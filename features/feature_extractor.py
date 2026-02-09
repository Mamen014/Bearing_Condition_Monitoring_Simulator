import numpy as np
from scipy.stats import kurtosis

def extract_features(signal, fs):
    # ---- Time domain ----
    rms = np.sqrt(np.mean(signal**2))
    peak = np.max(np.abs(signal))
    crest = peak / rms
    kurt = kurtosis(signal, fisher=True, bias=False)

    # ---- Frequency domain ----
    fft = np.abs(np.fft.rfft(signal))
    freqs = np.fft.rfftfreq(len(signal), d=1/fs)

    low_band = np.mean(fft[(freqs > 200) & (freqs < 500)])
    high_band = np.mean(fft[(freqs > 2000) & (freqs < 5000)])

    return {
        "rms": rms,
        "peak": peak,
        "crest": crest,
        "kurtosis": kurt,
        "low_band": low_band,
        "high_band": high_band,
    }
