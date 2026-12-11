"""Review mode: the rules for tracked changes. No AutoCAD calls here.

The AutoCAD plugin does the drawing work. This module decides layer names, round numbers, what the change log
holds, which layers to freeze, and the ordered steps that accept or reject a change. Each step is a plugin
operation, so a test can check the whole plan without AutoCAD. See docs/REVIEW_MODE.md.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = 1

# Layer names. The delete prefix was confirmed as MCP on 2026-12-03. The cloud prefix is MCP-NEW-REV-CLOUD, confirmed 2026-12-04.
# Change a prefix here (and in the tests) before any drawing uses review mode.
DELETE_PREFIX = "MCP-DELETE"
CLOUD_PREFIX = "MCP-NEW-REV-CLOUD"
DELETE_LAYER = re.compile(r"^MCP-DELETE-(\d{4}-\d{2}-\d{2})-(\d+)$")
CLOUD_LAYER = re.compile(r"^MCP-NEW-REV-CLOUD-(\d+)$")

OPEN = "open"
ACCEPTED = "accepted"
REJECTED = "rejected"


def delete_layer_name(day: dt.date, round_no: int) -> str:
    """MCP-DELETE-2026-11-28-1: the date, then the round number, which counts up through the drawing."""
    return f"{DELETE_PREFIX}-{day:%Y-%m-%d}-{round_no}"


def cloud_layer_name(round_no: int) -> str:
    """MCP-NEW-REV-CLOUD-1: the round number only."""
    return f"{CLOUD_PREFIX}-{round_no}"


def next_round(layer_names: list[str], pattern: re.Pattern[str], group: int) -> int:
    """One more than the highest round already used by a layer in the drawing. Gaps are not filled."""
    numbers = []
    for name in layer_names:
        match = pattern.match(name)
        if match:
            numbers.append(int(match[group]))
    return max(numbers, default=0) + 1


def is_review_layer(name: str) -> bool:
    return bool(DELETE_LAYER.match(name) or CLOUD_LAYER.match(name))


def branch_name(stem: str, action: str, when: dt.datetime) -> str:
    """The file saved on each toggle: <stem>_BRANCH-review-on-20261128-1630 (no extension; the caller adds .dwg)."""
    if action not in ("on", "off"):
        raise ValueError("action must be 'on' or 'off'")
    return f"{stem}_BRANCH-review-{action}-{when:%Y%m%d-%H%M}"


def log_path_for(drawing: Path) -> Path:
    """The change log sits beside the drawing: Plan.dwg -> Plan.review-log.json."""
    return drawing.with_name(f"{drawing.stem}.review-log.json")


@dataclass
class Item:
    """One tracked entity. For a delete, `layer` is where it was before the delete. For an add, it is the layer it
    was drawn on, and `cloud` is the handle of the rev cloud drawn round it."""

    handle: str
    op: str  # "delete", "add", "move" (moved, rotated, scaled, mirrored) or "edit" (layer or attribute text changed)
    layer: str
    cloud: str | None = None
    undo: list[dict[str, Any]] = field(default_factory=list)  # plug-in calls that put a move or edit back
    detail: str = ""  # what changed, in a few words

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"handle": self.handle, "op": self.op, "layer": self.layer}
        if self.cloud:
            out["cloud"] = self.cloud
        if self.undo:
            out["undo"] = self.undo
        if self.detail:
            out["detail"] = self.detail
        return out


@dataclass
class Round:
    """One tracked command. It can hold deletes, adds, or both."""

    number: int
    created: str  # ISO 8601 local time
    delete_layer: str | None = None
    cloud_layer: str | None = None
    status: str = OPEN
    items: list[Item] = field(default_factory=list)
    label: str = ""  # what the user asked for, in a few words
    clouds_drawn: bool = False

    def deletes(self) -> list[Item]:
        return [i for i in self.items if i.op == "delete"]

    def adds(self) -> list[Item]:
        return [i for i in self.items if i.op == "add"]

    def moves(self) -> list[Item]:
        return [i for i in self.items if i.op == "move"]

    def edits(self) -> list[Item]:
        return [i for i in self.items if i.op == "edit"]

    def changes(self) -> list[Item]:
        """Everything that gets a rev cloud: adds, moves and edits. Deletes do not; they sit on their own layer."""
        return [i for i in self.items if i.op != "delete"]

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"round": self.number, "created": self.created, "status": self.status,
                               "label": self.label, "clouds_drawn": self.clouds_drawn,
                               "items": [i.to_json() for i in self.items]}
        if self.delete_layer:
            out["delete_layer"] = self.delete_layer
        if self.cloud_layer:
            out["cloud_layer"] = self.cloud_layer
        return out


# The plug-in calls an undo step may make. The log is a file on disk, so it is not trusted to name any method.
UNDO_METHODS = frozenset({"transform_entity", "change_layer", "set_attributes", "restore_text"})
UNDO_TRANSFORMS = frozenset({"move", "rotate", "scale", "mirror"})


def check_undo(call: dict[str, Any]) -> None:
    """Refuse an undo call that is not one of the few the review log may make."""
    method = call.get("method")
    params = call.get("params")
    if method not in UNDO_METHODS or not isinstance(params, dict):
        raise RuntimeError(f"The change log asks for '{method}', which review mode never does. Left alone.")
    if method == "transform_entity" and params.get("op") not in UNDO_TRANSFORMS:
        raise RuntimeError("The change log asks for a transform that is not an undo. Left alone.")


def inverse_transform(params: dict[str, Any]) -> dict[str, Any] | None:
    """The transform_entity call that undoes `params` (a move, rotate, scale or mirror). None if there is none."""
    op = params.get("op")
    if op == "move":
        inv = {"op": "move", "dx": -float(params.get("dx", 0)), "dy": -float(params.get("dy", 0))}
        if "dz" in params:
            inv["dz"] = -float(params["dz"])
    elif op == "rotate":
        inv = {"op": "rotate", "base": params["base"], "angle_deg": -float(params["angle_deg"])}
    elif op == "scale":
        inv = {"op": "scale", "base": params["base"], "factor": 1.0 / float(params["factor"])}
    elif op == "mirror":
        inv = {"op": "mirror", "p1": params["p1"], "p2": params["p2"]}  # mirroring twice puts it back
    else:
        return None
    return {"method": "transform_entity", "params": {"handle": params["handle"], **inv}}


@dataclass
class Step:
    """One plugin operation. `optional` steps are skipped, and reported, when the entity is no longer there."""

    op: str  # erase, change_layer, ensure_layer, delete_layer, freeze_layer, thaw_layer, set_current_layer, undo
    params: dict[str, Any]
    optional: bool = False


class ChangeLog:
    """The review state of one drawing: whether review mode is on, and every round since it was first turned on."""

    def __init__(self, drawing: str, review_on: bool = False, rounds: list[Round] | None = None) -> None:
        self.drawing = drawing
        self.review_on = review_on
        self.rounds: list[Round] = rounds or []

    # ----- storage -----
    @classmethod
    def load(cls, path: Path) -> ChangeLog:
        if not path.is_file():
            return cls(drawing=path.name.replace(".review-log.json", ".dwg"))
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != SCHEMA:
            raise ValueError(f"{path.name}: unknown change log schema {data.get('schema')!r}")
        rounds = [
            Round(number=r["round"], created=r["created"], status=r["status"],
                  label=r.get("label", ""), clouds_drawn=bool(r.get("clouds_drawn")),
                  delete_layer=r.get("delete_layer"), cloud_layer=r.get("cloud_layer"),
                  items=[Item(handle=i["handle"], op=i["op"], layer=i["layer"], cloud=i.get("cloud"),
                              undo=list(i.get("undo", [])), detail=i.get("detail", ""))
                         for i in r["items"]])
            for r in data.get("rounds", [])
        ]
        return cls(drawing=data["drawing"], review_on=bool(data.get("review_on")), rounds=rounds)

    def save(self, path: Path) -> None:
        data = {"schema": SCHEMA, "drawing": self.drawing, "review_on": self.review_on,
                "rounds": [r.to_json() for r in self.rounds]}
        tmp = path.with_suffix(".json.part")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)

    # ----- queries -----
    def open_rounds(self) -> list[Round]:
        return [r for r in self.rounds if r.status == OPEN]

    def freeze_before(self, current: Round) -> list[str]:
        """Layers to freeze when `current` starts: every older open round's delete and cloud layers."""
        layers = []
        for r in self.open_rounds():
            if r.number >= current.number:
                continue
            layers += [name for name in (r.delete_layer, r.cloud_layer) if name]
        return layers

    # ----- recording -----
    def start_round(self, existing_layers: list[str], day: dt.date, now: dt.datetime,
                    deletes: bool, adds: bool) -> Round:
        """Open a round for a tracked command. Only the layers the command needs are made."""
        if not self.review_on:
            raise RuntimeError("Review mode is off. Turn it on first, so that the change is tracked.")
        number = len(self.rounds) + 1
        round_ = Round(number=number, created=now.isoformat(timespec="seconds"))
        if deletes:
            round_.delete_layer = delete_layer_name(
                day, next_round(existing_layers, DELETE_LAYER, 2))
        if adds:
            round_.cloud_layer = cloud_layer_name(next_round(existing_layers, CLOUD_LAYER, 1))
        self.rounds.append(round_)
        return round_

    def ensure_delete_layer(self, round_: Round, existing_layers: list[str], day: dt.date) -> str:
        """The round's delete layer, named on first use so a round with no deletes never makes one."""
        if not round_.delete_layer:
            round_.delete_layer = delete_layer_name(day, next_round(existing_layers, DELETE_LAYER, 2))
        return round_.delete_layer

    def ensure_cloud_layer(self, round_: Round, existing_layers: list[str]) -> str:
        if not round_.cloud_layer:
            round_.cloud_layer = cloud_layer_name(next_round(existing_layers, CLOUD_LAYER, 1))
        return round_.cloud_layer

    def current_round(self) -> Round | None:
        """The newest open round, if there is one."""
        open_ = self.open_rounds()
        return open_[-1] if open_ else None

    def record(self, round_: Round, item: Item) -> None:
        if round_.status != OPEN:
            raise RuntimeError(f"Round {round_.number} is {round_.status}; it cannot take changes.")
        if item.op == "delete" and not round_.delete_layer:
            raise RuntimeError("This round has no delete layer.")
        if item.op != "delete" and not round_.cloud_layer:
            raise RuntimeError("This round has no cloud layer.")
        round_.items.append(item)

    def set_review(self, on: bool) -> None:
        self.review_on = on

    def find(self, number: int) -> Round:
        for r in self.rounds:
            if r.number == number:
                return r
        raise KeyError(f"No round {number} in the change log.")


# ----- plans -----

def plan_accept(log: ChangeLog, round_numbers: list[int] | None = None) -> list[Step]:
    """Accept open rounds (all by default). Deleted entities are erased; rev clouds are removed; the layers go.
    Accepting an add, move or edit only removes its cloud, because the work stays."""
    rounds = log.open_rounds() if round_numbers is None else [log.find(n) for n in round_numbers]
    steps: list[Step] = []
    for r in rounds:
        if r.status != OPEN:
            raise RuntimeError(f"Round {r.number} is {r.status}.")
        for item in r.deletes():
            steps.append(Step("erase", {"handle": item.handle, "expect_layer": r.delete_layer}, optional=True))
        if r.delete_layer:
            steps.append(Step("delete_layer", {"name": r.delete_layer}, optional=True))
        for cloud in dict.fromkeys(i.cloud for i in r.changes() if i.cloud):  # each cloud once, in order
            steps.append(Step("erase", {"handle": cloud}, optional=True))
        if r.cloud_layer:
            steps.append(Step("delete_layer", {"name": r.cloud_layer}, optional=True))
    return steps


def plan_reject(log: ChangeLog, round_numbers: list[int] | None = None) -> list[Step]:
    """Undo rounds, newest first. The rounds must be the newest open ones: an older round cannot be undone while a
    newer one changed the same entities. Deletes go back to their layer; adds are erased; moves and edits are undone."""
    open_rounds = log.open_rounds()
    if round_numbers is None:
        rounds = list(reversed(open_rounds))
    else:
        wanted = set(round_numbers)
        for n in wanted:
            if log.find(n).status != OPEN:
                raise RuntimeError(f"Round {n} is {log.find(n).status}.")
        newest =[r.number for r in open_rounds][-len(wanted):] if wanted else []
        if set(newest) != wanted:
            raise RuntimeError("Only the newest open rounds can be rejected. Reject the newer rounds first.")
        rounds = [log.find(n) for n in sorted(wanted, reverse=True)]
    steps: list[Step] = []
    for r in rounds:
        if r.status != OPEN:
            raise RuntimeError(f"Round {r.number} is {r.status}.")
        for item in reversed(r.items):  # newest first, so each change is undone on top of the state it left
            if item.op == "delete":
                steps.append(Step("ensure_layer", {"name": item.layer}))
                steps.append(Step("change_layer", {"handle": item.handle, "layer": item.layer}, optional=True))
            elif item.op == "add":
                steps.append(Step("erase", {"handle": item.handle}, optional=True))
            else:  # move or edit: run its recorded undo calls, last first
                for call in reversed(item.undo):
                    steps.append(Step("undo", {"handle": item.handle, **call}, optional=True))
        for cloud in dict.fromkeys(i.cloud for i in r.changes() if i.cloud):
            steps.append(Step("erase", {"handle": cloud}, optional=True))
        if r.cloud_layer:
            steps.append(Step("delete_layer", {"name": r.cloud_layer}, optional=True))
        if r.delete_layer:
            steps.append(Step("delete_layer", {"name": r.delete_layer}, optional=True))
    return steps


def mark(log: ChangeLog, round_numbers: list[int] | None, status: str) -> None:
    """Set the status of the rounds a plan covered. Call it only after the plan has run."""
    rounds = log.open_rounds() if round_numbers is None else [log.find(n) for n in round_numbers]
    for r in rounds:
        r.status = status
