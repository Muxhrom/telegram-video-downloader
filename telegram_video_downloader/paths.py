from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path


APP_NAME = "TelegramVideoDownloader"
LINUX_APP_ID = "telegram-video-downloader"


def _xdg_root(variable: str, default: Path) -> Path:
    value = os.environ.get(variable)
    if value:
        candidate = Path(value)
        if candidate.is_absolute():
            return candidate
    return default


def _linux_downloads(home: Path, config_root: Path) -> Path:
    # user-dirs.dirs is data, not shell code. Recognize only the quoted absolute
    # path or $HOME prefix; never evaluate commands or arbitrary variables.
    try:
        lines = (config_root / "user-dirs.dirs").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        lines = []
    for line in lines:
        match = re.fullmatch(r'\s*XDG_DOWNLOAD_DIR="([^"\n]*)"\s*', line)
        if match:
            raw = match.group(1)
            if raw.startswith("$HOME/"):
                raw = str(home / raw[6:])
            elif raw == "$HOME":
                raw = str(home)
            if "$" not in raw and Path(raw).is_absolute():
                return Path(raw)
    return home / "Downloads"


@dataclass(frozen=True)
class AppPaths:
    data_dir: Path
    config_file: Path
    database_file: Path
    session_file: Path
    log_file: Path
    default_download_dir: Path
    tools_dir: Path
    openlist_dir: Path
    upload_staging_dir: Path
    compression_staging_dir: Path

    @classmethod
    def discover(cls) -> "AppPaths":
        home = Path.home()
        if sys.platform.startswith("linux"):
            data_dir = _xdg_root("XDG_DATA_HOME", home / ".local" / "share") / LINUX_APP_ID
            config_root = _xdg_root("XDG_CONFIG_HOME", home / ".config")
            config_dir = config_root / LINUX_APP_ID
            state_dir = _xdg_root("XDG_STATE_HOME", home / ".local" / "state") / LINUX_APP_ID
            downloads = _linux_downloads(home, config_root) / "Telegram Video Downloader"
        else:
            local_app_data = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
            data_dir = config_dir = state_dir = local_app_data / APP_NAME
            downloads = home / "Downloads" / "Telegram Video Downloader"
        return cls(
            data_dir=data_dir,
            config_file=config_dir / "config.json",
            database_file=data_dir / "state.sqlite3",
            session_file=data_dir / "telegram.session",
            log_file=state_dir / "app.log",
            default_download_dir=downloads,
            tools_dir=data_dir / "tools",
            openlist_dir=data_dir / "tools" / "openlist",
            upload_staging_dir=data_dir / "upload_staging",
            compression_staging_dir=data_dir / "compression_staging",
        )

    def ensure(self) -> None:
        for directory in (self.data_dir, self.config_file.parent, self.log_file.parent):
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.default_download_dir.mkdir(parents=True, exist_ok=True)
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        self.openlist_dir.mkdir(parents=True, exist_ok=True)
        self.upload_staging_dir.mkdir(parents=True, exist_ok=True)
        self.compression_staging_dir.mkdir(parents=True, exist_ok=True)
