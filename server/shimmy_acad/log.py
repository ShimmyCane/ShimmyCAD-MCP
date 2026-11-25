"""Server-side logging: one file, module name on every line, verbose by default.

Log file: %LOCALAPPDATA%\\ShimmyACAD2027\\logs\\server.log (rotates at 5 MB, keeps 3).
Level: SHIMMY_LOG_LEVEL=DEBUG (default) | INFO | WARNING | ERROR.
Warnings and errors also go to stderr. Stdout is never used, because MCP speaks over stdout.
"""

from __future__ import annotations

import logging
import os
import platform
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT_LOGGER = "shimmy_acad"
_FORMAT = "%(asctime)s %(levelname)-5s [%(name)s] %(message)s"
_configured = False


def log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "ShimmyACAD2027" / "logs"


def log_path() -> Path:
    return log_dir() / "server.log"


def setup_logging() -> Path:
    """Configure once per process. Safe to call repeatedly. Never raises."""
    global _configured
    path = log_path()
    if _configured:
        return path

    level_name = os.environ.get("SHIMMY_LOG_LEVEL", "DEBUG").upper()
    level = getattr(logging, level_name, logging.DEBUG)
    root = logging.getLogger(ROOT_LOGGER)
    root.setLevel(level)
    root.propagate = False

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(path, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(_FORMAT))
        root.addHandler(file_handler)
    except OSError as exc:
        sys.stderr.write(f"shimmy_acad: cannot write log file {path}: {exc}\n")

    console = logging.StreamHandler(sys.stderr)
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(console)

    _configured = True
    startup = logging.getLogger(f"{ROOT_LOGGER}.startup")
    startup.info("log file %s, level %s", path, level_name)
    startup.info("python %s on %s", platform.python_version(), platform.platform())
    startup.info("module files: %s", ", ".join(
        f"{name}={Path(__file__).parent / name}.py" for name in ("server", "bridge_client", "policy", "sheet", "log")
    ))
    return path
