"""acad_regen, acad_change_layer, acad_set_viewport_view: input checks and wire format. No AutoCAD needed."""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"ok": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_regen_sent(calls):
    server.acad_regen()
    assert calls[-1] == ("regen", None)


def test_change_layer_sent(calls):
    server.acad_change_layer(handle="B6E", layer="G-AI-NOTE-BAD")
    assert calls[-1] == ("change_layer", {"handle": "B6E", "layer": "G-AI-NOTE-BAD"})


def test_change_layer_refuses_bad_handle(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_change_layer(handle="not hex!", layer="0")


def test_set_viewport_view_sent(calls):
    server.acad_set_viewport_view(handle="358", view_center=[159.75, 14.25], scale=1)
    assert calls[-1] == ("set_viewport_view", {"handle": "358", "view_center": [159.75, 14.25], "scale": 1.0})


def test_set_viewport_view_refuses_bad_scale(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_set_viewport_view(handle="358", view_center=[1, 1], scale=0)


def test_new_commands_registered():
    assert {"acad_regen", "acad_change_layer", "acad_set_viewport_view", "acad_new_drawing"} <= server.registered_tool_names()
