"""Input discovery and loading for numeric vibration measurement files."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re

import numpy as np


_TIMESTAMP_PATTERN = re.compile(r"(\d{4}\.\d{2}\.\d{2}\.\d{2}\.\d{2}\.\d{2})")
_IMS_TIMESTAMP_FILENAME_PATTERN = re.compile(
    r"\d{4}\.\d{2}\.\d{2}\.\d{2}\.\d{2}\.\d{2}"
)


@dataclass(frozen=True)
class Measurement:
    """One sensor-channel signal window loaded from a source file."""

    source_path: Path
    channel_index: int
    timestamp: str | None
    signal: np.ndarray


def discover_measurements(input_dir: Path) -> list[Path]:
    """Return supported files, including timestamp-only NASA IMS filenames.

    pathlib treats the trailing .24 in a name such as
    2003.10.22.12.06.24 as a suffix, so IMS names are recognized explicitly.
    """
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")
    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {input_dir}")

    supported = {".txt", ".dat", ".csv"}
    paths = [
        path
        for path in input_dir.rglob("*")
        if path.is_file()
        and not path.name.startswith(".")
        and (
            path.suffix.lower() in supported
            or path.suffix == ""
            or _IMS_TIMESTAMP_FILENAME_PATTERN.fullmatch(path.name) is not None
        )
    ]
    return sorted(paths, key=lambda item: item.name)


def extract_timestamp(filename: str) -> str | None:
    """Parse the timestamp pattern used by NASA IMS filenames, if present."""
    match = _TIMESTAMP_PATTERN.search(Path(filename).name)
    if not match:
        return None

    try:
        return datetime.strptime(match.group(1), "%Y.%m.%d.%H.%M.%S").isoformat(sep=" ")
    except ValueError:
        return None


def _load_numeric_matrix(path: Path) -> np.ndarray:
    """Load a headerless whitespace- or comma-delimited numeric matrix."""
    try:
        matrix = np.loadtxt(path, dtype=float, ndmin=2)
    except ValueError as whitespace_error:
        try:
            matrix = np.loadtxt(path, dtype=float, delimiter=",", ndmin=2)
        except ValueError as comma_error:
            raise ValueError(
                f"Could not parse {path.name} as a numeric whitespace- or "
                "comma-delimited matrix."
            ) from comma_error

    if matrix.ndim != 2 or matrix.size == 0:
        raise ValueError(f"{path.name} does not contain a non-empty 2D matrix.")
    return matrix


def load_measurement(
    path: Path,
    channel_index: int = 4,
    expected_channels: int | None = None,
) -> Measurement:
    """Load one file and select a zero-based sensor column.

    expected_channels can be set from the selected NASA IMS experiment profile
    to catch a wrong experiment folder or inconsistent measurement layout.
    """
    if channel_index < 0:
        raise ValueError("channel_index must be zero or greater.")

    matrix = _load_numeric_matrix(path)
    if expected_channels is not None and matrix.shape[1] != expected_channels:
        raise ValueError(
            f"{path.name} contains {matrix.shape[1]} channel(s); "
            f"dataset set expects {expected_channels}."
        )
    if channel_index >= matrix.shape[1]:
        raise ValueError(
            f"{path.name} contains {matrix.shape[1]} channel(s); "
            f"channel index {channel_index} is unavailable."
        )

    signal = np.asarray(matrix[:, channel_index], dtype=np.float64)
    if signal.size < 16:
        raise ValueError(
            f"{path.name} contains only {signal.size} samples; at least 16 are required."
        )
    if not np.isfinite(signal).all():
        raise ValueError(f"{path.name} contains NaN or infinite signal values.")

    return Measurement(
        source_path=path,
        channel_index=channel_index,
        timestamp=extract_timestamp(path.name),
        signal=signal,
    )
