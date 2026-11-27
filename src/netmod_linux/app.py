"""Application entry point."""
from __future__ import annotations

import sys

from .ui.qt import QApplication

from .core import Controller
from .settings import Settings
from .ui.main_window import MainWindow


def main() -> int:
    if "--version" in sys.argv[1:]:
        from . import __version__

        print(f"NetMod Linux {__version__}")
        return 0
    if "--self-test" in sys.argv[1:]:
        app = QApplication.instance() or QApplication(sys.argv)
        from .core import Controller
        from .settings import Settings
        from .ui.main_window import MainWindow

        window = MainWindow(Controller(Settings()))
        window.show()
        app.processEvents()
        print("self-test OK")
        return 0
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
