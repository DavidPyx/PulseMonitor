"""Tests for platform-specific processor model parsing."""

import unittest

from src.monitoring.platforms.linux import _model_from_cpuinfo


class CpuModelTests(unittest.TestCase):
    def test_reads_model_name_from_linux_cpuinfo(self) -> None:
        cpuinfo = (
            "processor : 0\n"
            "model : 142\n"
            "model name : Example Processor 9000\n"
            "model name : Example Processor 9000\n"
        )

        self.assertEqual(
            _model_from_cpuinfo(cpuinfo),
            "Example Processor 9000",
        )

    def test_uses_hardware_description_when_model_name_is_absent(self) -> None:
        self.assertEqual(
            _model_from_cpuinfo("Hardware : Example ARM system\n"),
            "Example ARM system",
        )

    def test_returns_none_when_model_information_is_missing(self) -> None:
        self.assertIsNone(_model_from_cpuinfo("processor : 0\nmodel : 142\n"))


if __name__ == "__main__":
    unittest.main()
