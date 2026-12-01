from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from config.settings import load_settings
from ui.app import EylanWindow


def main() -> int:
    settings = load_settings()
    app = QApplication(sys.argv)
    app.setApplicationName("Eylan")
    window = EylanWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
