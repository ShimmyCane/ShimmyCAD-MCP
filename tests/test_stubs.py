"""Checks on the untested stubs that need no AutoCAD: the lists agree, the wrappers send what the live cases send,
and the stubs stay out of the default tool set."""

import inspect
import json
import re
from pathlib import Path

import pytest

from shimmy_acad import server, stub_specs, stubs, tool_groups

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugin" / "ShimmyBridge"
CS = "\n".join(p.read_text(encoding="utf-8") for p in sorted(PLUGIN.glob("Handlers.Stubs*.cs")))
METHODS = {row[1]: row for row in stub_specs.STUBS}


def test_every_stub_has_a_unique_untested_tool():
    names = [row[0] for row in stub_specs.STUBS]
    assert len(names) == len(set(names)) == len(METHODS)
    for name in names:
        assert name in server.TOOL_DOCS, name
        assert server.TOOL_DOCS[name].strip().startswith("UNTESTED"), name
        assert tool_groups.group_of(name) == "stubs"


def test_plugin_handlers_match_the_list():
    listed = re.search(r"StubMethods = new HashSet<string>\s*\{(.*?)\};", CS, re.S)[1]
    in_list = set(re.findall(r'"([a-z_0-9]+)"', listed))
    handled = set(re.findall(r'case "([a-z_0-9]+)":', CS))
    assert in_list == set(METHODS), sorted(in_list ^ set(METHODS))
    assert set(METHODS) <= handled, sorted(set(METHODS) - handled)


def test_every_live_case_key_exists_in_the_plugin():
    for c in stub_specs.CASES:
        if c["method"] not in METHODS:
            continue
        for key in c["params"]:
            assert f'"{key}"' in CS, f"{c['method']}: plug-in never reads '{key}'"


def test_every_stub_has_a_live_case():
    covered = {c["method"] for c in stub_specs.CASES}
    assert set(METHODS) <= covered, sorted(set(METHODS) - covered)


def _fill(value):
    if isinstance(value, str) and value.startswith("$"):
        return "1A"
    if isinstance(value, list):
        return [_fill(v) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v) for k, v in value.items()}
    return value


def test_each_wrapper_sends_what_its_live_case_sends(monkeypatch):
    sent = []
    monkeypatch.setattr(stubs, "_call", lambda method, params=None: sent.append((method, params or {})) or {})
    monkeypatch.setattr(stubs.policy, "check_dwg_path", lambda p, **k: Path(p))
    monkeypatch.setattr(stubs.policy, "check_output_path", lambda p, **k: Path(p))
    for c in stub_specs.CASES:
        if c.get("skip") or c["method"] not in METHODS or c.get("expect_error"):
            continue
        func = getattr(stubs, METHODS[c["method"]][0])
        kwargs = _fill(dict(c["params"]))
        sig = inspect.signature(func).parameters
        for flag in ("confirm", "confirm_outside_root"):
            if flag in sig:
                kwargs[flag] = True
        sent.clear()
        func(**kwargs)
        assert sent and sent[-1][0] == c["method"], c["name"]
        missing = set(c["params"]) - set(sent[-1][1])
        assert not missing, f"{c['name']}: wrapper dropped {missing}"


def test_destructive_stubs_refuse_without_confirm(monkeypatch):
    monkeypatch.setattr(stubs, "_call", lambda *a, **k: pytest.fail("called AutoCAD without confirm"))
    for call in (lambda: stubs.acad_explode("1A"), lambda: stubs.acad_join(["1A", "1B"]),
                 lambda: stubs.acad_delete_layer("X"), lambda: stubs.acad_delete_layout("X"),
                 lambda: stubs.acad_purge_unused(dry_run=False),
                 lambda: stubs.acad_find_replace_text("a", "b", dry_run=False),
                 lambda: stubs.acad_polyline_edit("1A", "convert")):
        with pytest.raises(RuntimeError, match="confirm=true"):
            call()


def test_stubs_are_not_loaded_by_default(monkeypatch):
    monkeypatch.delenv(tool_groups.ENV, raising=False)
    assert not tool_groups.enabled("acad_add_box") and tool_groups.enabled("acad_ping")
    assert not (server.registered_tool_names() & {r[0] for r in stub_specs.STUBS})
    monkeypatch.setenv(tool_groups.ENV, "all,stubs")
    assert tool_groups.enabled("acad_add_box") and tool_groups.enabled("acad_add_line")
    monkeypatch.setenv(tool_groups.ENV, "stubs")
    assert tool_groups.enabled("acad_add_box") and tool_groups.enabled("acad_ping") and not tool_groups.enabled("acad_add_line")


def test_generated_files_are_current():
    import subprocess, sys
    run = subprocess.run([sys.executable, str(ROOT / "tools" / "build_stubs.py"), "--check"], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout


def test_stub_cases_file_is_valid_probe_input():
    data = json.loads((ROOT / "tests" / "stub_cases.json").read_text())
    assert all({"name", "method", "params"} <= set(c) for c in data) and len(data) == len(stub_specs.CASES)
