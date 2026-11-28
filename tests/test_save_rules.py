"""Save and close-with-save must not overwrite a file outside the allowed folders, or the wrong drawing."""

import pytest

from shimmy_acad import policy, server


def bridge(monkeypatch, status):
    calls = []

    def call(method, params=None, *args, **kwargs):
        calls.append(method)
        return status if method == "get_status" else {"path": "done"}

    monkeypatch.setattr(server, "_call", call)
    return calls


def inside(name):
    return str(policy.project_root() / name)


OUTSIDE = "Q:\\elsewhere\\plan.dwg"
SAVES = [lambda **kw: server.acad_save(**kw), lambda **kw: server.acad_close(save=True, **kw)]


@pytest.mark.parametrize("save", SAVES)
def test_inside_the_allowed_folders_saves(monkeypatch, save):
    calls = bridge(monkeypatch, {"save_target": inside("a.dwg")})
    save()
    assert len(calls) == 2


@pytest.mark.parametrize("save", SAVES)
def test_outside_needs_confirm_and_names_the_file(monkeypatch, save):
    calls = bridge(monkeypatch, {"save_target": OUTSIDE})
    with pytest.raises(policy.PolicyError, match="plan.dwg.*confirm_outside_root"):
        save()
    assert calls == ["get_status"]
    save(confirm_outside_root=True)
    assert len(calls) == 3


@pytest.mark.parametrize("save", SAVES)
def test_old_plugin_never_saves_one_drawing_over_another(monkeypatch, save):
    calls = bridge(monkeypatch, {"active_document": inside("Drawing1.dwg"), "active_path": inside("Drawing1.dwg"),
                                 "last_save_as_path": inside("Design_copy.dwg")})
    with pytest.raises(RuntimeError, match="out of date"):
        save(confirm_outside_root=True)
    assert calls == ["get_status"]


def test_old_plugin_saving_the_same_drawing_is_allowed(monkeypatch):
    path = inside("a.dwg")
    calls = bridge(monkeypatch, {"active_document": path, "active_path": path, "last_save_as_path": path})
    server.acad_save()
    assert calls == ["get_status", "save_drawing"]


def test_no_dwg_path_is_left_to_the_plugin(monkeypatch):
    calls = bridge(monkeypatch, {"save_target": None})
    server.acad_save()
    assert calls == ["get_status", "save_drawing"]


def test_close_without_saving_does_not_ask_for_status(monkeypatch):
    calls = bridge(monkeypatch, {})
    server.acad_close(confirm=True)
    assert calls == ["close_drawing"]


@pytest.mark.parametrize("text, expected", [
    ("C:\\Drawings\\a.dwg", True),
    ("c:/drawings/a.dwg", True),
    ("\\\\server\\share\\a.dwg", True),
    ("/tmp/a.dwg", True),
    ("Drawing1.dwg", False),
    ("drawings\\a.dwg", False),
])
def test_absolute_paths_are_recognised_on_every_platform(text, expected):
    assert policy.is_absolute_path(text) is expected


def test_a_windows_path_is_never_inside_a_folder_on_another_system(monkeypatch):
    # Before the fix, a Windows path resolved under the current folder and was allowed.
    monkeypatch.setattr(policy, "allowed_roots", lambda: [policy.project_root()])
    with pytest.raises(policy.PolicyError, match="outside the allowed folders"):
        policy.check_dwg_path("Q:\\elsewhere\\plan.dwg", must_exist=False, confirm_outside_root=False)
