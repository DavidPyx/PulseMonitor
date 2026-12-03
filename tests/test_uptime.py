"""Tests for system uptime collection and formatting."""

import unittest
from unittest.mock import patch

from src.monitoring.uptime import format_system_uptime, get_system_uptime_seconds


class SystemUptimeTests(unittest.TestCase):
    def test_formats_uptime_as_days_hours_and_minutes(self) -> None:
        self.assertEqual(format_system_uptime(90_061), "1d 1h 1m")
        self.assertEqual(format_system_uptime(3_661), "1h 1m")
        self.assertEqual(format_system_uptime(59), "0m")

    def test_rejects_invalid_uptime_values(self) -> None:
        for value in (-1, float("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                format_system_uptime(value)

    def test_collects_uptime_from_system_boot_time(self) -> None:
        with (
            patch("src.monitoring.uptime.time.time", return_value=2_000),
            patch("src.monitoring.uptime.psutil.boot_time", return_value=1_000),
        ):
            self.assertEqual(get_system_uptime_seconds(), 1_000)


if __name__ == "__main__":
    unittest.main()
