"""The mcp-guide tools: refusal without confirm, status reporting, and where the build writes. No AutoCAD needed."""

import pytest

from shimmy_acad import guide_runner, server


@pytest.fixture(autouse=True)
def clean_run():
    guide_runner._RUN.clear()
    yield
    guide_runner._RUN.clear()


def test_build_needs_confirm(monkeypatch):
    monkeypatch.setattr(guide_runner, "start", lambda: pytest.fail("must not start without confirm"))
    with pytest.raises(RuntimeError, match="confirm=true"):
        server.acad_build_mcp_guide()


def test_build_checks_autocad_before_starting(monkeypatch):
    def no_bridge(*args, **kwargs):
        raise RuntimeError("AutoCAD bridge is not running.")

    monkeypatch.setattr(server, "_call", no_bridge)
    monkeypatch.setattr(guide_runner, "start", lambda: pytest.fail("must not start without AutoCAD"))
    with pytest.raises(RuntimeError, match="not running"):
        server.acad_build_mcp_guide(confirm=True)


def test_status_before_any_build():
    assert server.acad_mcp_guide_status()["state"] == "not started"


def test_output_folder_can_be_moved(monkeypatch, tmp_path):
    monkeypatch.setenv("SHIMMY_GUIDE_OUTPUT", str(tmp_path / "out"))
    assert guide_runner.output_root() == (tmp_path / "out").resolve()


class _Finished:
    def __init__(self, code):
        self.code = code

    def poll(self):
        return self.code


@pytest.mark.parametrize("code, text, state", [
    (None, "# Run V3.09 started x\n- 001 ok\n", "running"),
    (0, "# Run V3.09 started x\n- 001 ok\n- final DWG saved: a.dwg\n- PDF merged: a.pdf\n## Done: MCP Guide V3.09.\n", "done"),
    (1, "# Run V3.09 started x\n## STOPPED: boom\n", "failed"),
    (0, "# Run V3.09 started x\n", "failed"),  # ended without finishing
])
def test_status_reads_the_build_log(monkeypatch, tmp_path, code, text, state):
    log = tmp_path / "guide_build.log"
    log.write_text(text, encoding="utf-8")
    monkeypatch.setattr(guide_runner, "log_file", lambda: log)
    guide_runner._RUN.update(process=_Finished(code), started=0.0)
    result = guide_runner.status()
    assert result["state"] == state and result["label"] == "V3.09"
    if state == "done":
        assert result["pdf"] == "a.pdf" and result["dwg"] == "a.dwg"
