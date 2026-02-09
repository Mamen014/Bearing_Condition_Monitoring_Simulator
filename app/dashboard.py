import streamlit as st
import pandas as pd
from pathlib import Path
from streamlit_autorefresh import st_autorefresh

# --------------------------------------------------
# Paths
# --------------------------------------------------
FEATURE_FILE = Path("runtime/features.csv")
DECISION_FILE = Path("runtime/decision_log.csv")

# --------------------------------------------------
# Page config
# --------------------------------------------------
st.set_page_config(layout="wide")
st.title("IMS Bearing Predictive Maintenance Dashboard")

# Refresh every 2 seconds
st_autorefresh(interval=2000, key="refresh")

# --------------------------------------------------
# Constants
# --------------------------------------------------
PLOT_WINDOW = 300

STATE_COLORS = {
    "NORMAL": "#2ecc71",
    "EARLY_WARNING": "#f1c40f",
    "WARNING": "#e67e22",
    "CRITICAL": "#e74c3c",
}

# --------------------------------------------------
# Cached loaders (critical for performance)
# --------------------------------------------------
@st.cache_data(ttl=2)
def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)

# --------------------------------------------------
# Plot helper (Streamlit native)
# --------------------------------------------------
def plot_series(df, column):
    if column not in df.columns or df.empty:
        st.info(f"{column} not available yet")
        return

    st.line_chart(df[column].tail(PLOT_WINDOW), height=220)

# ==================================================
# Feature Monitoring
# ==================================================
st.header("Sensor Feature Monitoring")

df_feat = load_csv(FEATURE_FILE)

if not df_feat.empty and "sample" in df_feat.columns:
    df_feat = df_feat.set_index("sample")

    # -----------------------------
    # Time-Domain Features
    # -----------------------------
    st.subheader("Time-Domain Features")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**RMS Vibration Level**")
        plot_series(df_feat, "rms")

        st.markdown("**Crest Factor (Shock Indicator)**")
        plot_series(df_feat, "crest")

    with c2:
        st.markdown("**Kurtosis (Impulsiveness)**")
        plot_series(df_feat, "kurtosis")

        st.markdown("**Peak Amplitude**")
        plot_series(df_feat, "peak")

    # -----------------------------
    # Frequency-Domain Features
    # -----------------------------
    st.subheader("Frequency-Domain Features")

    c3, c4 = st.columns(2)

    with c3:
        st.markdown("**Low-Frequency Energy**")
        plot_series(df_feat, "low_band")

    with c4:
        st.markdown("**High-Frequency Energy**")
        plot_series(df_feat, "high_band")

else:
    st.info("Waiting for feature data...")

# ==================================================
# Health Index & Decision
# ==================================================
st.header("Bearing Health & Engineering Decision")

df_dec = load_csv(DECISION_FILE)

if not df_dec.empty and "sample" in df_dec.columns:
    df_dec = df_dec.set_index("sample")

    # -----------------------------
    # Health Metrics
    # -----------------------------
    st.subheader("Health Index & Degradation Trend")

    c5, c6 = st.columns(2)

    with c5:
        st.markdown("**Composite Health Index (CHI)**")
        plot_series(df_dec, "health_index")

        st.markdown("**Smoothed Health Index (EWMA)**")
        plot_series(df_dec, "ewma_chi")

    with c6:
        st.markdown("**Health Degradation Rate (Slope)**")
        plot_series(df_dec, "slope")

    # -----------------------------
    # Current Condition Panel
    # -----------------------------
    latest = df_dec.iloc[-1]
    state = latest["state"]

    st.subheader("Current Bearing Condition")

    st.markdown(
        f"""
        <div style="
            padding: 1.2rem;
            border-radius: 12px;
            background-color: {STATE_COLORS.get(state, "#bdc3c7")};
            color: white;
            font-size: 1.3rem;
            font-weight: 600;
        ">
            <div>STATE: {state}</div>
            <div style="margin-top: 0.4rem; font-size: 1.05rem;">
                ACTION: {latest["action"]}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

else:
    st.info("Waiting for decision data...")
