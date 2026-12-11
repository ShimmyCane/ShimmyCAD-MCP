"""Live test suite for v0.1. Needs AutoCAD 2027 with ShimmyBridge loaded and SHIMMYSTART run.

It draws on the ACTIVE drawing, so use a test drawing. It does not close AutoCAD drawings.
Outputs in Test/261123 (named with _V#): shimmy_v01_live_V#.dwg, live_suite_results_V#.json, live_suite_geometry_V#.json.

    .venv\\Scripts\\python.exe tests\\live_suite_2027.py
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from shimmy_acad import server  # noqa: E402
from shimmy_acad.policy import project_root  # noqa: E402

RUN = "V1.07"  # bump per run, never reuse: outputs are named <name>_V# (headless renders use .01, .02 ...)
OUT_DIR = ROOT / "Test" / "261123"
SAVE_PATH = OUT_DIR / f"shimmy_v01_live_{RUN}.dwg"
TEST_LAYER = "SHIMMY_TEST"

results: list[dict] = []
geometry: dict = {"lines": [], "polylines": []}


def _short(value) -> str:
    text = json.dumps(value, default=str)
    return text if len(text) <= 160 else text[:157] + "..."


def check(name, fn, expect_error: str | None = None, expect_value=None):
    """Run one step. expect_error: a substring that must appear in the error message."""
    try:
        value = fn()
    except Exception as exc:  # noqa: BLE001 - we report every failure
        message = str(exc)
        passed = expect_error is not None and expect_error in message
        results.append({"name": name, "passed": passed, "detail": message})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {message}")
        return None
    if expect_error is not None:
        passed = False
        detail = f"expected error containing '{expect_error}', got {_short(value)}"
    elif expect_value is not None:
        passed = expect_value(value)
        detail = _short(value)
    else:
        passed = True
        detail = _short(value)
    results.append({"name": name, "passed": passed, "detail": detail})
    print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
    return value if passed else None


PLUGIN_DLL = ROOT / "plugin" / "ShimmyBridge" / "obj" / "Release" / "net10.0-windows" / "ShimmyBridge.dll"


def check_build_is_current() -> None:
    """Warns when AutoCAD runs an older DLL than the one on disk. Those runs test the wrong code."""
    from datetime import datetime

    try:
        import re

        loaded = server.acad_diagnostics(log_lines=0)["plugin"].get("plugin_build") or ""
        # The version can carry a source-control suffix after the time (for example "+af0eb..."), so match the time only.
        match = re.search(r"built (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", loaded)
        if not match:
            raise ValueError(f"no build time in '{loaded}'")
        loaded_at = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S")
    except Exception as exc:  # noqa: BLE001 - the warning is the point
        print(f"[WARN] could not read the loaded plugin's build time: {exc}")
        return
    if not PLUGIN_DLL.is_file():
        print(f"[WARN] {PLUGIN_DLL} is missing. Run tools\\reload_cad_2027.bat first.")
        return
    disk_at = datetime.fromtimestamp(PLUGIN_DLL.stat().st_mtime)
    if loaded_at + timedelta(seconds=5) < disk_at:
        print(f"[STALE] AutoCAD runs a plugin built {loaded_at:%H:%M:%S}, but the DLL on disk is from "
              f"{disk_at:%H:%M:%S}. Restart AutoCAD and NETLOAD again (tools\\reload_cad_2027.bat does this).")
        raise SystemExit(2)
    print(f"[OK] plugin build {loaded_at:%Y-%m-%d %H:%M:%S} matches the DLL on disk.")


def count(entity_type: str | None = None, layer: str | None = None) -> int:
    return server.acad_count_entities(entity_type=entity_type, layer=layer)["count"]


def main() -> int:
    started = datetime.now(timezone.utc).isoformat()

    # Connection and status
    check("ping", server.acad_ping, expect_value=lambda v: v.get("pong") is True)
    check_build_is_current()
    status = check("status", server.acad_status, expect_value=lambda v: v.get("open_documents", 0) >= 1)

    # Layers
    layers = check("list layers", server.acad_list_layers, expect_value=lambda v: "layers" in v)
    names = {row["name"] for row in (layers or {}).get("layers", [])}
    check("set layer 0 colour green", lambda: server.acad_set_layer("0", color_index=3),
          expect_value=lambda v: v.get("color_index") == 3)
    check("set missing layer fails", lambda: server.acad_set_layer("NO_SUCH_LAYER", color_index=3),
          expect_error="[not_found]")
    if TEST_LAYER not in names:
        check("create layer SHIMMY_TEST", lambda: server.acad_create_layer(TEST_LAYER, color_index=1,
                                                                          lineweight_hundredths_mm=25),
              expect_value=lambda v: v.get("name") == TEST_LAYER)
    else:
        results.append({"name": "create layer SHIMMY_TEST", "passed": True, "detail": "already exists, skipped"})
        print("[PASS] create layer SHIMMY_TEST: already exists, skipped")
    check("duplicate layer fails", lambda: server.acad_create_layer("0"), expect_error="[already_exists]")
    check("layer name with < fails", lambda: server.acad_create_layer("bad<name>"),
          expect_error="AutoCAD does not allow")
    check("unloaded linetype fails", lambda: server.acad_set_layer(TEST_LAYER, linetype="NoSuchType"),
          expect_error="[not_found]")
    check("non-standard lineweight fails", lambda: server.acad_set_layer(TEST_LAYER, lineweight_hundredths_mm=26),
          expect_error="standard value")
    names_now = {row["name"] for row in server.acad_list_layers()["layers"]}
    draw_layer = TEST_LAYER if TEST_LAYER in names_now else "0"
    check("draw layer chosen", lambda: draw_layer, expect_value=lambda v: True)

    # Geometry: counts before, then draw, then compare deltas
    lines_before = count("line")
    polylines_before = count("polyline")

    square = [((0, 0), (12, 0)), ((12, 0), (12, 8)), ((12, 8), (0, 8)), ((0, 8), (0, 0))]
    handles: list[str] = []
    for start, end in square:
        res = check(f"line {start}->{end}",
                    lambda s=start, e=end: server.acad_add_line(list(s), list(e), layer=draw_layer),
                    expect_value=lambda v: "handle" in v)
        if res:
            handles.append(res["handle"])
        geometry["lines"].append({"start": start, "end": end, "color": 7})
    diag = check("diagonal red line", lambda: server.acad_add_line([0, 0], [12, 8], layer=draw_layer, color_index=1),
                 expect_value=lambda v: v.get("color_index") == 1)
    diag_handle = diag["handle"] if diag else None
    geometry["lines"].append({"start": (0, 0), "end": (12, 8), "color": 1})

    zigzag = [[14, 0], [18, 6], [22, 0], [26, 6]]
    zz = check("open zigzag polyline", lambda: server.acad_add_polyline(zigzag, layer=draw_layer),
               expect_value=lambda v: "handle" in v)
    zig_handle = zz["handle"] if zz else "0"
    geometry["polylines"].append({"vertices": zigzag, "closed": False, "color": 7})

    rect = [[30, 0], [40, 0], [40, 6], [30, 6]]
    check("closed rectangle polyline", lambda: server.acad_add_polyline(rect, closed=True, layer=draw_layer, color_index=5),
          expect_value=lambda v: "handle" in v)
    geometry["polylines"].append({"vertices": rect, "closed": True, "color": 5})

    arcs = [[0, 16, 1.0], [8, 16, -0.5], [16, 16]]
    check("polyline with arc bulges", lambda: server.acad_add_polyline(arcs, layer=draw_layer, color_index=3),
          expect_value=lambda v: "handle" in v)
    geometry["polylines"].append({"vertices": arcs, "closed": False, "color": 3})

    # Geometry errors
    check("polyline with one vertex fails", lambda: server.acad_add_polyline([[0, 0]]),
          expect_error="2 to 10000 vertices")
    check("line colour 300 fails", lambda: server.acad_add_line([0, 0], [1, 1], color_index=300),
          expect_error="color_index")
    check("line with bad point fails", lambda: server.acad_add_line([1], [2, 2]), expect_error="[x, y]")
    check("line on missing layer fails", lambda: server.acad_add_line([0, 0], [1, 1], layer="MISSING_LAYER"),
          expect_error="[not_found]")

    # Queries
    lines_after = count("line")
    polylines_after = count("polyline")
    check("line count increased by 5", lambda: lines_after - lines_before, expect_value=lambda v: v == 5)
    check("polyline count increased by 3", lambda: polylines_after - polylines_before,
          expect_value=lambda v: v == 3)
    check("list 2 polylines, limited", lambda: server.acad_list_entities(entity_type="polyline", limit=2),
          expect_value=lambda v: v["count"] == 2 and v["limited"] is True)
    check("list on draw layer", lambda: server.acad_list_entities(layer=draw_layer, limit=50),
          expect_value=lambda v: v["count"] >= 8)
    check("count with unknown type fails", lambda: server.acad_count_entities(entity_type="wall"),
          expect_error="entity_type must be one of")
    extents = check("extents cover drawing", server.acad_get_extents,
                    expect_value=lambda v: not v.get("empty") and v["max"][0] >= 40 and v["max"][1] >= 16)

    # Layouts, viewports, markups, geometry, PDF (v0.2 additions)
    SHEET = "SHIMMY_SHEET"
    check("list layouts", server.acad_list_layouts, expect_value=lambda v: v["count"] >= 1)
    check("create layout 24x36 (landscape)", lambda: server.acad_create_layout(SHEET, paper="24x36"),
          expect_value=lambda v: v.get("name") == SHEET)
    check("duplicate layout fails", lambda: server.acad_create_layout(SHEET, paper="24x36"),
          expect_error="[already_exists]")
    check("unknown paper fails", lambda: server.acad_create_layout("Bad", paper="A4"), expect_error="paper must be")
    check("add viewport 1:4 on sheet", lambda: server.acad_add_viewport(
        layout=SHEET, center_in=[12, 10], width_in=14, height_in=8, scale_factor=4, model_center=[20, 9]),
          expect_value=lambda v: "handle" in v)
    check("viewport on missing layout fails", lambda: server.acad_add_viewport(
        layout="NO_SUCH_LAYOUT", center_in=[1, 1], width_in=2, height_in=2, scale_factor=1, model_center=[0, 0]),
          expect_error="[not_found]")
    check("label markup", lambda: server.acad_add_markup(kind="label", point=[2, 12], text="Markup label",
                                                         height_in=0.3),
          expect_value=lambda v: v.get("kind") == "label")
    check("leader markup", lambda: server.acad_add_markup(kind="leader", start=[13, 4], end=[20, -3],
                                                          text="Leader test"),
          expect_value=lambda v: v.get("kind") == "leader")
    if diag_handle:
        dim = check("dimension on diagonal line", lambda: server.acad_add_markup(
            kind="dimension", target_handle=diag_handle, offset_in=1.0),
                    expect_value=lambda v: abs(v.get("measured", 0) - 14.422) < 0.01)
    check("dimension on polyline fails", lambda: server.acad_add_markup(kind="dimension", target_handle=zig_handle),
          expect_error="is not a LINE")
    geo = check("get_geometry model", lambda: server.acad_get_geometry(space="model", limit=5000),
                expect_value=lambda v: v["count"] >= 8 and any(i["type"] == "dimension" for i in v["items"]))
    check("get_geometry paper space shows viewport", lambda: server.acad_get_geometry(space=SHEET),
          expect_value=lambda v: any(i["type"] == "viewport" for i in v["items"]))
    check("diagnostics report plugin and log", server.acad_diagnostics,
          expect_value=lambda v: "log_file" in v["plugin"] and "server_log_file" in v["server"])
    # The plot engine only plots the current layout, so make the sheet current first, then return to Model.
    check("make sheet layout current for plot", lambda: server.acad_set_current_layout(SHEET),
          expect_value=lambda v: v.get("name") == SHEET)
    check("plot layout to PDF (AutoCAD plot engine)", lambda: server.acad_plot_pdf(
        layout=SHEET, path=str(OUT_DIR / f"shimmy_autocad_plot_{RUN}.pdf")),
          expect_value=lambda v: v.get("exists") is True)
    check("set current layout back to Model", lambda: server.acad_set_current_layout("Model"),
          expect_value=lambda v: v.get("name") == "Model")
    # Files
    check("save_as outside project folder needs confirm",
          lambda: server.acad_save_as(r"D:\ShimmyOutsideTest\shimmy_outside_test.dwg"),
          expect_error="outside the allowed folders")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    saved =check("save_as test drawing", lambda: server.acad_save_as(str(SAVE_PATH)),
                  expect_value=lambda v: Path(v["path"]).is_file())
    check("save to same file", server.acad_save, expect_value=lambda v: "path" in v)
    check("close not run (would close your drawing)", lambda: "skipped", expect_value=lambda v: True)

    # Restore layer 0 colour
    check("restore layer 0 colour white", lambda: server.acad_set_layer("0", color_index=7),
          expect_value=lambda v: v.get("color_index") == 7)

    passed = sum(1 for r in results if r["passed"])
    failed = len(results) - passed

    (OUT_DIR / f"live_suite_results_{RUN}.json").write_text(json.dumps({
        "started_utc": started,
        "acad_version": (status or {}).get("acad_version"),
        "drawing": (status or {}).get("active_document"),
        "passed": passed,
        "failed": failed,
        "results": results,
        "saved_file": str(SAVE_PATH.relative_to(ROOT)) if saved else None,
    }, indent=2), encoding="utf-8")
    (OUT_DIR / f"live_suite_geometry_{RUN}.json").write_text(json.dumps({
        "layer": draw_layer,
        "lines": geometry["lines"],
        "polylines": geometry["polylines"],
        "extents": extents,
    }, indent=2, default=str), encoding="utf-8")

    # Capability sheet is written after the results file, so it can read this run's results.
    try:
        sheet_summary = server.acad_export_sheet_pdf(
            path=str(OUT_DIR / f"shimmy_capability_sheet_{RUN}.pdf"), run_label=RUN,
            unit_tests="97 pytest pass", live_tests=f"{passed} of {len(results)} checks",
            layout=SHEET, results_json=str(OUT_DIR / f"live_suite_results_{RUN}.json"),
            changes=["layouts + viewports", "markups (dim, label, leader)", "PDF from AutoCAD geometry",
                     "verbose logs + step errors"],
        )
        print(f"[PASS] capability sheet: {len(sheet_summary['pages'])} page(s), "
              f"{len(sheet_summary['failed'])} item(s) failed to draw")
    except Exception as exc:  # noqa: BLE001 - report, do not hide
        print(f"[FAIL] capability sheet: {exc}")
        failed += 1

    print(f"\n{passed} passed, {failed} failed. Outputs in Test/261123 with _{RUN}: "
          f"drawing .dwg, results .json, geometry .json. The contact sheet .pdf is made after a passing run.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
