import numpy as np
import pandas as pd
import pytest

from bearing_monitor.pipeline import run_pipeline


def _write_signal(path, sample_rate=1_000):
    time_s = np.arange(512) / sample_rate
    signal = np.sin(2 * np.pi * 100 * time_s)
    matrix = np.column_stack([signal, np.zeros_like(signal)])
    np.savetxt(path, matrix)


def test_pipeline_loads_features_and_skips_processed_files(tmp_path):
    input_dir = tmp_path / "measurements"
    output_dir = tmp_path / "runtime"
    input_dir.mkdir()
    _write_signal(input_dir / "measurement_001.txt")

    first_run = run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        expected_channels=2,
        sample_rate_hz=1_000,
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
    assert features.loc[0, "channel_index"] == 0
    assert features.loc[0, "signal_rms"] > 0
    assert (output_dir / features.loc[0, "waveform_file"]).exists()
    assert (output_dir / features.loc[0, "spectrum_file"]).exists()
    assert not (output_dir / "latest_waveform.csv").exists()
    assert not (output_dir / "latest_spectrum.csv").exists()

    second_run = run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        expected_channels=2,
        sample_rate_hz=1_000,
        asset_id="Test-Rig",
        bearing_id="Bearing-A",
    )
    assert second_run["processed"] == 0
    assert second_run["rejected"] == 0
    assert second_run["skipped"] == 1


def test_pipeline_creates_distinct_snapshots_for_every_measurement(tmp_path):
    input_dir = tmp_path / "measurements"
    output_dir = tmp_path / "runtime"
    input_dir.mkdir()
    _write_signal(input_dir / "measurement_001.txt")
    _write_signal(input_dir / "measurement_002.txt")

    result = run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        expected_channels=2,
        sample_rate_hz=1_000,
        reset=True,
    )

    features = pd.read_csv(output_dir / "features.csv")
    assert result["processed"] == 2
    assert result["rejected"] == 0
    assert features["waveform_file"].nunique() == 2
    assert features["spectrum_file"].nunique() == 2
    assert all((output_dir / name).exists() for name in features["waveform_file"])
    assert all((output_dir / name).exists() for name in features["spectrum_file"])


def test_pipeline_prevents_mixing_dataset_configurations(tmp_path):
    input_dir = tmp_path / "measurements"
    output_dir = tmp_path / "runtime"
    input_dir.mkdir()
    _write_signal(input_dir / "measurement_001.txt")

    run_pipeline(
        input_dir,
        output_dir,
        channel_index=0,
        expected_channels=2,
        dataset_set=1,
        sample_rate_hz=1_000,
        reset=True,
    )

    with pytest.raises(RuntimeError, match="different configuration"):
        run_pipeline(
            input_dir,
            output_dir,
            channel_index=1,
            expected_channels=2,
            dataset_set=1,
            sample_rate_hz=1_000,
        )



def test_pipeline_recursively_processes_nested_archive_files_and_skips_them(tmp_path):
    input_dir = tmp_path / "3rd_test"
    nested_dir = input_dir / "4th_test" / "txt"
    nested_dir.mkdir(parents=True)
    _write_signal(nested_dir / "2004.03.04.09.27.46.txt")

    first = run_pipeline(
        input_dir,
        tmp_path / "runtime",
        channel_index=0,
        expected_channels=2,
        dataset_set=3,
        sample_rate_hz=1_000,
        reset=True,
    )
    second = run_pipeline(
        input_dir,
        tmp_path / "runtime",
        channel_index=0,
        expected_channels=2,
        dataset_set=3,
        sample_rate_hz=1_000,
    )

    features = pd.read_csv(tmp_path / "runtime" / "features.csv")
    assert first["processed"] == 1
    assert second["processed"] == 0
    assert second["skipped"] == 1
    assert features.loc[0, "source_file"] == "4th_test/txt/2004.03.04.09.27.46.txt"
