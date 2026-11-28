# Bearing Vibration Monitoring

An explainable vibration-monitoring application built around a measurement ETL pipeline. It reads NASA IMS snapshots, validates sensor channels, calculates vibration indicators, stores measurement history and presents a lightweight Streamlit monitoring screen.

This is a condition-monitoring foundation, not an RUL model or a certified machine-protection instrument.

## First release scope

- Read one vibration measurement window per file.
- Discover files recursively, including timestamp-named NASA IMS files nested in the original archive layout.
- Support numeric ASCII/text files and numeric comma-separated files.
- Treat rows as samples and columns as sensor channels.
- Detect the NASA IMS experiment layout and map bearing/sensor selections to the correct channel.
- Validate channel count, channel index, sample count and finite numeric values.
- Calculate RMS, peak, peak-to-peak, crest factor, kurtosis, frequency-band RMS and dominant frequency.
- Persist feature history and immutable, per-measurement waveform/spectrum snapshots.
- Replay files sequentially to simulate incoming measurements.
- Display condition status, indicators, RMS trends, time waveform and spectrum.

The NASA IMS dataset is not included in this repository.

## NASA IMS experiment layouts

The official NASA IMS readme describes three experiments. Each measurement contains 20,480 samples and the stated sampling rate is 20 kHz. Set 1 has two accelerometer channels per bearing; sets 2 and 3 have one channel per bearing. The original set-3 archive uses a nested folder named \`3rd_test/4th_test/txt\`; \`4th_test\` is not a separate fourth experiment.

| Experiment | Typical archive folder | Channels | Bearing channel mapping |
|---|---|---:|---|
| Set 1 | \`1st_test\` | 8 | B1: CH1–2, B2: CH3–4, B3: CH5–6, B4: CH7–8 |
| Set 2 | \`2nd_test\` | 4 | B1: CH1, B2: CH2, B3: CH3, B4: CH4 |
| Set 3 | \`3rd_test/4th_test/txt\` | 4 | B1: CH1, B2: CH2, B3: CH3, B4: CH4 |

Channel numbers shown above are one-based. The CLI accepts zero-based channel indices internally.

The dataset's documented end-of-test failures differ:
- Set 1: Bearing 3 inner-race defect and Bearing 4 rolling-element defect.
- Set 2: Bearing 1 outer-race failure.
- Set 3: Bearing 3 outer-race failure.

The profile defaults to Bearing 3, Sensor 1. For Set 2, select Bearing 1 to follow the documented failing bearing. See the dataset source and experiment README before using the experiment as a failure label.

## ETL flow

    Measurement files (including nested archive folders)
          |
          v
    Extract: discover, read one file, validate matrix/channel
          |
          v
    Transform: calculate time- and frequency-domain indicators
          |
          v
    Load:
      runtime/features.csv                  append-only measurement history
      runtime/waveforms/waveform_*.csv      immutable waveform snapshots
      runtime/spectra/spectrum_*.csv        immutable PSD snapshots
      runtime/rejected_measurements.csv     invalid measurement records
          |
          v
    Streamlit bearing monitor

A file is counted as processed only after its immutable waveform/spectrum snapshots and its feature row have been written. The dashboard never requires the ETL to replace a shared "latest" chart file. The last 64 snapshots are retained on a best-effort basis so the dashboard can safely read a recent measurement while replay continues.

Each feature row stores paths to its waveform and spectrum snapshots. This also prevents an older page refresh from reading a chart file while the ETL overwrites it.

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

Band definitions are 10–500 Hz, 500–2,000 Hz and 2,000 Hz to the smaller of 10,000 Hz or Nyquist frequency. These are broad-band indicators, not bearing-fault-frequency diagnoses.

Signal values retain the source-file units. Do not interpret values as g, mm/s or a standard vibration-severity class without sensor sensitivity, acquisition scaling and suitable machine context.

## Local setup

Use Python 3.10 or newer.

    python -m venv .venv
    pip install -r requirements.txt

### Optional synthetic demonstration

Generate a reproducible set of clearly labeled synthetic measurements:

    python scripts/generate_demo_data.py

Run the synthetic ETL:

    python scripts/run_pipeline.py --input-dir data/demo --reset --replay --delay 0.05

Synthetic readings are not real machine measurements.

## Run NASA IMS experiment 1

For Bearing 3, Sensor 1 (channel 5):

    python scripts/run_pipeline.py --input-dir data/IMS/1st_test --dataset-set 1 --bearing-number 3 --sensor-slot 1 --output-dir runtime/ims_set1_bearing3_sensor1 --reset --replay --delay 0.2

For Bearing 3, Sensor 2 (channel 6):

    python scripts/run_pipeline.py --input-dir data/IMS/1st_test --dataset-set 1 --bearing-number 3 --sensor-slot 2 --output-dir runtime/ims_set1_bearing3_sensor2 --reset --replay --delay 0.2

## Run NASA IMS experiment 2

For Bearing 1, which is the documented failing bearing in Set 2:

    python scripts/run_pipeline.py --input-dir data/IMS/2nd_test --dataset-set 2 --bearing-number 1 --output-dir runtime/ims_set2_bearing1 --reset --replay --delay 0.2

For Bearing 3 instead, change \`--bearing-number 1\` to \`--bearing-number 3\`. The selected one-based channel is the same as the bearing number.

## Run NASA IMS experiment 3

The original archive is nested. You can pass the inner \`txt\` directory:

    python scripts/run_pipeline.py --input-dir data/IMS/3rd_test/4th_test/txt --dataset-set 3 --bearing-number 3 --output-dir runtime/ims_set3_bearing3 --reset --replay --delay 0.2

Or pass the \`3rd_test\` parent directory. File discovery is recursive and finds the nested \`4th_test/txt\` directory automatically:

    python scripts/run_pipeline.py --input-dir data/IMS/3rd_test --dataset-set 3 --bearing-number 3 --output-dir runtime/ims_set3_bearing3 --reset --replay --delay 0.2

The folder named \`4th_test\` inside the original archive is part of experiment 3. NASA documents three test sets, not four.

### Automatic mapping and manual override

The CLI detects set 1, 2 or 3 from the input path. You can also specify the set explicitly with \`--dataset-set 1|2|3\`.

Defaults are Bearing 3, Sensor 1:
- Set 1 maps Bearing 3, Sensor 1 to channel index 4 (one-based CH5).
- Set 2/3 map Bearing 3 to channel index 2 (one-based CH3).
- Set 1 supports \`--sensor-slot 1\` or \`2\`.
- Set 2/3 have one channel per bearing; only \`--sensor-slot 1\` is valid.

Use \`--channel-index N\` only when intentionally overriding the dataset mapping. The selected channel must exist in that experiment's expected channel layout.

The pipeline checks that the matrix channel count matches the selected experiment. It will reject malformed or mismatched files with a clear reason instead of silently using the wrong sensor.

## Run the dashboard

Run the dashboard against the same output directory selected for the pipeline.

For example, if ETL uses \`--output-dir runtime/ims_set2_bearing1\`:

    streamlit run app/dashboard.py -- --runtime-dir runtime/ims_set2_bearing1

The dashboard refreshes every five seconds by default. Disable automatic refresh in its sidebar when examining completed history. Feature history is cached against its file version; waveform and spectrum snapshots are immutable, and plots are downsampled for display.

Run the pipeline and dashboard in separate terminals.

## Output isolation

Use a different \`--output-dir\` for each experiment/bearing/sensor configuration. The pipeline checks the configuration recorded in an existing feature file and stops if a different set, bearing, channel, sample rate or asset is mixed into it. This avoids confusing channel-4 data from experiment 1 with channel-3 data from experiment 2.

Use \`--reset\` only when you intend to rebuild that output directory. On Windows, stop the dashboard and close any CSV files in Excel before resetting an output directory.

## Interpreting the condition panel

The dashboard uses the median RMS of the first configurable number of measurements as a reference baseline. Its default demonstration thresholds are:
- Normal: current RMS below 1.5 times baseline.
- Warning: current RMS at or above 1.5 times baseline.
- Alarm: current RMS at or above 2.0 times baseline.

These multipliers are demonstration settings, not ISO 20816 limits, OEM limits, bearing-fault thresholds or safety trips. A real installation requires calibrated sensor data, machine classification, operating-speed/load context and validated alarm limits.

## Tests

    python -m pytest -q

GitHub Actions runs unit/integration tests, a synthetic ETL smoke test and Python compilation checks. Tests cover ingestion, nested IMS archive discovery, dataset/channel mapping, feature calculations, persistence and output isolation.

## Next engineering steps

1. Confirm sensor calibration, mounting position, rotational speed and machine operating conditions.
2. Add bearing geometry and characteristic-frequency markers (FTF, BSF, BPFO and BPFI).
3. Add alert persistence, baseline governance and multi-sensor/multi-bearing configuration.
4. Add a statistically grounded anomaly or degradation model only after measurement and monitoring are validated.
