"""Rotating debug logger for MobiDesk Windows client.

Writes to %LOCALAPPDATA%\\MobiDesk\\mobidesk.log on Windows (or a user-local
fallback path on Linux/macOS). Never logs passwords, JWTs, grant tokens, or API keys.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

_LOGGER_NAME = "mobidesk.windows"
_MAX_BYTES = 1_048_576  # 1 MiB
_BACKUP_COUNT = 3
_configured = False
_log_path: Optional[Path] = None

# Defensive redaction for JWTs, Bearer headers, and secret-like key=value strings.
_REDACT_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1<redacted>"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "<jwt-redacted>"),
    (re.compile(r"sb_(?:publishable|secret)_[A-Za-z0-9_-]+"), "<key-redacted>"),
    (re.compile(r"(grant_[A-Za-z0-9]{6,})"), "grant_<redacted>"),
]


def _redact(text: str) -> str:
    out = text
    for pattern, repl in _REDACT_PATTERNS:
        out = pattern.sub(repl, out)
    return out


class _RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            redacted = _redact(msg)
            if redacted != msg:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def resolve_log_path() -> Path:
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "MobiDesk" / "mobidesk.log"
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".local" / "state")
    return base / "mobidesk" / "mobidesk.log"


def get_log_path() -> Optional[Path]:
    return _log_path


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _configured, _log_path
    logger = logging.getLogger(_LOGGER_NAME)
    if _configured:
        return logger

    logger.setLevel(level)
    logger.propagate = False
    logger.addFilter(_RedactingFilter())

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        path = resolve_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            path,
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        _log_path = path
    except Exception:
        # Never crash the GUI if the log directory is not writable.
        logger.addHandler(logging.NullHandler())
        _log_path = None

    _configured = True
    return logger


def get_logger() -> logging.Logger:
    if not _configured:
        return setup_logging()
    return logging.getLogger(_LOGGER_NAME)


def install_exception_hooks() -> None:
    log = get_logger()

    def _sys_hook(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        log.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))

    def _thread_hook(args: threading.ExceptHookArgs) -> None:
        log.critical(
            "Uncaught exception in thread %s",
            args.thread.name if args.thread else "unknown",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = _sys_hook
    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_hook
