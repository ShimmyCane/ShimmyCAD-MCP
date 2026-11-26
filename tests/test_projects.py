"""Project folders: one per chat. Checked through call_tool, the way an MCP client calls."""

import asyncio
from datetime import date

import pytest

from shimmy_acad import policy, projects, server


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, "settings_file", lambda: tmp_path / "settings" / "projects.json")
    monkeypatch.delenv("SHIMMY_ALLOWED_ROOTS", raising=False)


@pytest.fixture
def main(tmp_path):
    folder = tmp_path / "jobs"
    folder.mkdir()
    projects.set_main_folder(str(folder))
    return folder.resolve()


@pytest.fixture
def bridge(monkeypatch):
    """A stand-in for AutoCAD. Set status to describe the active drawing."""
    state = {"status": {"active_document": "Drawing1.dwg", "save_target": None}, "calls": []}

    def call(method, params=None, *args, **kwargs):
        state["calls"].append(method)
        return state["status"] if method == "get_status" else {"documents": [], "ok": True}

    monkeypatch.setattr(server, "_call", call)
    return state


def client(name, **arguments):
    return asyncio.run(server.mcp.call_tool(name, arguments))


def schemas():
    return {t.name: t.input_schema if hasattr(t, "input_schema") else t.inputSchema
            for t in asyncio.run(server.mcp.list_tools())}


def test_every_tool_is_held_to_a_project_unless_listed_as_not_needing_one():
    all_tools = schemas()
    assert server.NO_PROJECT_NEEDED <= set(all_tools) and server.NEEDS_PROJECT_ONLY <= set(all_tools)
    for name, schema in all_tools.items():
        props = schema.get("properties", {})
        if name == "acad_rename_project":
            assert "project_id" in props
        elif name in server.NO_PROJECT_NEEDED:
            assert "project_id" not in props, name
        else:
            assert "project_id" in props, name
            assert ("confirm_outside_drawing" in props) == (name not in server.NEEDS_PROJECT_ONLY), name


def test_tool_parameters_are_still_described():
    props = schemas()["acad_add_line"]["properties"]
    assert {"start", "end", "layer", "color_index", "project_id", "confirm_outside_drawing"} <= set(props)
    assert props["project_id"]["type"] == "string" and props["confirm_outside_drawing"]["type"] == "boolean"


def test_both_prompts_are_offered_and_the_check_changes_nothing():
    assert {p.name for p in asyncio.run(server.mcp.list_prompts())} == {"mcp-check", "mcp-guide"}
    called = {word.strip(".,") for word in server.mcp_check_prompt().split() if word.startswith("acad_")}
    assert {"acad_ping", "acad_status", "acad_list_open_drawings", "acad_diagnostics"} <= called
    assert called <= server.NO_PROJECT_NEEDED | {"acad_save"}  # acad_save is only named in the warning


def test_server_instructions_tell_claude_to_ask():
    text = server.mcp.instructions
    assert "ask the user where project folders should go" in text and "acad_start_project" in text


@pytest.mark.parametrize("name,arguments", [
    ("acad_add_line", {"start": [0, 0], "end": [1, 1]}), ("acad_save", {}), ("acad_new_drawing", {}),
    ("acad_save_as", {"path": "C:\\x\\a.dwg"}),
])
def test_without_a_project_nothing_reaches_autocad(bridge, name, arguments):
    with pytest.raises(Exception, match="acad_start_project"):
        client(name, **arguments)
    with pytest.raises(Exception, match="acad_start_project"):
        client(name, project_id="0badbad0", **arguments)
    assert bridge["calls"] == []


def test_read_only_tools_need_no_project(bridge):
    client("acad_list_layers")
    assert bridge["calls"] == ["list_layers"]


def test_main_folder_needs_the_users_choice(tmp_path):
    with pytest.raises(Exception, match="No main project folder"):
        projects.start()
    with pytest.raises(Exception, match="confirm=true"):
        client("acad_set_projects_folder", path=str(tmp_path / "jobs"))
    client("acad_set_projects_folder", path=str(tmp_path / "jobs"), confirm=True)
    assert projects.main_folder() == (tmp_path / "jobs").resolve()


@pytest.mark.parametrize("bad", ["C:\\", "relative\\folder", str(__import__("pathlib").Path.home())])
def test_main_folder_cannot_be_a_drive_or_the_user_folder(bad):
    with pytest.raises(policy.PolicyError):
        projects.set_main_folder(bad)


def test_default_names_number_themselves_and_own_names_work(main):
    first, second = projects.start(), projects.start()
    assert first["name"] == f"Project_{date.today():%y%m%d}"
    assert second["name"] == first["name"] + "_02"
    assert first["project_id"] != second["project_id"]
    assert projects.start("2611 - Garage (JS)")["name"] == "2611 - Garage (JS)"
    with pytest.raises(policy.PolicyError, match="resume=true"):
        projects.start("2611 - Garage (JS)")
    assert projects.start("2611 - Garage (JS)", resume=True)["name"] == "2611 - Garage (JS)"
    assert "project_id" not in str(projects.status())


@pytest.mark.parametrize("bad", ["..", "a/b", "a\\b", "CON", "name.", "x" * 101, "what?"])
def test_bad_project_names_are_refused(main, bad):
    with pytest.raises(policy.PolicyError):
        projects.start(bad)
    assert list(main.iterdir()) == []


def draw(pid, **extra):
    return client("acad_add_line", start=[0, 0], end=[1, 1], project_id=pid, **extra)


def test_drawing_changes_only_inside_the_chats_own_project(main, bridge):
    one, two = projects.start("one"), projects.start("two")
    with pytest.raises(Exception, match="not saved in this chat's project folder"):
        draw(one["project_id"])
    bridge["status"] = {"active_document": "Drawing1.dwg", "save_target": str(main / "one" / "a.dwg")}
    draw(one["project_id"])
    assert bridge["calls"][-1] == "add_line"
    with pytest.raises(Exception, match="Nothing was changed"):
        draw(two["project_id"])
    draw(two["project_id"], confirm_outside_drawing=True)
    assert bridge["calls"][-1] == "add_line"


def test_an_outside_file_stays_outside_even_with_a_copy_saved_in_the_project(main, bridge, tmp_path):
    one = projects.start("one")
    bridge["status"] = {"active_document": str(tmp_path / "client.dwg"), "save_target": str(main / "one" / "copy.dwg")}
    with pytest.raises(Exception, match="outside this chat's project folder"):
        draw(one["project_id"])


def test_older_plugin_only_a_drawings_own_file_counts(main, bridge):
    one = projects.start("one")
    inside = str(main / "one" / "a.dwg")
    bridge["status"] = {"active_document": inside, "active_path": inside}
    draw(one["project_id"])
    bridge["status"] = {"active_document": "Drawing2.dwg", "active_path": inside, "last_save_as_path": inside}
    with pytest.raises(Exception, match="Nothing was changed"):
        draw(one["project_id"])


def test_files_are_limited_to_the_project_folder(main, bridge, monkeypatch, tmp_path):
    one = projects.start("one")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setenv("SHIMMY_ALLOWED_ROOTS", str(elsewhere))  # no longer enough for a chat
    for path in (elsewhere / "a.dwg", policy.project_root() / "a.dwg", main / "two.dwg"):
        with pytest.raises(Exception, match="outside the allowed folders"):
            client("acad_save_as", path=str(path), project_id=one["project_id"])
    client("acad_save_as", path=str(main / "one" / "a.dwg"), project_id=one["project_id"])
    client("acad_save_as", path=str(elsewhere / "a.dwg"), project_id=one["project_id"], confirm_outside_root=True)
    assert bridge["calls"] == ["save_as", "save_as"]
    assert policy.chat_project() is None


def test_attachments_use_the_project_folder(main, bridge, tmp_path):
    one = projects.start("one")
    bridge["status"] = {"active_document": "Drawing1.dwg", "save_target": str(main / "one" / "a.dwg")}
    outside = tmp_path / "logo.png"
    outside.write_bytes(b"x")
    with pytest.raises(Exception, match="outside the project folder"):
        client("acad_attach_image", path=str(outside), point=[0, 0], width_in=1, project_id=one["project_id"])
    assert "attach_image" not in bridge["calls"]


def test_rename_keeps_the_id_and_refuses_while_a_drawing_is_open(main):
    one = projects.start("one")
    with pytest.raises(policy.PolicyError, match="open in AutoCAD"):
        projects.rename(one["project_id"], "Better name", [str(main / "one" / "a.dwg")])
    renamed = projects.rename(one["project_id"], "Better name", ["Drawing1.dwg"])
    assert renamed["project_id"] == one["project_id"]
    assert projects.folder_for(one["project_id"]) == main / "Better name"


def test_python_callers_are_not_held_to_a_project(bridge):
    server.acad_add_line([0, 0], [1, 1])
    assert bridge["calls"] == ["add_line"]
