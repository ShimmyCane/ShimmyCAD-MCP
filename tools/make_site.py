"""Build index.html, the how-to page, from the Markdown files. Do not edit index.html by hand.

Run from anywhere:  python tools/make_site.py

Sources: docs/USER_GUIDE.md, docs/TOOLS.md, docs/TROUBLESHOOTING.md, README.md (section 7) and Releases.md.
The page is self-contained: no external scripts, fonts, analytics or cookies, and nothing is fetched when it
opens, so it also works when double-clicked from the unzipped download (offline=True).

The Markdown reader below handles only what those files use: headings, paragraphs, lists, tables, quotes,
code blocks, bold, italics, inline code and links.
"""

from __future__ import annotations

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
    "TOOLS.md": "#tools", "docs/TOOLS.md": "#tools", "TROUBLESHOOTING.md": "#problems",
}
# Troubleshooting rows that only make sense with the source code are left off the page.
DEVELOPER_WORDS = ("quick_start", "claude mcp", "tools\\", ".venv", "dotnet", "Claude Code", "ebuild", "SHIMMY_")
SHEETS = ["Basics", "Draw and edit", "Annotate", "Paper space", "Misc. tools", "New tools", "Geometry"]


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
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m[1])], text)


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
            items: list[str] = []
            while i < len(lines):
                current = item.match(lines[i])
                if current and ("ul" if current[1] == "-" else "ol") == tag:
                    items.append(current[2])
                elif items and lines[i].startswith("  ") and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t, offline)}</li>" for t in items) + f"</{tag}>")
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


def gallery(offline: bool) -> str:
    """The PDF that mcp-guide creates, shown inside "Test it"."""
    if offline:
        return ('<p class="sample"><strong>What mcp-guide should create:</strong> open '
                '<a href="MCP%20Guide.pdf">MCP Guide.pdf</a>, which is in the download.</p>')
    pages = sorted((ROOT / "assets/guide").glob("page-*.png"), key=lambda p: int(p.stem.split("-")[1]))
    figures = []
    for number, _page in enumerate(pages, 1):
        title = SHEETS[number - 1] if number <= len(SHEETS) else f"Sheet {number}"
        lazy = "" if number == 1 else ' loading="lazy"'
        src = f"assets/guide/page-{number}.png"
        figures.append(f'<figure data-name="{number} {title}"><a href="{src}"><img src="{src}" width="2400" height="1714"{lazy} '
                       f'alt="Guide sheet {number}: {title}"></a><figcaption>Sheet {number} of {len(pages)}: {title}</figcaption></figure>')
    return f"""<div id="guide"><h3>What mcp-guide should create</h3>
<p>This is a real result of <strong>mcp-guide</strong>. Choose a sheet, then select the image to enlarge it, or open the <a href="Template/MCP%20Guide%20-%20Latest.pdf">full PDF ({len(pages)} sheets, 42 x 30 in)</a>. Your dates, counts and AutoCAD version will differ. On the sheets, green means checked live, grey means built, and magenta means not in the MCP. Some wording on the sheets is older than this page; where they differ, follow this page.</p>
<div class="tabs" role="group" aria-label="Choose a guide sheet"></div>
{chr(10).join(figures)}</div>"""


def test_section(guide: str, offline: bool) -> str:
    body = section(guide, "Test it")
    marker = "### Then: more tests"
    if marker not in body:
        raise SystemExit("make_site: the user guide lost its 'Then: more tests' heading")
    first, rest = body.split(marker)
    return markdown(first.strip(), offline) + gallery(offline) + markdown(marker + rest, offline)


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
        ("install", "Install", markdown(section(guide, "What you need"), offline) + "<h3>Steps</h3>"
         + markdown(section(guide, "Install"), offline), ["docs/USER_GUIDE.md"]),
        ("test", "Test it", test_section(guide, offline), ["docs/USER_GUIDE.md"]),
        ("use", "Use it", markdown(section(guide, "Everyday use"), offline), ["docs/USER_GUIDE.md"]),
        ("tools", "What it can do", tools_html, ["docs/TOOLS.md"]),
        ("problems", "Problems", "\n".join(problem_parts), ["docs/USER_GUIDE.md", "docs/TROUBLESHOOTING.md"]),
        ("safety", "Safety and limits", markdown(section(read("README.md"), "7. Safety and limits"), offline), ["README.md"]),
        ("versions", "Versions", markdown(section(releases, "History").split("Full change list")[0], offline), ["Releases.md"]),
    ]
    nav = "".join(f'<a href="#{key}">{title}</a>' for key, title, _, _ in parts if key != "versions")
    body = "\n".join(
        f'<section id="{key}"><h2>{title}</h2>\n{content}\n{source(names, offline) if names else ""}</section>'
        for key, title, content, names in parts)
    return (TEMPLATE.replace("{{NAV}}", nav).replace("{{BODY}}", body)
            .replace("{{VERSION}}", version[1] if version else "not released"))


TEMPLATE = """<!doctype html>
<!-- Built by tools/make_site.py from the Markdown files. Do not edit by hand. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShimmyCAD MCP: how to use</title>
<meta name="description" content="Install, test and use ShimmyCAD MCP: drive AutoCAD from Claude in plain words.">
<style>
  /* Layout: a drawing sheet. Drafting-film ground, ruled title block, plain system type. */
  :root { --bg:#eef1f2; --sheet:#fff; --ink:#14212b; --soft:#4c5d69; --rule:#b9c4ca; --accent:#006d8f; --warn:#9a5b00; --warn-bg:#fff4dc;
    --sans:"Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif; --mono:"Cascadia Mono",Consolas,ui-monospace,Menlo,monospace; }
  @media (prefers-color-scheme: dark) { :root { --bg:#0f161b; --sheet:#172128; --ink:#e6edf0; --soft:#a3b3bd; --rule:#34454f; --accent:#4fc3e0; --warn:#e0a649; --warn-bg:#2d2613; color-scheme:dark; } }
  * { box-sizing:border-box; }
  html { scroll-behavior:smooth; }
  @media (prefers-reduced-motion: reduce) { html { scroll-behavior:auto; } }
  body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.6 var(--sans); }
  .wrap { max-width:960px; margin:0 auto; padding-inline:18px; }
  a { color:var(--accent); }
  a:focus-visible, button:focus-visible, summary:focus-visible, input:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
  h1,h2,h3,h4 { line-height:1.25; text-wrap:balance; margin:1.2em 0 .5em; }
  h1 { font-size:clamp(1.7rem,5vw,2.6rem); margin:0 0 .3em; }
  h2 { font-size:1.5rem; border-bottom:2px solid var(--ink); padding-bottom:.25em; }
  section { padding-top:20px; scroll-margin-top:10px; min-width:0; }
  p, li { max-width:72ch; }
  code { font-family:var(--mono); font-size:.88em; background:var(--sheet); border:1px solid var(--rule); border-radius:3px; padding:0 .25em; overflow-wrap:anywhere; }
  pre { background:var(--sheet); border:1px solid var(--rule); padding:10px 14px; overflow-x:auto; }
  nav { background:var(--sheet); border-bottom:1px solid var(--rule); }
  nav .wrap { display:flex; flex-wrap:wrap; gap:4px 18px; padding-block:10px; }
  nav a { text-decoration:none; }
  header.block { margin-top:22px; background:var(--sheet); border:2px solid var(--ink); padding:22px; }
  header.block p { margin:0; color:var(--soft); }
  .warn { background:var(--warn-bg); border-left:6px solid var(--warn); padding:12px 16px; margin-top:16px; }
  .button { display:inline-block; background:var(--accent); color:var(--sheet); text-decoration:none; font-weight:700; padding:12px 22px; }
  .scroll { overflow-x:auto; margin:10px 0; }
  table { border-collapse:collapse; width:100%; background:var(--sheet); font-size:.95rem; }
  th,td { border:1px solid var(--rule); padding:7px 10px; text-align:left; vertical-align:top; }
  td code { white-space:nowrap; }
  blockquote { margin:10px 0; border-left:4px solid var(--warn); padding:2px 14px; }
  blockquote p { margin:.4em 0; }
  details { background:var(--sheet); border:1px solid var(--rule); margin-bottom:6px; padding:0 12px; }
  summary { cursor:pointer; padding:9px 0; font-weight:600; }
  .finder { display:none; } .js .finder { display:block; }
  input[type=search] { font:inherit; padding:6px 10px; max-width:100%; width:20em; background:var(--sheet); color:var(--ink); border:1px solid var(--rule); }
  .source { font-size:.8rem; color:var(--soft); }
  .tabs { display:none; flex-wrap:wrap; gap:6px; margin-bottom:10px; } .js .tabs { display:flex; }
  .tabs button { font:inherit; font-size:.9rem; cursor:pointer; background:var(--sheet); color:var(--ink); border:1px solid var(--rule); padding:5px 10px; }
  .tabs button[aria-pressed="true"] { background:var(--ink); color:var(--sheet); }
  figure { margin:0 0 16px; }
  figure a { display:block; background:#fff; border:1px solid var(--rule); }  /* sheets are plotted on white paper */
  figure img { display:block; width:100%; height:auto; }
  figcaption { font-size:.9rem; color:var(--soft); }
  footer { margin-top:36px; border-top:1px solid var(--rule); padding-block:18px 36px; color:var(--soft); font-size:.85rem; }
</style>
</head>
<body>
<nav><div class="wrap">{{NAV}}</div></nav>
<main class="wrap">
<header class="block">
  <h1>How to use ShimmyCAD MCP</h1>
  <p>Ask Claude, in plain words, to do drafting chores in AutoCAD. It is a companion for drafters: you keep the drawing, make the design decisions and check the result. Version {{VERSION}}, experimental. Windows, AutoCAD 2026 or 2027, Claude Desktop.</p>
</header>
<div class="warn"><strong>This changes real drawings.</strong> Work on copies, keep backups and check every result. There is no undo tool.</div>
{{BODY}}
<footer>MIT license. AutoCAD is a trademark of Autodesk, Inc. Claude is a trademark of Anthropic. This project is not affiliated with or endorsed by either company. This page uses no cookies, analytics or external scripts.</footer>
</main>
<script>
(function () {
  document.documentElement.classList.add('js');
  var find = document.getElementById('find');
  if (find) find.addEventListener('input', function () {
    var term = find.value.trim().toLowerCase();
    document.querySelectorAll('#tools details').forEach(function (group) {
      var hits = 0;
      group.querySelectorAll('tbody tr').forEach(function (row) {
        var show = !term || row.textContent.toLowerCase().indexOf(term) > -1;
        row.hidden = !show; if (show) hits++;
      });
      group.hidden = !hits; group.open = !!term && hits > 0;
    });
  });
  var figures = Array.prototype.slice.call(document.querySelectorAll('#guide figure'));
  var tabs = document.querySelector('.tabs');
  if (!tabs) return;
  function show(index) {
    figures.forEach(function (f, i) { f.hidden = i !== index; });
    Array.prototype.forEach.call(tabs.children, function (b, i) { b.setAttribute('aria-pressed', String(i === index)); });
  }
  figures.forEach(function (f, i) {
    var button = document.createElement('button');
    button.type = 'button'; button.textContent = f.dataset.name;
    button.addEventListener('click', function () { show(i); });
    tabs.appendChild(button);
  });
  if (figures.length) show(0);
})();
</script>
</body>
</html>
"""


def main() -> int:
    (ROOT / "index.html").write_text(build(), encoding="utf-8")
    print("index.html written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
