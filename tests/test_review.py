"""Review mode rules: layer names, rounds, the change log, and the accept and reject plans. No AutoCAD needed."""

import datetime as dt

import pytest

from shimmy_acad import review

DAY = dt.date(2026, 11, 28)
NOW = dt.datetime(2026, 11, 28, 16, 30)


def started(log, deletes=False, adds=False, existing=()):
    return log.start_round(list(existing), DAY, NOW, deletes=deletes, adds=adds)


def test_layer_names_match_the_design():
    assert review.delete_layer_name(DAY, 1) == "MCP-DELETE-2026-11-28-1"
    assert review.cloud_layer_name(3) == "GAI-NEW-REV-CLOUD-3"
    assert review.is_review_layer("MCP-DELETE-2026-11-28-1")
    assert review.is_review_layer("GAI-NEW-REV-CLOUD-12")
    assert not review.is_review_layer("Walls")


def test_round_numbers_count_up_and_do_not_reuse_gaps():
    layers = ["MCP-DELETE-2026-11-27-1", "MCP-DELETE-2026-11-27-4", "GAI-NEW-REV-CLOUD-2"]
    assert review.next_round(layers, review.DELETE_LAYER, 2) == 5
    assert review.next_round(layers, review.CLOUD_LAYER, 1) == 3
    assert review.next_round([], review.CLOUD_LAYER, 1) == 1


def test_branch_name_has_the_action_and_time():
    assert review.branch_name("Plan", "on", NOW) == "Plan_BRANCH-review-on-20261128-1630"
    with pytest.raises(ValueError):
        review.branch_name("Plan", "maybe", NOW)


def test_the_log_sits_beside_the_drawing(tmp_path):
    assert review.log_path_for(tmp_path / "Plan.dwg") == tmp_path / "Plan.review-log.json"


def test_nothing_is_tracked_while_review_is_off():
    log = review.ChangeLog("Plan.dwg", review_on=False)
    with pytest.raises(RuntimeError, match="Review mode is off"):
        started(log, deletes=True)


def test_a_round_gets_only_the_layers_it_needs():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    r = started(log, deletes=True)
    assert r.delete_layer == "MCP-DELETE-2026-11-28-1" and r.cloud_layer is None
    r2 = started(log, adds=True, existing=["GAI-NEW-REV-CLOUD-1"])
    assert r2.cloud_layer == "GAI-NEW-REV-CLOUD-2" and r2.delete_layer is None


def test_each_new_round_freezes_the_older_open_ones():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    first = started(log, deletes=True, adds=True)
    second = started(log, deletes=True)
    assert log.freeze_before(second) == [first.delete_layer, first.cloud_layer]
    assert log.freeze_before(first) == []


def test_a_record_needs_the_matching_layer():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    r = started(log, deletes=True)
    with pytest.raises(RuntimeError, match="no cloud layer"):
        log.record(r, review.Item("2A", "add", "Walls"))
    log.record(r, review.Item("2A", "delete", "Walls"))
    assert [i.handle for i in r.deletes()] == ["2A"]


def test_the_log_round_trips_through_json(tmp_path):
    log = review.ChangeLog("Plan.dwg", review_on=True)
    r = started(log, deletes=True, adds=True)
    log.record(r, review.Item("2A", "delete", "Walls"))
    log.record(r, review.Item("3F", "add", "Doors", cloud="4C"))
    path = tmp_path / "Plan.review-log.json"
    log.save(path)
    back = review.ChangeLog.load(path)
    assert back.review_on and back.drawing == "Plan.dwg"
    assert back.rounds[0].items[1].cloud == "4C"
    assert back.rounds[0].delete_layer == r.delete_layer


def test_an_unknown_log_schema_is_refused(tmp_path):
    path = tmp_path / "Plan.review-log.json"
    path.write_text('{"schema": 99, "drawing": "Plan.dwg", "rounds": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        review.ChangeLog.load(path)


def test_accept_erases_deletes_then_removes_clouds_and_layers():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    r = started(log, deletes=True, adds=True)
    log.record(r, review.Item("2A", "delete", "Walls"))
    log.record(r, review.Item("3F", "add", "Doors", cloud="4C"))
    steps = review.plan_accept(log)
    assert [(s.op, s.params.get("handle") or s.params.get("name")) for s in steps] == [
        ("erase", "2A"), ("delete_layer", r.delete_layer),
        ("erase", "4C"), ("delete_layer", r.cloud_layer)]
    assert all(s.optional for s in steps)  # a missing entity is reported, not fatal


def test_reject_puts_deletes_back_and_erases_adds_newest_round_first():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    first = started(log, adds=True)
    log.record(first, review.Item("3F", "add", "Doors", cloud="4C"))
    second = started(log, deletes=True)
    log.record(second, review.Item("2A", "delete", "Walls"))
    steps = review.plan_reject(log)
    ops = [(s.op, s.params) for s in steps]
    # newest round first: the delete goes back to Walls before the older round's add is erased
    assert ops[0] == ("ensure_layer", {"name": "Walls"})
    assert ops[1] == ("change_layer", {"handle": "2A", "layer": "Walls"})
    assert ("erase", {"handle": "3F"}) in ops
    assert ops.index(("change_layer", {"handle": "2A", "layer": "Walls"})) < ops.index(("erase", {"handle": "3F"}))


def test_only_the_newest_open_rounds_can_be_rejected():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    older = started(log, deletes=True)
    log.record(older, review.Item("2A", "delete", "Walls"))
    newer = started(log, deletes=True)
    log.record(newer, review.Item("5B", "delete", "Doors"))
    with pytest.raises(RuntimeError, match="newest open rounds"):
        review.plan_reject(log, [older.number])
    assert review.plan_reject(log, [newer.number])  # the newest one is fine


def test_mark_sets_status_after_a_plan_runs():
    log = review.ChangeLog("Plan.dwg", review_on=True)
    r = started(log, deletes=True)
    log.record(r, review.Item("2A", "delete", "Walls"))
    review.mark(log, None, review.ACCEPTED)
    assert r.status == review.ACCEPTED
    with pytest.raises(RuntimeError, match="accepted"):
        review.plan_reject(log, [r.number])
