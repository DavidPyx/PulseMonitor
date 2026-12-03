"""Tests for cross-platform temperature monitoring."""

import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.monitoring.platforms.linux_temperature import get_temperature_readings
from src.monitoring.temperature import (
    TemperatureMonitoringUnavailable,
    get_temperature_readings as get_platform_temperature_readings,
)


class LinuxTemperatureTests(unittest.TestCase):
    @patch("src.monitoring.platforms.linux_temperature.psutil.sensors_temperatures")
    def test_reads_all_sensors_in_stable_order(self, sensors_temperatures) -> None:
        sensors_temperatures.return_value = {
            "nvme": [SimpleNamespace(label="Composite", current=34.5)],
            "coretemp": [
                SimpleNamespace(label="Package id 0", current=46.0),
                SimpleNamespace(label="Core 0", current=43.5),
            ],
        }

        readings = get_temperature_readings()

        self.assertEqual(
            [(reading.sensor_name, reading.label) for reading in readings],
            [
                ("CPU", "Core 0"),
                ("CPU", "Package"),
                ("NVMe drive", "Composite"),
            ],
        )
        self.assertEqual(
            [reading.temperature_celsius for reading in readings],
            [43.5, 46.0, 34.5],
        )

    @patch("src.monitoring.platforms.linux_temperature.psutil.sensors_temperatures")
    def test_ignores_non_finite_sensor_values(self, sensors_temperatures) -> None:
        sensors_temperatures.return_value = {
            "test": [
                SimpleNamespace(label="valid", current=25.0),
                SimpleNamespace(label="unreported", current=0.0),
                SimpleNamespace(label="nan", current=math.nan),
                SimpleNamespace(label="infinite", current=math.inf),
            ]
        }

        readings = get_temperature_readings()

        self.assertEqual(len(readings), 1)
        self.assertEqual(readings[0].label, "valid")

    @patch("src.monitoring.platforms.linux_temperature.psutil.sensors_temperatures")
    def test_returns_empty_when_no_sensors_are_exposed(self, sensors_temperatures) -> None:
        sensors_temperatures.return_value = {}

        self.assertEqual(get_temperature_readings(), ())

    @patch("src.monitoring.temperature.sys.platform", "win32")
    def test_reports_unsupported_platform(self) -> None:
        with self.assertRaises(TemperatureMonitoringUnavailable):
            get_platform_temperature_readings()


if __name__ == "__main__":
    unittest.main()
