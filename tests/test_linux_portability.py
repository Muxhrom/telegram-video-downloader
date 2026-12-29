import asyncio
import hashlib
import io
import os
import socket
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import httpx
import pytest

from telegram_video_downloader import credentials, openlist_manager
from telegram_video_downloader.config import AppConfig
from telegram_video_downloader.openlist_manager import OpenListManager, _linux_archive_binary, _owned_listening_socket
from telegram_video_downloader.paths import AppPaths


pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux only")


def isolated_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return AppPaths.discover()


def test_xdg_paths_and_unsafe_user_dirs_ignored(tmp_path, monkeypatch):
    paths = isolated_paths(tmp_path, monkeypatch)
    paths.config_file.parent.parent.mkdir()
    (paths.config_file.parent.parent / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/下载"\n')
    paths = AppPaths.discover()
    assert paths.config_file == tmp_path / "cfg/telegram-video-downloader/config.json"
    assert paths.log_file == tmp_path / "state/telegram-video-downloader/app.log"
    assert paths.data_dir == tmp_path / "data/telegram-video-downloader"
    assert paths.default_download_dir == tmp_path / "下载/Telegram Video Downloader"
    paths.ensure()
    assert paths.config_file.parent.is_dir() and paths.log_file.parent.is_dir()
    assert paths.data_dir.stat().st_mode & 0o077 == 0
    (paths.config_file.parent.parent / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$(touch bad)"\n')
    assert AppPaths.discover().default_download_dir == tmp_path / "Downloads/Telegram Video Downloader"


def test_linux_no_plaintext_when_secure_backend_unavailable(monkeypatch):
    def unavailable():
        raise credentials.CredentialUnavailable("test")
    monkeypatch.setattr(credentials, "_backend", unavailable)
    assert credentials.load_api_hash() is None
    assert "明文" in credentials.credential_error()
    with pytest.raises(credentials.CredentialUnavailable):
        credentials.save_api_hash("synthetic-not-a-real-key")


def archive_bytes(entries):
    target=io.BytesIO()
    with tarfile.open(fileobj=target,mode="w:gz") as bundle:
        for name, data, typ in entries:
            entry=tarfile.TarInfo(name)
            entry.type=typ
            entry.size=len(data)
            if typ==tarfile.SYMTYPE:
                entry.linkname="/tmp/unrelated"
            bundle.addfile(entry, io.BytesIO(data))
    return target.getvalue()


def fake_elf():
    binary=bytearray(80)
    binary[:6]=b"\x7fELF\x02\x01"
    binary[18:20]=(62).to_bytes(2,"little")
    return bytes(binary)


def test_linux_openlist_archive_verified_and_install(tmp_path, monkeypatch):
    p = isolated_paths(tmp_path, monkeypatch)
    p.ensure()
    manager = OpenListManager(p, AppConfig())
    payload = archive_bytes([("openlist",fake_elf(),tarfile.REGTYPE)])
    monkeypatch.setattr(openlist_manager,"LINUX_OPENLIST_SHA256",hashlib.sha256(payload).hexdigest())
    def fake_get(url):
        assert url == openlist_manager.LINUX_OPENLIST_URL
        return httpx.Response(200,content=payload)
    monkeypatch.setattr(manager,"_get",fake_get)
    executable=manager.install()
    assert executable.read_bytes()==fake_elf()
    assert executable.name=="openlist" and os.access(executable,os.X_OK)


@pytest.mark.parametrize("bad", [
    [("../openlist",b"bad",tarfile.REGTYPE)],
    [("openlist",b"bad",tarfile.REGTYPE)],
    [("openlist",b"",tarfile.SYMTYPE)],
])
def test_linux_openlist_archive_rejects_unsafe_members(bad):
    with pytest.raises(RuntimeError):
        _linux_archive_binary(archive_bytes(bad))


def test_linux_openlist_guards_existing_port_and_owned_process(tmp_path, monkeypatch):
    paths=isolated_paths(tmp_path,monkeypatch)
    paths.ensure()
    manager=OpenListManager(paths,AppConfig())
    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0))
        listener.listen()
        foreign_port=listener.getsockname()[1]
        monkeypatch.setattr(openlist_manager,"LINUX_PORTS",range(foreign_port,foreign_port+2))
        manager.config.openlist_port=foreign_port
        assert not manager.running()
        assert manager.choose_port()!=foreign_port
        with pytest.raises(RuntimeError):
            asyncio.run(manager.guard_request(httpx.Request("GET",f"http://127.0.0.1:{foreign_port}/dav")))
        manager.stop()
        assert listener.getsockname()[1] == foreign_port
    # Own independent synthetic process; no OpenList/Telegram accounts, no service changes.
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port=free.getsockname()[1]
    child=subprocess.Popen([sys.executable,"-c",
        "import socket,sys,time; s=socket.socket(); s.bind(('127.0.0.1',int(sys.argv[1]))); s.listen(); time.sleep(30)",
        str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    manager.process=child
    manager._owned_port=port
    manager.config.openlist_port=port
    try:
        for _ in range(40):
            if manager.running():
                break
            time.sleep(.05)
        assert manager.running()
        assert _owned_listening_socket(child.pid,port)
        asyncio.run(manager.guard_request(httpx.Request("GET",manager.webdav_url)))
        with pytest.raises(RuntimeError):
            asyncio.run(manager.guard_request(httpx.Request("GET","https://example.invalid/dav")))
        manager.stop()
        assert child.poll() is not None and not manager.running()
        with pytest.raises(RuntimeError):
            asyncio.run(manager.guard_request(httpx.Request("GET",manager.webdav_url)))
    finally:
        if child.poll() is None: child.terminate(); child.wait(timeout=5)
