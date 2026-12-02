"""System-wide network throughput collection."""

import time
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class NetworkRates:
    """Network receive and transmit rates, in bytes per second."""

    download_bytes_per_second: float
    upload_bytes_per_second: float


class NetworkRateMonitor:
    """Calculate throughput from successive system network counter samples."""

    def __init__(self) -> None:
        self._previous: tuple[int, int, float] | None = None

    def sample(self) -> NetworkRates | None:
        """Return rates since the previous sample, or None for the first sample."""
        counters = psutil.net_io_counters(pernic=False)
        if counters is None:
            raise OSError("System network counters are unavailable")

        sampled_at = time.monotonic()
        current = (counters.bytes_recv, counters.bytes_sent, sampled_at)
        previous = self._previous
        self._previous = current

        if previous is None:
            return None

        elapsed = sampled_at - previous[2]
        if elapsed <= 0:
            return None

        return NetworkRates(
            download_bytes_per_second=max(0, current[0] - previous[0]) / elapsed,
            upload_bytes_per_second=max(0, current[1] - previous[1]) / elapsed,
        )
