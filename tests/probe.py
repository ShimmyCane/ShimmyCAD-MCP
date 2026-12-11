"""Low-level probe for the ShimmyBridge plugin. Sends raw bridge methods and prints or saves the replies.

Needs AutoCAD running with ShimmyBridge loaded and SHIMMYSTART run. It draws on the ACTIVE drawing,
so use a test drawing.

    .venv\\Scripts\\python.exe tests\\probe.py methods
        List the bridge methods the plugin knows.

    .venv\\Scripts\\python.exe tests\\probe.py call <method> ["{json params}"]
        Send one call and print the raw reply, for example:
        tests\\probe.py call count_entities "{\\"entity_type\\": \\"line\\"}"

    .venv\\Scripts\\python.exe tests\\probe.py run [tests\\probe_cases.json]
        Run a case file. Writes Test\\probe\\probe_<UTC stamp>.json with every request, reply and timing.
        Each case: {"name", "method", "params", "expect_error": optional code, "skip": optional bool,
        "save": optional {"name": "reply key"}}. A saved value is used in later cases as "$name".
        Add --only TEXT to run just the cases whose name contains TEXT.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from shimmy_acad.bridge_client import BridgeClient, BridgeError, BridgeUnavailable  # noqa: E402

OUT_DIR = ROOT / "Test" / "probe"
DEFAULT_CASES = ROOT / "tests" / "probe_cases.json"

# Keep in step with plugin/ShimmyBridge/Handlers.cs Dispatch().
METHODS = [
    "ping", "get_status", "open_drawing", "save_drawing", "save_as", "close_drawing",
    "create_layer", "set_layer", "list_layers", "add_line", "add_polyline", "add_spline",
    "load_linetype", "add_circle", "add_polyarc", "offset_entity", "list_entities",
    "count_entities", "get_extents", "list_layouts", "create_layout", "set_current_layout",
    "add_viewport", "add_sheet_text", "add_sheet_outline", "build_sheet", "layout_info",
    "add_markup", "get_geometry", "plot_pdf", "diagnose", "transform_entity", "insert_block",
    "list_blocks", "get_attributes", "set_attributes", "list_file_blocks", "import_block",
    "add_hatch", "add_text",
]
# The untested stub handlers are listed in server/shimmy_acad/stub_specs.py (run: probe.py run tests/stub_cases.json).


def _send(client: BridgeClient, method: str, params: dict) -> dict:
    """Return a dict with ok, reply or error, and elapsed_ms. Never raises for bridge errors."""
    started = time.perf_counter()
    entry: dict = {"method": method, "params": params}
    try:
        entry["ok"] = True
        entry["reply"] = client.call(method, params)
    except BridgeError as exc:
        entry["ok"] = False
        entry["error"] = {"code": exc.code, "message": exc.message, "where": exc.where()}
    except BridgeUnavailable as exc:
        entry["ok"] = False
        entry["error"] = {"code": "unavailable", "message": str(exc), "where": "server"}
    entry["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return entry


def cmd_methods(_args) -> int:
    print("\n".join(METHODS))
    return 0


def cmd_call(args) -> int:
    try:
        params = json.loads(args.params) if args.params else {}
    except ValueError as exc:
        print(f"params is not valid JSON: {exc}")
        return 2
    if not isinstance(params, dict):
        print("params must be a JSON object, e.g. {\"layer\": \"0\"}")
        return 2
    entry = _send(BridgeClient(), args.method, params)
    print(json.dumps(entry, indent=2, default=str))
    return 0 if entry["ok"] else 1


def cmd_run(args) -> int:
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    client = BridgeClient()
    started = datetime.now(timezone.utc)
    rows = []
    passed = failed = skipped = 0
    saved: dict[str, object] = {}

    def fill(value):
        """Replace "$name" with a value saved by an earlier case."""
        if isinstance(value, str) and value.startswith("$") and value[1:] in saved:
            return saved[value[1:]]
        if isinstance(value, list):
            return [fill(v) for v in value]
        if isinstance(value, dict):
            return {k: fill(v) for k, v in value.items()}
        return value

    for case in cases:
        name = case["name"]
        if args.only and args.only.lower() not in name.lower():
            continue
        if case.get("skip"):
            rows.append({"name": name, "status": "SKIP", "note": case.get("note", "")})
            skipped += 1
            print(f"[SKIP] {name}")
            continue
        entry = _send(client, case["method"], fill(case.get("params", {})))
        if entry["ok"] and isinstance(entry.get("reply"), dict):
            for var, key in case.get("save", {}).items():
                if key in entry["reply"]:
                    saved[var] = entry["reply"][key]
        expect = case.get("expect_error")
        if expect is not None:
            ok = (not entry["ok"]) and entry.get("error", {}).get("code") == expect
        else:
            ok = entry["ok"]
        entry.update({"name": name, "status": "PASS" if ok else "FAIL"})
        rows.append(entry)
        if ok:
            passed += 1
        else:
            failed += 1
        detail = json.dumps(entry.get("reply") if entry["ok"] else entry.get("error"), default=str)
        print(f"[{entry['status']}] {name} ({entry['elapsed_ms']} ms): {detail[:160]}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"probe_{started:%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({
        "started_utc": started.isoformat(),
        "cases_file": str(Path(args.cases).name),
        "passed": passed, "failed": failed, "skipped": skipped,
        "results": rows,
    }, indent=2, default=str), encoding="utf-8")
    print(f"\n{passed} passed, {failed} failed, {skipped} skipped. Full replies: {out}")
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("methods", help="list bridge methods").set_defaults(func=cmd_methods)
    p_call = sub.add_parser("call", help="send one call")
    p_call.add_argument("method")
    p_call.add_argument("params", nargs="?", default="", help="JSON object of parameters")
    p_call.set_defaults(func=cmd_call)
    p_run = sub.add_parser("run", help="run a case file")
    p_run.add_argument("cases", nargs="?", default=str(DEFAULT_CASES))
    p_run.add_argument("--only", default="", help="run only cases whose name contains this text")
    p_run.set_defaults(func=cmd_run)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
