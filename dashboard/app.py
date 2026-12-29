
import json
import time
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="AEGIS | Intelligent Traffic Monitoring",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent.parent
MOCK_FILE = BASE_DIR / "data" / "sample_metrics.json"
API_BASE = "http://127.0.0.1:8000"

# =========================================================
# AEGIS THEME
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background:
        radial-gradient(circle at 10% 0%, #172554 0%, transparent 30%),
        linear-gradient(135deg, #070b18 0%, #0b1120 55%, #111827 100%);
    color: #e5e7eb;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #101a30, #080e1d);
    border-right: 1px solid #263650;
}

[data-testid="stSidebar"] * {
    color: #dbeafe;
}

.hero {
    padding: 28px 30px;
    border: 1px solid #263b5c;
    border-radius: 20px;
    background: linear-gradient(120deg, #101f3c, #101827 65%, #172554);
    box-shadow: 0 12px 40px rgba(0,0,0,.25);
    margin-bottom: 24px;
}

.hero-title {
    font-size: 34px;
    font-weight: 800;
    letter-spacing: -1px;
    color: #f8fafc;
}

.hero-subtitle {
    color: #9fb5d4;
    font-size: 14px;
    margin-top: 8px;
}

.section-heading {
    font-size: 22px;
    font-weight: 750;
    color: #eaf2ff;
    margin: 20px 0 12px 0;
}

.metric-card {
    background: linear-gradient(145deg, #17243b, #101827);
    border: 1px solid #2c405f;
    border-radius: 15px;
    padding: 18px;
    min-height: 112px;
    box-shadow: 0 8px 22px rgba(0,0,0,.18);
}

.metric-label {
    color: #9db2ce;
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: .7px;
}

.metric-value {
    color: #f8fafc;
    font-size: 29px;
    font-weight: 800;
    margin-top: 8px;
}

.metric-caption {
    color: #93a4bb;
    font-size: 11px;
    margin-top: 5px;
}

.panel {
    background: #111c2e;
    border: 1px solid #283b58;
    border-radius: 16px;
    padding: 18px;
}

.status-pill {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 700;
    background: #173b31;
    color: #6ee7b7;
    border: 1px solid #23785a;
}

.warning-pill {
    background: #493318;
    color: #fbbf24;
    border: 1px solid #9a6a22;
}

div[data-testid="stTabs"] button {
    color: #a9bdd7;
    font-weight: 650;
}

div[data-testid="stTabs"] button[aria-selected="true"] {
    color: #60a5fa;
    border-bottom-color: #60a5fa;
}

.stButton button {
    border-radius: 10px;
    border: 1px solid #36577e;
    background: #172b49;
    color: #eaf2ff;
}

.stButton button:hover {
    border-color: #60a5fa;
    background: #203b60;
}

[data-testid="stDataFrame"] {
    border: 1px solid #2c405f;
    border-radius: 12px;
}

div[data-testid="stAlert"] {
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# DATA GENERATION FOR DEMO GRAPHS
# =========================================================

np.random.seed(42)

def make_traffic_data(mode, count=60):
    seconds = np.arange(count)

    if mode == "Normal":
        rps = np.random.normal(180, 45, count)
        rps = np.clip(rps, 65, 290)

    elif mode == "Flash Crowd":
        rps = np.random.normal(250, 65, count)
        surge = np.linspace(0, 220, count)
        rps = rps + surge * 0.35
        rps = np.clip(rps, 90, 550)

    else:
        rps = np.random.normal(600, 100, count)
        surge = np.linspace(0, 500, count)
        rps = rps + surge * 0.4
        rps = np.clip(rps, 250, 1300)

    return pd.DataFrame({
        "Time Window": seconds,
        "Requests Per Second": rps.astype(int)
    })


normal_data = make_traffic_data("Normal")
flash_data = make_traffic_data("Flash Crowd")
ddos_data = make_traffic_data("DDoS")


# =========================================================
# MOCK DATA
# =========================================================

def default_mock_data():
    now = datetime.now().strftime("%H:%M:%S")

    return {
        "latest": {
            "timestamp": now,
            "rps": 185,
            "total_requests_logged": 12450,
            "ip_entropy": 4.25,
            "url_entropy": 3.80,
            "iat_cv": 0.72,
            "max_ip_share": 0.12,
            "error_rate": 2.5,
            "prediction": "Normal",
            "flash_prob": 0.18,
            "ddos_prob": 0.08,
            "recommended_action": "Allow Traffic",
            "fixed_threshold": {
                "threshold": 200,
                "alert": False,
                "decision": "Normal",
                "est_dropped_pct": 0
            }
        },
        "history": [],
        "logs": []
    }


def load_mock_data():
    if not MOCK_FILE.exists():
        return default_mock_data()

    try:
        with open(MOCK_FILE, "r", encoding="utf-8") as file:
            raw = json.load(file)

        if "latest" in raw:
            return {
                "latest": raw.get("latest", {}),
                "history": raw.get("history", []),
                "logs": raw.get("logs", [])
            }

        if "data" in raw and isinstance(raw["data"], dict):
            raw = raw["data"]

        return {
            "latest": raw.get("latest", raw),
            "history": raw.get("history", []),
            "logs": raw.get("logs", [])
        }

    except Exception as error:
        st.error(f"Could not read mock data: {error}")
        return default_mock_data()


# =========================================================
# API CONNECTION
# =========================================================

def get_api_data():
    try:
        latest_response = requests.get(
            f"{API_BASE}/metrics/latest", timeout=2
        )
        history_response = requests.get(
            f"{API_BASE}/metrics/history", timeout=2
        )
        logs_response = requests.get(
            f"{API_BASE}/logs/recent", timeout=2
        )

        latest_response.raise_for_status()
        history_response.raise_for_status()
        logs_response.raise_for_status()

        latest = latest_response.json()
        history = history_response.json()
        logs = logs_response.json()

        if isinstance(history, dict):
            history = history.get("history", history.get("data", []))

        if isinstance(logs, dict):
            logs = logs.get("logs", logs.get("data", []))

        return {
            "latest": latest,
            "history": history,
            "logs": logs
        }, True

    except requests.RequestException:
        return None, False


# =========================================================
# SIDEBAR
# =========================================================

st.sidebar.markdown("## 🛡️ AEGIS CONTROL")

st.sidebar.markdown("---")

offline_mode = st.sidebar.toggle(
    "Offline Mock Mode",
    value=True,
    help="Use sample data without requiring the backend."
)

threshold = st.sidebar.slider(
    "Reference RPS Threshold",
    min_value=50,
    max_value=400,
    value=200,
    step=10
)

st.sidebar.markdown("---")
st.sidebar.markdown("### SYSTEM CONFIGURATION")
st.sidebar.caption("Traffic analysis and adaptive response")
st.sidebar.caption("Sliding window: 10 seconds")
st.sidebar.caption("Window stride: 2 seconds")
st.sidebar.caption("Refresh interval: 2 seconds")

st.sidebar.markdown("---")
st.sidebar.markdown("### PROJECT INFORMATION")
st.sidebar.caption("EDI Project 1")
st.sidebar.caption("Group 12")
st.sidebar.caption("Intelligent Traffic Surge Detection")


# =========================================================
# LOAD DATA
# =========================================================

if offline_mode:
    bundle = load_mock_data()
    connected = False
else:
    bundle, connected = get_api_data()

    if not connected:
        st.error(
            "Backend connection failed. Start the FastAPI server "
            "or enable Offline Mock Mode."
        )
        st.stop()

latest = bundle.get("latest", {})
history = bundle.get("history", [])
logs = bundle.get("logs", [])

def get_value(data, key, default=0):
    value = data.get(key, default)
    return default if value is None else value


rps = get_value(latest, "rps", 0)
ip_entropy = get_value(latest, "ip_entropy", 0)
url_entropy = get_value(latest, "url_entropy", 0)
iat_cv = get_value(latest, "iat_cv", 0)
max_ip_share = get_value(latest, "max_ip_share", 0)
error_rate = get_value(latest, "error_rate", 0)

prediction = str(get_value(latest, "prediction", "Unknown"))
flash_prob = get_value(latest, "flash_prob", 0)
ddos_prob = get_value(latest, "ddos_prob", 0)
recommended_action = str(
    get_value(latest, "recommended_action", "Not Available")
)

fixed = latest.get("fixed_threshold", {})
if not isinstance(fixed, dict):
    fixed = {}

fixed_decision = fixed.get(
    "decision",
    "Alert" if fixed.get("alert", False) else "Normal"
)

fixed_threshold = fixed.get("threshold", threshold)
estimated_dropped = fixed.get("est_dropped_pct", 0)


# =========================================================
# HERO HEADER
# =========================================================

st.markdown("""
<div class="hero">
    <div class="hero-title">🛡️ AEGIS | Intelligent Traffic Monitoring</div>
    <div class="hero-subtitle">
        Flash Crowd and DDoS Detection • Adaptive Response System • EDI Project 1
    </div>
</div>
""", unsafe_allow_html=True)

if offline_mode:
    st.warning(
        "OFFLINE DEMONSTRATION MODE — displayed detection metrics are sample values, "
        "not real-time ML predictions."
    )
else:
    st.success("Connected to FastAPI backend.")


# =========================================================
# LIVE METRIC CARDS
# =========================================================

st.markdown('<div class="section-heading">LIVE NETWORK OVERVIEW</div>',
            unsafe_allow_html=True)

def metric_card(label, value, caption):
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        <div class="metric-caption">{caption}</div>
    </div>
    """, unsafe_allow_html=True)


c1, c2, c3, c4 = st.columns(4)

with c1:
    metric_card("Requests / Second", f"{rps}", "Current traffic intensity")

with c2:
    metric_card("IP Entropy", f"{ip_entropy:.2f}", "Source IP distribution")

with c3:
    metric_card("URL Entropy", f"{url_entropy:.2f}", "Requested URL distribution")

with c4:
    metric_card("Error Rate", f"{error_rate}%", "Failed request percentage")


c5, c6, c7, c8 = st.columns(4)

with c5:
    metric_card("Inter-Arrival CV", f"{iat_cv:.2f}", "Request timing variation")

with c6:
    metric_card("Max IP Share", f"{max_ip_share}", "Largest source IP share")

with c7:
    metric_card("Flash Probability", f"{float(flash_prob):.2f}", "ML probability")

with c8:
    metric_card("DDoS Probability", f"{float(ddos_prob):.2f}", "ML probability")


# =========================================================
# MAIN NAVIGATION
# =========================================================

tabs = st.tabs([
    "📊 Graphs",
    "🌐 Traffic Monitoring System",
    "🔍 Traffic Analysis",
    "🧠 Detection & Analysis",
    "⚡ Action Taken"
])


# =========================================================
# TAB 1: GRAPHS
# =========================================================

with tabs[0]:

    st.markdown(
        '<div class="section-heading">TRAFFIC PATTERN VISUALIZATION</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "Each traffic scenario is shown independently to make its behaviour easier to compare."
    )

    def plot_traffic(df, title, color, key):
        fig = px.line(
            df,
            x="Time Window",
            y="Requests Per Second",
            title=title,
            markers=True
        )

        fig.update_traces(
            line=dict(color=color, width=3),
            marker=dict(size=5)
        )

        fig.add_hline(
            y=threshold,
            line_dash="dash",
            line_color="#fbbf24",
            annotation_text=f"Reference threshold: {threshold} RPS"
        )

        fig.update_layout(
            height=360,
            template="plotly_dark",
            paper_bgcolor="#111c2e",
            plot_bgcolor="#111c2e",
            font=dict(color="#dbeafe"),
            title_font_size=17,
            margin=dict(l=15, r=15, t=55, b=15),
            xaxis_title="Time Window",
            yaxis_title="Requests Per Second",
            legend_title=""
        )

        st.plotly_chart(fig, use_container_width=True, key=key)

    left, right = st.columns(2)

    with left:
        plot_traffic(
            normal_data,
            "Normal Traffic Pattern",
            "#34d399",
            "normal_graph"
        )

    with right:
        plot_traffic(
            flash_data,
            "Flash Crowd Traffic Pattern",
            "#fbbf24",
            "flash_graph"
        )

    plot_traffic(
        ddos_data,
        "DDoS Attack Traffic Pattern",
        "#fb7185",
        "ddos_graph"
    )

    st.markdown(
        '<div class="section-heading">TRAFFIC DISTRIBUTION</div>',
        unsafe_allow_html=True
    )

    comparison = pd.DataFrame({
        "Scenario": ["Normal", "Flash Crowd", "DDoS"],
        "Average RPS": [
            normal_data["Requests Per Second"].mean(),
            flash_data["Requests Per Second"].mean(),
            ddos_data["Requests Per Second"].mean()
        ]
    })

    fig = px.bar(
        comparison,
        x="Scenario",
        y="Average RPS",
        color="Scenario",
        color_discrete_map={
            "Normal": "#34d399",
            "Flash Crowd": "#fbbf24",
            "DDoS": "#fb7185"
        },
        text_auto=".0f"
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#111c2e",
        plot_bgcolor="#111c2e",
        height=350,
        showlegend=False
    )

    st.plotly_chart(fig, use_container_width=True)


# =========================================================
# TAB 2: TRAFFIC MONITORING
# =========================================================

with tabs[1]:

    st.markdown(
        '<div class="section-heading">REAL-TIME TRAFFIC MONITORING</div>',
        unsafe_allow_html=True
    )

    st.caption("Current traffic information received from the selected data source.")

    m1, m2, m3 = st.columns(3)

    with m1:
        st.metric("Current RPS", f"{rps}")

    with m2:
        st.metric("Total Requests", f"{get_value(latest, 'total_requests_logged', 0):,}")

    with m3:
        st.metric("Error Rate", f"{error_rate}%")

    st.markdown("### Current Traffic Status")

    if prediction.lower() == "normal":
        st.success(f"🟢 {prediction} Traffic")
    elif "flash" in prediction.lower():
        st.warning(f"🟡 {prediction}")
    elif "ddos" in prediction.lower():
        st.error(f"🔴 {prediction}")
    else:
        st.info(f"Status: {prediction}")

    st.markdown("### Traffic History")

    if isinstance(history, list) and len(history) > 0:
        history_df = pd.DataFrame(history)

        if "timestamp" in history_df.columns and "rps" in history_df.columns:
            fig = px.line(
                history_df,
                x="timestamp",
                y="rps",
                markers=True,
                title="Requests Per Second Over Time"
            )

            fig.add_hline(
                y=threshold,
                line_dash="dash",
                line_color="#fbbf24",
                annotation_text="Reference threshold"
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="#111c2e",
                plot_bgcolor="#111c2e",
                height=400
            )

            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            history_df,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No backend history is currently available.")


# =========================================================
# TAB 3: TRAFFIC ANALYSIS
# =========================================================

with tabs[2]:

    st.markdown(
        '<div class="section-heading">NETWORK TRAFFIC ANALYSIS</div>',
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Traffic Indicator Values")

        indicator_df = pd.DataFrame({
            "Indicator": [
                "Requests Per Second",
                "IP Entropy",
                "URL Entropy",
                "Inter-Arrival CV",
                "Maximum IP Share",
                "Error Rate"
            ],
            "Current Value": [
                rps,
                ip_entropy,
                url_entropy,
                iat_cv,
                max_ip_share,
                error_rate
            ]
        })

        st.dataframe(
            indicator_df,
            use_container_width=True,
            hide_index=True
        )

    with col2:
        st.markdown("### Indicator Distribution")

        fig = go.Figure()

        fig.add_trace(go.Bar(
            x=indicator_df["Indicator"],
            y=indicator_df["Current Value"],
            marker=dict(
                color=[
                    "#60a5fa",
                    "#34d399",
                    "#a78bfa",
                    "#fbbf24",
                    "#fb7185",
                    "#38bdf8"
                ]
            )
        ))

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#111c2e",
            plot_bgcolor="#111c2e",
            height=390,
            xaxis_tickangle=-25
        )

        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Traffic Scenario Comparison")

    scenario_df = pd.DataFrame({
        "Scenario": ["Normal", "Flash Crowd", "DDoS"],
        "Average RPS": [
            normal_data["Requests Per Second"].mean(),
            flash_data["Requests Per Second"].mean(),
            ddos_data["Requests Per Second"].mean()
        ],
        "Maximum RPS": [
            normal_data["Requests Per Second"].max(),
            flash_data["Requests Per Second"].max(),
            ddos_data["Requests Per Second"].max()
        ],
        "Minimum RPS": [
            normal_data["Requests Per Second"].min(),
            flash_data["Requests Per Second"].min(),
            ddos_data["Requests Per Second"].min()
        ]
    })

    st.dataframe(
        scenario_df.round(2),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# TAB 4: DETECTION AND ANALYSIS
# =========================================================

with tabs[3]:

    st.markdown(
        '<div class="section-heading">INTELLIGENT DETECTION ENGINE</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "ML probabilities and the fixed-threshold baseline are displayed separately."
    )

    d1, d2 = st.columns(2)

    with d1:
        st.markdown("### ML Detection Probabilities")

        probability_df = pd.DataFrame({
            "Traffic Class": ["Flash Crowd", "DDoS"],
            "Probability": [
                float(flash_prob),
                float(ddos_prob)
            ]
        })

        fig = px.bar(
            probability_df,
            x="Traffic Class",
            y="Probability",
            color="Traffic Class",
            color_discrete_map={
                "Flash Crowd": "#fbbf24",
                "DDoS": "#fb7185"
            },
            text_auto=".2f"
        )

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#111c2e",
            plot_bgcolor="#111c2e",
            height=350,
            yaxis=dict(range=[0, 1])
        )

        st.plotly_chart(fig, use_container_width=True)

    with d2:
        st.markdown("### Detection Verdict")

        st.markdown(f"""
        <div class="panel">
            <p style="color:#94a3b8;">ML Prediction</p>
            <h2 style="color:#60a5fa;">{prediction}</h2>
            <hr style="border-color:#334155;">
            <p style="color:#94a3b8;">Fixed Threshold Verdict</p>
            <h2 style="color:#fbbf24;">{fixed_decision}</h2>
            <p style="color:#94a3b8;">Threshold: {fixed_threshold} RPS</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("### ML vs Fixed Threshold Comparison")

    comparison_df = pd.DataFrame({
        "Detection Method": ["Machine Learning", "Fixed Threshold"],
        "Verdict": [prediction, str(fixed_decision)],
        "Decision Basis": [
            "Model output",
            f"RPS reference: {fixed_threshold}"
        ]
    })

    st.dataframe(
        comparison_df,
        use_container_width=True,
        hide_index=True
    )

    st.markdown("### Estimated Traffic Dropped")

    st.metric(
        "Estimated Dropped Traffic",
        f"{estimated_dropped}%"
    )

    st.info(
        "The estimated dropped-traffic value is displayed from the backend "
        "baseline output. It is not independently calculated by this dashboard."
    )


# =========================================================
# TAB 5: ACTION TAKEN
# =========================================================

with tabs[4]:

    st.markdown(
        '<div class="section-heading">ADAPTIVE RESPONSE MANAGEMENT</div>',
        unsafe_allow_html=True
    )

    st.markdown("### Recommended Response")

    st.markdown(f"""
    <div class="panel">
        <p style="color:#94a3b8;">Current Recommended Action</p>
        <h2 style="color:#34d399;">{recommended_action}</h2>
        <p style="color:#94a3b8;">
            This action is displayed from the current detection output.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Response State")

    if prediction.lower() == "normal":
        st.success("🟢 Normal State — monitor incoming traffic.")
    elif "flash" in prediction.lower():
        st.warning("🟡 Flash Crowd State — handle legitimate traffic surge.")
    elif "ddos" in prediction.lower():
        st.error("🔴 DDoS State — follow the configured mitigation playbook.")
    else:
        st.info("Detection state is currently unavailable.")

    st.markdown("### Action Summary")

    action_df = pd.DataFrame({
        "Parameter": [
            "ML Prediction",
            "Flash Crowd Probability",
            "DDoS Probability",
            "Recommended Action",
            "Fixed Threshold Verdict",
            "Reference Threshold"
        ],
        "Value": [
            prediction,
            flash_prob,
            ddos_prob,
            recommended_action,
            fixed_decision,
            fixed_threshold
        ]
    })

    st.dataframe(
        action_df,
        use_container_width=True,
        hide_index=True
    )

    st.markdown("### Recent Request Logs")

    if isinstance(logs, list) and len(logs) > 0:
        logs_df = pd.DataFrame(logs)

        st.dataframe(
            logs_df.head(15),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No recent request logs are available.")


# =========================================================
# FOOTER
# =========================================================

st.markdown("---")

footer1, footer2 = st.columns(2)

with footer1:
    st.caption("🛡️ AEGIS — Intelligent Traffic Monitoring System")

with footer2:
    st.caption(
        f"Last dashboard refresh: {datetime.now().strftime('%H:%M:%S')}"
    )


# =========================================================
# AUTO REFRESH
# =========================================================

if not offline_mode:
    time.sleep(2)
    st.rerun()
