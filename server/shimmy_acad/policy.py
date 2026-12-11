"""Input checks and file-access policy for the ShimmyCAD MCP server.

Everything here runs before a request reaches AutoCAD, so bad input never touches a drawing.
"""

from __future__ import annotations

import contextvars
import math
import ntpath
import os
import re
from pathlib import Path, PureWindowsPath
from typing import Iterable, Sequence

# Layer names: AutoCAD rejects these characters.
FORBIDDEN_LAYER_CHARS = set('<>/\\":;?*|=`')
MAX_NAME_LENGTH = 255

# AutoCAD standard lineweights in hundredths of a millimetre.
STANDARD_LINEWEIGHTS = frozenset(
    {0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211}
)

MAX_VERTICES = 10_000
MAX_LIST_LIMIT = 2_000
ENTITY_TYPES = frozenset({"line", "polyline", "circle", "arc", "text", "mtext", "insert", "hatch", "dimension",
                          "image", "spline", "ellipse", "table", "viewport", "leader"})


class PolicyError(ValueError):
    """Input or path rejected before it reaches AutoCAD."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def project_root() -> Path:
    """The ShimmyCAD MCP project folder: server/shimmy_acad/policy.py -> project root."""
    return Path(__file__).resolve().parents[2]


# Set while a tool call from an MCP client runs: that chat's project folder.
_chat_project: contextvars.ContextVar[Path | None] = contextvars.ContextVar("shimmy_chat_project", default=None)


def set_chat_project(folder: Path | None) -> contextvars.Token:
    return _chat_project.set(folder)


def reset_chat_project(token: contextvars.Token) -> None:
    _chat_project.reset(token)


def chat_project() -> Path | None:
    return _chat_project.get()


def allowed_roots() -> list[Path]:
    """Folders where files may be used without an extra confirmation.

    During a call from an MCP client with a project, that project folder and nothing else. For Python callers
    (tests, the guide builder): this install folder, plus SHIMMY_ALLOWED_ROOTS (separated by ';').
    """
    chat = chat_project()
    if chat is not None:
        return [chat.resolve()]
    roots = [project_root()]
    extra = os.environ.get("SHIMMY_ALLOWED_ROOTS", "")
    for item in extra.split(";"):
        item = item.strip().strip('"')
        if item:
            roots.append(Path(item))
    return [r.resolve() for r in roots]


def _is_inside(path: Path, root: Path) -> bool:
    if isinstance(path, PureWindowsPath) and not isinstance(root, PureWindowsPath):
        return False  # a Windows path is never inside a folder of another system
    try:
        path.relative_to(root)
        return True
    except (ValueError, TypeError):
        return False


def _resolve_text(text: str) -> Path:
    """The resolved path for the folder test. On Windows, Path.resolve() is exact. Elsewhere (tests on another system),
    a Windows path is kept as a Windows path: resolving it would place it under the current folder and wrongly allow it."""
    if os.name != "nt" and (_WINDOWS_DRIVE.match(text) or text.startswith("\\\\")):
        return PureWindowsPath(ntpath.normpath(text))
    return Path(text).resolve()


_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


def is_absolute_path(text: str) -> bool:
    """True for a path the user can point at: C:\\..., \\\\server\\share\\..., or a POSIX absolute path. Windows
    paths count on every platform, because AutoCAD reports them that way, and ntpath and pathlib disagree about them
    on some Python versions."""
    return bool(_WINDOWS_DRIVE.match(text) or text.startswith("\\\\") or Path(text).is_absolute())


def is_inside(path: Path, root: Path) -> bool:
    return _is_inside(Path(path).resolve(), Path(root).resolve())


def is_allowed(path: Path) -> bool:
    return any(is_inside(path, root) for root in allowed_roots())


def check_dwg_path(
    raw: str,
    *,
    must_exist: bool,
    confirm_outside_root: bool,
    roots: Iterable[Path] | None = None,
) -> Path:
    """Validate a .dwg path. Outside the allowed folders it needs confirm_outside_root=True.

    Claude must ask the user before passing confirm_outside_root=True.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise PolicyError("bad_request", "Path is empty.")
    if "\x00" in raw:
        raise PolicyError("bad_request", "Path has an invalid character.")

    text = raw.strip().strip('"')
    if not is_absolute_path(text):
        raise PolicyError("bad_request", "Path must be absolute, for example C:\\Drawings\\plan.dwg.")
    path = Path(text)
    if path.suffix.lower() != ".dwg":
        raise PolicyError("bad_request", "Path must end in .dwg.")

    resolved = _resolve_text(text)
    if must_exist and (isinstance(resolved, PureWindowsPath) or not resolved.is_file()):
        raise PolicyError("not_found", f"File not found: {resolved}")

    folders = list(roots) if roots is not None else allowed_roots()
    if not any(_is_inside(resolved, root) for root in folders):
        if not confirm_outside_root:
            raise PolicyError(
                "outside_allowed_folders",
                "This file is outside the allowed folders. Ask the user to confirm, then retry with "
                "confirm_outside_root=true.",
            )
    return resolved


def validate_layer_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise PolicyError("bad_request", "Layer name must not be empty.")
    if len(name) > MAX_NAME_LENGTH:
        raise PolicyError("bad_request", f"Layer name must be {MAX_NAME_LENGTH} characters or fewer.")
    bad = sorted({c for c in name if c in FORBIDDEN_LAYER_CHARS})
    if bad:
        raise PolicyError("bad_request", f"Layer name has characters AutoCAD does not allow: {' '.join(bad)}")
    return name


def validate_block_name(name: str) -> str:
    """Block names follow the same character rules as layer names in AutoCAD."""
    if not isinstance(name, str) or not name.strip():
        raise PolicyError("bad_request", "Block name must not be empty.")
    if len(name) > MAX_NAME_LENGTH:
        raise PolicyError("bad_request", f"Block name must be {MAX_NAME_LENGTH} characters or fewer.")
    bad = sorted({c for c in name if c in FORBIDDEN_LAYER_CHARS})
    if bad:
        raise PolicyError("bad_request", f"Block name has characters AutoCAD does not allow: {' '.join(bad)}")
    return name


def validate_layout_name(name: str) -> str:
    """Layout names follow the same character rules as layer names in AutoCAD."""
    if not isinstance(name, str) or not name.strip():
        raise PolicyError("bad_request", "Layout name must not be empty.")
    if len(name) > MAX_NAME_LENGTH:
        raise PolicyError("bad_request", f"Layout name must be {MAX_NAME_LENGTH} characters or fewer.")
    bad = sorted({c for c in name if c in FORBIDDEN_LAYER_CHARS})
    if bad:
        raise PolicyError("bad_request", f"Layout name has characters AutoCAD does not allow: {' '.join(bad)}")
    return name


ATTRIBUTE_TAG_RE = re.compile(r"[A-Za-z0-9_.\-]{1,255}")
MAX_ATTRIBUTES = 200
MAX_ATTRIBUTE_TEXT = 2000


def validate_attribute_values(values) -> dict[str, str]:
    """Attribute tag -> text, for insert and set. Tags: letters, digits, '_', '-', '.'. Text: one line."""
    if not isinstance(values, dict) or not values:
        raise PolicyError("bad_request", "attributes must be a non-empty object of tag: text.")
    if len(values) > MAX_ATTRIBUTES:
        raise PolicyError("bad_request", f"Too many attributes (max {MAX_ATTRIBUTES}).")
    out: dict[str, str] = {}
    for tag, text in values.items():
        if not isinstance(tag, str) or not ATTRIBUTE_TAG_RE.fullmatch(tag):
            raise PolicyError("bad_request",
                              f"Attribute tag {tag!r} is not valid. Use letters, digits, underscore, hyphen or dot.")
        if isinstance(text, bool) or not isinstance(text, (str, int, float)):
            raise PolicyError("bad_request", f"Value for attribute '{tag}' must be text or a number.")
        s = str(text)
        if len(s) > MAX_ATTRIBUTE_TEXT or any(c in s for c in "\r\n\x00"):
            raise PolicyError("bad_request",
                              f"Value for attribute '{tag}' must be one line, {MAX_ATTRIBUTE_TEXT} characters or fewer.")
        out[tag] = s
    return out


def validate_color_index(value: int | None, *, allow_zero: bool) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolicyError("bad_request", "color_index must be a whole number.")
    low = 0 if allow_zero else 1
    if not low <= value <= 255:
        raise PolicyError("bad_request", f"color_index must be {low} to 255 (AutoCAD colour index).")
    return value


def validate_lineweight(value: int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolicyError("bad_request", "lineweight_hundredths_mm must be a whole number.")
    if value not in STANDARD_LINEWEIGHTS:
        raise PolicyError(
            "bad_request",
            "lineweight_hundredths_mm must be an AutoCAD standard value, for example 0, 13, 25, 50, 100.",
        )
    return value


def validate_point(value: Sequence[float], name: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) not in (2, 3):
        raise PolicyError("bad_request", f"'{name}' must be [x, y] or [x, y, z].")
    out: list[float] = []
    for component in value:
        if isinstance(component, bool) or not isinstance(component, (int, float)):
            raise PolicyError("bad_request", f"'{name}' must contain numbers only.")
        if not math.isfinite(component):
            raise PolicyError("bad_request", f"'{name}' must contain finite numbers.")
        out.append(float(component))
    return out


def validate_vertices(vertices: Sequence[Sequence[float]]) -> list[list[float]]:
    if not isinstance(vertices, (list, tuple)) or not 2 <= len(vertices) <= MAX_VERTICES:
        raise PolicyError("bad_request", f"A polyline needs 2 to {MAX_VERTICES} vertices.")
    out: list[list[float]] = []
    for i, v in enumerate(vertices):
        if not isinstance(v, (list, tuple)) or len(v) not in (2, 3):
            raise PolicyError("bad_request", f"Vertex {i} must be [x, y] or [x, y, bulge].")
        point = validate_point(v[:2], f"vertex {i}")
        if len(v) == 3:
            bulge = v[2]
            if isinstance(bulge, bool) or not isinstance(bulge, (int, float)) or not math.isfinite(bulge):
                raise PolicyError("bad_request", f"Vertex {i} bulge must be a finite number.")
            point.append(float(bulge))
        out.append(point)
    return out


def validate_entity_type(value: str | None) -> str | None:
    if value is None:
        return None
    if value.lower() not in ENTITY_TYPES:
        raise PolicyError("bad_request", f"entity_type must be one of: {', '.join(sorted(ENTITY_TYPES))}.")
    return value.lower()


def validate_limit(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolicyError("bad_request", "limit must be a whole number.")
    return max(1, min(value, MAX_LIST_LIMIT))


# ---------- Layouts, markups, output ----------

PAPER_SIZES = ("24x36", "30x42", "letter", "tabloid", "custom")
MARKUP_KINDS = ("dimension", "label", "leader")
MAX_PAPER_IN = 120.0
MAX_MODEL_SCALE = 100_000.0


def _number(value, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PolicyError("bad_request", f"'{name}' must be a finite number.")
    if not low <= value <= high:
        raise PolicyError("bad_request", f"'{name}' must be between {low:g} and {high:g}.")
    return float(value)


def validate_paper(value: str) -> str:
    if not isinstance(value, str) or value.strip().lower() not in PAPER_SIZES:
        raise PolicyError("bad_request", f"paper must be one of: {', '.join(PAPER_SIZES)}.")
    return value.strip().lower()


def validate_paper_size(width_in: float | None, height_in: float | None) -> tuple[float, float] | None:
    if width_in is None and height_in is None:
        return None
    if width_in is None or height_in is None:
        raise PolicyError("bad_request", "Custom paper needs both width_in and height_in.")
    return (_number(width_in, "width_in", 0.1, MAX_PAPER_IN), _number(height_in, "height_in", 0.1, MAX_PAPER_IN))


def validate_scale_factor(value) -> float:
    """Drawing units per paper inch. 48 means 1/4 in = 1 ft (1 paper inch = 48 drawing inches)."""
    return _number(value, "scale_factor", 0.001, MAX_MODEL_SCALE)


def validate_height(value, name: str = "height_in") -> float:
    """Text heights: 0.01 to 10 inches."""
    return _number(value, name, 0.01, 10.0)


def validate_number(value, name: str, low: float, high: float) -> float:
    """Any finite number in a range, with a clear message."""
    return _number(value, name, low, high)


HATCH_PATTERN_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")


def validate_pattern(value: str) -> str:
    """AutoCAD hatch pattern names: letters, digits, '_' and '-', up to 32 characters. SOLID is allowed."""
    if not isinstance(value, str) or not HATCH_PATTERN_RE.match(value.strip()):
        raise PolicyError("bad_request", "Pattern name must be letters, digits, '_' or '-' (e.g. ANSI31, SOLID).")
    return value.strip().upper()


def validate_transform_op(value: str) -> str:
    ops = ("move", "copy", "rotate", "scale", "mirror", "erase")
    if not isinstance(value, str) or value.strip().lower() not in ops:
        raise PolicyError("bad_request", f"op must be one of: {', '.join(ops)}.")
    return value.strip().lower()


def validate_length(value, name: str) -> float:
    """Sheet lengths in paper inches (viewport sizes, markup positions): 0.01 to 120 inches."""
    return _number(value, name, 0.01, MAX_PAPER_IN)


def validate_offset(value) -> float:
    return _number(value, "offset_in", -100.0, 100.0)


def validate_markup_kind(value: str) -> str:
    if not isinstance(value, str) or value.strip().lower() not in MARKUP_KINDS:
        raise PolicyError("bad_request", f"kind must be one of: {', '.join(MARKUP_KINDS)}.")
    return value.strip().lower()


def validate_markup_text(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 255:
        raise PolicyError("bad_request", "Markup text must be 1 to 255 characters.")
    return value


def validate_mtext_text(value) -> str:
    """Multi-line text for acad_add_mtext: 1 to 2000 characters."""
    if not isinstance(value, str) or not 1 <= len(value) <= 2000:
        raise PolicyError("bad_request", "text must be 1 to 2000 characters.")
    return value


def validate_change_text(find, replace) -> tuple[str, str]:
    """Find text for acad_change_text: 1 to 255 characters. Replace text: 0 to 255 (empty deletes the match)."""
    if not isinstance(find, str) or not 1 <= len(find) <= 255:
        raise PolicyError("bad_request", "find must be 1 to 255 characters.")
    if replace is None:
        replace = ""
    if not isinstance(replace, str) or len(replace) > 255:
        raise PolicyError("bad_request", "replace must be at most 255 characters.")
    return find, replace


def validate_sheet_items(items) -> list[dict]:
    """Checks a list of {text, point, height_in} for acad_add_sheet_text. Returns a clean copy."""
    if not isinstance(items, list) or not items:
        raise PolicyError("bad_request", "items must be a non-empty list of {text, point, height_in}.")
    if len(items) > 50:
        raise PolicyError("bad_request", "At most 50 text items per call.")
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise PolicyError("bad_request", "Each item must be an object with text, point and height_in.")
        out.append({
            "text": validate_markup_text(item.get("text")),
            "point": validate_point(item.get("point"), "point"),
            "height_in": validate_height(item.get("height_in", 0.25)),
        })
    return out


def validate_handle(value: str) -> str:
    """AutoCAD handles are 1 to 16 hex digits."""
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 16:
        raise PolicyError("bad_request", "Handle must be 1 to 16 hex digits, e.g. 27A.")
    text = value.strip().upper()
    if any(c not in "0123456789ABCDEF" for c in text):
        raise PolicyError("bad_request", "Handle must be hex digits only, e.g. 27A.")
    return text


def check_output_path(raw: str, *, suffixes: tuple[str, ...], confirm_outside_root: bool,
                      roots: Iterable[Path] | None = None) -> Path:
    """Absolute output path with one of the given suffixes (e.g. .pdf, .png). Same folder rules as .dwg."""
    if not isinstance(raw, str) or not raw.strip():
        raise PolicyError("bad_request", "Path is empty.")
    if "\x00" in raw:
        raise PolicyError("bad_request", "Path has an invalid character.")
    text = raw.strip().strip('"')
    if not is_absolute_path(text):
        raise PolicyError("bad_request", "Path must be absolute, for example C:\\Drawings\\sheet.pdf.")
    path = Path(text)
    if path.suffix.lower() not in suffixes:
        raise PolicyError("bad_request", f"Path must end in {' or '.join(suffixes)}.")
    resolved = _resolve_text(text)
    folders = list(roots) if roots is not None else allowed_roots()
    if not any(_is_inside(resolved, root) for root in folders) and not confirm_outside_root:
        raise PolicyError(
            "outside_allowed_folders",
            "This file is outside the allowed folders. Ask the user to confirm, then retry with "
            "confirm_outside_root=true.",
        )
    return resolved
