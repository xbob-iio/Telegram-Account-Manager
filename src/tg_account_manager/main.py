from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from .config import APP_NAME, AppPaths
from .services.async_runtime import AsyncRuntime
from .storage.database import DatabaseManager, Repository
from .ui.main_window import MainWindow


def run() -> int:
    paths = AppPaths.default()
    paths.ensure()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    database = DatabaseManager(paths.database_path)
    database.ensure_schema()
    repository = Repository(database)

    runtime = AsyncRuntime()
    runtime.start()

    window = MainWindow(paths=paths, repository=repository, runtime=runtime)
    window.show()

    app.aboutToQuit.connect(runtime.shutdown)
    app.aboutToQuit.connect(database.close)
    return app.exec()
