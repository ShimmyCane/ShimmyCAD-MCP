"""Read-only look at a Sheet Set Manager .dst file. Nothing here writes to the file.

The .dst layout is not documented in a source we have checked, so this reports what it finds (format, size, hash,
and for XML the tag names) instead of guessing at fields. Real reads and edits go through the Sheet Set Manager COM
objects in the plug-in; see docs/SHEET_SETS.md.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any

MAX_READ = 8 * 1024 * 1024
PREVIEW = 300


def detect(head: bytes) -> str:
    if not head:
        return "empty"
    if head[:2] == b"\x1f\x8b":
        return "gzip"
    if head[:4] == b"PK\x03\x04":
        return "zip"
    text = head.lstrip(b"\xef\xbb\xbf").lstrip()
    if text[:5] == b"<?xml" or text[:1] == b"<":
        return "xml"
    if head[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf16-text"
    return "binary"


def inspect(path: Path) -> dict[str, Any]:
    if path.suffix.lower() != ".dst":
        raise ValueError("Not a .dst file.")
    size = path.stat().st_size
    data = path.read_bytes()[:MAX_READ]
    kind = detect(data[:64])
    out: dict[str, Any] = {"file": path.name, "bytes": size, "format": kind,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if size <= MAX_READ else None,
                           "read_only": True}
    if kind == "xml":
        text = data.decode("utf-8", errors="replace")
        tags = Counter(re.findall(r"<([A-Za-z_][\w:.-]*)", text))
        out["top_tags"] = dict(tags.most_common(15))
        out["preview"] = re.sub(r"\s+", " ", text[:PREVIEW])
    elif kind in ("gzip", "zip", "utf16-text"):
        out["note"] = f"The file is {kind}; it is not unpacked here."
    elif kind == "binary":
        out["note"] = "Binary content. Use acad_sheetset_list (Sheet Set Manager) to read the sheets."
    return out
