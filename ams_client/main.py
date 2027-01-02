"""Standalone entrypoint for launching the USD AMS Client."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import AMSMainWindow


def main(argv: list[str] | None = None, host=None) -> int:
    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication(argv if argv is not None else sys.argv)

    window = AMSMainWindow(host=host)
    window.show()

    if owns_app:
        return app.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
