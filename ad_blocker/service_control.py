"""The ONLY actions the Telegram bot is allowed to take: restart the
service via the OS's own service manager, and read (never write) the log
file. There is deliberately no generic command-execution path here.
"""

from __future__ import annotations

import platform
import subprocess
from pathlib import Path

WINDOWS_TASK_NAME = "LocalAdBlocker"
LINUX_SERVICE_NAME = "ad-blocker"


def restart_service(timeout: float = 20.0) -> str:
    system = platform.system()
    try:
        if system == "Windows":
            # Stopping a task that isn't running is a harmless no-op; only
            # the /Run result determines success.
            subprocess.run(
                ["schtasks", "/End", "/TN", WINDOWS_TASK_NAME],
                capture_output=True, timeout=timeout, text=True,
            )
            result = subprocess.run(
                ["schtasks", "/Run", "/TN", WINDOWS_TASK_NAME],
                capture_output=True, timeout=timeout, text=True,
            )
            if result.returncode != 0:
                return f"Restart failed: {(result.stderr or result.stdout).strip()}"
            return "Restart command sent (Windows Scheduled Task)."
        else:
            result = subprocess.run(
                ["sudo", "systemctl", "restart", LINUX_SERVICE_NAME],
                capture_output=True, timeout=timeout, text=True,
            )
            if result.returncode != 0:
                return f"Restart failed: {(result.stderr or result.stdout).strip()}"
            return "Restart command sent (systemd)."
    except Exception as exc:
        return f"Restart failed: {exc}"


def tail_log(log_path: str | Path, lines: int = 20, max_lines: int = 200) -> str:
    lines = max(1, min(lines, max_lines))
    path = Path(log_path)
    if not path.exists():
        return f"No log file found at {path}"
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as exc:
        return f"Failed to read log: {exc}"
    tail = content[-lines:]
    return "\n".join(tail) if tail else "(log is empty)"
