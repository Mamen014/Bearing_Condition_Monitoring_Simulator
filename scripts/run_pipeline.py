"""Command-line entry point for the vibration ETL pipeline."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bearing_monitor.pipeline import run_pipeline  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract vibration indicators from measurement files."
    )
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data/IMS/1st_test")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "runtime")
    parser.add_argument("--channel-index", type=int, default=4, help="Zero-based sensor column.")
    parser.add_argument("--sample-rate", type=float, default=20_000.0, help="Samples per second.")
    parser.add_argument("--asset-id", default="IMS-Test-Rig")
    parser.add_argument("--bearing-id", default="Bearing-3")
    parser.add_argument("--max-files", type=int, default=None)
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Wait between files to simulate a streaming measurement source.",
    )
    parser.add_argument("--delay", type=float, default=0.2, help="Replay delay in seconds.")
    parser.add_argument("--reset", action="store_true", help="Remove previous runtime outputs first.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    if not args.input_dir.exists():
        raise SystemExit(
            f"Input directory not found: {args.input_dir}\n"
            "Download/extract the dataset or provide --input-dir."
        )

    try:
        result = run_pipeline(
            args.input_dir,
            args.output_dir,
            channel_index=args.channel_index,
            sample_rate_hz=args.sample_rate,
            asset_id=args.asset_id,
            bearing_id=args.bearing_id,
            max_files=args.max_files,
            replay_delay_s=args.delay if args.replay else 0.0,
            reset=args.reset,
        )
    except (FileNotFoundError, NotADirectoryError, RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    print(
        "ETL summary: "
        f"{result['processed']} processed, "
        f"{result['rejected']} rejected, "
        f"{result['skipped']} skipped."
    )


if __name__ == "__main__":
    main()
