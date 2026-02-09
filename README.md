# IMS Bearing Predictive Maintenance – Streaming Health Monitoring System

## Overview

This repository implements a **streaming predictive maintenance (PdM) system** using the NASA IMS bearing dataset.
The system simulates real-time vibration monitoring, extracts meaningful condition indicators, computes anomaly scores, and aggregates them into a **Composite Health Index (CHI)** to support **early warning, condition assessment, and maintenance decision-making**.

The design emphasizes:

* Engineering interpretability
* Streaming behavior (online monitoring)
* Clear separation between **signal processing**, **health modeling**, and **decision logic**

This is **not a black-box ML model**, but a physics-informed, statistically grounded condition monitoring pipeline.


## Dataset Description

**Dataset:** NASA IMS Bearing Dataset (https://data.nasa.gov/dataset/ims-bearings)
**Path:** `data/IMS/1st_test/`

* 2156 files (ASCII format)
* Each file represents **1 second of vibration data**
* Sampling frequency: **20 kHz**
* 8 channels per file (multiple bearings & sensor directions)
* This implementation focuses on:

  * **Bearing 3**
  * **Channel index 4** (0-based)


## System Architecture

```
data/IMS/1st_test/        # Raw vibration files (1 sec per file)
│
simulator/
 └─ stream_source.py     # Streams files sequentially (real-time simulation)
│
features/
 └─ feature_extractor.py # Time & frequency domain feature extraction
│
models/
 └─ health_model.py      # Baseline stats, anomaly scoring, CHI, EWMA, slope
│
rules/
 └─ rules_engine.py      # Health state & action logic
│
runtime/
 ├─ features.csv         # Extracted features (streamed)
 ├─ decision_log.csv     # Health index, state, action
│
main.py                  # Streaming PdM engine
dashboard.py             # Streamlit visualization
config.py                # Central configuration
```


## Processing Pipeline (Conceptual Flow)

### 1. Streaming Simulation

Raw vibration files are streamed sequentially to mimic online sensor data:

```
File → Signal → Feature Extraction → Health Evaluation → Decision
```

This mirrors real industrial condition monitoring systems.

---

### 2. Feature Extraction (Condition Indicators)

Extracted **per 1-second signal window**:

#### Time-Domain Features

| Feature      | Meaning                  | Why it matters          |
| ------------ | ------------------------ | ----------------------- |
| RMS          | Overall vibration energy | Increases with wear     |
| Peak         | Maximum amplitude        | Captures extreme events |
| Crest Factor | Peak / RMS               | Sensitive to impacts    |
| Kurtosis     | Impulsiveness            | Early fault indicator   |

#### Frequency-Domain Features

| Feature          | Meaning                   | Why it matters           |
| ---------------- | ------------------------- | ------------------------ |
| Low-band energy  | Structural vibration      | Load & imbalance         |
| High-band energy | Bearing fault frequencies | Surface damage & pitting |

These features are **well-established in vibration diagnostics literature**.


### 3. Baseline Modeling (Healthy Reference)

A **statistical baseline** is built from a known healthy operating window:

```python
BASELINE_START = 250
BASELINE_END   = 1200
```

Why not from sample 0?

* Early startup data often contains:

  * Transients
  * Sensor settling
  * Non-representative behavior

Baseline uses **mean & standard deviation** per feature.


### 4. Anomaly Scoring

Each feature is converted into a **z-score**:

```
z = (current_value − baseline_mean) / baseline_std
```

This answers:

> *How abnormal is the current behavior compared to healthy conditions?*


### 5. Composite Health Index (CHI)

Individual anomaly scores are combined into a **single health metric**:

```
CHI = Σ (weightᵢ × |zᵢ|)
```

* Weights reflect engineering importance
* Produces a **dimensionless health severity index**
* Enables simple threshold-based decisions


### 6. Smoothing & Trend Detection

#### EWMA (Exponentially Weighted Moving Average)

* Reduces noise
* Preserves degradation trend

#### Rolling Slope

* Detects **rate of degradation**
* Distinguishes stable vs accelerating failure

---

### 7. Health State & Engineering Action

Decision rules:

| State         | Condition             | Action                |
| ------------- | --------------------- | --------------------- |
| NORMAL        | Low CHI               | No action             |
| EARLY_WARNING | CHI rising            | Increase inspection   |
| WARNING       | Sustained abnormality | Plan replacement      |
| CRITICAL      | Severe degradation    | Immediate maintenance |

This aligns with **maintenance engineering practices**, not ML probabilities.


## Visualization Dashboard

Built using **Streamlit** with auto-refresh:

### Dashboard Sections

* Sensor feature trends (time & frequency domain)
* Composite Health Index & EWMA
* Degradation slope
* Current bearing state
* Recommended maintenance action

The dashboard behaves like a **live monitoring system**, even though the data is historical.


## Design Philosophy

### Why not end-to-end ML?

* PdM systems must be:

  * Explainable
  * Auditable
  * Trusted by engineers
* This approach allows:

  * Clear reasoning
  * Easy tuning
  * Domain validation

### Why streaming instead of batch?

Because **failures evolve over time**, and early warning only makes sense online.


## How to Run

```bash
# 1. Start the PdM engine
python main.py

# 2. In another terminal, start the dashboard
streamlit run dashboard.py
```

## Intended Use

This project is suitable for:

* PdM proof-of-concept
* Engineering demonstrations
* Teaching condition monitoring fundamentals
* Foundation for RUL or ML extension

## Future Extensions

* Remaining Useful Life (RUL) estimation
* Adaptive baselines
* Multi-bearing support
* Alert persistence & notifications
* ML-based anomaly detection


## Final Note

This system intentionally prioritizes **engineering validity over algorithmic complexity**.

It reflects how **real industrial predictive maintenance systems are designed and justified**, not just how models are trained.