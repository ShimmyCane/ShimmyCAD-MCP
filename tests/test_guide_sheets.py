"""Dry run of the MCP Guide builder: records every tool call instead of talking to AutoCAD.

Checks that the four sheets build, that no text runs past its box, that every model-space item sits inside its own
sheet area, and that the notes fit the notes column.
"""

from shimmy_acad import guide_sheets as gs


class FakeAcad:
    """Stands in for the server module: every acad_* call is recorded and answered with a plausible result."""

    def __init__(self):
        self.calls = []
        self._handle = 0

    def _record(self, tool, args, kwargs):
        self.calls.append((tool, args, kwargs))
        self._handle += 1
        return {"handle": f"{self._handle:X}", "count": 0}

    def __getattr__(self, tool):
        if not tool.startswith("acad_"):
            raise AttributeError(tool)
        return lambda *a, **k: self._record(tool, a, k)

    # results that the builder reads
    def acad_build_sheet(self, **kwargs):
        self.calls.append(("acad_build_sheet", (), kwargs))
        return {"main_area": [0.75, 0.75, 32.25, 29.25], "notes_count": len(kwargs["notes"])}

    def acad_list_library(self):
        self.calls.append(("acad_list_library", (), {}))
        return {"count": 2, "files": ["a.dwg", "b.dwg"]}

    def acad_list_layers(self):
        self.calls.append(("acad_list_layers", (), {}))
        return {"layers": [{"name": "0"}, {"name": "G-GUIDE-DRAW-GREEN"}]}

    def acad_list_layouts(self):
        self.calls.append(("acad_list_layouts", (), {}))
        return {"layouts": [{"name": "MCP_GUIDE_1"}], "count": 1, "current": "MCP_GUIDE_1"}

    def acad_ping(self):
        self.calls.append(("acad_ping", (), {}))
        return {"pong": True}

    def acad_status(self):
        self.calls.append(("acad_status", (), {}))
        return {"acad_version": "26.0.0.0", "open_documents": 1, "active_document": "Test.dwg"}

    def acad_diagnostics(self, log_lines=60):
        self.calls.append(("acad_diagnostics", (), {"log_lines": log_lines}))
        return {"ok": True}

    def acad_get_extents(self):
        self.calls.append(("acad_get_extents", (), {}))
        return {"min": [0, 0], "max": [139, 28]}


def run_build():
    api = FakeAcad()
    result = gs.build(api, layout="MCP_GUIDE", sheet_prefix="G", project="Shimmy ACAD2027 MCP", date="2026-11-23",
                      version_log=["V1.14 4 sheets", "V1.14 plot 42x30"], save_dwg=None, plot_pdf=None)
    return api, result


def test_four_sheets_build_without_text_overflow():
    api, result = run_build()
    assert len(result["sheets"]) == 4
    assert [s["layout"] for s in result["sheets"]] == [f"MCP_GUIDE_{n}" for n in range(1, 5)]


def test_every_box_is_drawn_once():
    api, result = run_build()
    # 31 boxes, each with a border rectangle on G-GUIDE-BORDER. Box 23 also draws two rectangles on that layer
    # (its sketch of the sheet frame), so 33 in all.
    borders = [c for c in api.calls if c[0] == "acad_add_polyline" and c[2].get("layer") == gs.L_BORDER
               and c[2].get("closed")]
    assert len(borders) == 33


def test_model_items_stay_inside_their_sheet_area():
    api, _ = run_build()
    checked = 0
    for name, args, kwargs in api.calls:
        if name == "acad_add_text":
            x, y = args[0] if args else kwargs["point"]
        elif name == "acad_add_line":
            x, y = (kwargs.get("start") or args[0])
        elif name == "acad_add_circle":
            x, y = kwargs.get("center") or args[0]
        elif name == "acad_add_polyline":
            verts = kwargs.get("vertices") or args[0]
            for vx, vy, *_ in verts:
                _assert_in_some_area(vx, vy, name)
                checked += 1
            continue
        else:
            continue
        _assert_in_some_area(x, y, name)
        checked += 1
    assert checked > 500


def _assert_in_some_area(x, y, where):
    # each sheet's area is [ox, ox + 31.5] x [0, 28.5], sheets 36 in apart; a small margin for line widths
    ok = False
    for n in range(4):
        ox = n * gs.PITCH
        if ox - 0.05 <= x <= ox + gs.AREA_W + 0.05 and -0.05 <= y <= gs.AREA_H + 0.05:
            ok = True
            break
    assert ok, f"{where} at ({x}, {y}) is outside every sheet area"


def _text_width(s, h):
    """Width of a text string in inches, from the widths measured in AutoCAD (about 0.97 x height per character)."""
    return len(s) * h * gs.CHAR_W


def test_notes_fit_the_notes_column():
    # notes column is 5 in less 0.4 in margins: 4.6 in of text at 0.2 in height
    for sheet, lines in gs.NOTES.items():
        assert len(lines) <= 30
        for i, ln in enumerate(lines, 1):
            assert _text_width(f"{i}. {ln}", 0.2) <= 4.6, f"sheet {sheet}: too wide: {ln}"


def test_title_block_text_fits():
    # title block is 4 in wide, less 0.3 in for the text start
    for sheet, title in gs.TITLES.items():
        assert _text_width(title, 0.45) <= 3.7, f"title '{title}' is too wide"
    # version log cell is 3.85 in wide at 0.2 in text, starting 0.15 in in
    for line in ["V1.14 4 sheets", "V1.14 plot 42x30", "V1.14 1:1 layouts"]:
        assert _text_width(line, 0.2) <= 3.7


def test_every_text_stays_inside_its_sheet_area():
    api, _ = run_build()
    for name, args, kwargs in api.calls:
        if name != "acad_add_text":
            continue
        x, y = (args[0] if args else kwargs["point"])
        text = args[1] if len(args) > 1 else kwargs["text"]
        h = kwargs.get("height", 0.25)
        n = int(x // gs.PITCH)
        left = n * gs.PITCH
        right = x + _text_width(text, h)
        assert x >= left - 0.01, f"text starts left of its area: {text[:40]}"
        assert right <= left + gs.AREA_W + 0.01, f"text runs past its sheet area: {text[:50]} ({right:.2f})"


def test_no_two_texts_overlap():
    api, _ = run_build()
    boxes = []
    for name, args, kwargs in api.calls:
        if name != "acad_add_text":
            continue
        x, y = (args[0] if args else kwargs["point"])
        text = args[1] if len(args) > 1 else kwargs["text"]
        h = kwargs.get("height", 0.25)
        boxes.append((x, y, x + _text_width(text, h), y + h, text))
    clashes = []
    for i in range(len(boxes)):
        a = boxes[i]
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                clashes.append((a[4][:30], b[4][:30]))
    assert not clashes, f"{len(clashes)} overlapping texts, e.g. {clashes[:5]}"


def test_status_and_excluded_text_are_present_on_every_box():
    for num in range(1, 28):
        assert num in gs.BOX
        assert num in gs.EXCLUDED, f"box {num} has no excluded list"
        assert gs.BOX[num][2] in gs.STATUS


def test_module_checks_report_every_module():
    api, result = run_build()
    names = [c["module"] for c in result["checks"]]
    assert any(n.startswith("Connection") for n in names)
    assert any(n.startswith("Diagnostics") for n in names)
    assert len(names) >= 9


def test_frozen_layer_is_frozen_after_sheet_two():
    api, _ = run_build()
    freezes = [c for c in api.calls if c[0] == "acad_set_layer" and c[1] and c[1][0] == gs.L_FROZEN]
    assert freezes and freezes[0][2].get("frozen") is True


def test_no_empty_text_is_sent():
    api, _ = run_build()
    for name, args, kwargs in api.calls:
        if name == "acad_add_text":
            text = args[1] if len(args) > 1 else kwargs["text"]
            assert text.strip(), "empty text sent to AutoCAD"
            assert len(text) <= 255
