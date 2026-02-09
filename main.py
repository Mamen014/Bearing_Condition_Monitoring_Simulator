import pandas as pd
from pathlib import Path
import logging

from config import *

from simulator.stream_source import stream_ims
from features.feature_extractor import extract_features

from models.health_model import (
    BaselineStats,
    composite_health_index,
    ewma_update,
    rolling_slope,
)

from rules.rules_engine import decide_state, decide_action

# --------------------------------------------------
# Logging setup
# --------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("PdM")

# --------------------------------------------------
# Paths
# --------------------------------------------------
DATA_DIR = "data/IMS/1st_test"

OUT_DIR = Path("runtime")
OUT_DIR.mkdir(exist_ok=True)

FEATURE_FILE = OUT_DIR / "features.csv"
DECISION_FILE = OUT_DIR / "decision_log.csv"

# --------------------------------------------------
# Runtime state
# --------------------------------------------------
sample_idx = 0
feature_history = []

ewma_history = []
prev_ewma_chi = None

# Baseline models per feature
baseline_models = {
    "rms": BaselineStats(),
    "crest": BaselineStats(),
    "kurtosis": BaselineStats(),
    "high_band": BaselineStats(),
}

baseline_fitted = False

logger.info("PdM engine started")
logger.info(f"Streaming data from: {DATA_DIR}")

# ==================================================
# Streaming loop
# ==================================================
for ts, signal in stream_ims(DATA_DIR, CHANNEL_INDEX, STREAM_DELAY):

    # ----------------------------------------------
    # 1. Feature extraction (per snapshot)
    # ----------------------------------------------
    features = extract_features(signal, FS)
    sample_idx += 1

    feature_row = {"sample": sample_idx, **features}
    feature_history.append(feature_row)

    pd.DataFrame([feature_row]).to_csv(
        FEATURE_FILE,
        mode="a",
        header=not FEATURE_FILE.exists(),
        index=False,
    )

    logger.info(f"Features extracted for sample {sample_idx}")

    # ----------------------------------------------
    # 2. Baseline learning phase (ONCE)
    # ----------------------------------------------
    if not baseline_fitted and sample_idx >= BASELINE_END:
        df_hist = pd.DataFrame(feature_history)

        baseline_df = df_hist[
            (df_hist["sample"] >= BASELINE_START) &
            (df_hist["sample"] <= BASELINE_END)
        ]

        if baseline_df.empty:
            raise RuntimeError(
                "Baseline window is empty. "
                "Check BASELINE_START / BASELINE_END."
            )

        for feature, model in baseline_models.items():
            model.fit(baseline_df[feature])

        baseline_fitted = True
        logger.info(
            f"Baseline fitted using samples "
            f"{BASELINE_START}–{BASELINE_END}"
        )

    # ----------------------------------------------
    # 3. Before baseline: emit LEARNING state
    # ----------------------------------------------
    if not baseline_fitted:
        learning_row = {
            "sample": sample_idx,
            "health_index": None,
            "ewma_chi": None,
            "slope": None,
            "state": "LEARNING",
            "action": "Collecting healthy baseline",
        }

        pd.DataFrame([learning_row]).to_csv(
            DECISION_FILE,
            mode="a",
            header=not DECISION_FILE.exists(),
            index=False,
        )
        continue

    # ----------------------------------------------
    # 4. Anomaly scoring (relative to baseline)
    # ----------------------------------------------
    anomaly_scores = {
        feature: model.score(features[feature])
        for feature, model in baseline_models.items()
    }

    # ----------------------------------------------
    # 5. Composite Health Index (CHI)
    # ----------------------------------------------
    chi = composite_health_index(anomaly_scores, FEATURE_WEIGHTS)

    # ----------------------------------------------
    # 6. EWMA smoothing (degradation memory)
    # ----------------------------------------------
    ewma_chi = ewma_update(prev_ewma_chi, chi, EWMA_ALPHA)
    prev_ewma_chi = ewma_chi
    ewma_history.append(ewma_chi)

    # ----------------------------------------------
    # 7. Trend detection (rate of degradation)
    # ----------------------------------------------
    chi_slope = rolling_slope(ewma_history, SLOPE_WINDOW)

    # ----------------------------------------------
    # 8. Decision logic
    # ----------------------------------------------
    state = decide_state(ewma_chi, chi_slope)
    action = decide_action(state)

    logger.info(
        f"Sample {sample_idx} | "
        f"CHI={chi:.2f}, EWMA={ewma_chi:.2f}, "
        f"Slope={chi_slope:.4f} | State={state}"
    )

    # ----------------------------------------------
    # 9. Persist decision
    # ----------------------------------------------
    decision_row = {
        "sample": sample_idx,
        "health_index": chi,
        "ewma_chi": ewma_chi,
        "slope": chi_slope,
        "state": state,
        "action": action,
    }

    pd.DataFrame([decision_row]).to_csv(
        DECISION_FILE,
        mode="a",
        header=not DECISION_FILE.exists(),
        index=False,
    )
