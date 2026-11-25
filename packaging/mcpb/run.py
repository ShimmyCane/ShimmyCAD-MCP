"""Entry point used by the Claude Desktop bundle. The shimmy_acad package sits beside this file."""

import os

# An optional setting left empty may arrive as the unfilled placeholder. Treat that as "not set".
if "${" in os.environ.get("SHIMMY_ALLOWED_ROOTS", ""):
    del os.environ["SHIMMY_ALLOWED_ROOTS"]

# The MCP Guide is written where the user can find it: the chosen drawing folder, or else Documents.
base = os.environ.get("SHIMMY_ALLOWED_ROOTS", "").split(";")[0].strip() or os.path.join(os.path.expanduser("~"), "Documents")
os.environ.setdefault("SHIMMY_GUIDE_OUTPUT", os.path.join(base, "ShimmyCAD MCP Guide"))

from shimmy_acad.server import main  # noqa: E402

main()
