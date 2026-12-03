"""Export collected monitoring samples to CSV."""

import csv
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

StatisticsRow = tuple[datetime, str, float, str]


def export_statistics_csv(
    file_path: str | Path,
    samples: Iterable[StatisticsRow],
) -> int:
    """Write timestamped metric samples and return the number of exported rows."""
    ordered_samples = sorted(samples, key=lambda sample: sample[0])
    with Path(file_path).open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("timestamp", "metric", "value", "unit"))
        writer.writerows(
            (
                timestamp.isoformat(timespec="milliseconds"),
                metric,
                value,
                unit,
            )
            for timestamp, metric, value, unit in ordered_samples
        )
    return len(ordered_samples)
