"""Generate clearly labeled synthetic vibration windows for a dashboard smoke test."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np


def generate_demo_data(
    output_dir: Path,
    *,
    count: int = 100,
    sample_count: int = 4096,
    sample_rate_hz: float = 20_000.0,
    channel_count: int = 8,
    target_channel: int = 4,
    seed: int = 42,
) -> int:
    """Write multi-channel text windows with a staged synthetic degradation trend."""
    if count < 1 or sample_count < 64:
        raise ValueError("count must be >= 1 and sample_count must be >= 64.")
    if sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be greater than zero.")
    if channel_count < 1 or not 0 <= target_channel < channel_count:
        raise ValueError("target_channel must refer to a valid channel.")

    output_dir.mkdir(parents=True, exist_ok=True)
    for old_file in output_dir.glob("*.demo.txt"):
        old_file.unlink()

    rng = np.random.default_rng(seed)
    time_s = np.arange(sample_count, dtype=float) / sample_rate_hz
    start = datetime(2003, 10, 22, 12, 6, 24)

    for index in range(count):
        matrix = rng.normal(0.0, 0.02, size=(sample_count, channel_count))
        degradation = 1.0 if index < 50 else 1.0 + (index - 49) * 0.035

        signal = degradation * (
            0.40 * np.sin(2 * np.pi * 120.0 * time_s)
            + 0.12 * np.sin(2 * np.pi * 2_500.0 * time_s)
        )
        signal += rng.normal(0.0, 0.015 * degradation, size=sample_count)

        if index >= 65:
            impulse_count = min(2 + (index - 65) // 5, 10)
            positions = rng.integers(0, sample_count, size=impulse_count)
            for position in positions:
                width = min(5, sample_count - position)
                signal[position : position + width] += (
                    rng.choice([-1.0, 1.0]) * (0.35 + 0.04 * (index - 65))
                )

        matrix[:, target_channel] = signal
        timestamp = (start + timedelta(seconds=index)).strftime("%Y.%m.%d.%H.%M.%S")
        np.savetxt(output_dir / f"{timestamp}.demo.txt", matrix, fmt="%.8f")

    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/demo"))
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--sample-count", type=int, default=4096)
    parser.add_argument("--sample-rate", type=float, default=20_000.0)
    parser.add_argument("--channels", type=int, default=8)
    parser.add_argument("--target-channel", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    written = generate_demo_data(
        args.output_dir,
        count=args.count,
        sample_count=args.sample_count,
        sample_rate_hz=args.sample_rate,
        channel_count=args.channels,
        target_channel=args.target_channel,
        seed=args.seed,
    )
    print(
        f"Generated {written} SYNTHETIC vibration windows in {args.output_dir}. "
        "These are demonstration data, not real machine measurements."
    )


if __name__ == "__main__":
    main()
