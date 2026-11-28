"""Lightweight bearing vibration monitoring dashboard."""

from __future__ import annotations

import argparse
from math import ceil
from pathlib import Path
import sys

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

runtime_parser = argparse.ArgumentParser(add_help=False)
runtime_parser.add_argument(
    "--runtime-dir",
    type=Path,
    default=ROOT / "runtime",
    help="Runtime output directory used by scripts/run_pipeline.py.",
)
runtime_args, _ = runtime_parser.parse_known_args(sys.argv[1:])
RUNTIME = runtime_args.runtime_dir
if not RUNTIME.is_absolute():
    RUNTIME = ROOT / RUNTIME
RUNTIME = RUNTIME.resolve()
FEATURE_FILE = RUNTIME / "features.csv"
MAX_WAVEFORM_POINTS = 2_000
MAX_TREND_POINTS = 1_000

st.set_page_config(
    page_title="Bearing Vibration Monitor",
    page_icon="",
    layout="wide",
)
st.title("Bearing Vibration Monitor")
st.caption("Vibration condition overview · time waveform · frequency spectrum")

with st.sidebar:
    st.header("Monitoring configuration")
    refresh_enabled = st.toggle("Automatic refresh (5 seconds)", value=True)
    if refresh_enabled:
        st_autorefresh(interval=5_000, key="bearing-monitor-refresh")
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

@st.cache_data(ttl=5, show_spinner=False)
def read_csv_snapshot(path: str, modified_ns: int, file_size: int) -> pd.DataFrame:
    """Read an immutable snapshot or append-only feature CSV, keyed by file version."""
    del modified_ns, file_size  # Included in the cache key to invalidate on file changes.
    try:
        return pd.read_csv(path, low_memory=False, on_bad_lines="skip")
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        return pd.DataFrame()


def load_csv(path: Path) -> pd.DataFrame:
    try:
        stat = path.stat()
    except OSError:
        return pd.DataFrame()
    if stat.st_size == 0:
        return pd.DataFrame()
    return read_csv_snapshot(str(path), stat.st_mtime_ns, stat.st_size)


def downsample_frame(frame: pd.DataFrame, max_points: int) -> pd.DataFrame:
    if len(frame) <= max_points:
        return frame
    step = ceil(len(frame) / max_points)
    return frame.iloc[::step]


if not FEATURE_FILE.exists():
    st.info(
        "No processed vibration measurements found. Run the ETL pipeline first:\n\n"
        "python scripts/run_pipeline.py --replay --delay 0.2"
    )
    st.stop()

features = load_csv(FEATURE_FILE)
if features.empty:
    st.info("No complete feature records are available yet.")
    st.stop()

required = {
    "measurement_index", "source_file", "signal_rms", "dataset_set",
    "bearing_id", "channel_index", "sample_rate_hz",
}
missing = required.difference(features.columns)
if missing:
    st.error(
        "The runtime output uses an older format. Stop the ETL process, then run "
        "the pipeline once with --reset to create the new snapshot format."
    )
    st.stop()

features = features.dropna(
    subset=["measurement_index", "source_file", "signal_rms", "waveform_file", "spectrum_file"]
)
if features.empty:
    st.info("Waiting for a complete measurement record.")
    st.stop()

features = features.sort_values("measurement_index").reset_index(drop=True)
latest = features.iloc[-1]

dataset_set = int(latest["dataset_set"])
asset = str(latest.get("asset_id", "Unspecified asset"))
bearing = str(latest.get("bearing_id", "Unspecified bearing"))
channel = int(latest.get("channel_index", 0))
sample_rate = float(latest.get("sample_rate_hz", 0.0))
timestamp = latest.get("timestamp", "")
source_file = latest.get("source_file", "")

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

meta1, meta2, meta3, meta4 = st.columns(4)
meta1.metric("Dataset", f"NASA IMS · Set {dataset_set}")
meta2.metric("Asset / bearing", f"{asset} · {bearing}")
meta3.metric("Sensor channel", f"{channel + 1} (zero-based {channel})")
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
st.line_chart(downsample_frame(trend.tail(MAX_TREND_POINTS), MAX_TREND_POINTS), height=260)

left, right = st.columns(2)
with left:
    st.subheader("Time waveform")
    waveform_name = latest.get("waveform_file", "")
    waveform_path = (RUNTIME / str(waveform_name)).resolve() if waveform_name else None
    if waveform_path is None or not waveform_path.is_relative_to(RUNTIME.resolve()):
        st.info("Latest waveform snapshot is not available.")
    else:
        waveform = load_csv(waveform_path)
        if waveform.empty or not {"time_s", "amplitude"}.issubset(waveform.columns):
            st.info("Latest waveform snapshot is not available yet.")
        else:
            waveform = downsample_frame(waveform, MAX_WAVEFORM_POINTS)
            st.line_chart(waveform.set_index("time_s")[["amplitude"]], height=260)
            st.caption(
                f"DC-removed amplitude · {len(waveform):,} display points "
                "(the ETL retains the original signal for feature calculations)."
            )

with right:
    st.subheader("Frequency spectrum")
    spectrum_name = latest.get("spectrum_file", "")
    spectrum_path = (RUNTIME / str(spectrum_name)).resolve() if spectrum_name else None
    if spectrum_path is None or not spectrum_path.is_relative_to(RUNTIME.resolve()):
        st.info("Latest spectrum snapshot is not available.")
    else:
        spectrum = load_csv(spectrum_path)
        if spectrum.empty or not {"frequency_hz", "psd"}.issubset(spectrum.columns):
            st.info("Latest spectrum snapshot is not available yet.")
        else:
            st.line_chart(spectrum.set_index("frequency_hz")[["psd"]], height=260)
            st.caption("Welch power spectral density versus frequency (Hz).")

st.subheader("Frequency-band indicators")
b1, b2, b3 = st.columns(3)
b1.metric("Low band RMS · 10–500 Hz", f"{float(latest['low_band_rms']):.5g}")
b2.metric("Mid band RMS · 500–2,000 Hz", f"{float(latest['mid_band_rms']):.5g}")
b3.metric("High band RMS · 2,000 Hz–Nyquist", f"{float(latest['high_band_rms']):.5g}")

with st.expander("Recent measurements"):
    st.dataframe(features.tail(20).iloc[::-1], use_container_width=True, hide_index=True)

rejected_file = RUNTIME / "rejected_measurements.csv"
rejected = load_csv(rejected_file)
if not rejected.empty:
    with st.expander(f"Rejected measurements ({len(rejected)})"):
        st.dataframe(rejected.tail(50), use_container_width=True, hide_index=True)
