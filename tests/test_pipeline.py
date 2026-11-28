import numpy as np
import pandas as pd

from bearing_monitor.pipeline import run_pipeline


def test_pipeline_loads_features_and_skips_processed_files(tmp_path):
    input_dir = tmp_path / "measurements"
    output_dir = tmp_path / "runtime"
    input_dir.mkdir()

    sample_rate = 1_000
    time_s = np.arange(512) / sample_rate
    signal = np.sin(2 * np.pi * 100 * time_s)
    matrix = np.column_stack([signal, np.zeros_like(signal)])
    np.savetxt(input_dir / "measurement_001.txt", matrix)

    first_run = run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        sample_rate_hz=sample_rate,
        asset_id="Test-Rig",
        bearing_id="Bearing-A",
        reset=True,
    )

    assert first_run == {
        "discovered": 1,
        "processed": 1,
        "rejected": 0,
        "skipped": 0,
    }
    features = pd.read_csv(output_dir / "features.csv")
    assert len(features) == 1
    assert features.loc[0, "asset_id"] == "Test-Rig"
    assert features.loc[0, "bearing_id"] == "Bearing-A"
    assert features.loc[0, "signal_rms"] > 0
    assert (output_dir / "latest_waveform.csv").exists()
    assert (output_dir / "latest_spectrum.csv").exists()

    second_run = run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        sample_rate_hz=sample_rate,
    )
    assert second_run["processed"] == 0
    assert second_run["skipped"] == 1
