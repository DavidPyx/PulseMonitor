"""Tests for Linux user-session autostart configuration."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.services.autostart import AutostartService


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux-only autostart")
class AutostartServiceTests(unittest.TestCase):
    def test_unsupported_platform_does_not_read_linux_config_paths(self) -> None:
        with (
            patch("src.services.autostart.sys.platform", "win32"),
            patch(
                "src.services.autostart.QStandardPaths.writableLocation",
                side_effect=AssertionError("Must not query Linux startup paths"),
            ),
        ):
            service = AutostartService()

            self.assertFalse(service.supported)
            self.assertFalse(service.is_enabled())

    def test_autostart_entry_can_be_enabled_and_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            autostart_directory = Path(directory) / "config" / "autostart"
            project_root = Path(directory) / "Pulse Monitor"
            service = AutostartService(
                autostart_directory,
                executable="/opt/Pulse Monitor/bin/python",
                project_root=project_root,
            )

            self.assertFalse(service.is_enabled())
            service.set_enabled(True)
            self.assertTrue(service.is_enabled())
            contents = service._entry_path.read_text(encoding="utf-8")
            self.assertIn(
                f'"PYTHONPATH={project_root}"',
                contents,
            )
            self.assertIn('"/opt/Pulse Monitor/bin/python" "-m" "src.main"', contents)
            self.assertFalse(list(autostart_directory.glob("*.tmp")))

            service.set_enabled(False)

            self.assertFalse(service.is_enabled())
            service.set_enabled(False)


if __name__ == "__main__":
    unittest.main()
