import datetime as dt
from pathlib import Path

import pytest

from shimmy_acad import review, review_runner as rr
from sim_drawing import SimDrawing

NOW = lambda: dt.datetime(2026, 12, 3, 10, 0)  # noqa: E731


def make(tmp_path, sim=None):
    sim = sim or SimDrawing()
    log = review.ChangeLog(drawing="Plan.dwg", review_on=True)
    return sim, rr.Session(sim, tmp_path / "Plan.dwg", log, now=NOW)


def test_delete_is_a_move_and_accept_erases(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (10, 0))
    out = s.track_delete(h)
    assert out["tracked"] and sim.entities[h]["layer"] == "MCP-DELETE-2026-12-03-1"
    s.accept(None)
    assert h not in sim.entities and "MCP-DELETE-2026-12-03-1" not in sim.layers


def test_reject_restores_layer(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (10, 0))
    s.track_delete(h)
    s.reject(None)
    assert sim.entities[h]["layer"] == "A-WALL"
    assert s.log.rounds[0].status == review.REJECTED


def test_add_gets_one_cloud_and_reject_removes_all(tmp_path):
    sim, s = make(tmp_path)
    before = len(sim.entities)
    a = sim.add("A-WALL", (0, 0), (2, 2))
    b = sim.add("A-WALL", (2.5, 0), (4, 2))
    s.track_add(a, "A-WALL"); s.track_add(b, "A-WALL")
    clouds = s.close_round()
    assert len(clouds) == 1
    s.reject(None)
    assert len(sim.entities) == before
    assert not any(n.startswith("GAI-NEW") for n in sim.layers)


def test_accept_keeps_work_removes_cloud(tmp_path):
    sim, s = make(tmp_path)
    a = sim.add("A-WALL", (0, 0), (2, 2))
    s.track_add(a, "A-WALL")
    s.accept(None)
    assert list(sim.entities) == [a]


def test_new_round_freezes_older(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (1, 1))
    s.track_delete(h)
    s.begin_round("second")
    h2 = sim.add("A-WALL", (5, 5), (6, 6))
    s.track_delete(h2)
    assert sim.layers["MCP-DELETE-2026-12-03-1"]["frozen"] is True
    assert sim.layers["MCP-DELETE-2026-12-03-2"]["frozen"] is False


def test_freeze_current_layer_falls_back(tmp_path):
    sim, s = make(tmp_path)
    sim.layers["X"] = {"frozen": False}
    sim.current = "X"
    assert s.freeze(["X"]) == ["X"] and sim.current == "0"


def test_missing_delete_layer_is_reported(tmp_path):
    sim, s = make(tmp_path)
    sim.no_delete_layer = True
    h = sim.add("A-WALL", (0, 0), (1, 1))
    s.track_delete(h)
    rep = s.accept(None)
    assert rep["layers_left"] == ["MCP-DELETE-2026-12-03-1"]
    assert h not in sim.entities


def test_erase_skipped_if_entity_moved_off_layer(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (1, 1))
    s.track_delete(h)
    sim.entities[h]["layer"] = "A-WALL"  # someone restored it by hand
    rep = s.accept(None)
    assert h in sim.entities and rep["skipped"]


def test_log_persists_and_tracking_follows_active_drawing(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (1, 1))
    s.track_delete(h)
    loaded = review.ChangeLog.load(s.log_path)
    assert loaded.rounds[0].deletes()[0].handle == h
    rr.set_active(s)
    s.drawing = Path(sim.path)
    try:
        assert rr.tracked_session(sim) is s
        sim.path = "C:/Other.dwg"
        assert rr.tracked_session(sim) is None
    finally:
        rr.set_active(None)


def test_cloud_scales_with_size():
    small = rr.cloud_shape((0, 0, 2, 1))[4]
    big = rr.cloud_shape((0, 0, 200, 100))[4]
    assert small < big <= 12.0


def test_manual_layer_message_names_the_layers():
    from shimmy_acad import server
    out = server._manual_layers({"layers_left": ["MCP-DELETE-2026-12-03-1"]})
    assert "MCP-DELETE-2026-12-03-1" in out["ask_user"] and "delete" in out["ask_user"].lower()
    assert "ask_user" not in server._manual_layers({"layers_left": []})
