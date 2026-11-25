"""Render the published guide PDF to one image per sheet, for index.html.

Run from anywhere:  python tools/make_previews.py      (needs the "guide" extra: pymupdf)

Check the PDF for personal details BEFORE running this: whatever is on the sheets becomes a public image.
"""

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "Template" / "MCP Guide - Latest.pdf"
OUT = ROOT / "assets" / "guide"
WIDTH_PX = 2400  # wide enough to read the sheet text when zoomed


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(str(PDF)) as doc:
        for number, page in enumerate(doc, 1):
            zoom = WIDTH_PX / page.rect.width
            page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(str(OUT / f"page-{number}.png"))
        count = len(doc)
    for extra in OUT.glob("page-*.png"):  # a shorter PDF must not leave old sheets behind
        if int(extra.stem.split("-")[1]) > count:
            extra.unlink()
    print(f"{count} preview image(s) written to {OUT.relative_to(ROOT).as_posix()}")
    print("Now run tools/make_site.py to update index.html.")


if __name__ == "__main__":
    main()
