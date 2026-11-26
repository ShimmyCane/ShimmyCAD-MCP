"""Layer fixes in the guide builder: the cell 061 hatch, and the sheet outline labels. A stand-in records the calls."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import guide_samples  # noqa: E402
import make_guide_dwg_v3 as builder  # noqa: E402


class Recorder:
    def __init__(self, answers=None):
        self.calls, self.answers = [], answers or {}

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, kwargs))
            return self.answers.get(name, {"handle": f"H{len(self.calls)}"})

        return call

    def named(self, name):
        return [kwargs for called, kwargs in self.calls if called == name]


def test_cell_005_shows_every_high_priority_line_in_full():
    """The builder cuts long lines and drops lines past the eighth, so todo.md must fit."""
    shown = builder.high_priority_lines()
    assert shown == builder.high_priority_lines(limit=99, width=999)


def test_the_island_hatch_is_on_the_guide_hatch_layer():
    server = Recorder()
    guide_samples.draw(server, "g:hatch_islands", 0.0, 0.0, 0.0, Path("x.dwg"))
    assert [c["layer"] for c in server.named("acad_add_associative_hatch")] == ["G-GUIDE-HATCH-BLUE"]


def test_the_sheet_outline_and_its_label_move_together(monkeypatch):
    server = Recorder({"acad_add_sheet_outline": {"handle": "OUTLINE"},
                       "acad_list_entities": {"entities": [{"handle": "LABEL"}]},
                       "acad_get_geometry": {"items": []}})
    monkeypatch.setattr(builder, "server", server)
    monkeypatch.setattr(builder.gs, "ensure_layout", lambda *a, **k: None)
    try:
        builder.build_sheet_layout(builder.V5_SHEETS + 1, [], "TOPIC", [])
    except (KeyError, AttributeError, TypeError):
        pass  # later steps need a real drawing; the calls being checked come first
    moved = [(c["handle"], c["layer"]) for c in server.named("acad_change_layer")]
    assert moved[:2] == [("OUTLINE", "G-CELL-BORDER-NPLT"), ("LABEL", "G-CELL-BORDER-NPLT")]
    assert server.named("acad_list_entities") == [{"entity_type": "text", "layer": "SHIMMY_SHEET_OUTLINE"}]
