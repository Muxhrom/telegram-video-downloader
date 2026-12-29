from __future__ import annotations

import logging
import sys

import keyring

SERVICE_NAME = "TelegramVideoDownloader"
API_HASH_USER = "telegram_api_hash"
OPENLIST_PASSWORD_USER = "openlist_admin_password"
LOGGER = logging.getLogger(__name__)
LINUX_KEYRING_NOTICE = (
    "未发现可用的 Linux 安全凭据服务或钱包未解锁。请启动/解锁 KDE Wallet "
    "或其他 Secret Service 钱包后重新登录；不会把密码写入明文文件。"
)
_last_error = ""


class CredentialUnavailable(RuntimeError):
    pass


def _backend():
    if not sys.platform.startswith("linux"):
        # Preserve Windows' existing credential-manager behavior and service ID.
        return keyring
    allowed = {"keyring.backends.SecretService", "keyring.backends.kwallet"}
    selected = keyring.get_keyring()
    if type(selected).__module__ in allowed:
        return selected
    # ChainerBackend can include insecure/fail backends; choose a known secure backend explicitly.
    candidates = [
        backend for backend in keyring.backend.get_all_keyring()
        if type(backend).__module__ in allowed
    ]
    if candidates:
        return max(candidates, key=lambda item: item.priority)
    raise CredentialUnavailable(LINUX_KEYRING_NOTICE)


def credential_error() -> str:
    return _last_error


def _load(username: str) -> str | None:
    global _last_error
    try:
        result = _backend().get_password(SERVICE_NAME, username)
        _last_error = ""
        return result
    except Exception:
        if not sys.platform.startswith("linux"):
            raise
        # Do not leak backend exception messages, account details, or secrets.
        _last_error = LINUX_KEYRING_NOTICE
        LOGGER.info("Linux secure credential backend unavailable or locked.")
        return None


def _save(username: str, value: str) -> None:
    global _last_error
    try:
        _backend().set_password(SERVICE_NAME, username, value)
        _last_error = ""
    except Exception as exc:
        if not sys.platform.startswith("linux"):
            raise
        _last_error = LINUX_KEYRING_NOTICE
        raise CredentialUnavailable(_last_error) from None


def save_api_hash(value: str) -> None:
    _save(API_HASH_USER, value)


def load_api_hash() -> str | None:
    return _load(API_HASH_USER)


def delete_api_hash() -> None:
    global _last_error
    try:
        _backend().delete_password(SERVICE_NAME, API_HASH_USER)
        _last_error = ""
    except keyring.errors.PasswordDeleteError:
        pass
    except Exception:
        if not sys.platform.startswith("linux"):
            raise
        _last_error = LINUX_KEYRING_NOTICE


def save_openlist_password(value: str) -> None:
    _save(OPENLIST_PASSWORD_USER, value)


def load_openlist_password() -> str | None:
    return _load(OPENLIST_PASSWORD_USER)
