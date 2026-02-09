import streamlit as st
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt
from streamlit_autorefresh import st_autorefresh

# Paths
FEATURE_FILE = Path("runtime/features.csv")
DECISION_FILE = Path("runtime/decision_log.csv")

# Page config
st.set_page_config(layout="wide")
st.title("IMS Bearing Predictive Maintenance Dashboard")

# Auto-refresh every 1 second
st_autorefresh(interval=1000, key="refresh")

# Plot helper
def plot_series(df, column, title, ylabel):
    if column not in df.columns or df.empty:
        st.warning(f"{column} not available yet")
        return

    fig, ax = plt.subplots(figsize=(6, 3))
    ax.plot(df.index, df[column])
    ax.set_title(title)
    ax.set_xlabel("Sample")
    ax.set_ylabel(ylabel)
    ax.grid(True)
    st.pyplot(fig, clear_figure=True)

# Feature Monitoring
st.header("Sensor Feature Monitoring")

if FEATURE_FILE.exists():
    df_feat = pd.read_csv(FEATURE_FILE)

    if not df_feat.empty and "sample" in df_feat.columns:
        df_feat = df_feat.set_index("sample")

        st.subheader("Time-Domain Features")
        c1, c2 = st.columns(2)

        with c1:
            plot_series(df_feat, "rms", "RMS Vibration", "RMS")
            plot_series(df_feat, "crest", "Crest Factor", "Crest")

        with c2:
            plot_series(df_feat, "kurtosis", "Kurtosis", "Kurtosis")
            plot_series(df_feat, "peak", "Peak Amplitude", "Peak")

        st.subheader("Frequency-Domain Features")
        c3, c4 = st.columns(2)

        with c3:
            plot_series(df_feat, "low_band", "Low-Frequency Energy", "Amplitude")

        with c4:
            plot_series(df_feat, "high_band", "High-Frequency Energy", "Amplitude")
else:
    st.info("Waiting for feature data...")