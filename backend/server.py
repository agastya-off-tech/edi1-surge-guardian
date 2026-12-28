import time
import csv
import os

from collections import deque
from datetime import datetime
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.window_aggregator import compute_window_features


# Optional imports from teammates

try:
    from baseline.fixed_threshold import evaluate_fixed_threshold
except Exception:
    def evaluate_fixed_threshold(rps, threshold=200.0):
        alert = rps > threshold
        return {
            "alert": alert,
            "decision": "BLOCK_EXCESS" if alert else "ALLOW"
        }


try:
    from ml.inference import predict_window
except Exception:
    def predict_window(features):
        rps = features["rps"]

        if rps < 100:
            return {
                "prediction": "Normal",
                "flash_prob": 0.05,
                "ddos_prob": 0.02,
                "action": "KEEP_BASELINE (1x)"
            }

        if (features["url_entropy"] > 1.0
                and features["ip_entropy"] > 2.5):
            return {
                "prediction": "Flash_Crowd",
                "flash_prob": 0.88,
                "ddos_prob": 0.10,
                "action": "SCALE_UP (+2 Workers)"
            }

        return {
            "prediction": "DDoS_Attack",
            "flash_prob": 0.09,
            "ddos_prob": 0.90,
            "action": "FREEZE_SCALING + RATE_LIMIT"
        }


# FastAPI application

app = FastAPI(
    title="EDI-1 Traffic Surge Backend",
    version="1.0"
)

# Allow frontend connections during development

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# Configuration

WINDOW_SECONDS = 5.0
MAX_EVENTS = 20000

live_logs = deque(maxlen=MAX_EVENTS)
metric_history = deque(maxlen=60)

events_lock = Lock()


# CSV logging setup

LOG_CSV = os.path.join("data", "traffic_log.csv")

os.makedirs("data", exist_ok=True)

if not os.path.exists(LOG_CSV) or os.path.getsize(LOG_CSV) == 0:
    with open(LOG_CSV, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(
            ["timestamp", "ip", "url", "status"]
        )


# Six monitored routes

MONITORED_PATHS = {
    "/home",
    "/products",
    "/search",
    "/cart",
    "/checkout",
    "/login"
}


# Middleware: records incoming traffic

@app.middleware("http")
async def log_requests(request: Request, call_next):

    response = await call_next(request)

    path = request.url.path

    if path in MONITORED_PATHS:

        now = time.monotonic()

        client_ip = request.headers.get(
            "X-Forwarded-For",
            request.client.host if request.client else "unknown"
        ).split(",")[0].strip()

        entry = {
            "timestamp": now,
            "ip": client_ip,
            "url": path,
            "status": response.status_code
        }

        with events_lock:
            live_logs.append(entry)

            with open(LOG_CSV, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([
                    datetime.now().strftime("%H:%M:%S"),
                    client_ip,
                    path,
                    response.status_code
                ])

    return response


# Demo webpage routes
@app.get("/home")
def home():
    return {"page": "home"}


@app.get("/products")
def products():
    return {"page": "products"}


@app.get("/search")
def search():
    return {"page": "search"}


@app.get("/cart")
def cart():
    return {"page": "cart"}


@app.get("/checkout")
def checkout():
    return {"page": "checkout"}


@app.get("/login")
def login():
    return {"page": "login"}

# Health check

@app.get("/health")
async def health():
    return {
        "status": "running",
        "message": "Local backend is ready"
    }


# Latest metrics + ML + baseline

@app.get("/metrics/latest")
async def get_latest_metrics():

    cutoff = time.monotonic() - WINDOW_SECONDS

    with events_lock:
        recent = [
            row.copy()
            for row in live_logs
            if row["timestamp"] >= cutoff
        ]
        total_logged = len(live_logs)
    features = compute_window_features(
        recent,
        WINDOW_SECONDS
    )

    ml_out = predict_window(features)

    baseline_out = evaluate_fixed_threshold(
        features["rps"]
    )

    snapshot = {
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "total_requests_logged": total_logged,

        **features,

        "prediction": ml_out.get("prediction", "Normal"),
        "flash_prob": ml_out.get("flash_prob", 0.0),
        "ddos_prob": ml_out.get("ddos_prob", 0.0),

        "recommended_action": ml_out.get(
            "action", "KEEP_BASELINE"
        ),

        "fixed_threshold": baseline_out
    }

    with events_lock:
        metric_history.append(snapshot.copy())

    return snapshot


# Previous metric snapshots

@app.get("/metrics/history")
async def get_metric_history():

    with events_lock:
        return list(metric_history)


# Latest 15 requests

@app.get("/logs/recent")
async def get_recent_logs():

    with events_lock:
        return list(live_logs)[-15:][::-1]
