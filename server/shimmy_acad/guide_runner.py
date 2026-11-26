"""Runs the MCP Guide builder (tools/make_guide_dwg_v4.py) as a separate process, and reports how it is going.

The build takes a few minutes, longer than a tool call should stay open, so it runs in the background and
acad_mcp_guide_status reads its log. The builder talks to AutoCAD through the same server functions.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from . import log as shimmy_log, policy

_RUN: dict[str, Any] = {}


def builder_path() -> Path:
    return policy.project_root() / "tools" / "make_guide_dwg_v4.py"


def output_root() -> Path:
    """Where the builder writes. SHIMMY_GUIDE_OUTPUT if set (the downloaded extension sets it), else Test/."""
    value = os.environ.get("SHIMMY_GUIDE_OUTPUT", "").strip()
    return Path(value).resolve() if value else policy.project_root() / "Test"


def log_file() -> Path:
    return shimmy_log.log_dir() / "guide_build.log"


def is_running() -> bool:
    process = _RUN.get("process")
    return process is not None and process.poll() is None


def start() -> dict[str, Any]:
    builder = builder_path()
    if not builder.is_file():
        raise RuntimeError(f"The guide builder is not part of this installation: {builder} is missing.")
    if is_running():
        raise RuntimeError("A guide build is already running. Check it with acad_mcp_guide_status.")

    # From a chat, the guide goes into that chat's project folder.
    chat = policy.chat_project()
    output = chat / "MCP Guide" if chat else output_root()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["SHIMMY_GUIDE_OUTPUT"] = str(output)
    # Only the build process may write to the output folder without a further confirmation.
    env["SHIMMY_ALLOWED_ROOTS"] = ";".join(filter(None, [env.get("SHIMMY_ALLOWED_ROOTS", ""), str(output)]))
    env["PYTHONIOENCODING"] = "utf-8"

    log_file().parent.mkdir(parents=True, exist_ok=True)
    with log_file().open("w", encoding="utf-8") as sink:
        # The build must never write to this server's stdout: that is the MCP connection.
        process = subprocess.Popen(
            [sys.executable, "-u", str(builder)], cwd=str(policy.project_root()), env=env,
            stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    _RUN.update(process=process, started=time.time(), output=output)
    return {
        "started": True,
        "output_folder": str(output),
        "log": str(log_file()),
        "tell_the_user": (
            "The MCP Guide build has started. It usually takes a few minutes: this is a good time for a quick coffee "
            "break. Do not click in AutoCAD, switch drawings or close AutoCAD until it finishes. When you are back, "
            "ask: 'Is the MCP guide done?'"
        ),
        "instructions": "Do not call other AutoCAD tools while the build runs. Check progress with acad_mcp_guide_status.",
    }


def status() -> dict[str, Any]:
    process = _RUN.get("process")
    if process is None:
        return {"state": "not started", "note": "No guide build has been started since this server started."}
    text = log_file().read_text(encoding="utf-8", errors="replace") if log_file().is_file() else ""
    lines = [line for line in text.splitlines() if line.strip()]
    label = re.search(r"# Run (\S+) started", text)
    done = re.search(r"## Done: .*", text)
    pdf = re.search(r"- PDF merged: (.+)", text)
    dwg = re.search(r"- final DWG saved: (.+)", text)
    code = process.poll()
    if code is None:
        state = "running"
    elif code == 0 and done and pdf:
        state = "done"
    else:
        state = "failed"
    result: dict[str, Any] = {
        "state": state,
        "label": label[1] if label else None,
        "minutes": round((time.time() - _RUN["started"]) / 60, 1),
        "cells_finished": len(re.findall(r"^- \d{3} ok$", text, re.M)),
        "recent": lines[-8:],
        "log": str(log_file()),
    }
    if state == "done":
        result.update(pdf=pdf[1].strip(), dwg=dwg[1].strip() if dwg else None, summary=done[0],
                      tell_the_user="The guide is built. Open the PDF and check it by eye: a finished build does not "
                                    "prove that every sample looks right.")
    elif state == "failed":
        result["tell_the_user"] = "The build stopped before finishing. Report the recent lines; do not retry without asking."
    return result
