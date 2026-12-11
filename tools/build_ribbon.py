"""Write docs/ribbon.json from the ribbon table in server/shimmy_acad/ribbon.py.

    python tools/build_ribbon.py          write docs/ribbon.json
    python tools/build_ribbon.py --check  exit 1 if docs/ribbon.json is out of date (used by quality_check.py)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
TARGET = ROOT / "docs" / "ribbon.json"


def build() -> str:
    from shimmy_acad import ribbon, server  # noqa: E402

    return json.dumps(ribbon.as_json(server.TOOL_DOCS), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    text = build()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.is_file() else ""
        if current != text:
            print("docs/ribbon.json is out of date. Run: python tools/build_ribbon.py")
            return 1
        print("docs/ribbon.json is up to date")
        return 0
    TARGET.write_text(text, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
