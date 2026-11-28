"""ETL orchestration and CSV persistence."""

from __future__ import annotations

import csv
import logging
import os
from pathlib import Path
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
    "bearing_id",
    "channel_index",
    "sample_rate_hz",
    "sample_count",
    "duration_s",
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


def _append_csv_row(path: Path, fields: list[str], row: dict) -> None:
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def _write_csv_atomic(path: Path, fields: list[str], rows: list[dict]) -> None:
    """Replace a latest-window output atomically so the dashboard avoids partial files."""
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary_path, path)


def _read_processed_sources(path: Path, reset: bool) -> set[str]:
    if reset:
        for output in (
            path,
            path.with_name("latest_waveform.csv"),
            path.with_name("latest_spectrum.csv"),
            path.with_name("rejected_measurements.csv"),
        ):
            output.unlink(missing_ok=True)
        return set()

    if not path.exists() or path.stat().st_size == 0:
        return set()

    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FEATURE_FIELDS:
            raise RuntimeError(
                f"{path} has an incompatible schema. Re-run with --reset "
                "to rebuild the output files."
            )
        return {row["source_file"] for row in reader if row.get("source_file")}


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    *,
    channel_index: int = 4,
    sample_rate_hz: float = 20_000.0,
    asset_id: str = "IMS-Test-Rig",
    bearing_id: str = "Bearing-3",
    max_files: int | None = None,
    replay_delay_s: float = 0.0,
    reset: bool = False,
) -> dict[str, int]:
    """Run ETL over a directory; previously loaded source files are skipped."""
    if sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be greater than zero.")
    if replay_delay_s < 0:
        raise ValueError("replay_delay_s cannot be negative.")
    if max_files is not None and max_files < 1:
        raise ValueError("max_files must be at least 1.")

    output_dir.mkdir(parents=True, exist_ok=True)
    feature_path = output_dir / "features.csv"
    rejected_path = output_dir / "rejected_measurements.csv"
    processed_sources = _read_processed_sources(feature_path, reset)
    paths = discover_measurements(input_dir)
    if max_files is not None:
        paths = paths[:max_files]

    processed_count = 0
    rejected_count = 0
    measurement_index = len(processed_sources)

    for path in paths:
        if path.name in processed_sources:
            continue

        try:
            measurement = load_measurement(path, channel_index=channel_index)
            features, centered, frequencies, psd = extract_features(
                measurement.signal, sample_rate_hz
            )
            measurement_index += 1

            feature_row = {
                "measurement_index": measurement_index,
                "timestamp": measurement.timestamp or "",
                "source_file": path.name,
                "asset_id": asset_id,
                "bearing_id": bearing_id,
                "channel_index": channel_index,
                "sample_rate_hz": sample_rate_hz,
                "sample_count": int(measurement.signal.size),
                "duration_s": measurement.signal.size / sample_rate_hz,
                **features,
            }
            _append_csv_row(feature_path, FEATURE_FIELDS, feature_row)

            sample_indices = np.arange(centered.size)
            time_values = sample_indices / sample_rate_hz
            waveform_rows = [
                {"sample_index": int(index), "time_s": float(timestamp), "amplitude": float(value)}
                for index, timestamp, value in zip(sample_indices, time_values, centered)
            ]
            _write_csv_atomic(
                output_dir / "latest_waveform.csv",
                ["sample_index", "time_s", "amplitude"],
                waveform_rows,
            )

            spectrum_rows = [
                {"frequency_hz": float(freq), "psd": float(power)}
                for freq, power in zip(frequencies, psd)
            ]
            _write_csv_atomic(
                output_dir / "latest_spectrum.csv",
                ["frequency_hz", "psd"],
                spectrum_rows,
            )

            processed_sources.add(path.name)
            processed_count += 1
            LOGGER.info(
                "Processed %s | RMS=%.6g | peak=%.6g",
                path.name,
                features["signal_rms"],
                features["peak"],
            )
        except (OSError, ValueError, IndexError) as exc:
            rejected_count += 1
            _append_csv_row(
                rejected_path,
                ["source_file", "error"],
                {"source_file": path.name, "error": str(exc)},
            )
            LOGGER.warning("Rejected %s: %s", path.name, exc)

        if replay_delay_s:
            time.sleep(replay_delay_s)

    LOGGER.info(
        "ETL finished | processed=%d | rejected=%d | discovered=%d",
        processed_count,
        rejected_count,
        len(paths),
    )
    return {
        "discovered": len(paths),
        "processed": processed_count,
        "rejected": rejected_count,
        "skipped": len(paths) - processed_count - rejected_count,
    }
