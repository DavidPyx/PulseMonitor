"""Application entry point for PulseMonitor."""

import sys

from PySide6.QtWidgets import QApplication

from src import __version__
from src.ui.dashboard import Dashboard


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PulseMonitor")
    app.setApplicationVersion(__version__)

    dashboard = Dashboard()
    dashboard.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
