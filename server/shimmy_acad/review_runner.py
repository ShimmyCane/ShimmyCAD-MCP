"""Review mode at work: track deletes and adds, draw clouds, and run accept and reject against a drawing.

review.py holds the rules (names, rounds, the log, the plans). This module carries them out by calling the plug-in
through a `call(method, params)` function, so a test can pass a simulated drawing instead of AutoCAD.

A round is one request from the user. It opens when the model calls acad_review_round (or lazily on the first tracked
change) and closes when the next round starts, or when review mode is turned off. Closing draws the clouds.
Tracked: adds, deletes, moves (move, rotate, scale, mirror), copies (as adds), layer changes and attribute edits.
Not tracked: edits made inside other tools (fillet, trim, text and dimension changes, block redefine).
"""

from __future__ import annotations

import datetime as dt
import math
from pathlib import Path
from typing import Any, Callable

from . import review
from .review import ChangeLog, Item, Round, Step

Call = Callable[[str, dict[str, Any] | None], dict[str, Any]]

# Tools whose result is a new entity worth marking with a cloud.
ADD_TOOLS = ("acad_add_", "acad_insert_block", "acad_attach_", "acad_offset", "acad_convert_revision_cloud")
DELETE_COLOUR = 8  # grey: deleted work reads as faded
CLOUD_COLOUR = 1  # red, as a marked-up cloud usually is
MAX_CLOUD_HANDLES = 200


class Session:
    """Review state for one drawing: its change log and the calls that act on the drawing."""

    def __init__(self, call: Call, drawing: Path, log: ChangeLog,
                 now: Callable[[], dt.datetime] = dt.datetime.now) -> None:
        self.call = call
        self.drawing = drawing
        self.log = log
        self.now = now

    # ----- plumbing -----
    @property
    def log_path(self) -> Path:
        return review.log_path_for(self.drawing)

    def save(self) -> None:
        self.log.save(self.log_path)

    def layer_names(self) -> list[str]:
        layers = self.call("list_layers", None).get("layers", [])
        return [(x.get("name") if isinstance(x, dict) else str(x)) or "" for x in layers]

    def ensure_layer(self, name: str, colour: int) -> None:
        if name not in self.layer_names():
            self.call("create_layer", {"name": name, "color_index": colour})

    def freeze(self, names: list[str]) -> list[str]:
        """Freeze layers. The current layer cannot be frozen, so '0' becomes current first. Returns names frozen."""
        done = []
        for name in names:
            try:
                self.call("set_layer", {"name": name, "frozen": True})
            except RuntimeError as exc:
                if "current" not in str(exc).lower():
                    raise
                self.call("set_layer", {"name": "0", "make_current": True})
                self.call("set_layer", {"name": name, "frozen": True})
            done.append(name)
        return done

    # ----- rounds -----
    def current_round(self) -> Round:
        """The open round, or a new unlabelled one, so a tracked change is never lost."""
        round_ = self.log.current_round()
        if round_ is None:
            round_ = self.log.start_round(self.layer_names(), self.now().date(), self.now(), deletes=False, adds=False)
            self.save()
        return round_

    def begin_round(self, label: str) -> Round:
        """Close the current round (drawing its clouds), then open a new one for the next request."""
        self.close_round()
        round_ = self.log.start_round(self.layer_names(), self.now().date(), self.now(), deletes=False, adds=False)
        round_.label = label.strip()[:80]
        self.save()
        return round_

    def close_round(self) -> list[str]:
        """Draw the clouds for the open round. Returns the cloud handles. Safe to call twice."""
        round_ = self.log.current_round()
        if round_ is None or round_.clouds_drawn or not round_.changes():
            return []
        layer = self.log.ensure_cloud_layer(round_, self.layer_names())
        self.ensure_layer(layer, CLOUD_COLOUR)
        self.freeze(self.log.freeze_before(round_))
        handles = self._draw_clouds(round_, layer)
        round_.clouds_drawn = True
        self.save()
        return handles

    # ----- tracking -----
    def track_delete(self, handle: str) -> dict[str, Any]:
        """A delete becomes a move to the round's delete layer. The entity keeps its handle and its geometry."""
        props = self.call("query_properties", {"handle": handle})
        layer = str(props.get("layer") or "0")
        if review.DELETE_LAYER.match(layer):
            return {"erased": handle, "tracked": False, "note": "Already on a review delete layer."}
        round_ = self.current_round()
        had_layer = bool(round_.delete_layer)
        target = self.log.ensure_delete_layer(round_, self.layer_names(), self.now().date())
        if not had_layer:
            self.ensure_layer(target, DELETE_COLOUR)
            self.freeze(self.log.freeze_before(round_))
        self.call("change_layer", {"handle": handle, "layer": target})
        self.log.record(round_, Item(handle=handle, op="delete", layer=layer))
        self.save()
        return {"erased": handle, "tracked": True, "round": round_.number, "moved_to": target, "was_on": layer}

    def track_add(self, handle: str, layer: str) -> dict[str, Any]:
        round_ = self.current_round()
        self.log.ensure_cloud_layer(round_, self.layer_names())
        self.log.record(round_, Item(handle=handle, op="add", layer=layer or "0"))
        self.save()
        return {"review_round": round_.number}

    def track_change(self, handle: str, op: str, undo: list[dict[str, Any]], detail: str) -> dict[str, Any]:
        """A move or an edit that has already happened. `undo` is the plug-in calls that put it back."""
        for call in undo:
            review.check_undo(call)
        props = self.call("query_properties", {"handle": handle})
        round_ = self.current_round()
        self.log.ensure_cloud_layer(round_, self.layer_names())
        self.log.record(round_, Item(handle=handle, op=op, layer=str(props.get("layer") or "0"), undo=undo, detail=detail))
        self.save()
        return {"review_round": round_.number, "review_tracked": detail}

    # ----- clouds -----
    def _draw_clouds(self, round_: Round, layer: str) -> list[str]:
        boxes: list[tuple[float, float, float, float]] = []
        owners: list[Item] = []
        for item in round_.changes()[:MAX_CLOUD_HANDLES]:
            try:
                ext = self.call("entity_extents", {"handle": item.handle})
            except RuntimeError:
                continue  # the entity is gone: nothing to mark
            lo, hi = ext.get("min"), ext.get("max")
            if lo and hi:
                boxes.append((float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])))
                owners.append(item)
        handles = []
        for box, members in cluster(boxes, owners):
            x0, y0, x1, y1, arc = cloud_shape(box)
            rect = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            made = self.call("add_polyline", {"vertices": rect, "closed": True, "layer": layer})
            # The helper rectangle is the tool's own, so it is erased here without asking: it is not user geometry.
            cloud = self.call("convert_revision_cloud", {"handle": made["handle"], "arc_length_in": arc,
                                                          "bulge": 0.5, "erase_source": True})
            for item in members:
                item.cloud = cloud["handle"]
            handles.append(cloud["handle"])
        return handles

    # ----- accept and reject -----
    def accept(self, round_numbers: list[int] | None) -> dict[str, Any]:
        self.close_round()
        steps = review.plan_accept(self.log, round_numbers)
        report = run_steps(self.call, steps)
        review.mark(self.log, round_numbers, review.ACCEPTED)
        self.save()
        return report

    def reject(self, round_numbers: list[int] | None) -> dict[str, Any]:
        steps = review.plan_reject(self.log, round_numbers)
        report = run_steps(self.call, steps)
        review.mark(self.log, round_numbers, review.REJECTED)
        self.save()
        return report

    def status(self) -> dict[str, Any]:
        return {
            "review_on": self.log.review_on,
            "log": str(self.log_path),
            "open_rounds": [
                {"round": r.number, "label": r.label, "deletes": len(r.deletes()), "adds": len(r.adds()),
                 "moves": len(r.moves()), "edits": len(r.edits()),
                 "delete_layer": r.delete_layer, "cloud_layer": r.cloud_layer, "clouds_drawn": r.clouds_drawn}
                for r in self.log.open_rounds()],
            "closed_rounds": len(self.log.rounds) - len(self.log.open_rounds()),
        }


# ----- geometry for clouds -----

def cluster(boxes, owners):
    """Merge boxes that touch or nearly touch, so one cloud marks one area of change. Returns (box, members)."""
    if not boxes:
        return []
    diag = math.hypot(max(b[2] for b in boxes) - min(b[0] for b in boxes),
                      max(b[3] for b in boxes) - min(b[1] for b in boxes))
    gap = max(0.5, 0.03 * diag)
    parent = list(range(len(boxes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if a[0] - gap <= b[2] and b[0] - gap <= a[2] and a[1] - gap <= b[3] and b[1] - gap <= a[3]:
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(boxes)):
        groups.setdefault(find(i), []).append(i)
    out = []
    for members in groups.values():
        box = (min(boxes[i][0] for i in members), min(boxes[i][1] for i in members),
               max(boxes[i][2] for i in members), max(boxes[i][3] for i in members))
        out.append((box, [owners[i] for i in members]))
    return sorted(out, key=lambda row: (row[0][0], row[0][1]))


def cloud_shape(box):
    """The rectangle to draw round a box, and the bump length. A small box gets small bumps and a large one larger
    bumps, in drawing units. The sheet scale is not known here, so this is proportional; tune in one place."""
    x0, y0, x1, y1 = box
    size = max(x1 - x0, y1 - y0, 0.01)
    arc = min(max(0.06 * size, 0.3), 12.0)
    pad = max(0.5 * arc, 0.04 * size)
    return x0 - pad, y0 - pad, x1 + pad, y1 + pad, round(arc, 3)


# ----- running a plan -----

def run_steps(call: Call, steps: list[Step]) -> dict[str, Any]:
    """Carry out accept or reject steps. An optional step that fails is skipped and reported, not fatal: the entity may
    already be gone. A delete_layer the plug-in cannot do leaves the (empty) layer in place and says so."""
    done = 0
    skipped: list[dict[str, str]] = []
    layers_left: list[str] = []
    known: list[str] | None = None
    for step in steps:
        try:
            if step.op == "erase":
                expect = step.params.get("expect_layer")
                if expect:
                    layer = str(call("query_properties", {"handle": step.params["handle"]}).get("layer"))
                    if layer != expect:
                        skipped.append({"step": "erase", "handle": step.params["handle"],
                                        "why": f"it is on layer {layer}, not {expect}: left alone"})
                        continue
                call("transform_entity", {"handle": step.params["handle"], "op": "erase"})
            elif step.op == "undo":
                review.check_undo(step.params)
                call(step.params["method"], step.params["params"])
            elif step.op == "change_layer":
                call("change_layer", {"handle": step.params["handle"], "layer": step.params["layer"]})
            elif step.op == "ensure_layer":
                if known is None:
                    known = [(x.get("name") if isinstance(x, dict) else str(x))
                             for x in call("list_layers", None).get("layers", [])]
                if step.params["name"] not in known:
                    call("create_layer", {"name": step.params["name"]})
                    known.append(step.params["name"])
            elif step.op == "delete_layer":
                try:
                    call("delete_layer", {"name": step.params["name"]})
                except RuntimeError as exc:
                    layers_left.append(step.params["name"])
                    skipped.append({"step": "delete_layer", "name": step.params["name"], "why": str(exc)[:140]})
                    continue
            else:
                raise ValueError(f"Unknown review step: {step.op}")
            done += 1
        except RuntimeError as exc:
            if not step.optional:
                raise
            skipped.append({"step": step.op, "why": str(exc)[:140], **{k: str(v) for k, v in step.params.items()
                                                                       if k in ("handle", "name")}})
    return {"steps_done": done, "skipped": skipped, "layers_left": layers_left}


# ----- the live session the server hooks use -----

_ACTIVE: Session | None = None


def set_active(session: Session | None) -> None:
    global _ACTIVE
    _ACTIVE = session


def is_tracking() -> bool:
    return _ACTIVE is not None and _ACTIVE.log.review_on


def tracked_session(call: Call) -> Session | None:
    """The tracking session if it belongs to the drawing that is active now; None otherwise (the user switched)."""
    if not is_tracking():
        return None
    status = call("get_status", None)
    path = status.get("active_path") or ""
    return _ACTIVE if _ACTIVE is not None and str(_ACTIVE.drawing) == str(path) else None


def maybe_track_delete(call: Call, handle: str) -> dict[str, Any] | None:
    """Used by the erase path. None means review mode is off for this drawing, so the caller erases as usual."""
    session = tracked_session(call)
    return session.track_delete(handle) if session else None


def maybe_track_add(call: Call, tool_name: str, result: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    """Used after an add tool. Returns extra result fields: the round number, or a note if tracking failed."""
    if not tool_name.startswith(ADD_TOOLS):
        return {}
    handle = result.get("handle")
    if not isinstance(handle, str):
        return {}
    try:
        session = tracked_session(call)
        if session is None:
            return {}
        return session.track_add(handle, str(args.get("layer") or result.get("layer") or "0"))
    except Exception as exc:  # tracking must never turn a successful draw into an error
        return {"review_tracking": f"FAILED, this add is not tracked: {exc}"}


# ----- moves and edits -----

def _safely(work) -> dict[str, Any]:
    try:
        return work() or {}
    except Exception as exc:  # tracking must never turn a successful edit into an error
        return {"review_tracking": f"FAILED, this change is not tracked: {exc}"}


def layer_before(call: Call, handle: str) -> str | None:
    """The entity's layer before a change_layer, or None when it will not be tracked."""
    try:
        session = tracked_session(call)
        return str(call("query_properties", {"handle": handle}).get("layer") or "0") if session else None
    except Exception:
        return None


def attributes_before(call: Call, handle: str) -> dict[str, str] | None:
    try:
        if tracked_session(call) is None:
            return None
        rows = call("get_attributes", {"handle": handle}).get("attributes", [])
        return {str(r["tag"]): str(r.get("value", "")) for r in rows if not r.get("constant")}
    except Exception:
        return None


def track_transform(call: Call, params: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """After acad_transform: a copy is an add; a move, rotate, scale or mirror is a tracked move."""
    def work() -> dict[str, Any]:
        session = tracked_session(call)
        if session is None:
            return {}
        if params["op"] == "copy":
            new = result.get("handle")
            return session.track_add(new, str(result.get("layer") or "0")) if isinstance(new, str) else {}
        inverse = review.inverse_transform(params)
        if inverse is None:
            return {}
        return session.track_change(params["handle"], "move", [inverse], f"{params['op']} {params['handle']}")
    return _safely(work)


def track_layer_change(call: Call, handle: str, old_layer: str, new_layer: str) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        session = tracked_session(call)
        if session is None or old_layer == new_layer:
            return {}
        undo = {"method": "change_layer", "params": {"handle": handle, "layer": old_layer}}
        return session.track_change(handle, "edit", [undo], f"layer {old_layer} to {new_layer}")
    return _safely(work)


def track_attributes(call: Call, handle: str, old: dict[str, str], new: dict[str, str]) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        session = tracked_session(call)
        changed = {k: old[k] for k in new if k in old and old[k] != new[k]}
        if session is None or not changed:
            return {}
        undo = {"method": "set_attributes", "params": {"handle": handle, "values": changed}}
        return session.track_change(handle, "edit", [undo], f"attribute text on {handle}")
    return _safely(work)


MAX_TEXT_TRACKED = 200


def track_text_changes(call: Call, result: dict[str, Any]) -> dict[str, Any]:
    """After acad_change_text: each text item that changed becomes a tracked edit that can be put back."""
    def work() -> dict[str, Any]:
        session = tracked_session(call)
        items = result.get("items")
        if session is None or not isinstance(items, list) or not items:
            return {}
        done = 0
        for row in items[:MAX_TEXT_TRACKED]:
            undo = {"method": "restore_text", "params": {"handle": row["handle"], "text": row["before"]}}
            session.track_change(row["handle"], "edit", [undo], f"text on {row['handle']}")
            done += 1
        note = {"review_tracked": f"{done} text item(s)"}
        if len(items) > done:
            note["review_tracking"] = f"{len(items) - done} more text items changed but are NOT tracked (limit {MAX_TEXT_TRACKED})."
        return note
    return _safely(work)
