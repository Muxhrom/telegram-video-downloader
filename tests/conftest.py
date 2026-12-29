import pytest

from telegram_video_downloader import credentials


@pytest.fixture(autouse=True)
def isolated_test_credentials(monkeypatch):
    class MemoryKeyring:
        def __init__(self):
            self.values = {}

        def get_password(self, service, username):
            return self.values.get((service, username))

        def set_password(self, service, username, password):
            self.values[(service, username)] = password

        def delete_password(self, service, username):
            self.values.pop((service, username), None)

    backend = MemoryKeyring()
    monkeypatch.setattr(credentials, "_backend", lambda: backend)
