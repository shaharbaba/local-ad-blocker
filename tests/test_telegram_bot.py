import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import telegram_bot  # noqa: E402  (path manipulation must come first)


def test_is_authorized_matches_string():
    assert telegram_bot.is_authorized("12345", "12345")


def test_is_authorized_matches_across_types():
    assert telegram_bot.is_authorized(12345, "12345")


def test_is_authorized_rejects_other_chat():
    assert not telegram_bot.is_authorized("999", "12345")


def test_handle_command_help():
    reply = telegram_bot.handle_command("/help", "127.0.0.1", 5353, Path("nonexistent.log"))
    assert "status" in reply and "restart" in reply and "logs" in reply


def test_handle_command_empty_defaults_to_help():
    reply = telegram_bot.handle_command("", "127.0.0.1", 5353, Path("nonexistent.log"))
    assert reply == telegram_bot.HELP_TEXT


def test_handle_command_unknown():
    reply = telegram_bot.handle_command("/frobnicate", "127.0.0.1", 5353, Path("nonexistent.log"))
    assert "Unknown command" in reply
    assert "/frobnicate" in reply


def test_handle_command_logs(tmp_path):
    log_file = tmp_path / "test.log"
    log_file.write_text("\n".join(f"line{i}" for i in range(30)))

    reply = telegram_bot.handle_command("/logs 5", "127.0.0.1", 5353, log_file)

    assert reply.splitlines() == [f"line{i}" for i in range(25, 30)]


def test_handle_command_logs_ignores_bad_arg(tmp_path):
    log_file = tmp_path / "test.log"
    log_file.write_text("only line")

    reply = telegram_bot.handle_command("/logs notanumber", "127.0.0.1", 5353, log_file)

    assert reply == "only line"


def test_handle_command_status(monkeypatch):
    monkeypatch.setattr(telegram_bot, "check", lambda host, port: (True, ["OK thing", "STATUS: RUNNING"]))

    reply = telegram_bot.handle_command("/status", "127.0.0.1", 5353, Path("nonexistent.log"))

    assert "STATUS: RUNNING" in reply


def test_handle_command_restart(monkeypatch):
    monkeypatch.setattr(telegram_bot, "restart_service", lambda: "Restart command sent (mock).")

    reply = telegram_bot.handle_command("/restart", "127.0.0.1", 5353, Path("nonexistent.log"))

    assert reply == "Restart command sent (mock)."


def test_handle_command_is_case_insensitive_and_ignores_leading_slash():
    reply_with_slash = telegram_bot.handle_command("/HELP", "127.0.0.1", 5353, Path("x"))
    reply_without_slash = telegram_bot.handle_command("HELP", "127.0.0.1", 5353, Path("x"))
    assert reply_with_slash == reply_without_slash == telegram_bot.HELP_TEXT
