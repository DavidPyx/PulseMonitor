"""Linux per-user desktop autostart integration."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths


class AutostartService:
    """Manage a PulseMonitor XDG autostart entry for the current user."""

    def __init__(
        self,
        autostart_directory: Path | None = None,
        *,
        executable: str | None = None,
        project_root: Path | None = None,
    ) -> None:
        if autostart_directory is None:
            if self.supported:
                config_directory = QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.GenericConfigLocation
                )
                if not config_directory:
                    raise OSError(
                        "Unable to locate the user configuration directory"
                    )
                autostart_directory = Path(config_directory) / "autostart"
            else:
                autostart_directory = Path()
        self._entry_path = autostart_directory / "PulseMonitor.desktop"
        self._executable = executable or sys.executable
        self._project_root = project_root or Path(__file__).resolve().parents[2]

    @property
    def supported(self) -> bool:
        return sys.platform.startswith("linux")

    def is_enabled(self) -> bool:
        return self.supported and self._entry_path.is_file()

    def set_enabled(self, enabled: bool) -> None:
        if not self.supported:
            raise OSError("Automatic startup is currently supported on Linux only")
        if not enabled:
            self._entry_path.unlink(missing_ok=True)
            return

        self._entry_path.parent.mkdir(parents=True, exist_ok=True)
        if getattr(sys, "frozen", False):
            command = (self._executable,)
        else:
            command = (
                "/usr/bin/env",
                f"PYTHONPATH={self._project_root}",
                self._executable,
                "-m",
                "src.main",
            )
        exec_line = " ".join(_desktop_entry_quote(part) for part in command)
        contents = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=PulseMonitor\n"
            "Comment=Monitor system resources\n"
            f"Exec={exec_line}\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        temporary_path = self._entry_path.with_suffix(
            f".desktop.{os.getpid()}.tmp"
        )
        try:
            temporary_path.write_text(contents, encoding="utf-8")
            temporary_path.replace(self._entry_path)
        except OSError:
            temporary_path.unlink(missing_ok=True)
            raise


def _desktop_entry_quote(argument: str) -> str:
    escaped = (
        argument.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("`", "\\`")
        .replace("$", "\\$")
    )
    return f'"{escaped}"'
