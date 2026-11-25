"""What an MCP client receives when a tool refuses: the reason must arrive, not just the tool's name."""

import asyncio

import pytest

from shimmy_acad import server


@pytest.mark.parametrize("name, arguments, expected", [
    ("acad_close", {}, "confirm=true"),
    ("acad_add_line", {"start": [0], "end": [1, 1]}, "[x, y]"),
    ("acad_open", {"path": "relative.dwg"}, "must be absolute"),
    ("acad_build_mcp_guide", {}, "confirm=true"),
])
def test_the_reason_reaches_the_client(name, arguments, expected):
    with pytest.raises(Exception) as caught:
        asyncio.run(server.mcp.call_tool(name, arguments))
    assert expected in str(caught.value)


def test_direct_callers_keep_the_original_exception():
    with pytest.raises(RuntimeError, match="confirm=true"):
        server.acad_close()
