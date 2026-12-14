"""Assemble the GAMA Days 2026 book of abstracts.

Inputs (this folder):
  cover.tex      cover page
  toc.tex        table of contents layout
  toc.json       one entry per abstract, in book order: Sciencesconf id (or, for a
                 submission without id, a "key" naming its files), title,
                 authors; its printed page number is rewritten by this script
  abstracts.pdf  the abstracts as exported by Sciencesconf, in toc.json order
  originals/     optional: authors' PDFs named by Sciencesconf id (767597.pdf),
                 used whole instead of that submission's pages
  reformatted/   optional: abstracts re-typeset with the template, named by
                 Sciencesconf id; used before originals/
Outputs:
  toc.json                             page numbers updated
  ../public/book-gamadays2026-en.pdf   the book, served by the website
  ../public/images/book-cover.png      cover thumbnail for the website
  ../src/data/book.json                contents list for the website's book page

Each submission's pages come from reformatted/<id>.pdf, else originals/<id>.pdf,
else abstracts.pdf, so a replacement may have more or fewer pages than the
Sciencesconf copy. Page numbers are recomputed: Sciencesconf's printed number and
top rule are removed and the book stamps its own number at the bottom centre
(skipped where it would land on the abstract's content) and a rule across the
top of each abstract's first page. Cover and contents get roman page labels.
Contents entries and PDF bookmarks point to the abstracts.
Run: python build_book.py   (needs lualatex and PyMuPDF)
"""
import json
import re
import subprocess
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOC = HERE / "toc.json"
OUT = ROOT / "public" / "book-gamadays2026-en.pdf"
COVER_PNG = ROOT / "public" / "images" / "book-cover.png"
SITE_JSON = ROOT / "src" / "data" / "book.json"
FIRST_PRINTED = 2  # printed number of the first abstracts page

LATEX_ESCAPES = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_", "$": r"\$"}

# Where the book stamps its own marks, in page coordinates (origin top-left),
# at the spots Sciencesconf used: number baseline 54 pt above the bottom edge,
# rule 58 pt below the top edge.
NUMBER_BASELINE = 54.018
NUMBER_SIZE = 10
RULE_Y = 58.03
RULE_X = (72, 525.543)
RULE_WIDTH = 0.398


def tex_escape(s: str) -> str:
    return "".join(LATEX_ESCAPES.get(c, c) for c in s)


# Sciencesconf page number: text shown at baseline y = 54.018 (PDF coordinates),
# written as "... 54.018 Td [(34)]TJ" or "... 54.018007 Tm /cmr10 10.9 Tf [<0038003b>]TJ".
NUMBER_TJ = re.compile(rb"(54\.018\d*\s+T[dm]\s*(?:/\S+\s+[\d.]+\s+Tf\s*)?)\[[^\]]*\]\s*TJ")

# Sciencesconf rule across the top of every page, 58 pt from the top edge, written as
# "0 0 m 453.543 0 l S" (after a translation) or "72 783.864 m 525.543 783.864 l .398 w 0 0 0 RG S".
RULE_STROKE = re.compile(
    rb"(453\.543 0 l|525\.543 783\.864 l)(\s+(?:[\d.]+\s+w\s+)?(?:[\d.]+\s+[\d.]+\s+[\d.]+\s+RG\s+)?)S"
)


def drop_sciencesconf_marks(doc: pymupdf.Document, page: pymupdf.Page) -> None:
    """Blank Sciencesconf's printed number and end its rule with "n" (no painting)."""
    for xref in page.get_contents():
        stream = doc.xref_stream(xref)
        new = NUMBER_TJ.sub(rb"\1[]TJ", stream, count=1)
        new = RULE_STROKE.sub(rb"\1\2n", new, count=1)
        if new != stream:
            doc.update_stream(xref, new)


# Sciencesconf embeds each submitted page as a form XObject named after the file.
SUBMISSION_FILE = re.compile(r"/PTEX\.FileName \(\./(\d+)\.pdf\)")


def submissions(doc: pymupdf.Document) -> list[tuple[str | None, list[int]]]:
    """Sciencesconf id and page indices of each submission, in document order.

    A few pages carry their content directly instead of an embedded file; a run
    of such pages is one submission without a known id.
    """
    groups: list[tuple[str | None, list[int]]] = []
    for i, page in enumerate(doc):
        ids = {m.group(1) for xref, *_ in page.get_xobjects()
               for m in [SUBMISSION_FILE.search(doc.xref_object(xref))] if m}
        assert len(ids) <= 1, f"page {i + 1}: several submissions {ids}"
        sid = ids.pop() if ids else None
        if groups and groups[-1][0] == sid:
            groups[-1][1].append(i)
        else:
            groups.append((sid, [i]))
    return groups


def free(page: pymupdf.Page, area: pymupdf.Rect) -> bool:
    """True if no text, image or drawing of the page overlaps the area."""
    others = [pymupdf.Rect(w[:4]) for w in page.get_text("words")]
    others += [pymupdf.Rect(im["bbox"]) for im in page.get_image_info()]
    others += [dr["rect"] for dr in page.get_drawings()
               if dr["rect"].get_area() < 0.5 * page.rect.get_area()]  # not the page background
    return not any(r.intersects(area) for r in others)


def stamp_number(page: pymupdf.Page, printed: int) -> bool:
    text = str(printed)
    width = pymupdf.get_text_length(text, fontname="tiro", fontsize=NUMBER_SIZE)
    y = page.rect.height - NUMBER_BASELINE
    x = (page.rect.width - width) / 2
    if not free(page, pymupdf.Rect(x - 6, y - NUMBER_SIZE, x + width + 6, y + 3)):
        return False
    page.insert_text((x, y), text, fontname="tiro", fontsize=NUMBER_SIZE)
    return True


def stamp_rule(page: pymupdf.Page) -> bool:
    if not free(page, pymupdf.Rect(RULE_X[0], RULE_Y - 2, RULE_X[1], RULE_Y + 2)):
        return False
    page.draw_line((RULE_X[0], RULE_Y), (RULE_X[1], RULE_Y), width=RULE_WIDTH)
    return True


def assemble(toc: list[dict]) -> pymupdf.Document:
    """The abstracts part of the book; sets each toc entry's printed page."""
    abstracts = pymupdf.open(HERE / "abstracts.pdf")
    groups = submissions(abstracts)
    assert len(groups) == len(toc), f"{len(groups)} submissions in abstracts.pdf, {len(toc)} in toc.json"
    body = pymupdf.open()
    sources = []
    for entry, (sid, pages) in zip(toc, groups):
        assert entry.get("id") == sid, f"toc.json id {entry.get('id')} vs abstracts.pdf {sid}: {entry['title']}"
        entry["page"] = FIRST_PRINTED + body.page_count
        key = sid or entry.get("key")  # "key": file name for a submission without id
        for folder in ("reformatted", "originals"):
            if key and (file := HERE / folder / f"{key}.pdf").exists():
                body.insert_pdf(pymupdf.open(file))
                sources.append(f"{entry['page']} {folder}/{file.name}")
                break
        else:
            for i in pages:
                drop_sciencesconf_marks(abstracts, abstracts[i])
            body.insert_pdf(abstracts, from_page=pages[0], to_page=pages[-1])
    print("replaced submissions:", sources)

    first_pages = {e["page"] for e in toc}
    unnumbered, unruled = [], []
    for i, page in enumerate(body):
        printed = FIRST_PRINTED + i
        if not stamp_number(page, printed):
            unnumbered.append(printed)
        if printed in first_pages and not stamp_rule(page):
            unruled.append(printed)
    print("no page number (would overlap content):", unnumbered)
    print("no top rule (would overlap content):", unruled)
    return body


def lualatex(name: str) -> None:
    for _ in range(2):  # second pass places the cover's tikz overlay
        subprocess.run(
            ["lualatex", "-interaction=nonstopmode", "-halt-on-error", name],
            cwd=HERE, check=True, stdout=subprocess.DEVNULL,
        )


def main() -> None:
    toc = json.loads(TOC.read_text(encoding="utf-8"))
    body = assemble(toc)
    TOC.write_text(json.dumps(toc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    (HERE / "toc-entries.tex").write_text(
        "\n".join(
            f"\\entry{{{e['page']}}}{{{tex_escape(e['title'])}}}{{{tex_escape(e['authors'])}}}"
            for e in toc
        ),
        encoding="utf-8",
    )
    lualatex("cover.tex")
    lualatex("toc.tex")

    book = pymupdf.open()
    book.insert_pdf(pymupdf.open(HERE / "cover.pdf"))
    book.insert_pdf(pymupdf.open(HERE / "toc.pdf"))
    front = book.page_count
    book.insert_pdf(body)

    def physical(printed: int) -> int:  # 0-based index in the book
        return front + printed - FIRST_PRINTED

    # Contents entries: "gotopage:N" URIs -> internal links
    for i in range(1, front):
        page = book[i]
        for link in page.get_links():
            uri = link.get("uri", "")
            if uri.startswith("gotopage:"):
                page.delete_link(link)
                page.insert_link({
                    "kind": pymupdf.LINK_GOTO,
                    "from": link["from"],
                    "page": physical(int(uri.split(":", 1)[1])),
                    "to": pymupdf.Point(0, 0),
                })

    book.set_toc(
        [[1, "Contents", 2]]
        + [[1, f"{e['title']} — {e['authors']}", physical(e["page"]) + 1] for e in toc]
    )
    book.set_page_labels([
        {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
        {"startpage": front, "prefix": "", "style": "D", "firstpagenum": FIRST_PRINTED},
    ])
    book.set_metadata({**book.metadata, "title": "GAMA Days 2026 — Book of Abstracts"})

    book[0].get_pixmap(dpi=110).save(COVER_PNG)
    SITE_JSON.write_text(
        json.dumps(
            [{**e, "pdfPage": physical(e["page"]) + 1} for e in toc],
            ensure_ascii=False, indent=1,
        ),
        encoding="utf-8",
    )

    tmp = OUT.with_suffix(".tmp.pdf")
    book.save(tmp, garbage=3, deflate=True)
    book.close()
    tmp.replace(OUT)
    print(f"{OUT.name}: {front} front pages + {body.page_count} abstract pages")


if __name__ == "__main__":
    main()
