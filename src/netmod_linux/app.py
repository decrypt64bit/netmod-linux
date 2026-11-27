"""Application entry point."""
from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from .core import Controller
from .settings import Settings
from .ui.main_window import MainWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("NetMod Linux")
    app.setOrganizationName("netmod-linux")
    settings = Settings()
    controller = Controller(settings)
    controller.log("NetMod Linux ready")
    window = MainWindow(controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
