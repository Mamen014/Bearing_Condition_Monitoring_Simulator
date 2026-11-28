# Bearing Vibration Monitoring

A small, explainable vibration-monitoring application built around an ETL pipeline. The first implementation replays vibration measurement files, validates each signal window, extracts time- and frequency-domain indicators, stores the results, and presents them in a Streamlit monitoring screen.

This is a condition-monitoring foundation, not an RUL model or a certified machine-protection instrument.

## First release scope

- Read one vibration measurement window per file.
- Support numeric ASCII/text files and numeric comma-separated files.
- Treat rows as samples and columns as sensor channels.
- Select a channel, sampling frequency, asset and bearing from the command line.
- Validate channel availability, sample count and finite numeric values.
- Calculate RMS, peak, peak-to-peak, crest factor, kurtosis, frequency-band RMS and dominant frequency.
- Persist feature history plus the latest waveform and power spectrum.
- Replay files sequentially to simulate incoming measurements.
- Display current indicators, vibration trends, waveform and spectrum.

The NASA IMS dataset is not included in this repository. You can use the optional synthetic-data generator to exercise the pipeline, or put an extracted IMS dataset under `data/IMS/1st_test/` and configure a compatible input directory.

## ETL flow

    Measurement files
          |
          v
    Extract: read one file and select one sensor channel
          |
          v
    Transform: validate signal and calculate indicators
          |
          v
    Load: runtime/features.csv
          +-- runtime/latest_waveform.csv
          +-- runtime/latest_spectrum.csv
          +-- runtime/rejected_measurements.csv
          |
          v
    Streamlit bearing monitor

Each input file represents one measurement window. The NASA IMS 1st_test files are commonly used as one-second windows sampled at 20 kHz. The defaults therefore select channel index 4 (the fifth column), use 20,000 Hz, and label the monitored location Bearing 3. Change these settings for other datasets or sensors.

## Calculated indicators

| Indicator | Interpretation |
|---|---|
| Signal RMS | Overall vibration amplitude after removing the signal mean |
| Peak | Largest absolute amplitude |
| Peak-to-peak | Difference between maximum and minimum amplitude |
| Crest factor | Peak divided by RMS; highlights impulsive peaks |
| Kurtosis | Fourth standardized moment; helps identify impulsive signal content |
| Low/mid/high-band RMS | RMS contribution estimated by integrating Welch PSD over configured frequency bands |
| Dominant frequency | Frequency with the largest non-DC Welch PSD value |

Band definitions in this first release are 10–500 Hz, 500–2,000 Hz and 2,000 Hz to the smaller of 10,000 Hz or Nyquist frequency. Bands are a configurable starting point, not bearing-fault-frequency diagnoses.

Signal values are reported in the units of the source file. The NASA IMS text files do not provide an engineering-unit calibration in this application. Do not interpret these values as g, mm/s or a standard vibration-severity class without sensor sensitivity, acquisition scaling and suitable machine context.

## Local setup

Use Python 3.10 or newer.

    python -m venv .venv

Activate the environment, then install dependencies:

    pip install -r requirements.txt

### Option A: generate synthetic demonstration data

A fresh checkout does not contain proprietary or external measurement data. Generate a reproducible set of eight-channel synthetic measurement windows:

    python scripts/generate_demo_data.py

The generator creates 100 files under `data/demo/`. Channel index 4 contains an artificial vibration trend that progresses from a stable level to higher RMS and impulsive activity. These readings are synthetic and must never be presented as measurements from a real machine.

Run the pipeline against the generated data:

    python scripts/run_pipeline.py --input-dir data/demo --reset --replay --delay 0.05

### Option B: NASA IMS measurement data

Put the extracted NASA IMS 1st_test files in `data/IMS/1st_test/`. Then run:

    python scripts/run_pipeline.py --reset --replay --delay 0.2

## Run the ETL pipeline

Process the available files as a batch:

    python scripts/run_pipeline.py --input-dir data/demo

Replay the files sequentially with a 0.2 second delay between measurements:

    python scripts/run_pipeline.py --input-dir data/demo --replay --delay 0.2

Select another input directory or sensor channel:

    python scripts/run_pipeline.py --input-dir path/to/measurements --channel-index 0 --sample-rate 25600

Reset outputs before a clean run:

    python scripts/run_pipeline.py --input-dir data/demo --reset --replay --delay 0.2

The pipeline skips source files already recorded in `features.csv`. Use `--reset` when you want to rebuild the output from the beginning. Invalid files are written to `rejected_measurements.csv` and do not stop processing of later files.

## Run the dashboard

Start the pipeline in one terminal. In another terminal, run:

    streamlit run app/dashboard.py

The dashboard refreshes automatically and reads the CSV outputs from runtime/.

## Interpreting the condition panel

The dashboard uses the median RMS of the first configurable number of measurements as a reference baseline. Its default demonstration thresholds are:

- Normal: current RMS below 1.5 times baseline.
- Warning: current RMS at or above 1.5 times baseline.
- Alarm: current RMS at or above 2.0 times baseline.

These multipliers are deliberately presented as configurable relative thresholds. They are not ISO 20816 limits, OEM limits, bearing-fault thresholds or safety trips. A real installation requires calibrated sensor data, machine classification, operating-speed/load context and validated alarm limits.

## Output files

| File | Contents |
|---|---|
| features.csv | One row per successfully processed measurement window |
| latest_waveform.csv | DC-removed samples from the latest processed window |
| latest_spectrum.csv | Welch power spectral density from the latest processed window |
| rejected_measurements.csv | Input files rejected by the extraction or validation step |

Runtime output and raw measurement data are excluded from Git.

## Tests

    python -m pytest -q

A GitHub Actions workflow runs the unit tests and compiles the Python modules on pushes to the development branch and pull requests targeting master. The tests cover signal feature calculations, malformed measurements and timestamp extraction.

## Next engineering steps

1. Confirm sensor calibration, mounting position, rotational speed and machine operating conditions.
2. Add machine-specific bearing geometry and characteristic-frequency markers (FTF, BSF, BPFO and BPFI).
3. Add alert persistence, baseline governance and multi-sensor/multi-bearing configuration.
4. Add a statistically grounded anomaly or degradation model only after the measurement and monitoring foundation is validated.
