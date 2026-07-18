from types import SimpleNamespace

from ad_blocker import service_control


def test_tail_log_returns_last_n_lines(tmp_path):
    log_file = tmp_path / "test.log"
    log_file.write_text("\n".join(f"line{i}" for i in range(30)))

    result = service_control.tail_log(log_file, lines=5)

    assert result.splitlines() == [f"line{i}" for i in range(25, 30)]


def test_tail_log_caps_at_max_lines(tmp_path):
    log_file = tmp_path / "test.log"
    log_file.write_text("\n".join(f"line{i}" for i in range(500)))

    result = service_control.tail_log(log_file, lines=10_000, max_lines=50)

    assert len(result.splitlines()) == 50


def test_tail_log_missing_file(tmp_path):
    result = service_control.tail_log(tmp_path / "nope.log")
    assert "No log file found" in result


def test_tail_log_empty_file(tmp_path):
    log_file = tmp_path / "empty.log"
    log_file.write_text("")
    assert service_control.tail_log(log_file) == "(log is empty)"


def test_restart_service_windows(monkeypatch):
    monkeypatch.setattr(service_control.platform, "system", lambda: "Windows")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(service_control.subprocess, "run", fake_run)

    result = service_control.restart_service()

    assert "Restart command sent" in result
    assert calls[0][:3] == ["schtasks", "/End", "/TN"]
    assert calls[1][:3] == ["schtasks", "/Run", "/TN"]


def test_restart_service_windows_failure(monkeypatch):
    monkeypatch.setattr(service_control.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        service_control.subprocess, "run",
        lambda cmd, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="task not found"),
    )

    result = service_control.restart_service()

    assert "Restart failed" in result
    assert "task not found" in result


def test_restart_service_linux(monkeypatch):
    monkeypatch.setattr(service_control.platform, "system", lambda: "Linux")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(service_control.subprocess, "run", fake_run)

    result = service_control.restart_service()

    assert "Restart command sent" in result
    assert calls[0] == ["sudo", "systemctl", "restart", service_control.LINUX_SERVICE_NAME]


def test_restart_service_handles_exception(monkeypatch):
    monkeypatch.setattr(service_control.platform, "system", lambda: "Linux")

    def raise_error(cmd, **kwargs):
        raise FileNotFoundError("systemctl not found")

    monkeypatch.setattr(service_control.subprocess, "run", raise_error)

    result = service_control.restart_service()

    assert "Restart failed" in result
