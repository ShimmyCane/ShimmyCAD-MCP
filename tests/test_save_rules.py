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
