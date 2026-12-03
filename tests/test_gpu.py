"""Tests for optional Intel GPU telemetry parsing."""

import unittest
from unittest.mock import patch

from src.monitoring.gpu import GpuSample
from src.monitoring.platforms.linux_gpu import (
    IntelGpuTopMonitor,
    parse_intel_gpu_sample,
)


class IntelGpuTelemetryTests(unittest.TestCase):
    def test_extracts_peak_engine_usage_and_shared_memory(self) -> None:
        sample = parse_intel_gpu_sample(
            {
                "engines": {
                    "Render/3D": {"busy": 22.5},
                    "Video": {"busy": 47.0},
                },
                "clients": {
                    "1": {
                        "memory": {
                            "system": {"resident": "1024"},
                            "local": {"resident": "4096"},
                        }
                    },
                    "2": {"memory": {"system": {"resident": "2048"}}},
                },
            }
        )

        self.assertEqual(sample, GpuSample(47.0, 3072))

    def test_returns_none_when_usage_counters_are_missing(self) -> None:
        self.assertIsNone(parse_intel_gpu_sample({"engines": {}}))
        self.assertIsNone(parse_intel_gpu_sample({"frequency": {"actual": 300}}))

    def test_extracts_per_process_gpu_engine_usage(self) -> None:
        sample = parse_intel_gpu_sample(
            {
                "engines": {"Render/3D": {"busy": 25.0}},
                "clients": {
                    "first-client": {
                        "pid": "123",
                        "engine-classes": {
                            "Render/3D": {"busy": "12.5"},
                            "Video": {"busy": "8.0"},
                        },
                    },
                    "second-client": {
                        "pid": "123",
                        "engine-classes": {
                            "Render/3D": {"busy": "17.0"},
                        },
                    },
                    "invalid-pid": {
                        "pid": "unknown",
                        "engine-classes": {"Render/3D": {"busy": "99.0"}},
                    },
                },
            }
        )

        self.assertEqual(
            sample.process_usage_percent_by_pid,
            ((123, 17.0),),
        )

    @patch("src.monitoring.platforms.linux_gpu.get_intel_gpu_model", return_value="Test GPU")
    def test_consumes_incremental_json_samples(self, get_model) -> None:
        monitor = IntelGpuTopMonitor()
        received = []
        monitor.sample_updated.connect(received.append)
        monitor._buffer = (
            '[{"engines":{"Render/3D":{"busy":25}}},'
            '{"engines":{"Render/3D":{"busy":'
        )

        monitor._consume_samples()
        self.assertEqual(received, [GpuSample(25.0, None)])

        monitor._buffer += "50}}}]"
        monitor._consume_samples()
        self.assertEqual(received, [GpuSample(25.0, None), GpuSample(50.0, None)])

    @patch("src.monitoring.platforms.linux_gpu.get_intel_gpu_model", return_value="Test GPU")
    @patch("src.monitoring.platforms.linux_gpu.shutil.which", return_value=None)
    def test_reports_optional_tool_requirement(self, which, get_model) -> None:
        monitor = IntelGpuTopMonitor()
        statuses = []
        monitor.status_changed.connect(statuses.append)

        monitor.start()

        self.assertIn("intel-gpu-tools", statuses[0])


if __name__ == "__main__":
    unittest.main()
