"""Tests the bridge client against a fake plugin on localhost, and the tool-level checks.

No AutoCAD needed. The fake server speaks the same JSON-lines protocol as ShimmyBridge.cs.
"""

import json
import socket
import threading
from pathlib import Path

import pytest

from shimmy_acad import server
from shimmy_acad.bridge_client import BridgeClient, BridgeError, BridgeUnavailable


class FakePlugin:
    """Single-request-at-a-time fake of the ShimmyBridge listener."""

    def __init__(self, token="secret-token", handler=None):
        self.token = token
        self.handler = handler or (lambda method, params: {"echo": method, "params": params})
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                data = b""
                while not data.endswith(b"\n"):
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                req = json.loads(data.decode("utf-8"))
                if req.get("token") != self.token:
                    resp = {"id": req.get("id"), "ok": False,
                            "error": {"code": "bad_token", "message": "Token missing or wrong."}}
                else:
                    try:
                        result = self.handler(req["method"], req.get("params", {}))
                        resp = {"id": req.get("id"), "ok": True, "result": result}
                    except Exception as exc:  # noqa: BLE001 - test double
                        resp = {"id": req.get("id"), "ok": False,
                                "error": {"code": "no_document", "message": str(exc)}}
                conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

    def close(self):
        self.sock.close()


def write_info(path: Path, port: int, token: str, protocol: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"protocol": protocol, "port": port, "token": token}), encoding="utf-8")
    return path


@pytest.fixture()
def plugin():
    fake = FakePlugin()
    yield fake
    fake.close()


def test_missing_info_file_says_how_to_start(tmp_path):
    client = BridgeClient(info_path=tmp_path / "nope.json")
    with pytest.raises(BridgeUnavailable) as exc:
        client.call("ping")
    assert "SHIMMYSTART" in str(exc.value)


def test_round_trip_ok(tmp_path, plugin):
    info = write_info(tmp_path / "bridge.json", plugin.port, plugin.token)
    result = BridgeClient(info_path=info).call("ping", {"a": 1})
    assert result == {"echo": "ping", "params": {"a": 1}}


def test_wrong_token_is_rejected(tmp_path, plugin):
    info = write_info(tmp_path / "bridge.json", plugin.port, "wrong")
    with pytest.raises(BridgeError) as exc:
        BridgeClient(info_path=info).call("ping")
    assert exc.value.code == "bad_token"


def test_protocol_mismatch_is_clear(tmp_path, plugin):
    info = write_info(tmp_path / "bridge.json", plugin.port, plugin.token, protocol=99)
    with pytest.raises(BridgeUnavailable) as exc:
        BridgeClient(info_path=info).call("ping")
    assert "protocol" in str(exc.value).lower()


def test_connection_refused_is_unavailable(tmp_path):
    # Bind and close to get a port that nothing listens on.
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    info = write_info(tmp_path / "bridge.json", port, "t")
    with pytest.raises(BridgeUnavailable):
        BridgeClient(info_path=info).call("ping")


def test_invalid_info_file(tmp_path):
    bad = tmp_path / "bridge.json"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(BridgeUnavailable):
        BridgeClient(info_path=bad).call("ping")


def test_error_from_plugin_is_surfaced_as_tool_error(tmp_path, monkeypatch):
    def handler(method, params):
        raise RuntimeError("No drawing is open in AutoCAD.")

    fake = FakePlugin(handler=handler)
    try:
        info = write_info(tmp_path / "bridge.json", fake.port, fake.token)
        monkeypatch.setattr(server, "_bridge", BridgeClient(info_path=info))
        with pytest.raises(RuntimeError) as exc:
            server.acad_status()
        assert "no_document" in str(exc.value)
    finally:
        fake.close()


def test_add_polyline_sends_array_vertices(tmp_path, monkeypatch):
    seen = {}

    def handler(method, params):
        seen["method"] = method
        seen["params"] = params
        return {"handle": "1A"}

    fake = FakePlugin(handler=handler)
    try:
        info = write_info(tmp_path / "bridge.json", fake.port, fake.token)
        monkeypatch.setattr(server, "_bridge", BridgeClient(info_path=info))
        server.acad_add_polyline([[0, 0], [10, 0, 0.5], [10, 10]], closed=True, layer="NOTES")
    finally:
        fake.close()
    assert seen["method"] == "add_polyline"
    assert seen["params"]["vertices"] == [[0.0, 0.0], [10.0, 0.0, 0.5], [10.0, 10.0]]
    assert seen["params"]["closed"] is True
    assert seen["params"]["layer"] == "NOTES"


def test_bad_input_fails_before_bridge(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("bridge should not be called for invalid input")

    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(ValueError):
        server.acad_create_layer("bad<name>")
    with pytest.raises(ValueError):
        server.acad_add_line([0], [1, 1])
    with pytest.raises(ValueError):
        server.acad_list_entities(entity_type="wall")


def test_close_without_save_needs_confirm(monkeypatch):
    monkeypatch.setattr(server._bridge, "call", lambda *a, **k: {"closed": "x"})
    with pytest.raises(RuntimeError) as exc:
        server.acad_close(save=False, confirm=False)
    assert "confirm" in str(exc.value)
    assert server.acad_close(save=False, confirm=True) == {"closed": "x"}


def test_open_outside_folder_needs_confirmation(monkeypatch, tmp_path):
    monkeypatch.setattr(server._bridge, "call", lambda *a, **k: {"name": "x"})
    outside = tmp_path / "outside.dwg"
    outside.write_bytes(b"")
    with pytest.raises(ValueError) as exc:
        server.acad_open(str(outside))
    assert "confirm_outside_root" in str(exc.value)


def test_tools_are_registered():
    names = server.registered_tool_names()
    expected = {
        "acad_ping", "acad_status", "acad_open", "acad_save", "acad_save_as", "acad_close",
        "acad_create_layer", "acad_set_layer", "acad_list_layers", "acad_add_line",
        "acad_add_polyline", "acad_list_entities", "acad_count_entities", "acad_get_extents",
    }
    assert expected <= names
