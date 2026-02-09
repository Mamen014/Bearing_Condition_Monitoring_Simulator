FS = 20000                
CHANNEL_INDEX = 4         
STREAM_DELAY = 0.2        

BASELINE_START = 250
BASELINE_END = 1200

FEATURE_WEIGHTS = {
    "rms": 0.25,
    "crest": 0.25,
    "kurtosis": 0.25,
    "high_band": 0.25,
}

EWMA_ALPHA = 0.2
SLOPE_WINDOW = 10