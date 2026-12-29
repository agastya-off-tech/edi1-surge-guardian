
import time
import csv
import os
import math

from collections import deque
from datetime import datetime
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.window_aggregator import compute_window_features


# --------------------------------------------------
# 1. FALLBACK ML IMPLEMENTATION
# --------------------------------------------------

def fallback_predict_window(features):

    rps = features["rps"]

    if rps < 100:
        prediction = "Normal"
        probabilities = {
            "Normal": 0.93,
            "Flash_Crowd": 0.05,
            "DDoS": 0.02
        }

    elif (
        features["url_entropy"] > 1.0
        and features["ip_entropy"] > 2.5
    ):
        prediction = "Flash_Crowd"
        probabilities = {
            "Normal": 0.02,
            "Flash_Crowd": 0.88,
            "DDoS": 0.10
        }

    else:
        prediction = "DDoS"
        probabilities = {
            "Normal": 0.01,
            "Flash_Crowd": 0.09,
            "DDoS": 0.90
        }

    return {
        "prediction": prediction,
        "prediction_source": "Backend fallback",
        "probabilities": probabilities,
        "uncertain": False,
        "anomaly": False
    }


# --------------------------------------------------
# 2. IMPORT REAL ML MODEL
# --------------------------------------------------

USING_REAL_ML = False

try:
    from ml.inference import predict_window

    USING_REAL_ML = True
    print("Real ML inference module loaded successfully.")

except Exception as e:

    print("WARNING: ML inference unavailable.")
    print("Using backend fallback instead.")
    print("Reason:", e)

    predict_window = fallback_predict_window


# --------------------------------------------------
# 3. FALLBACK RESPONSE ENGINE
# --------------------------------------------------

def fallback_generate_response(inference_result):

    prediction = inference_result.get("prediction")
    uncertain = inference_result.get("uncertain", False)

    if uncertain:
        return {
            "action": "MONITOR",
            "severity": "WARNING",
            "message": "Prediction is uncertain. Monitor traffic.",
            "recommended_steps": [
                "Monitor traffic metrics",
                "Review model probabilities",
                "Collect more data"
            ]
        }

    if prediction == "Normal":
        return {
            "action": "ALLOW",
            "severity": "LOW",
            "message": "Traffic appears normal. Allow requests.",
            "recommended_steps": [
                "Continue normal traffic processing",
                "Keep monitoring traffic metrics"
            ]
        }

    if prediction == "Flash_Crowd":
        return {
            "action": "SCALE",
            "severity": "MEDIUM",
            "message": "Legitimate traffic surge detected. Scale resources.",
            "recommended_steps": [
                "Increase server capacity",
                "Enable load balancing",
                "Use caching where possible"
            ]
        }

    if prediction == "DDoS":
        return {
            "action": "RATE_LIMIT_AND_PROTECT",
            "severity": "CRITICAL",
            "message": "Potential DDoS traffic detected.",
            "recommended_steps": [
                "Apply rate limiting",
                "Enable protective filtering",
                "Alert the security team"
            ]
        }

    return {
        "action": "MONITOR",
        "severity": "WARNING",
        "message": "Unknown prediction. Human review recommended.",
        "recommended_steps": [
            "Inspect incoming traffic",
            "Review model output"
        ]
    }


# --------------------------------------------------
# 4. IMPORT REAL RESPONSE ENGINE
# --------------------------------------------------

USING_REAL_RESPONSE_ENGINE = False

try:
    from ml.response_engine import generate_response

    USING_REAL_RESPONSE_ENGINE = True
    print("Real response engine loaded successfully.")

except Exception as e:

    print("WARNING: Response engine unavailable.")
    print("Using backend fallback instead.")
    print("Reason:", e)

    generate_response = fallback_generate_response


# --------------------------------------------------
# 5. OPTIONAL BASELINE IMPORT
# --------------------------------------------------

USING_REAL_BASELINE = False

try:
    from baseline.fixed_threshold import evaluate_fixed_threshold

    USING_REAL_BASELINE = True
    print("Real fixed-threshold module loaded successfully.")

except Exception as e:

    print("WARNING: Baseline module unavailable.")
    print("Using backend fallback instead.")
    print("Reason:", e)

    def evaluate_fixed_threshold(rps, threshold=200.0):

        alert = rps > threshold

        return {
            "alert": alert,
            "decision": "BLOCK_EXCESS" if alert else "ALLOW"
        }


# --------------------------------------------------
# 6. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="EDI-1 Traffic Surge Backend",
    version="1.1"
)


# CORS configuration

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# 7. CONFIGURATION
# --------------------------------------------------

WINDOW_SECONDS = 5.0
MAX_EVENTS = 20000

live_logs = deque(maxlen=MAX_EVENTS)
metric_history = deque(maxlen=60)

events_lock = Lock()


# --------------------------------------------------
# 8. CSV LOGGING SETUP
# --------------------------------------------------

LOG_CSV = os.path.join("data", "traffic_log.csv")

os.makedirs("data", exist_ok=True)

if not os.path.exists(LOG_CSV) or os.path.getsize(LOG_CSV) == 0:

    with open(LOG_CSV, "w", newline="", encoding="utf-8") as f:

        csv.writer(f).writerow(
            ["timestamp", "ip", "url", "status"]
        )


# --------------------------------------------------
# 9. MONITORED WEBSITE ROUTES
# --------------------------------------------------

MONITORED_PATHS = {
    "/home",
    "/products",
    "/search",
    "/cart",
    "/checkout",
    "/login"
}


# --------------------------------------------------
# 10. REQUEST LOGGING MIDDLEWARE
# --------------------------------------------------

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


# --------------------------------------------------
# 11. DEMO WEBSITE ROUTES
# --------------------------------------------------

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


# --------------------------------------------------
# 12. HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
async def health():

    return {
        "status": "running",
        "message": "Local backend is ready"
    }


# --------------------------------------------------
# 13. HELPER FUNCTIONS
# --------------------------------------------------

def normalize_prediction(label):

    label = str(label or "Normal")

    if label == "DDoS_Attack":
        return "DDoS"

    return label


def safe_probability(probabilities, label):

    try:
        value = float(probabilities.get(label, 0.0))

        if not math.isfinite(value):
            return 0.0

        return round(max(0.0, min(1.0, value)), 4)

    except (TypeError, ValueError):
        return 0.0


# --------------------------------------------------
# 14. LATEST METRICS + ML + RESPONSE ENGINE
# --------------------------------------------------

@app.get("/metrics/latest")
async def get_latest_metrics():

    # Get requests from the last 5 seconds

    cutoff = time.monotonic() - WINDOW_SECONDS

    with events_lock:

        recent = [
            row.copy()
            for row in live_logs
            if row["timestamp"] >= cutoff
        ]

        total_logged = len(live_logs)

    # Calculate six traffic features

    features = compute_window_features(
        recent,
        WINDOW_SECONDS
    )

    # ----------------------------------------------
    # STAGE 1: ML INFERENCE
    # ----------------------------------------------

    inference_mode = "Real ML" if USING_REAL_ML else "Fallback"

    try:

        ml_out = predict_window(features)

        if not isinstance(ml_out, dict):
            raise TypeError("ML inference must return a dictionary.")

    except Exception as e:

        print("ML inference runtime error:", e)

        # Use conservative fallback and mark uncertainty.
        ml_out = fallback_predict_window(features)

        ml_out["uncertain"] = True
        ml_out["prediction_source"] = (
            "Backend fallback after ML runtime error"
        )

        inference_mode = "Fallback after runtime error"

    # Normalize the prediction label

    prediction = normalize_prediction(
        ml_out.get("prediction", "Normal")
    )

    uncertain = bool(
        ml_out.get("uncertain", False)
    )

    # ----------------------------------------------
    # STAGE 2: THREE-CLASS PROBABILITIES
    # ----------------------------------------------

    raw_probabilities = ml_out.get("probabilities", {})

    if not isinstance(raw_probabilities, dict):
        raw_probabilities = {}

    # Support the previous DDoS_Attack label if encountered.

    if (
        "DDoS" not in raw_probabilities
        and "DDoS_Attack" in raw_probabilities
    ):
        raw_probabilities = dict(raw_probabilities)
        raw_probabilities["DDoS"] = raw_probabilities["DDoS_Attack"]

    probabilities = {
        "Normal": safe_probability(
            raw_probabilities, "Normal"
        ),

        "Flash_Crowd": safe_probability(
            raw_probabilities, "Flash_Crowd"
        ),

        "DDoS": safe_probability(
            raw_probabilities, "DDoS"
        )
    }

    normal_prob = probabilities["Normal"]
    flash_prob = probabilities["Flash_Crowd"]
    ddos_prob = probabilities["DDoS"]

    # ----------------------------------------------
    # STAGE 3: RESPONSE ENGINE
    # ----------------------------------------------

    # Pass the complete inference result to the response engine.

    inference_for_response = dict(ml_out)

    inference_for_response["prediction"] = prediction
    inference_for_response["uncertain"] = uncertain

    response_mode = (
        "Real response engine"
        if USING_REAL_RESPONSE_ENGINE
        else "Fallback"
    )

    try:

        response_out = generate_response(
            inference_for_response
        )

        if not isinstance(response_out, dict):
            raise TypeError(
                "Response engine must return a dictionary."
            )

    except Exception as e:

        print("Response engine runtime error:", e)

        # A failed response engine should recommend monitoring.

        safe_inference = dict(inference_for_response)
        safe_inference["uncertain"] = True

        response_out = fallback_generate_response(
            safe_inference
        )

        response_mode = "Fallback after runtime error"

    # Extract response engine outputs

    action = response_out.get(
        "action", "MONITOR"
    )

    severity = response_out.get(
        "severity", "WARNING"
    )

    message = response_out.get(
        "message", "No response message available."
    )

    recommended_steps = response_out.get(
        "recommended_steps", []
    )

    # ----------------------------------------------
    # STAGE 4: FIXED THRESHOLD
    # ----------------------------------------------

    baseline_out = evaluate_fixed_threshold(
        features["rps"]
    )

    # ----------------------------------------------
    # STAGE 5: COMBINE EVERYTHING
    # ----------------------------------------------

    snapshot = {

        "timestamp": datetime.now().strftime("%H:%M:%S"),

        "total_requests_logged": total_logged,

        # Six traffic features

        **features,

        # ML predictions

        "prediction": prediction,

        "probabilities": probabilities,

        "normal_prob": normal_prob,
        "flash_prob": flash_prob,
        "ddos_prob": ddos_prob,

        "uncertain": uncertain,

        "prediction_source": ml_out.get(
            "prediction_source"
        ),

        "uncertainty_band": ml_out.get(
            "uncertainty_band"
        ),

        # Additional ML analysis

        "anomaly": ml_out.get(
            "anomaly", False
        ),

        "anomaly_score": ml_out.get(
            "anomaly_score"
        ),

        "rule_result": ml_out.get(
            "rule_result"
        ),

        "ml_prediction": normalize_prediction(
            ml_out.get("ml_prediction", prediction)
        ),

        "rule_ml_disagreement": ml_out.get(
            "rule_ml_disagreement", False
        ),

        "top_reasons": ml_out.get(
            "top_reasons", []
        ),

        # Response engine

        "action": action,

        "recommended_action": action,

        "severity": severity,

        "message": message,

        "recommended_steps": recommended_steps,

        # Fixed threshold output

        "fixed_threshold": baseline_out,

        # Integration diagnostics

        "integration_status": {
            "ml_inference": inference_mode,
            "response_engine": response_mode,
            "baseline": (
                "Real baseline"
                if USING_REAL_BASELINE
                else "Fallback"
            )
        }
    }

    # Save snapshot for frontend history charts

    with events_lock:

        metric_history.append(snapshot.copy())

    return snapshot


# --------------------------------------------------
# 15. METRIC HISTORY
# --------------------------------------------------

@app.get("/metrics/history")
async def get_metric_history():

    with events_lock:

        return list(metric_history)


# --------------------------------------------------
# 16. RECENT REQUEST LOGS
# --------------------------------------------------

@app.get("/logs/recent")
async def get_recent_logs():

    with events_lock:

        return list(live_logs)[-15:][::-1]
    