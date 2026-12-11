"""Review mode tracks moves and edits: each is recorded with the call that undoes it."""

import datetime as dt

import pytest

from shimmy_acad import review, review_runner as rr
from sim_drawing import SimDrawing

NOW = lambda: dt.datetime(2026, 12, 5, 10, 0)  # noqa: E731


def make(tmp_path):
    sim = SimDrawing()
    log = review.ChangeLog(drawing="Plan.dwg", review_on=True)
    return sim, rr.Session(sim, tmp_path / "Plan.dwg", log, now=NOW)


def test_inverse_transforms():
    mv = review.inverse_transform({"handle": "1", "op": "move", "dx": 3, "dy": -2})
    assert mv["params"] == {"handle": "1", "op": "move", "dx": -3.0, "dy": 2.0}
    rot = review.inverse_transform({"handle": "1", "op": "rotate", "base": [0, 0], "angle_deg": 30})
    assert rot["params"]["angle_deg"] == -30.0
    sc = review.inverse_transform({"handle": "1", "op": "scale", "base": [0, 0], "factor": 4})
    assert sc["params"]["factor"] == 0.25
    mi = review.inverse_transform({"handle": "1", "op": "mirror", "p1": [0, 0], "p2": [1, 0]})
    assert mi["params"]["op"] == "mirror"
    assert review.inverse_transform({"handle": "1", "op": "copy"}) is None


def test_a_move_is_undone_by_reject_and_clouded_on_close(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    params = {"handle": h, "op": "move", "dx": 5.0, "dy": 0.0}
    sim("transform_entity", params)
    s.track_change(h, "move", [review.inverse_transform(params)], f"move {h}")
    assert sim.entities[h]["min"][0] == 5
    assert len(s.close_round()) == 1  # a moved entity gets a cloud
    s.reject(None)
    assert sim.entities[h]["min"][0] == 0
    assert not any(e["layer"].startswith("MCP-NEW-REV-CLOUD") for e in sim.entities.values())


def test_accept_keeps_the_move_and_removes_the_cloud(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    params = {"handle": h, "op": "move", "dx": 5.0, "dy": 0.0}
    sim("transform_entity", params)
    s.track_change(h, "move", [review.inverse_transform(params)], "move")
    s.accept(None)
    assert sim.entities[h]["min"][0] == 5
    assert len(sim.entities) == 1 and not any(n.startswith("MCP-NEW") for n in sim.layers)


def test_layer_change_and_attribute_edit_are_undone(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    sim.entities[h]["attrs"] = {"NUMBER": "A-101", "TITLE": "PLAN"}
    sim.layers["A-DOOR"] = {"frozen": False}
    sim("change_layer", {"handle": h, "layer": "A-DOOR"})
    s.track_change(h, "edit", [{"method": "change_layer", "params": {"handle": h, "layer": "A-WALL"}}], "layer")
    sim("set_attributes", {"handle": h, "values": {"TITLE": "FLOOR PLAN"}})
    s.track_change(h, "edit", [{"method": "set_attributes", "params": {"handle": h, "values": {"TITLE": "PLAN"}}}], "attr")
    s.reject(None)
    assert sim.entities[h]["layer"] == "A-WALL" and sim.entities[h]["attrs"]["TITLE"] == "PLAN"


def test_a_delete_after_a_move_is_undone_in_the_right_order(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    params = {"handle": h, "op": "move", "dx": 5.0, "dy": 0.0}
    sim("transform_entity", params)
    s.track_change(h, "move", [review.inverse_transform(params)], "move")
    s.track_delete(h)
    s.reject(None)
    assert sim.entities[h]["layer"] == "A-WALL" and sim.entities[h]["min"][0] == 0


def test_the_log_round_trips_undo_data(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    params = {"handle": h, "op": "move", "dx": 1.0, "dy": 1.0}
    s.track_change(h, "move", [review.inverse_transform(params)], "move")
    loaded = review.ChangeLog.load(s.log_path)
    item = loaded.rounds[0].items[0]
    assert item.op == "move" and item.undo[0]["method"] == "transform_entity" and item.detail == "move"


def test_the_log_cannot_make_review_mode_call_anything_else(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    with pytest.raises(RuntimeError, match="never does"):
        s.track_change(h, "edit", [{"method": "save_as", "params": {"path": "x"}}], "bad")
    with pytest.raises(RuntimeError, match="not an undo"):
        review.check_undo({"method": "transform_entity", "params": {"op": "erase", "handle": h}})
    # a hand-edited log that names a bad method is skipped and reported on reject, never run
    s.log.ensure_cloud_layer(s.current_round(), [])
    s.log.record(s.current_round(), review.Item(handle=h, op="edit", layer="0", undo=[{"method": "save_as", "params": {}}]))
    report = s.reject(None)
    assert any("never does" in x["why"] for x in report["skipped"]) and "save_as" not in sim.calls


def test_status_counts_moves_and_edits(tmp_path):
    sim, s = make(tmp_path)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    s.track_change(h, "move", [review.inverse_transform({"handle": h, "op": "move", "dx": 1, "dy": 0})], "m")
    row = s.status()["open_rounds"][0]
    assert row["moves"] == 1 and row["edits"] == 0


# ---------- through the real tools ----------

@pytest.fixture
def live(tmp_path, monkeypatch):
    from shimmy_acad import server
    sim, s = make(tmp_path)
    sim.path = str(tmp_path / "Plan.dwg")
    monkeypatch.setattr(server._bridge, "call", lambda method, params=None, **k: sim(method, params))
    rr.set_active(s)
    yield server, sim, s
    rr.set_active(None)


def test_acad_transform_move_is_tracked_and_reject_puts_it_back(live):
    server, sim, s = live
    h = sim.add("A-WALL", (0, 0), (2, 2))
    out = server.acad_transform(h, "move", dx=4, dy=0)
    assert out["review_round"] == 1 and sim.entities[h]["min"][0] == 4
    s.reject(None)
    assert sim.entities[h]["min"][0] == 0


def test_acad_change_layer_is_tracked(live):
    server, sim, s = live
    h = sim.add("A-WALL", (0, 0), (2, 2))
    sim.layers["A-DOOR"] = {"frozen": False}
    out = server.acad_change_layer(h, "A-DOOR")
    assert out["review_tracked"].startswith("layer A-WALL to A-DOOR")
    s.reject(None)
    assert sim.entities[h]["layer"] == "A-WALL"


def test_acad_set_attributes_is_tracked(live):
    server, sim, s = live
    h = sim.add("A-WALL", (0, 0), (2, 2))
    sim.entities[h]["attrs"] = {"TITLE": "PLAN"}
    server.acad_set_attributes(h, {"TITLE": "FLOOR PLAN"})
    assert sim.entities[h]["attrs"]["TITLE"] == "FLOOR PLAN"
    s.reject(None)
    assert sim.entities[h]["attrs"]["TITLE"] == "PLAN"


def test_nothing_is_tracked_when_review_mode_is_off(live):
    server, sim, s = live
    rr.set_active(None)
    h = sim.add("A-WALL", (0, 0), (2, 2))
    out = server.acad_transform(h, "move", dx=4, dy=0)
    assert "review_round" not in out and not s.log.rounds


def test_find_and_replace_text_is_tracked_and_undone(live):
    server, sim, s = live
    a = sim.add("A-ANNO", (0, 0), (2, 1)); sim.entities[a]["text"] = "SEE SHEET A-1"
    b = sim.add("A-ANNO", (4, 0), (6, 1)); sim.entities[b]["text"] = "SEE SHEET A-1 AND A-2"
    out = server.acad_change_text("A-1", "A-9")
    assert sim.entities[a]["text"] == "SEE SHEET A-9" and out["review_tracked"] == "2 text item(s)"
    s.reject(None)
    assert sim.entities[a]["text"] == "SEE SHEET A-1" and sim.entities[b]["text"] == "SEE SHEET A-1 AND A-2"


def test_text_changes_over_the_limit_are_reported_not_tracked(live, monkeypatch):
    server, sim, s = live
    monkeypatch.setattr(rr, "MAX_TEXT_TRACKED", 1)
    for i in range(3):
        sim.entities[sim.add("A-ANNO", (i, 0), (i + 1, 1))]["text"] = "X"
    out = server.acad_change_text("X", "Y")
    assert out["review_tracked"] == "1 text item(s)" and "NOT tracked" in out["review_tracking"]
