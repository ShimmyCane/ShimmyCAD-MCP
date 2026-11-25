"""Headless: render the capability sheet from a saved live run. No AutoCAD needed.

Reads Test/261123/live_suite_geometry_<RUN>.json and live_suite_results_<RUN>.json, writes a sheet with a new
increment label. Never overwrites: refuses if the output already exists.

    .venv\\Scripts\\python.exe tests\\render_from_results.py --run V1.02 --label V1.02.01
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from shimmy_acad import sheet  # noqa: E402

OUT_DIR = ROOT / "Test" / "261123"


def items_from_suite_geometry(geo: dict) -> list[dict]:
    """The live suite stores lines and polylines as its own inputs. Convert them to the sheet's item format."""
    items = []
    for i, line in enumerate(geo.get("lines", [])):
        items.append({"type": "line", "handle": f"line{i}", "color_index": line.get("color", 7),
                      "start": line["start"], "end": line["end"]})
    for i, pl in enumerate(geo.get("polylines", [])):
        items.append({"type": "polyline", "handle": f"pl{i}", "color_index": pl.get("color", 7),
                      "closed": pl.get("closed", False), "vertices": pl["vertices"]})
    return items


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="the run whose files to read, e.g. V1.02")
    parser.add_argument("--label", required=True, help="the increment to write, e.g. V1.02.01")
    args = parser.parse_args()

    pdf_path = OUT_DIR / f"shimmy_capability_sheet_{args.label}.pdf"
    if pdf_path.exists():
        print(f"Refusing to overwrite {pdf_path.name}. Pick the next increment.")
        return 1

    geo_file = OUT_DIR / f"live_suite_geometry_{args.run}.json"
    res_file = OUT_DIR / f"live_suite_results_{args.run}.json"
    geo = json.loads(geo_file.read_text(encoding="utf-8"))
    res = json.loads(res_file.read_text(encoding="utf-8"))
    results = res.get("results", [])

    model = {"space": "model", "count": 0, "items": items_from_suite_geometry(geo)}
    model["count"] = len(model["items"])
    passed, total = res.get("passed", 0), len(results)
    meta = {
        "title": f"Shimmy ACAD2027 MCP {args.label} capability sheet",
        "subtitle": f"Headless render of live run {args.run}",
        "run_label": args.label,
        "log_rows": [
            f"Sheet      {args.label}",
            f"Source     live run {args.run}",
            f"Drawing    {str(res.get('drawing', '-'))[:22]}",
            f"Live tests {passed} of {total} checks",
            "Render     headless (no AutoCAD)",
        ],
    }
    summary = sheet.render_sheet(model, pdf_path, meta, results=results)
    print(f"Wrote {pdf_path}")
    print(f"Pages: {[p['name'] for p in summary['pages']]}  drawn: {summary['total_drawn']}  "
          f"failed: {summary['failed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
