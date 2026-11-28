"""NASA IMS experiment layouts and bearing-to-channel selection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


_DATASET_DIRS = {
    1: {"1st_test", "1st"},
    2: {"2nd_test", "2nd"},
    # The original NASA archive calls the third experiment's inner folder
    # "4th_test". Some repackaged archives use "3rd_test".
    3: {"3rd_test", "3rd", "4th_test", "4th"},
}


@dataclass(frozen=True)
class DatasetProfile:
    dataset_set: int
    display_name: str
    expected_channels: int
    channel_index: int
    bearing_number: int
    sensor_slot: int

    @property
    def bearing_id(self) -> str:
        return f"Bearing-{self.bearing_number}"

    @property
    def sensor_label(self) -> str:
        return f"Sensor {self.sensor_slot}"


def detect_dataset_set(input_dir: Path) -> int:
    """Detect the experiment number from any path component."""
    parts = {part.lower() for part in input_dir.parts}
    # Check experiment 3 before the archive-specific 4th_test inner folder.
    for dataset_set in (1, 2, 3):
        if parts.intersection(_DATASET_DIRS[dataset_set]):
            return dataset_set
    raise ValueError(
        f"Cannot infer NASA IMS dataset set from '{input_dir}'. "
        "Pass --dataset-set 1, 2 or 3."
    )


def resolve_dataset_profile(
    input_dir: Path,
    *,
    dataset_set: int | str = "auto",
    bearing_number: int = 3,
    sensor_slot: int = 1,
    channel_index: int | None = None,
) -> DatasetProfile:
    """Resolve the channel layout for the selected IMS experiment and bearing.

    Experiment 1 stores two sensor channels per bearing (8 total).
    Experiments 2 and 3 store one sensor channel per bearing (4 total).
    """
    resolved_set = detect_dataset_set(input_dir) if str(dataset_set).lower() == "auto" else int(dataset_set)
    if resolved_set not in (1, 2, 3):
        raise ValueError("dataset_set must be 1, 2, 3 or 'auto'.")
    if bearing_number not in (1, 2, 3, 4):
        raise ValueError("bearing_number must be between 1 and 4.")
    if sensor_slot not in (1, 2):
        raise ValueError("sensor_slot must be 1 or 2.")

    if resolved_set == 1:
        expected_channels = 8
        mapped_channel = (bearing_number - 1) * 2 + (sensor_slot - 1)
        display_name = "NASA IMS 1st test"
    else:
        expected_channels = 4
        if sensor_slot != 1:
            raise ValueError(
                f"NASA IMS test set {resolved_set} has one channel per bearing; "
                "use --sensor-slot 1."
            )
        mapped_channel = bearing_number - 1
        display_name = f"NASA IMS test set {resolved_set}"

    selected_channel = mapped_channel if channel_index is None else channel_index
    if selected_channel < 0 or selected_channel >= expected_channels:
        raise ValueError(
            f"Channel index {selected_channel} is invalid for dataset set "
            f"{resolved_set}, which has {expected_channels} channels."
        )

    return DatasetProfile(
        dataset_set=resolved_set,
        display_name=display_name,
        expected_channels=expected_channels,
        channel_index=selected_channel,
        bearing_number=bearing_number,
        sensor_slot=sensor_slot,
    )
