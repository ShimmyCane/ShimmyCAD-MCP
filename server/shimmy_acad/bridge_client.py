"""Talks to the ShimmyBridge plugin inside AutoCAD over 127.0.0.1.

The plugin writes its port and token to bridge.json when the user runs SHIMMYSTART.
The token is read from that file for each call and is never logged or returned to Claude.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import time
import uuid
from pathlib import Path
from typing import Any

log = logging.getLogger("shimmy_acad.bridge_client")

PROTOCOL_VERSION = 1
DEFAULT_TIMEOUT_S = 90.0
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class BridgeUnavailable(RuntimeError):
    """AutoCAD or the plugin is not running, or the connection file is missing."""


class BridgeError(RuntimeError):
    """AutoCAD returned an error for this request. module and step say where in the plugin it failed."""

    def __init__(self, code: str, message: str, module: str | None = None, step: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.module = module or "unknown"
        self.step = step or "unknown"

    def where(self) -> str:
        return f"{self.module}/{self.step}"


def default_info_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "ShimmyACAD2027" / "bridge.json"


class BridgeClient:
    def __init__(self, info_path: Path | None = None, timeout: float = DEFAULT_TIMEOUT_S) -> None:
        self._info_path = info_path or default_info_path()
        self._timeout = timeout

    def _load_info(self) -> tuple[int, str]:
        if not self._info_path.is_file():
            raise BridgeUnavailable(
                "AutoCAD bridge is not running. Open AutoCAD 2027, load ShimmyBridge.dll with NETLOAD, "
                "then type SHIMMYSTART."
            )
        try:
            info = json.loads(self._info_path.read_text(encoding="utf-8"))
            port = int(info["port"])
            token = str(info["token"])
            protocol = int(info.get("protocol", 0))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise BridgeUnavailable("bridge.json is unreadable. Type SHIMMYSTART in AutoCAD again.") from exc
        if protocol != PROTOCOL_VERSION:
            raise BridgeUnavailable(
                f"Plugin protocol {protocol} does not match server protocol {PROTOCOL_VERSION}. "
                "Rebuild and reload the plugin."
            )
        if not 1 <= port <= 65535:
            raise BridgeUnavailable("bridge.json has an invalid port.")
        return port, token

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        started = time.perf_counter()
        log.debug("call %s params=%s", method, _short(params))
        try:
            result = self._call(method, params)
        except (BridgeUnavailable, BridgeError) as exc:
            log.warning("call %s failed after %.0f ms: %s", method, (time.perf_counter() - started) * 1000, exc)
            raise
        log.debug("call %s ok in %.0f ms", method, (time.perf_counter() - started) * 1000)
        return result

    def _call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        port, token = self._load_info()
        log.debug("connecting to 127.0.0.1:%d (connection file %s)", port, self._info_path)
        request = {
            "id": uuid.uuid4().hex,
            "token": token,
            "method": method,
            "params": params or {},
        }
        payload = (json.dumps(request) + "\n").encode("utf-8")

        try:
            with socket.create_connection(("127.0.0.1", port), timeout=self._timeout) as sock:
                sock.sendall(payload)
                line = _read_line(sock)
        except ConnectionRefusedError as exc:
            raise BridgeUnavailable(
                "AutoCAD bridge is not listening. AutoCAD may have closed, or SHIMMYSTART was not run."
            ) from exc
        except socket.timeout as exc:
            raise BridgeError("timeout", "AutoCAD did not respond in time. Check for an open dialog.") from exc
        except OSError as exc:
            raise BridgeUnavailable(f"Could not reach AutoCAD bridge: {exc.__class__.__name__}.") from exc

        try:
            response = json.loads(line)
        except ValueError as exc:
            raise BridgeError("bad_response", "AutoCAD sent a response that is not JSON.") from exc

        if response.get("ok"):
            result = response.get("result")
            return result if isinstance(result, dict) else {}
        error = response.get("error") or {}
        err = BridgeError(
            str(error.get("code", "error")),
            str(error.get("message", "Unknown error.")),
            module=error.get("module"),
            step=error.get("step"),
        )
        log.warning("bridge error for %s: [%s] at %s: %s", method, err.code, err.where(), err.message)
        raise err


def _short(params: dict[str, Any] | None, limit: int = 240) -> str:
    """Parameters for logs. The token never reaches this function."""
    text = json.dumps(params or {}, default=str)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _read_line(sock: socket.socket) -> str:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_RESPONSE_BYTES:
            raise BridgeError("bad_response", "AutoCAD response is too large.")
        chunks.append(chunk)
        if b"\n" in chunk:
            break
    data = b"".join(chunks)
    newline = data.find(b"\n")
    if newline >= 0:
        data = data[:newline]
    return data.decode("utf-8", errors="replace")
