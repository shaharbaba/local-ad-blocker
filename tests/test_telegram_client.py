import json

import pytest

from ad_blocker.telegram_client import TelegramConfig, load_config, notify, send_message


def test_load_config_missing_file(tmp_path):
    assert load_config(str(tmp_path / "does_not_exist.json")) is None


def test_load_config_valid_file(tmp_path):
    f = tmp_path / "telegram_config.json"
    f.write_text(json.dumps({"bot_token": "abc:123", "chat_id": 555}))
    config = load_config(str(f))
    assert config.bot_token == "abc:123"
    assert config.chat_id == "555"


def test_load_config_malformed_file(tmp_path):
    f = tmp_path / "telegram_config.json"
    f.write_text("not json")
    assert load_config(str(f)) is None


class _FakeResponse:
    def __init__(self, status=200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_send_message_success(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: _FakeResponse(200))
    config = TelegramConfig(bot_token="abc", chat_id="1")
    assert send_message(config, "hello") is True


def test_send_message_failure_does_not_raise(monkeypatch):
    def raise_error(req, timeout=None):
        raise OSError("network down")

    monkeypatch.setattr("urllib.request.urlopen", raise_error)
    config = TelegramConfig(bot_token="abc", chat_id="1")
    assert send_message(config, "hello") is False


def test_notify_no_config_is_noop(tmp_path):
    assert notify("hi", config_path=str(tmp_path / "missing.json")) is False


def test_notify_cooldown(tmp_path, monkeypatch):
    config_file = tmp_path / "telegram_config.json"
    config_file.write_text(json.dumps({"bot_token": "abc", "chat_id": "1"}))
    state_file = tmp_path / "state.json"

    calls = []
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: (calls.append(1), _FakeResponse(200))[1])

    sent_first = notify("first", config_path=str(config_file), cooldown_seconds=300, state_path=str(state_file))
    sent_second = notify("second", config_path=str(config_file), cooldown_seconds=300, state_path=str(state_file))

    assert sent_first is True
    assert sent_second is False
    assert len(calls) == 1


def test_notify_zero_cooldown_always_sends(tmp_path, monkeypatch):
    config_file = tmp_path / "telegram_config.json"
    config_file.write_text(json.dumps({"bot_token": "abc", "chat_id": "1"}))
    state_file = tmp_path / "state.json"

    calls = []
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: (calls.append(1), _FakeResponse(200))[1])

    notify("first", config_path=str(config_file), cooldown_seconds=0, state_path=str(state_file))
    notify("second", config_path=str(config_file), cooldown_seconds=0, state_path=str(state_file))

    assert len(calls) == 2
