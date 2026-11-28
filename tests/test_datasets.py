from pathlib import Path

import pytest

from bearing_monitor.datasets import detect_dataset_set, resolve_dataset_profile


def test_set_one_maps_bearing_three_to_channels_five_and_six():
    path = Path("data/IMS/1st_test")

    first = resolve_dataset_profile(path, bearing_number=3, sensor_slot=1)
    second = resolve_dataset_profile(path, bearing_number=3, sensor_slot=2)

    assert first.dataset_set == 1
    assert first.expected_channels == 8
    assert first.channel_index == 4
    assert second.channel_index == 5


@pytest.mark.parametrize("folder", ["2nd_test", "2nd"])
def test_set_two_maps_one_channel_per_bearing(folder):
    profile = resolve_dataset_profile(
        Path("data/IMS") / folder,
        bearing_number=3,
    )

    assert profile.dataset_set == 2
    assert profile.expected_channels == 4
    assert profile.channel_index == 2


@pytest.mark.parametrize("folder", ["3rd_test", "3rd_test/4th_test/txt", "4th_test/txt"])
def test_set_three_archive_folder_names_map_to_experiment_three(folder):
    path = Path("data/IMS") / folder

    assert detect_dataset_set(path) == 3
    profile = resolve_dataset_profile(path, bearing_number=3)
    assert profile.channel_index == 2
    assert profile.expected_channels == 4


def test_set_two_rejects_second_sensor_slot():
    with pytest.raises(ValueError, match="one channel per bearing"):
        resolve_dataset_profile(
            Path("data/IMS/2nd_test"),
            bearing_number=3,
            sensor_slot=2,
        )


def test_manual_channel_override_is_validated():
    profile = resolve_dataset_profile(
        Path("data/IMS/2nd_test"),
        bearing_number=3,
        channel_index=3,
    )
    assert profile.channel_index == 3

    with pytest.raises(ValueError, match="invalid"):
        resolve_dataset_profile(
            Path("data/IMS/2nd_test"),
            bearing_number=3,
            channel_index=4,
        )
