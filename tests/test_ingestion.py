from pathlib import Path

import numpy as np
import pytest

from bearing_monitor.ingestion import discover_measurements, extract_timestamp, load_measurement


def test_loads_selected_channel_from_whitespace_matrix(tmp_path: Path):
    path = tmp_path / "2003.10.22.12.06.24"
    matrix = np.column_stack([np.arange(32), np.arange(32) + 100])
    np.savetxt(path, matrix)

    measurement = load_measurement(path, channel_index=1)

    assert measurement.signal.size == 32
    assert measurement.signal[0] == pytest.approx(100)
    assert measurement.timestamp == "2003-10-22 12:06:24"


def test_discovers_ims_timestamp_names_and_standard_files(tmp_path: Path):
    (tmp_path / "b_measurement").write_text("1 2\n3 4\n")
    (tmp_path / "a_measurement.csv").write_text("1,2\n3,4\n")
    (tmp_path / "2003.10.22.12.06.24").write_text("1 2\n3 4\n")
    (tmp_path / "not_a_measurement.24").write_text("ignored")
    (tmp_path / ".hidden").write_text("ignored")

    paths = discover_measurements(tmp_path)

    assert [path.name for path in paths] == [
        "2003.10.22.12.06.24",
        "a_measurement.csv",
        "b_measurement",
    ]


def test_rejects_missing_channel(tmp_path: Path):
    path = tmp_path / "measurement.txt"
    np.savetxt(path, np.ones((32, 2)))

    with pytest.raises(ValueError, match="channel index 4"):
        load_measurement(path, channel_index=4)


def test_timestamp_returns_none_for_unrecognized_name():
    assert extract_timestamp("measurement_001.txt") is None
