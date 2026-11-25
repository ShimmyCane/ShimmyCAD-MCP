"""acad_add_mtext: multi-line text with a named style. No AutoCAD needed."""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"handle": "C00"}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_mtext_sends_style_and_size(calls):
    server.acad_add_mtext(point=[0.7, 16], text="V1.18\\PGuide", height=0.125, style="Annotative")
    method, params = calls[-1]
    assert method == "add_mtext"
    assert params["style"] == "Annotative" and params["height"] == 0.125 and params["width"] == 10.0


def test_mtext_refuses_empty_text(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_add_mtext(point=[0, 0], text="")


def test_mtext_height_bounds(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_add_mtext(point=[0, 0], text="x", height=0)


def test_mtext_registered():
    assert "acad_add_mtext" in server.registered_tool_names()
    assert server.TOOL_DOCS["acad_add_mtext"].strip()
