import numpy as np
import pytest

from bearing_monitor.features import extract_features


def test_sine_wave_rms_and_dominant_frequency():
    sample_rate = 20_000
    duration = 1.0
    time = np.arange(int(sample_rate * duration)) / sample_rate
    signal = 2.0 * np.sin(2 * np.pi * 1_000 * time) + 4.0

    features, centered, frequencies, psd = extract_features(signal, sample_rate)

    assert features["signal_rms"] == pytest.approx(2.0 / np.sqrt(2), rel=1e-3)
    assert features["peak"] == pytest.approx(2.0, rel=1e-3)
    assert features["crest_factor"] == pytest.approx(np.sqrt(2), rel=1e-3)
    assert features["dc_offset"] == pytest.approx(4.0, abs=1e-10)
    assert features["dominant_frequency_hz"] == pytest.approx(1_000, abs=10)
    assert centered.mean() == pytest.approx(0.0, abs=1e-10)
    assert frequencies.size == psd.size


def test_constant_signal_has_zero_ac_rms():
    features, _, _, _ = extract_features(np.full(128, 3.0), 2_000)

    assert features["signal_rms"] == pytest.approx(0.0)
    assert features["crest_factor"] == pytest.approx(0.0)
    assert np.isnan(features["kurtosis"])
    assert features["dominant_frequency_hz"] == pytest.approx(0.0)


def test_rejects_invalid_sample_rate():
    with pytest.raises(ValueError, match="sample_rate_hz"):
        extract_features(np.arange(32), 0)


def test_rejects_non_finite_signal():
    signal = np.ones(32)
    signal[4] = np.nan

    with pytest.raises(ValueError, match="NaN or infinite"):
        extract_features(signal, 1_000)
