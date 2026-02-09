import numpy as np

#Anomaly Scoring
class BaselineStats:
    def __init__(self):
        self.mean = None
        self.std = None
        self.fitted = False

    def fit(self, values):
        values = np.asarray(values)
        self.mean = values.mean()
        self.std = values.std()
        self.fitted = True

    def score(self, value):
        if not self.fitted or self.std == 0:
            return 0.0
        return (value - self.mean) / self.std

#Composite Health Indexing (CHI)
def composite_health_index(anomaly_scores, weights):
    """
    anomaly_scores: dict {feature_name: z_score}
    weights: dict {feature_name: weight}
    """
    chi = 0.0
    for feature, score in anomaly_scores.items():
        w = weights.get(feature, 0.0)
        chi += w * max(0.0, score)
    return chi

#Smoothing Index Value with EMWA (Exponential Weighted Moving Average)
def ewma_update(prev, current, alpha):
    if prev is None:
        return current
    return alpha * current + (1 - alpha) * prev

#Define Slope
def rolling_slope(values, window):
    if len(values) < window:
        return 0.0

    y = np.array(values[-window:])
    x = np.arange(len(y))

    slope, _ = np.polyfit(x, y, 1)
    return slope