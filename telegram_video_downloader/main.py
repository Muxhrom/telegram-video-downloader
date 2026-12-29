from __future__ import annotations

import logging
import json
import os
import tempfile
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import __version__
from .config import AppConfig
from .paths import AppPaths
from .ui import MainWindow


from .theme import APP_STYLE


def configure_logging(paths: AppPaths) -> None:
    logging.basicConfig(
        filename=paths.log_file,
        level=logging.INFO,
        encoding="utf-8",
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _application(arguments: list[str]) -> QApplication:
    app = QApplication(arguments)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)
    app.setApplicationName("Telegram 视频下载器")
    app.setOrganizationName("Local")
    app.setQuitOnLastWindowClosed(False)
    resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    icon_path = resource_root / "assets" / "app-icon.png"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    return app


def self_test() -> int:
    """Exercise the real GUI entry using only volatile mock credentials and empty local data."""
    from PySide6.QtTest import QTest
    from . import credentials

    class EmptyKeyring:
        @staticmethod
        def get_password(_service, _user):
            return None
        @staticmethod
        def set_password(_service, _user, _value):
            raise AssertionError("Self-test may not store credentials")
        @staticmethod
        def delete_password(_service, _user):
            raise AssertionError("Self-test may not delete credentials")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    credentials._backend = lambda: EmptyKeyring()
    with tempfile.TemporaryDirectory(prefix="telegram-downloader-self-test-") as temp:
        root = Path(temp)
        data = root / "data"
        paths = AppPaths(
            data_dir=data, config_file=data / "config.json", database_file=data / "state.sqlite3",
            session_file=data / "telegram.session", log_file=data / "app.log",
            default_download_dir=root / "downloads", tools_dir=data / "tools",
            openlist_dir=data / "tools" / "openlist", upload_staging_dir=data / "upload_staging",
            compression_staging_dir=data / "compression_staging",
        )
        paths.ensure()
        app = _application([sys.argv[0]])
        window = MainWindow(paths, AppConfig())
        window.show()
        try:
            QTest.qWait(700)
            assert window.worker.isRunning() and window.upload_worker.isRunning() and window.compression_worker.is_running()
            assert window.windowTitle() == "Telegram 视频下载器"
            assert not window.upload_worker.openlist.running()
            assert not paths.session_file.exists()
            window.set_chats([{"chat_id": -1001, "title": "Synthetic", "kind": "频道"}], from_cache=True)
            assert window.chat_list.count() == 1
            for page in range(6):
                window.nav_group.button(page).click()
                assert window.pages.currentIndex() == page
            app.processEvents()
            assert not window.grab().isNull()
            platform = app.platformName()
            icon_loaded = not app.windowIcon().isNull()
        finally:
            window.quit_application()
            window.hide()
        assert not window.worker.isRunning() and not window.upload_worker.isRunning() and not window.compression_worker.is_running()
        print(json.dumps({"ok": True, "version": __version__, "qt_platform": platform,
                          "icon_loaded": icon_loaded, "pages": 6, "workers_stopped": True}, ensure_ascii=False))
    return 0


def main() -> int:
    if "--version" in sys.argv:
        print(__version__)
        return 0
    if "--self-test" in sys.argv:
        return self_test()
    paths = AppPaths.discover()
    paths.ensure()
    configure_logging(paths)
    app = _application(sys.argv)
    config = AppConfig.load(paths.config_file)
    window = MainWindow(paths, config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
