"""Tests for network throughput sampling."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.monitoring.network import NetworkRateMonitor


class NetworkRateMonitorTests(unittest.TestCase):
    @patch("src.monitoring.network.time.monotonic")
    @patch("src.monitoring.network.psutil.net_io_counters")
    def test_calculates_rates_from_counter_differences(
        self,
        counters: unittest.mock.Mock,
        monotonic: unittest.mock.Mock,
    ) -> None:
        counters.side_effect = [
            SimpleNamespace(bytes_recv=1000, bytes_sent=2000),
            SimpleNamespace(bytes_recv=5000, bytes_sent=3000),
        ]
        monotonic.side_effect = [10.0, 12.0]
        monitor = NetworkRateMonitor()

        self.assertIsNone(monitor.sample())
        rates = monitor.sample()

        self.assertIsNotNone(rates)
        self.assertEqual(rates.download_bytes_per_second, 2000)
        self.assertEqual(rates.upload_bytes_per_second, 500)

    @patch("src.monitoring.network.time.monotonic")
    @patch("src.monitoring.network.psutil.net_io_counters")
    def test_counter_reset_does_not_produce_negative_rates(
        self,
        counters: unittest.mock.Mock,
        monotonic: unittest.mock.Mock,
    ) -> None:
        counters.side_effect = [
            SimpleNamespace(bytes_recv=1000, bytes_sent=2000),
            SimpleNamespace(bytes_recv=10, bytes_sent=20),
        ]
        monotonic.side_effect = [1.0, 2.0]
        monitor = NetworkRateMonitor()

        monitor.sample()
        rates = monitor.sample()

        self.assertIsNotNone(rates)
        self.assertEqual(rates.download_bytes_per_second, 0)
        self.assertEqual(rates.upload_bytes_per_second, 0)

    @patch("src.monitoring.network.psutil.net_io_counters", return_value=None)
    def test_missing_system_counters_raise(
        self,
        counters: unittest.mock.Mock,
    ) -> None:
        with self.assertRaises(OSError):
            NetworkRateMonitor().sample()


if __name__ == "__main__":
    unittest.main()
