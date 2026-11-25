"""acad_change_text: find and replace in existing text. No AutoCAD needed: input checks and wire format only."""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"changed": 0, "layouts": {}}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_change_text_sends_find_and_replace(calls):
    server.acad_change_text(find="OF X", replace="OF 5")
    assert calls[-1] == ("change_text", {"find": "OF X", "replace": "OF 5", "match_case": True})


def test_change_text_replace_defaults_to_delete(calls):
    server.acad_change_text(find="DRAFT ")
    assert calls[-1][1]["replace"] == ""


def test_change_text_layout_is_checked_and_sent(calls):
    server.acad_change_text(find="OF X", replace="OF 5", layout="MCP_GUIDE_1")
    assert calls[-1][1]["layout"] == "MCP_GUIDE_1"


def test_change_text_match_case_off(calls):
    server.acad_change_text(find="of x", replace="OF 5", match_case=False)
    assert calls[-1][1]["match_case"] is False


def test_change_text_empty_find_refused(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_change_text(find="", replace="x")


def test_change_text_long_find_refused(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_change_text(find="x" * 256, replace="y")


def test_change_text_bad_layout_refused(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_change_text(find="OF X", replace="OF 5", layout="bad:name")


def test_change_text_registered():
    assert "acad_change_text" in server.registered_tool_names()
    assert server.TOOL_DOCS["acad_change_text"].strip()
