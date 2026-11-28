# Bearing Vibration Monitoring

A measurement-first bearing condition-monitoring application built with Python, NumPy, SciPy, Pandas and Streamlit.

The project ingests vibration snapshots, validates sensor channels, extracts time- and frequency-domain condition indicators, persists measurement history, and presents a live-style bearing-monitoring dashboard.

> **Scope:** This repository provides a transparent vibration ETL and monitoring foundation. It does not currently estimate Remaining Useful Life (RUL), identify a specific bearing fault, or act as a certified machine-protection system.

## Features

- Recursively discover timestamp-named NASA IMS measurement files and common TXT, DAT and CSV files.
- Select a bearing and sensor channel using the NASA IMS experiment layout.
- Validate numeric data, channel count, channel index, sample count and finite values.
- Extract RMS, peak, peak-to-peak, crest factor, kurtosis, frequency-band RMS and dominant frequency.
- Calculate a Welch power spectral density (PSD) for the latest measurement.
- Persist append-only feature history and immutable waveform/spectrum snapshots.
- Replay historical measurement files sequentially to simulate incoming sensor data.
- Display current condition indicators, RMS history, waveform and frequency spectrum in a Streamlit dashboard.
- Run unit, integration and synthetic ETL smoke tests in GitHub Actions.

## Dataset reference

This project uses the **IMS Bearing Dataset**, provided by the Center for Intelligent Maintenance Systems (IMS), University of Cincinnati, and listed in NASA's Prognostics Center of Excellence (PCoE) repository.

| Resource | Link |
|---|---|
| NASA PCoE dataset entry and download | [NASA PCoE – Bearings](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/) |
| Direct dataset archive | [4. Bearings.zip](https://phm-datasets.s3.amazonaws.com/NASA/4.+Bearings.zip) |
| NASA Open Data metadata | [IMS Bearings](https://data.nasa.gov/dataset/ims-bearings) |
| Dataset documentation | The *Readme Document for IMS Bearing Data* distributed with the archive |

The archive is not committed to this repository. Download it from NASA PCoE, extract it locally, and point the CLI at the relevant experiment directory. The NASA Open Data record identifies IMS, University of Cincinnati as the dataset provider. The NASA PCoE entry requests citation of the dataset contributors when the data is used in publications.

### Dataset description

The accompanying dataset documentation describes three run-to-failure experiments. Each vibration snapshot is documented as a one-second record containing 20,480 samples at a nominal sampling rate of 20 kHz. Rows are sequential samples and columns are accelerometer channels.

| Experiment | Documented files | Channels | Channel-to-bearing mapping | Documented end-of-test failure |
|---|---:|---:|---|---|
| Set 1 | 2,156 | 8 | Bearing 1: CH1–2; Bearing 2: CH3–4; Bearing 3: CH5–6; Bearing 4: CH7–8 | Bearing 3 inner race; Bearing 4 rolling element |
| Set 2 | 984 | 4 | Bearing 1: CH1; Bearing 2: CH2; Bearing 3: CH3; Bearing 4: CH4 | Bearing 1 outer race |
| Set 3 | 4,448 | 4 | Bearing 1: CH1; Bearing 2: CH2; Bearing 3: CH3; Bearing 4: CH4 | Bearing 3 outer race |

Channel labels in this table are **one-based**. The command-line \`--channel-index\` override is **zero-based**.

**Set 3 archive naming note:** Some distributions place the third experiment's files inside a directory named \`4th_test\`, commonly under \`3rd_test/4th_test/txt\`. This is an archive-layout quirk, not a fourth experiment. The loader searches recursively and the dataset profile treats \`4th_test\` as Set 3 when no Set 1 or Set 2 directory is selected.

### Dataset citation

Use the following dataset citation when documenting results that rely on the IMS Bearing Dataset:

> J. Lee, H. Qiu, G. Yu, J. Lin, and Rexnord Technical Services (2007). “Bearing Data Set.” NASA Prognostics Data Repository, NASA Ames Research Center, Moffett Field, CA. Dataset provided by the Center for Intelligent Maintenance Systems, University of Cincinnati.

The NASA Open Data record lists a U.S. Government Works license for the dataset record. That dataset statement does not assign a software license to this repository. This repository currently has no separate project-level \`LICENSE\` file.

## Repository structure

\`\`\`text
Predictive_Maintenance_Simulator/
├── .github/
│   └── workflows/
│       └── tests.yml                 # CI: tests, synthetic ETL smoke test, compile check
├── app/
│   └── dashboard.py                  # Streamlit bearing monitoring dashboard
├── scripts/
│   ├── generate_demo_data.py         # Reproducible synthetic vibration data generator
│   └── run_pipeline.py               # ETL command-line entry point
├── src/
│   └── bearing_monitor/
│       ├── __init__.py
│       ├── datasets.py               # NASA IMS set detection and channel mapping
│       ├── features.py               # Time-domain and frequency-domain features
│       ├── ingestion.py              # Recursive file discovery and signal validation
│       └── pipeline.py               # ETL orchestration and output persistence
├── tests/
│   ├── test_datasets.py              # Experiment and channel-mapping tests
│   ├── test_features.py              # Signal-feature tests
│   ├── test_ingestion.py             # File discovery and validation tests
│   └── test_pipeline.py              # Persistence, idempotency and isolation tests
├── .gitignore
├── pyproject.toml                    # Pytest configuration
├── requirements.txt
└── README.md
\`\`\`

The following directories are created locally and intentionally excluded from Git:

\`\`\`text
data/                                 # Downloaded NASA data and generated demo data
└── IMS/
    ├── 1st_test/
    ├── 2nd_test/
    └── 3rd_test/                     # May contain nested 4th_test/txt/

runtime/                              # ETL outputs; use one directory per run/profile
├── features.csv                      # Append-only feature history
├── rejected_measurements.csv         # Inputs that failed validation/processing
├── waveforms/
│   └── waveform_*.csv                # Immutable, versioned waveform snapshots
└── spectra/
    └── spectrum_*.csv                # Immutable, versioned PSD snapshots
\`\`\`

## Processing architecture

\`\`\`text
Vibration measurement files
          │
          ▼
EXTRACT
  • Recursive file discovery
  • Numeric matrix loading
  • Timestamp and channel selection
          │
          ▼
TRANSFORM
  • Signal validation
  • DC offset removal
  • Time-domain feature extraction
  • Welch PSD and frequency-band indicators
          │
          ▼
LOAD
  • Append feature record
  • Write immutable waveform snapshot
  • Write immutable spectrum snapshot
  • Record rejected inputs separately
          │
          ▼
STREAMLIT DASHBOARD
  • Current bearing condition
  • RMS trend
  • Time waveform
  • Frequency spectrum
\`\`\`

### Extracted indicators

| Indicator | Calculation / purpose |
|---|---|
| DC offset | Mean of the unmodified input signal |
| Signal RMS | RMS of the signal after mean removal |
| Peak | Largest absolute AC amplitude |
| Peak-to-peak | Maximum minus minimum AC amplitude |
| Crest factor | Peak divided by RMS |
| Kurtosis | Pearson kurtosis of the AC signal |
| Low-band RMS | PSD-integrated RMS from 10–500 Hz |
| Mid-band RMS | PSD-integrated RMS from 500–2,000 Hz |
| High-band RMS | PSD-integrated RMS from 2,000 Hz to the smaller of 10,000 Hz or Nyquist |
| Dominant frequency | Non-DC frequency bin with maximum Welch PSD |

The frequency bands are configurable starting indicators, not bearing fault-frequency diagnoses. Specific fault-frequency analysis requires bearing geometry and running speed.

**Units:** The pipeline retains the numeric units in the source files. It does not convert values to g or mm/s because sensor calibration, sensitivity and acquisition scaling must be established before assigning engineering units.

### Output and reliability behavior

- \`features.csv\` is append-only and stores the relative paths to the waveform and spectrum belonging to each measurement.
- Waveform and spectrum files use unique measurement-index names. The ETL does not replace a shared "latest" CSV while the dashboard is reading it.
- A feature record is appended only after its waveform and spectrum snapshots have been written successfully.
- The most recent 64 waveform and spectrum snapshots are retained on a best-effort basis. Feature history remains in \`features.csv\`; older chart snapshots may be pruned.
- Rejected inputs are recorded in \`rejected_measurements.csv\` with the source path and error.
- A repeated run skips source files already recorded for the same configuration.
- A runtime directory is tied to its dataset set, bearing, channel, sampling rate and asset. Use a separate output directory for another configuration.

## Installation

Python 3.10 or newer is recommended.

### Windows PowerShell

\`\`\`powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
\`\`\`

### macOS / Linux

\`\`\`bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
\`\`\`

## Quick start with synthetic data

A synthetic generator is provided so the application can be tested without downloading the NASA archive. The generated records are artificial and must not be presented as real machine measurements.

Generate 100 demonstration measurement windows:

\`\`\`bash
python scripts/generate_demo_data.py
\`\`\`

Run the synthetic ETL replay:

\`\`\`bash
python scripts/run_pipeline.py \
  --input-dir data/demo \
  --dataset-set 1 \
  --bearing-number 3 \
  --output-dir runtime/demo_bearing3 \
  --reset \
  --replay \
  --delay 0.05
\`\`\`

Open a second terminal and launch the dashboard:

\`\`\`bash
streamlit run app/dashboard.py -- --runtime-dir runtime/demo_bearing3
\`\`\`

## Run the NASA IMS experiments

The CLI automatically detects the experiment from a directory component named \`1st_test\`, \`2nd_test\`, \`3rd_test\` or \`4th_test\`. Use \`--dataset-set\` explicitly when the extracted folder name is ambiguous or has been renamed.

The default profile is Bearing 3, Sensor 1.

### Set 1 — two channels per bearing

Bearing 3, Sensor 1 (CH5):

\`\`\`powershell
python scripts/run_pipeline.py \`
  --input-dir data/IMS/1st_test \`
  --dataset-set 1 \`
  --bearing-number 3 \`
  --sensor-slot 1 \`
  --output-dir runtime/ims_set1_bearing3_sensor1 \`
  --reset --replay --delay 0.2
\`\`\`

Bearing 3, Sensor 2 (CH6): change \`--sensor-slot 1\` to \`--sensor-slot 2\` and use a different output directory.

### Set 2 — one channel per bearing

Bearing 1 (CH1), the documented failing bearing for Set 2:

\`\`\`powershell
python scripts/run_pipeline.py \`
  --input-dir data/IMS/2nd_test \`
  --dataset-set 2 \`
  --bearing-number 1 \`
  --output-dir runtime/ims_set2_bearing1 \`
  --reset --replay --delay 0.2
\`\`\`

For Bearing 3, use \`--bearing-number 3\`; its mapped channel is CH3.

### Set 3 — one channel per bearing

If the files are under \`data/IMS/3rd_test/4th_test/txt\`, pass that folder:

\`\`\`powershell
python scripts/run_pipeline.py \`
  --input-dir data/IMS/3rd_test/4th_test/txt \`
  --dataset-set 3 \`
  --bearing-number 3 \`
  --output-dir runtime/ims_set3_bearing3 \`
  --reset --replay --delay 0.2
\`\`\`

Alternatively, pass the \`data/IMS/3rd_test\` parent directory. Recursive discovery searches below it.

### CLI options

| Argument | Default | Description |
|---|---|---|
| \`--input-dir\` | \`data/IMS/1st_test\` | Directory containing measurement files |
| \`--output-dir\` | \`runtime\` | Output directory for one dataset/bearing profile |
| \`--dataset-set\` | \`auto\` | Experiment 1, 2 or 3; \`auto\` detects from the path |
| \`--bearing-number\` | \`3\` | Bearing 1–4 |
| \`--sensor-slot\` | \`1\` | Sensor 1 or 2; sensor 2 applies only to Set 1 |
| \`--channel-index\` | mapped | Optional zero-based channel override |
| \`--sample-rate\` | \`20000\` | Sampling frequency in samples per second |
| \`--asset-id\` | \`IMS-Test-Rig\` | Asset identifier recorded in feature history |
| \`--bearing-id\` | mapped | Optional bearing label override |
| \`--max-files\` | all | Limit the number of files processed |
| \`--replay\` | off | Wait between files to simulate streaming |
| \`--delay\` | \`0.2\` | Replay delay in seconds |
| \`--reset\` | off | Remove previous outputs before processing |

The profile validates the expected number of channels (8 for Set 1; 4 for Sets 2 and 3). A mismatch is rejected with a reason rather than silently selecting a different sensor.

Use a distinct \`--output-dir\` for every dataset/bearing/sensor profile. The pipeline refuses to mix configurations in an existing feature-history file.

## Dashboard

Start the dashboard in a separate terminal and point it to the same runtime directory used by the ETL command:

\`\`\`powershell
streamlit run app/dashboard.py -- --runtime-dir runtime/ims_set1_bearing3_sensor1
\`\`\`

Dashboard behavior:

- Automatic refresh every five seconds, with an option to disable it.
- Cached CSV loading keyed by file modification time and size.
- Immutable waveform and PSD snapshots to avoid ETL/dashboard file-replacement conflicts.
- Downsampled chart rendering to reduce browser and Streamlit workload.
- Recent measurement history and rejected-file details in expandable sections.

## Condition status and alarm thresholds

The dashboard calculates a reference RMS as the median of the first configurable number of processed measurements. Default demonstration multipliers are:

| Status | Rule |
|---|---|
| Normal | Current RMS is below 1.5 × reference RMS |
| Warning | Current RMS is at or above 1.5 × reference RMS |
| Alarm | Current RMS is at or above 2.0 × reference RMS |
| Learning | Fewer than the configured number of baseline measurements are available |

These are relative demonstration thresholds, not ISO 20816 severity limits, OEM limits, bearing-fault thresholds or machine-protection trips. Real deployment requires calibrated units, sensor mounting details, machine class, operating speed/load context and validated alarm limits.

## Tests and continuous integration

Run the test suite locally:

\`\`\`bash
python -m pytest -q
\`\`\`

GitHub Actions runs:

1. Unit and integration tests.
2. Synthetic measurement generation and end-to-end ETL smoke test.
3. Python bytecode compilation check.

The tests cover signal features, NASA IMS file discovery and channel mapping, malformed inputs, immutable snapshot persistence, idempotent replay and output-configuration isolation.

## Engineering roadmap

1. Confirm source sensor calibration, mounting location, rotational speed and operating condition.
2. Add bearing geometry and characteristic-frequency markers (FTF, BSF, BPFO and BPFI).
3. Add alert persistence, baseline governance and multi-sensor configuration.
4. Evaluate statistical anomaly detection on validated measurements.
5. Consider RUL modelling only after establishing reliable degradation indicators and suitable ground truth.

## Acknowledgements

The IMS Bearing Dataset was provided by the Center for Intelligent Maintenance Systems, University of Cincinnati, with support from Rexnord, and is distributed through NASA's Prognostics Center of Excellence repository.

NASA PCoE dataset entry: <https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/>

NASA Open Data metadata: <https://data.nasa.gov/dataset/ims-bearings>

Dataset citation: J. Lee, H. Qiu, G. Yu, J. Lin, and Rexnord Technical Services (2007), “Bearing Data Set,” NASA Prognostics Data Repository, NASA Ames Research Center, Moffett Field, CA.
