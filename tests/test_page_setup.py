"""acad_get_page_setup / acad_set_page_setup: wire format and input checks. No AutoCAD needed."""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"centred": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_set_centred_sent(calls):
    server.acad_set_page_setup(layout="MCP_GUIDE_1", centred=True)
    assert calls[-1] == ("set_page_setup", {"layout": "MCP_GUIDE_1", "centred": True})


def test_set_plot_type_sent(calls):
    server.acad_set_page_setup(layout="MCP_GUIDE_1", plot_type="layout")
    assert calls[-1] == ("set_page_setup", {"layout": "MCP_GUIDE_1", "plot_type": "layout"})


def test_set_needs_something_to_change(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_set_page_setup(layout="MCP_GUIDE_1")


def test_set_bad_plot_type_refused(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_set_page_setup(layout="MCP_GUIDE_1", plot_type="window")


def test_get_page_setup_sent(calls):
    server.acad_get_page_setup(layout="MCP_GUIDE_5")
    assert calls[-1] == ("get_page_setup", {"layout": "MCP_GUIDE_5"})


def test_page_setup_tools_registered():
    assert {"acad_get_page_setup", "acad_set_page_setup"} <= server.registered_tool_names()
