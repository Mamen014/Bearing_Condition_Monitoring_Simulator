"""Simple bearing vibration monitoring dashboard."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

RUNTIME = ROOT / "runtime"
FEATURE_FILE = RUNTIME / "features.csv"
WAVEFORM_FILE = RUNTIME / "latest_waveform.csv"
SPECTRUM_FILE = RUNTIME / "latest_spectrum.csv"

st.set_page_config(
    page_title="Bearing Vibration Monitor",
    page_icon="",
    layout="wide",
)
st_autorefresh(interval=2_000, key="bearing-monitor-refresh")

st.title("Bearing Vibration Monitor")
st.caption("Vibration condition overview · measurement replay · time and frequency diagnostics")

with st.sidebar:
    st.header("Monitoring configuration")
    baseline_windows = st.number_input(
        "Healthy reference windows",
        min_value=5,
        max_value=500,
        value=50,
        step=5,
    )
    warning_multiplier = st.number_input(
        "Warning threshold × baseline",
        min_value=1.05,
        max_value=5.0,
        value=1.5,
        step=0.05,
    )
    alarm_multiplier = st.number_input(
        "Alarm threshold × baseline",
        min_value=1.10,
        max_value=8.0,
        value=2.0,
        step=0.05,
    )
    st.caption(
        "Relative demonstration limits only. They are not ISO, OEM or "
        "machine-protection alarm settings."
    )

if not FEATURE_FILE.exists():
    st.info(
        "No processed vibration measurements found. Run the ETL pipeline first:\n\n"
        "python scripts/run_pipeline.py --replay --delay 0.2"
    )
    st.stop()


@st.cache_data(ttl=1)
def read_csv(path: str) -> pd.DataFrame:
    file_path = Path(path)
    if not file_path.exists() or file_path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(file_path)


features = read_csv(str(FEATURE_FILE))
if features.empty:
    st.info("The feature file is empty. Start the ETL pipeline to ingest measurements.")
    st.stop()

features = features.sort_values("measurement_index").reset_index(drop=True)
latest = features.iloc[-1]
baseline_count = min(int(baseline_windows), len(features))
baseline_values = pd.to_numeric(
    features["signal_rms"].head(baseline_count), errors="coerce"
).dropna()

if baseline_values.empty:
    st.error("The selected reference window does not contain valid RMS measurements.")
    st.stop()

baseline_rms = float(baseline_values.median())
warning_limit = baseline_rms * float(warning_multiplier)
alarm_limit = baseline_rms * float(alarm_multiplier)
if alarm_limit <= warning_limit:
    st.warning("Alarm threshold must exceed warning threshold. It has been adjusted for display.")
    alarm_limit = warning_limit * 1.01

current_rms = float(latest["signal_rms"])
if len(features) < int(baseline_windows):
    condition = "LEARNING"
elif current_rms >= alarm_limit:
    condition = "ALARM"
elif current_rms >= warning_limit:
    condition = "WARNING"
else:
    condition = "NORMAL"

asset = str(latest.get("asset_id", "Unspecified asset"))
bearing = str(latest.get("bearing_id", "Unspecified bearing"))
channel = int(latest.get("channel_index", 0))
sample_rate = float(latest.get("sample_rate_hz", 0.0))
timestamp = latest.get("timestamp", "")
source_file = latest.get("source_file", "")

meta1, meta2, meta3, meta4 = st.columns(4)
meta1.metric("Asset", asset)
meta2.metric("Bearing", bearing)
meta3.metric("Sensor channel", f"{channel + 1} (column {channel})")
meta4.metric("Sampling rate", f"{sample_rate:,.0f} Hz")

if condition == "NORMAL":
    st.success("BEARING CONDITION: NORMAL")
elif condition == "WARNING":
    st.warning("BEARING CONDITION: WARNING — inspect vibration trend and operating condition.")
elif condition == "ALARM":
    st.error("BEARING CONDITION: ALARM — investigate the bearing and verify measurement validity.")
else:
    st.info(
        f"BEARING CONDITION: LEARNING — collecting the configured reference window "
        f"({len(features)}/{int(baseline_windows)} measurements)."
    )

st.subheader("Latest vibration measurement")
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Overall RMS", f"{current_rms:.5g}", help="DC-removed signal RMS, in source units.")
k2.metric("Peak", f"{float(latest['peak']):.5g}", help="Largest absolute AC amplitude.")
k3.metric("Peak-to-peak", f"{float(latest['peak_to_peak']):.5g}")
k4.metric("Crest factor", f"{float(latest['crest_factor']):.3f}")
k5.metric("Kurtosis", f"{float(latest['kurtosis']):.3f}")

st.caption(
    f"Measurement: {source_file} · Source timestamp: {timestamp or 'not encoded in filename'} · "
    f"Samples: {int(latest['sample_count']):,} · Duration: {float(latest['duration_s']):.3f} s"
)
st.caption(
    f"Reference RMS: {baseline_rms:.5g} · Warning: {warning_limit:.5g} · "
    f"Alarm: {alarm_limit:.5g} · Values retain source-file units."
)

st.divider()
st.subheader("Vibration trend")
trend = features[["measurement_index", "signal_rms"]].copy()
trend = trend.set_index("measurement_index")
trend["Reference baseline"] = baseline_rms
trend["Warning limit"] = warning_limit
trend["Alarm limit"] = alarm_limit
st.line_chart(trend.tail(600), height=300)

left, right = st.columns(2)
with left:
    st.subheader("Time waveform")
    waveform = read_csv(str(WAVEFORM_FILE))
    if waveform.empty:
        st.info("Latest waveform is not available yet.")
    else:
        waveform = waveform.set_index("time_s")
        st.line_chart(waveform[["amplitude"]], height=260)
        st.caption("DC-removed amplitude versus time (seconds).")

with right:
    st.subheader("Frequency spectrum")
    spectrum = read_csv(str(SPECTRUM_FILE))
    if spectrum.empty:
        st.info("Latest spectrum is not available yet.")
    else:
        spectrum = spectrum.set_index("frequency_hz")
        st.line_chart(spectrum[["psd"]], height=260)
        st.caption("Welch power spectral density versus frequency (Hz).")

st.subheader("Frequency-band indicators")
b1, b2, b3 = st.columns(3)
b1.metric("Low band RMS · 10–500 Hz", f"{float(latest['low_band_rms']):.5g}")
b2.metric("Mid band RMS · 500–2,000 Hz", f"{float(latest['mid_band_rms']):.5g}")
b3.metric("High band RMS · 2,000 Hz–Nyquist", f"{float(latest['high_band_rms']):.5g}")

with st.expander("Recent measurements"):
    st.dataframe(features.tail(20).iloc[::-1], use_container_width=True, hide_index=True)

rejected_file = RUNTIME / "rejected_measurements.csv"
if rejected_file.exists() and rejected_file.stat().st_size > 0:
    rejected = read_csv(str(rejected_file))
    if not rejected.empty:
        with st.expander(f"Rejected measurements ({len(rejected)})"):
            st.dataframe(rejected.tail(50), use_container_width=True, hide_index=True)
