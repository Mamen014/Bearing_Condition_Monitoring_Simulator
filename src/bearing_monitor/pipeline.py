"""ETL orchestration and lock-safe CSV persistence."""

from __future__ import annotations

import csv
import logging
from pathlib import Path
import shutil
import time

import numpy as np

from .features import extract_features
from .ingestion import discover_measurements, load_measurement


LOGGER = logging.getLogger("bearing_monitor")

FEATURE_FIELDS = [
    "measurement_index",
    "timestamp",
    "source_file",
    "asset_id",
    "dataset_set",
    "bearing_id",
    "channel_index",
    "sample_rate_hz",
    "sample_count",
    "duration_s",
    "waveform_file",
    "spectrum_file",
    "dc_offset",
    "signal_rms",
    "peak",
    "peak_to_peak",
    "crest_factor",
    "kurtosis",
    "low_band_rms",
    "mid_band_rms",
    "high_band_rms",
    "dominant_frequency_hz",
]

WAVEFORM_FIELDS = ["sample_index", "time_s", "amplitude"]
SPECTRUM_FIELDS = ["frequency_hz", "psd"]

# Retain enough recent snapshots for a dashboard refresh to finish while the
# replay process continues. Old files are pruned opportunistically.
SNAPSHOTS_TO_RETAIN = 64
MAX_WAVEFORM_POINTS = 4096


def _append_csv_row(path: Path, fields: list[str], row: dict) -> None:
    """Append one complete CSV row. No existing file is replaced."""
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    """Write a new immutable snapshot file; the dashboard never reads it mid-write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _prune_snapshot_files(directory: Path, retain: int = SNAPSHOTS_TO_RETAIN) -> None:
    """Best-effort cleanup; leave files alone if Windows currently has them open."""
    if not directory.exists():
        return
    files = sorted(directory.glob("*.csv"), key=lambda item: item.name)
    for old_file in files[:-retain]:
        try:
            old_file.unlink(missing_ok=True)
        except OSError as exc:
            LOGGER.debug("Could not prune snapshot %s: %s", old_file.name, exc)


def _reset_outputs(output_dir: Path, feature_path: Path) -> None:
    """Remove previous run output; run with the dashboard closed on Windows."""
    for output in (
        feature_path,
        output_dir / "rejected_measurements.csv",
        output_dir / "latest_waveform.csv",
        output_dir / "latest_spectrum.csv",
    ):
        try:
            output.unlink(missing_ok=True)
        except PermissionError as exc:
            raise RuntimeError(
                f"Cannot reset {output}: it may be open in another program. "
                "Stop Streamlit/Excel and rerun with --reset."
            ) from exc

    for directory in (output_dir / "waveforms", output_dir / "spectra"):
        try:
            shutil.rmtree(directory, ignore_errors=False)
        except FileNotFoundError:
            pass
        except PermissionError as exc:
            raise RuntimeError(
                f"Cannot reset {directory}: it may be open in another program. "
                "Stop Streamlit/Excel and rerun with --reset."
            ) from exc


def _read_processed_sources(
    path: Path,
    reset: bool,
    output_dir: Path,
    *,
    dataset_set: int,
    bearing_id: str,
    channel_index: int,
    sample_rate_hz: float,
    asset_id: str,
) -> tuple[set[str], int]:
    if reset:
        _reset_outputs(output_dir, path)
        return set(), 0

    if not path.exists() or path.stat().st_size == 0:
        return set(), 0

    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FEATURE_FIELDS:
            raise RuntimeError(
                f"{path} has an incompatible schema. Run once with --reset "
                "to rebuild outputs using the new snapshot format."
            )
        processed: set[str] = set()
        highest_index = 0
        for row in reader:
            expected = {
                "dataset_set": str(dataset_set),
                "bearing_id": bearing_id,
                "channel_index": str(channel_index),
                "sample_rate_hz": str(sample_rate_hz),
                "asset_id": asset_id,
            }
            mismatched = [
                key for key, value in expected.items()
                if row.get(key) != value
            ]
            if mismatched:
                raise RuntimeError(
                    f"{path} contains measurements from a different configuration "
                    f"({', '.join(mismatched)}). Use a separate --output-dir for "
                    "each dataset/bearing configuration or rerun with --reset."
                )
            if row.get("source_file"):
                processed.add(row["source_file"])
            try:
                highest_index = max(highest_index, int(row.get("measurement_index") or 0))
            except ValueError:
                continue
    return processed, highest_index


def _snapshot_rows(
    centered: np.ndarray,
    sample_rate_hz: float,
    frequencies: np.ndarray,
    psd: np.ndarray,
) -> tuple[list[dict], list[dict]]:
    """Prepare a compact waveform view and the complete calculated PSD."""
    if centered.size > MAX_WAVEFORM_POINTS:
        selected = np.linspace(
            0, centered.size - 1, MAX_WAVEFORM_POINTS, dtype=np.int64
        )
    else:
        selected = np.arange(centered.size)

    waveform_rows = [
        {
            "sample_index": int(index),
            "time_s": float(index / sample_rate_hz),
            "amplitude": float(centered[index]),
        }
        for index in selected
    ]
    spectrum_rows = [
        {"frequency_hz": float(freq), "psd": float(power)}
        for freq, power in zip(frequencies, psd)
    ]
    return waveform_rows, spectrum_rows


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    *,
    channel_index: int = 4,
    expected_channels: int | None = None,
    dataset_set: int = 1,
    sample_rate_hz: float = 20_000.0,
    asset_id: str = "IMS-Test-Rig",
    bearing_id: str = "Bearing-3",
    max_files: int | None = None,
    replay_delay_s: float = 0.0,
    reset: bool = False,
) -> dict[str, int]:
    """Process measurements once and persist chart snapshots without file replacement."""
    if sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be greater than zero.")
    if replay_delay_s < 0:
        raise ValueError("replay_delay_s cannot be negative.")
    if max_files is not None and max_files < 1:
        raise ValueError("max_files must be at least 1.")
    if channel_index < 0:
        raise ValueError("channel_index must be zero or greater.")
    if expected_channels is not None and channel_index >= expected_channels:
        raise ValueError("channel_index must be smaller than expected_channels.")

    output_dir.mkdir(parents=True, exist_ok=True)
    feature_path = output_dir / "features.csv"
    rejected_path = output_dir / "rejected_measurements.csv"
    processed_sources, measurement_index = _read_processed_sources(
        feature_path,
        reset,
        output_dir,
        dataset_set=dataset_set,
        bearing_id=bearing_id,
        channel_index=channel_index,
        sample_rate_hz=sample_rate_hz,
        asset_id=asset_id,
    )
    paths = discover_measurements(input_dir)
    if max_files is not None:
        paths = paths[:max_files]

    processed_count = 0
    rejected_count = 0
    skipped_count = 0

    for path in paths:
        source_name = path.relative_to(input_dir).as_posix()
        if source_name in processed_sources:
            skipped_count += 1
            continue

        try:
            measurement = load_measurement(
                path,
                channel_index=channel_index,
                expected_channels=expected_channels,
            )
            features, centered, frequencies, psd = extract_features(
                measurement.signal, sample_rate_hz
            )

            next_index = measurement_index + 1
            waveform_rows, spectrum_rows = _snapshot_rows(
                centered, sample_rate_hz, frequencies, psd
            )
            waveform_name = f"waveform_{next_index:08d}.csv"
            spectrum_name = f"spectrum_{next_index:08d}.csv"
            waveform_path = output_dir / "waveforms" / waveform_name
            spectrum_path = output_dir / "spectra" / spectrum_name

            # Write immutable, versioned artifacts before committing the feature
            # row. A failed visualization write therefore cannot create a
            # false-positive feature record or overwrite a file being read.
            _write_csv(waveform_path, WAVEFORM_FIELDS, waveform_rows)
            _write_csv(spectrum_path, SPECTRUM_FIELDS, spectrum_rows)

            feature_row = {
                "measurement_index": next_index,
                "timestamp": measurement.timestamp or "",
                "source_file": source_name,
                "asset_id": asset_id,
                "dataset_set": dataset_set,
                "bearing_id": bearing_id,
                "channel_index": channel_index,
                "sample_rate_hz": sample_rate_hz,
                "sample_count": int(measurement.signal.size),
                "duration_s": measurement.signal.size / sample_rate_hz,
                "waveform_file": f"waveforms/{waveform_name}",
                "spectrum_file": f"spectra/{spectrum_name}",
                **features,
            }
            _append_csv_row(feature_path, FEATURE_FIELDS, feature_row)

            measurement_index = next_index
            processed_sources.add(source_name)
            processed_count += 1

            # Cleanup is deliberately best-effort and never changes the
            # success/rejection classification of a completed measurement.
            if processed_count % 16 == 0:
                _prune_snapshot_files(output_dir / "waveforms")
                _prune_snapshot_files(output_dir / "spectra")

            LOGGER.info(
                "Processed %s | set=%d | channel=%d | RMS=%.6g | peak=%.6g",
                source_name,
                dataset_set,
                channel_index + 1,
                features["signal_rms"],
                features["peak"],
            )
        except (OSError, ValueError, IndexError) as exc:
            rejected_count += 1
            _append_csv_row(
                rejected_path,
                ["source_file", "error"],
                {"source_file": source_name, "error": str(exc)},
            )
            LOGGER.warning("Rejected %s: %s", source_name, exc)

        if replay_delay_s:
            time.sleep(replay_delay_s)

    LOGGER.info(
        "ETL finished | processed=%d | rejected=%d | skipped=%d | discovered=%d",
        processed_count,
        rejected_count,
        skipped_count,
        len(paths),
    )
    return {
        "discovered": len(paths),
        "processed": processed_count,
        "rejected": rejected_count,
        "skipped": skipped_count,
    }
