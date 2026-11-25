"""v0.4 checks: block attributes and block import. No AutoCAD needed.

The C# side is UNVERIFIED until a live run (see todo.md, v0.4). These tests cover the Python input checks
and that the wire format sent to the plugin has the names the plugin reads.
"""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    """Records what would be sent to AutoCAD, and returns a canned reply."""
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"ok": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


@pytest.fixture
def no_bridge(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called for invalid input")

    monkeypatch.setattr(server._bridge, "call", boom)


def test_attribute_values_accept_text_and_numbers():
    assert policy.validate_attribute_values({"TAG_1": "A", "rev-2": 3, "x.y": 1.5}) == {
        "TAG_1": "A", "rev-2": "3", "x.y": "1.5"}


@pytest.mark.parametrize("bad", [{}, [], "text", None])
def test_attribute_values_need_a_non_empty_object(bad):
    with pytest.raises(policy.PolicyError):
        policy.validate_attribute_values(bad)


@pytest.mark.parametrize("tag", ["", "has space", "bad<tag>", "x" * 256, "line\nbreak"])
def test_attribute_tag_must_be_plain(tag):
    with pytest.raises(policy.PolicyError):
        policy.validate_attribute_values({tag: "v"})


@pytest.mark.parametrize("value", [True, None, ["a"], {"n": 1}])
def test_attribute_value_must_be_text_or_number(value):
    with pytest.raises(policy.PolicyError):
        policy.validate_attribute_values({"TAG": value})


@pytest.mark.parametrize("value", ["two\nlines", "tab\x00nul", "x" * 2001])
def test_attribute_value_is_one_bounded_line(value):
    with pytest.raises(policy.PolicyError):
        policy.validate_attribute_values({"TAG": value})


def test_block_name_uses_autocad_rules_and_its_own_message():
    assert policy.validate_block_name("DOOR-TAG") == "DOOR-TAG"
    with pytest.raises(policy.PolicyError) as exc:
        policy.validate_block_name("bad<block>")
    assert "Block name" in exc.value.message


def test_insert_sends_attributes_under_the_wire_name(calls):
    server.acad_insert_block(name="Title", point=[1, 2], attributes={"SHEET": "A-101"})
    method, params = calls[-1]
    assert method == "insert_block"
    assert params["attributes"] == {"SHEET": "A-101"}


def test_insert_without_attributes_sends_no_key(calls):
    server.acad_insert_block(name="Title", point=[1, 2])
    assert "attributes" not in calls[-1][1]


def test_set_attributes_sends_handle_and_values(calls):
    server.acad_set_attributes(handle="27A", values={"SHEET": "A-102"})
    assert calls[-1] == ("set_attributes", {"handle": "27A", "values": {"SHEET": "A-102"}})


def test_set_attributes_needs_values(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_set_attributes(handle="27A", values={})


def test_get_attributes_checks_handle(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_get_attributes(handle="not a handle")


def test_import_block_refuses_outside_folder_without_confirm(no_bridge, tmp_path, monkeypatch):
    outside = tmp_path / "library.dwg"
    outside.write_bytes(b"x")
    monkeypatch.setattr(policy, "allowed_roots", lambda: [tmp_path / "elsewhere"])
    with pytest.raises(policy.PolicyError) as exc:
        server.acad_import_block(path=str(outside), block_name="Title")
    assert exc.value.code == "outside_allowed_folders"


def test_import_block_sends_checked_path_and_name(calls, tmp_path, monkeypatch):
    dwg = tmp_path / "library.dwg"
    dwg.write_bytes(b"x")
    monkeypatch.setattr(policy, "allowed_roots", lambda: [tmp_path])
    server.acad_import_block(path=str(dwg), block_name="Title")
    method, params = calls[-1]
    assert method == "import_block"
    assert params == {"path": str(dwg.resolve()), "block_name": "Title"}


def test_import_block_rejects_non_dwg(no_bridge, tmp_path, monkeypatch):
    monkeypatch.setattr(policy, "allowed_roots", lambda: [tmp_path])
    f = tmp_path / "library.dxf"
    f.write_bytes(b"x")
    with pytest.raises(policy.PolicyError):
        server.acad_list_file_blocks(path=str(f))


def test_v04_tools_registered():
    names = server.registered_tool_names()
    assert {"acad_get_attributes", "acad_set_attributes", "acad_list_file_blocks", "acad_import_block"} <= names


def test_library_lists_dwg_files_only(tmp_path, monkeypatch):
    lib = tmp_path / "library"
    lib.mkdir()
    (lib / "b.dwg").write_bytes(b"x")
    (lib / "a.dwg").write_bytes(b"x")
    (lib / "c.dxf").write_bytes(b"x")
    monkeypatch.setattr(policy, "project_root", lambda: tmp_path)
    result = server.acad_list_library()
    assert result["files"] == ["a.dwg", "b.dwg"]
    assert result["count"] == 2


def test_library_missing_folder_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(policy, "project_root", lambda: tmp_path)
    assert server.acad_list_library()["count"] == 0
