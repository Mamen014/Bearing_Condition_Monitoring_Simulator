"""Time- and frequency-domain vibration feature extraction."""

from __future__ import annotations

import numpy as np
from scipy.integrate import trapezoid
from scipy.signal import welch
from scipy.stats import kurtosis


def _band_rms(
    frequencies: np.ndarray,
    psd: np.ndarray,
    low_hz: float,
    high_hz: float,
) -> float:
    """Estimate RMS contribution from a frequency band using PSD integration."""
    mask = (frequencies >= low_hz) & (frequencies < high_hz)
    if np.count_nonzero(mask) < 2:
        return 0.0
    power = float(trapezoid(psd[mask], frequencies[mask]))
    return float(np.sqrt(max(power, 0.0)))


def extract_features(
    signal: np.ndarray,
    sample_rate_hz: float,
) -> tuple[dict[str, float], np.ndarray, np.ndarray, np.ndarray]:
    """Calculate vibration indicators and return the PSD used for the spectrum.

    Amplitude values retain the source file's units. The signal mean is removed
    before calculating AC vibration indicators.
    """
    if sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be greater than zero.")

    raw = np.asarray(signal, dtype=np.float64).reshape(-1)
    if raw.size < 16:
        raise ValueError("A measurement window must contain at least 16 samples.")
    if not np.isfinite(raw).all():
        raise ValueError("Signal contains NaN or infinite values.")

    dc_offset = float(np.mean(raw))
    centered = raw - dc_offset

    rms = float(np.sqrt(np.mean(np.square(centered))))
    peak = float(np.max(np.abs(centered)))
    peak_to_peak = float(np.ptp(centered))
    crest_factor = float(peak / rms) if rms > np.finfo(float).eps else 0.0
    kurt = (
        float(kurtosis(centered, fisher=False, bias=False))
        if rms > np.finfo(float).eps
        else float("nan")
    )

    frequencies, psd = welch(
        centered,
        fs=sample_rate_hz,
        nperseg=min(2048, centered.size),
        scaling="density",
    )

    nyquist_hz = sample_rate_hz / 2.0
    high_band_limit = min(10_000.0, nyquist_hz)
    dominant_index = (
        int(np.argmax(psd[1:]) + 1)
        if psd.size > 1 and rms > np.finfo(float).eps
        else 0
    )
    dominant_frequency = float(frequencies[dominant_index]) if dominant_index else 0.0

    features = {
        "dc_offset": dc_offset,
        "signal_rms": rms,
        "peak": peak,
        "peak_to_peak": peak_to_peak,
        "crest_factor": crest_factor,
        "kurtosis": kurt,
        "low_band_rms": _band_rms(frequencies, psd, 10.0, min(500.0, nyquist_hz)),
        "mid_band_rms": _band_rms(frequencies, psd, 500.0, min(2_000.0, nyquist_hz)),
        "high_band_rms": _band_rms(frequencies, psd, 2_000.0, high_band_limit),
        "dominant_frequency_hz": dominant_frequency,
    }
    return features, centered, frequencies, psd
