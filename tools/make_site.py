"""Build index.html, the how-to page, from the Markdown files. Do not edit index.html by hand.

Run from anywhere:  python tools/make_site.py

Styles and script: assets/site/. Sources: docs/USER_GUIDE.md, docs/TOOLS.md, docs/TROUBLESHOOTING.md, README.md (sections 2 and 7) and Releases.md.
index.html links assets/site (style sheet, script, fonts). The page inside the download (offline=True) has them
built in, so it also works when double-clicked. No external scripts, fonts, analytics or cookies.

The Markdown reader below handles only what those files use: headings, paragraphs, lists, tables, quotes,
code blocks, bold, italics, inline code and links.
"""

from __future__ import annotations

import base64
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Links in the Markdown that have a matching place on the page.
ANCHORS = {
    "README.md#7-safety-and-limits": "#safety", "README.md#allowed-folders": "#install",
    "README.md#sendcommand-off-by-default": "#safety", "#sendcommand-off-by-default": "#safety",
    "#allowed-folders": "#install", "docs/USER_GUIDE.md": "#install", "USER_GUIDE.md": "#install",
    "docs/USER_GUIDE.md#install": "#install", "#7-safety-and-limits": "#safety",
    "Releases.md": "#download", "Releases.md#code-signing-policy": "#signing",
    "TOOLS.md": "#tools","docs/TOOLS.md": "#tools", "TROUBLESHOOTING.md": "#problems",
}
# Troubleshooting rows that only make sense with the source code are left off the page.
DEVELOPER_WORDS = ("quick_start", "claude mcp", "tools\\", ".venv", "dotnet", "Claude Code", "ebuild", "SHIMMY_")


def read(name: str) -> str:
    return re.sub(r"<!--.*?-->\n?", "", (ROOT / name).read_text(encoding="utf-8-sig"), flags=re.S)


def section(text: str, heading: str, level: int = 2) -> str:
    """The body under a heading, up to the next heading of the same or a higher level."""
    match = re.search(rf"^{'#' * level} {re.escape(heading)}[ \t]*\n(.*?)(?=^#{{1,{level}}} |\Z)", text, re.M | re.S)
    if not match:
        raise SystemExit(f"make_site: heading not found: {heading}")
    return match[1].strip()


def inline(text: str, offline: bool) -> str:
    codes: list[str] = []

    def keep_code(match: re.Match) -> str:
        codes.append(f"<code>{html.escape(match[1])}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = html.escape(text, quote=False)

    def link(match: re.Match) -> str:
        label, target = match[1], match[2]
        if target.startswith("https://"):
            return f'<a href="{target}">{label}</a>'
        if target in ANCHORS:
            return f'<a href="{ANCHORS[target]}">{label}</a>'
        if target.startswith("downloads/") and not offline:
            return f'<a href="{target}" download>{label}</a>'
        return label  # a file that has no place on this page: keep the words only

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m[1])], text)


def list_item(first: str, more: list[str], offline: bool) -> str:
    """One list item: its own text, then any list indented below it. An unindented line starts a new line."""
    nested = next((n for n, line in enumerate(more) if re.match(r"^ +(-|\d+\.) ", line)), len(more))
    text = inline(first, offline)
    for line in more[:nested]:
        text += (" " if line.startswith(" ") else "<br>") + inline(line.strip(), offline)
    below = more[nested:]
    if below:
        indent = len(below[0]) - len(below[0].lstrip(" "))
        text += markdown("\n".join(l[indent:] if l[:indent].isspace() else l for l in below), offline)
    return f"<li>{text}</li>"


def markdown(text: str, offline: bool, shift: int = 0) -> str:
    lines, out, i = text.split("\n"), [], 0
    item = re.compile(r"^(-|\d+\.) +(.*)$")
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            end = next(j for j in range(i + 1, len(lines)) if lines[j].startswith("```"))
            out.append(f"<pre><code>{html.escape(chr(10).join(lines[i + 1:end]))}</code></pre>")
            i = end + 1
        elif match := re.match(r"^(#{2,4}) +(.*)$", line):
            level = min(len(match[1]) + shift, 5)
            out.append(f"<h{level}>{inline(match[2], offline)}</h{level}>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], rows[2:]
            thead = "" if not any(head) else "<thead><tr>" + "".join(f"<th>{inline(c, offline)}</th>" for c in head) + "</tr></thead>"
            tbody = "".join("<tr>" + "".join(f"<td>{inline(c, offline)}</td>" for c in row) + "</tr>" for row in body)
            out.append(f'<div class="scroll"><table>{thead}<tbody>{tbody}</tbody></table></div>')
        elif match := item.match(line):
            tag = "ul" if match[1] == "-" else "ol"
            start = "" if match[1] in ("-", "1.") else f' start="{match[1][:-1]}"'
            items: list[tuple[str, list[str]]] = []  # each item's first line, and the lines that belong to it
            while i < len(lines):
                current = item.match(lines[i])
                if current and ("ul" if current[1] == "-" else "ol") == tag:
                    items.append((current[2], []))
                elif current or not lines[i].strip() or re.match(r"^(#|\||>|```)", lines[i]):
                    break
                else:
                    items[-1][1].append(lines[i])
                i += 1
            out.append(f"<{tag}{start}>" + "".join(list_item(t, more, offline) for t, more in items) + f"</{tag}>")
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> "))
                i += 1
            out.append(f"<blockquote><p>{inline(' '.join(quote), offline)}</p></blockquote>")
        else:
            para = [line]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>|```|- |\d+\. )", lines[i]):
                para.append(lines[i])
                i += 1
            out.append(f"<p>{inline(' '.join(para), offline)}</p>")
    return "\n".join(out)


def user_rows_only(table_text: str) -> str:
    return "\n".join(l for l in table_text.split("\n") if not any(w.lower() in l.lower() for w in DEVELOPER_WORDS))


def source(names: list[str], offline: bool) -> str:
    shown = ", ".join(n if offline else f'<a href="{n}">{n}</a>' for n in names)
    return f'<p class="source">Source: {shown}</p>'


def tools_section(offline: bool) -> tuple[str, dict[str, int]]:
    text = read("docs/TOOLS.md")
    rows = re.findall(r"^\| `acad_\w+` \|[^|]*\| \**(Live|Partial|Unverified|Off)", text, re.M)
    counts = {k: rows.count(k) for k in ("Live", "Partial", "Unverified", "Off")}
    counts["all"] = len(rows)
    groups = []
    for name in re.findall(r"^## (.+?)[ \t]*$", text, re.M):
        body = section(text, name)
        if "| `acad_" in body:
            number = len(re.findall(r"^\| `acad_", body, re.M))
            groups.append(f'<details><summary>{html.escape(name)} <small>({number})</small></summary>\n'
                          f"{markdown(body, offline, 1)}\n</details>")
    not_built = markdown(section(text, "Not built", 3), offline)
    return f"""<p>Of {counts['all']} tools, <b>{counts['Live']}</b> have run successfully in live AutoCAD, <b>{counts['Partial']}</b> are partly checked, <b>{counts['Unverified']}</b> are built but not verified live, and <b>{counts['Off']}</b> is switched off.</p>
{markdown(section(text, 'Status key'), offline)}
<p class="finder"><label for="find">Find a tool or a task</label> <input id="find" type="search" placeholder="for example: fillet, layer, plot"></p>
{chr(10).join(groups)}
<h3>Not built yet</h3>
{not_built}""", counts


def sample_pdf(offline: bool) -> str:
    """The PDF that mcp-guide creates, shown in a viewer inside "Test it". The download holds its own copy."""
    src = "MCP%20Guide.pdf" if offline else "Template/MCP%20Guide%20-%20Latest.pdf"
    return f"""<div id="guide"><h3>What mcp-guide should create</h3>
<p>This is a real result of <strong>mcp-guide</strong>. Your dates, counts and AutoCAD version will differ. On the sheets, green means checked live, grey means built, and magenta means not in the MCP. Some wording on the sheets is older than this page; where they differ, follow this page.</p>
<p><a href="{src}">Open the PDF on its own</a> if it does not show below, as on many phones.</p>
<iframe class="pdf" src="{src}#view=FitH" title="MCP Guide sample sheets (PDF)" loading="lazy"></iframe></div>"""


def test_section(guide: str, offline: bool) -> str:
    body = section(guide, "Test it")
    marker = "### Then: more tests"
    if marker not in body:
        raise SystemExit("make_site: the user guide lost its 'Then: more tests' heading")
    first, rest = body.split(marker)
    return markdown(first.strip(), offline) + sample_pdf(offline) + markdown(marker + rest, offline)


def quick_start(offline: bool) -> str:
    """The README's Quick start steps for users: everything above its source instructions."""
    body = section(read("README.md"), "2. Quick start")
    marker = "### Install from source"
    if marker not in body:
        raise SystemExit("make_site: the README lost its 'Install from source' heading")
    return markdown(body.split(marker)[0].strip(), offline)


def auto_load(guide: str, offline: bool) -> str:
    """The optional installer steps. The guide's line pointing to the Quick start is not needed on the page."""
    body = section(guide, "Install")
    return markdown(body[body.index("### "):], offline)


def page_assets(offline: bool) -> tuple[str, str]:
    """The tags for the style sheet and script. index.html links the files in assets/site. The page inside the
    download has to stand alone, so they, and the fonts, are written into it."""
    if not offline:
        return ('<link rel="stylesheet" href="assets/site/site.css">', '<script src="assets/site/site.js"></script>')
    folder = ROOT / "assets/site"
    script = (folder / "site.js").read_text(encoding="utf-8")
    return f"<style>\n{stylesheet()}</style>", f"<script>\n{script}</script>"


def stylesheet() -> str:
    """assets/site/site.css with its fonts written into it."""
    folder = ROOT / "assets/site"

    def embed(match: re.Match) -> str:
        font = base64.b64encode((folder / match[1]).read_bytes()).decode("ascii")
        return f'url("data:font/woff2;base64,{font}")'

    return re.sub(r'url\("(fonts/[^"]+\.woff2)"\)', embed, (folder / "site.css").read_text(encoding="utf-8"))


def build(offline: bool = False) -> str:
    guide = read("docs/USER_GUIDE.md")
    releases = read("Releases.md")
    trouble = read("docs/TROUBLESHOOTING.md")
    tools_html, counts = tools_section(offline)
    version = re.search(r"\| Version \| ([\d.]+)", releases)
    zip_link = re.search(r"\]\((downloads/[^)]+\.zip)\)", releases)

    if offline:
        download = "<p>You already have the download: this page is inside it. Continue with <a href=\"#install\">Install</a>.</p>"
    else:
        # With no zip yet, the text in Releases.md says so; no button is shown.
        button = f'<p><a class="button" href="{zip_link[1]}" download>Download ShimmyCAD MCP</a></p>' if zip_link else ""
        download = (button + markdown(section(releases, "Current download"), offline)
                    + "<h3>Earlier releases</h3>" + markdown(section(releases, "Earlier releases").split("To check any zip")[0], offline)
                    + "<h3>Before you trust a download</h3>" + markdown(section(releases, "Before you trust a download"), offline)
                    + "<h3>Do I need a Claude store?</h3>"
                    + markdown(section(releases, "Do I need to publish it in a Claude store?"), offline))

    problem_parts = ["<h3>Installing</h3>", markdown(section(guide, "Install problems"), offline)]
    for name in ("Connection", "While drawing", "Layouts and plotting"):
        problem_parts += [f"<h3>{name}</h3>", markdown(user_rows_only(section(trouble, name)), offline)]

    parts = [
        ("download", "Download", download, ["Releases.md"]),
        ("install", "Install", quick_start(offline) + auto_load(guide, offline), ["README.md", "docs/USER_GUIDE.md"]),
        ("test", "Test it", test_section(guide, offline), ["docs/USER_GUIDE.md"]),
        ("use", "Use it", markdown(section(guide, "Everyday use"), offline), ["docs/USER_GUIDE.md"]),
        ("tools", "What it can do", tools_html, ["docs/TOOLS.md"]),
        ("problems", "Problems", "\n".join(problem_parts), ["docs/USER_GUIDE.md", "docs/TROUBLESHOOTING.md"]),
        ("safety", "Safety and limits", markdown(section(read("README.md"), "7. Safety and limits"), offline), ["README.md"]),
        ("signing", "Code signing policy", markdown(section(releases, "Code signing policy"), offline), ["Releases.md"]),
        ("versions", "Versions",markdown(section(releases, "History").split("Full change list")[0], offline), ["Releases.md"]),
    ]
    nav = "".join(f'<a href="#{key}">{title}</a>' for key, title, _, _ in parts if key != "versions")
    body = "\n".join(
        f'<section id="{key}"><h2>{title}</h2>\n{content}\n{source(names, offline) if names else ""}</section>'
        for key, title, content, names in parts)
    style, script = page_assets(offline)
    return (TEMPLATE.replace("{{STYLE}}", style).replace("{{SCRIPT}}", script).replace("{{NAV}}", nav).replace("{{BODY}}", body)
            .replace("{{VERSION}}", version[1] if version else "not released"))


TEMPLATE = """<!doctype html>
<!-- Built by tools/make_site.py from the Markdown files. Do not edit by hand. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShimmyCAD MCP: how to use</title>
<meta name="description" content="Install, test and use ShimmyCAD MCP: drive AutoCAD from Claude in plain words.">
{{STYLE}}
</head>
<body>
<header class="app-header"><div class="bar">
  <a class="brand" href="#top"><span class="brand-title">ShimmyCAD MCP</span><span class="brand-sub">Version {{VERSION}}</span></a>
  <nav aria-label="Sections">{{NAV}}</nav>
</div></header>
<main class="wrap" id="top">
<div class="intro">
  <h1>How to use ShimmyCAD MCP</h1>
  <p>Ask Claude, in plain words, to do drafting chores in AutoCAD. It is a companion for drafters: you keep the drawing, make the design decisions and check the result. Version {{VERSION}}, experimental. Windows, AutoCAD 2026 or 2027, Claude Desktop.</p>
</div>
<div class="warn"><strong>This changes real drawings.</strong> Work on copies, keep backups and check every result. There is no undo tool.</div>
{{BODY}}
<footer>MIT license. AutoCAD is a trademark of Autodesk, Inc. Claude is a trademark of Anthropic. This project is not affiliated with or endorsed by either company. This page uses no cookies, analytics or external scripts. Fonts: IBM Plex Mono (&copy; IBM Corp.), Newsreader and Barlow Condensed (&copy; their project authors), under the <a href="https://openfontlicense.org">SIL Open Font License</a>.</footer>
</main>
{{SCRIPT}}
</body>
</html>
"""


def main() -> int:
    (ROOT / "index.html").write_text(build(), encoding="utf-8")
    print("index.html written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
