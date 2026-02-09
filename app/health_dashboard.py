import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from streamlit_autorefresh import st_autorefresh
from config import *

# Config
DATA_FILE = Path("runtime/decision_log.csv")

WINDOW = 400

STATE_COLORS = {
    "NORMAL": "#E8F5E9",
    "EARLY_WARNING": "#FFF8E1",
    "WARNING": "#FFE0B2",
    "CRITICAL": "#FDECEA",
}

LINE_COLOR = "#1C1C1C"
ACCENT_COLOR = "#B71C1C"

# -----------------------------
# Page setup
# -----------------------------
st.set_page_config(layout="wide")
st.title("Bearing Health Monitoring")

st_autorefresh(interval=1000, key="refresh")

if not DATA_FILE.exists():
    st.info("Waiting for health index data...")
    st.stop()

df = pd.read_csv(DATA_FILE)

if df.empty:
    st.info("Health data not available yet...")
    st.stop()

df = df.tail(WINDOW)

# -----------------------------
# KPI Header (Luxury touch)
# -----------------------------
latest = df.iloc[-1]

col1, col2, col3 = st.columns(3)
col1.metric("Health Index", f"{latest['ewma_chi']:.2f}")
col2.metric("Trend (Slope)", f"{latest['slope']:.4f}")
col3.metric("State", latest["state"])

st.divider()

# -----------------------------
# Plot
# -----------------------------
fig, ax = plt.subplots(figsize=(12, 4))

# Background state zones
for i in range(len(df) - 1):
    state = df.iloc[i]["state"]
    ax.axvspan(
        df.iloc[i]["sample"],
        df.iloc[i + 1]["sample"],
        color=STATE_COLORS[state],
        alpha=0.35,
        linewidth=0,
    )

# Health index line
ax.plot(
    df["sample"],
    df["ewma_chi"],
    color=LINE_COLOR,
    linewidth=2.5,
    label="EWMA Health Index",
)

# State transitions (minimal markers)
state_changes = df["state"] != df["state"].shift(1)
for _, row in df[state_changes].iterrows():
    ax.axvline(
        row["sample"],
        color=ACCENT_COLOR,
        linestyle="--",
        alpha=0.6,
        linewidth=1,
    )

# Styling
ax.set_title("Composite Bearing Health Index", fontsize=14, weight="bold")
ax.set_xlabel("Sample")
ax.set_ylabel("Health Index")
ax.grid(True, alpha=0.2)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

st.pyplot(fig, clear_figure=True)

# -----------------------------
# Engineering Action (Clear & Calm)
# -----------------------------
st.subheader("Recommended Engineering Action")

st.markdown(
    f"""
**Current Condition:** `{latest['state']}`  
**Action:** {latest['action']}
"""
)
