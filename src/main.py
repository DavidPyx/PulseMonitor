"""Application entry point for PulseMonitor."""

import sys

from PySide6.QtWidgets import QApplication

from src import __version__
from src.services.settings import SettingsService
from src.ui.dashboard import Dashboard


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PulseMonitor")
    app.setApplicationVersion(__version__)

    settings = SettingsService()
    dashboard = Dashboard(settings)
    if settings.start_minimized():
        dashboard.showMinimized()
    else:
        dashboard.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
