"""Draft HAL metadata for each abstract, extracted from the book PDF.

Reads ../../public/book-gamadays2026-en.pdf and ../toc.json, and writes
metadata.draft.json: per abstract, its key (Sciencesconf id or toc "key"),
title, printed pages, header lines (authors, affiliations, emails, with
superscripts written ^n^), keywords and abstract text.

The draft is reviewed by hand into metadata.json: author names, affiliation
numbers and affiliation texts come from free-form PDF headers, which no rule
parses reliably.
Run: python extract_metadata.py
"""
import json
import re
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
BOOK = HERE.parent.parent / "public" / "book-gamadays2026-en.pdf"
TOC = HERE.parent / "toc.json"
FRONT = 4  # cover + contents pages before printed page 2
FIRST_PRINTED = 2
OUT = HERE / "metadata.draft.json"

SECTION = re.compile(r"^(keywords?|abstract|additional material|references?|introduction)\b", re.I)


def lines_of(page: pymupdf.Page) -> list[dict]:
    """Text lines in reading order, superscripts marked ^...^, with font size and boldness."""
    H = page.rect.height
    out = []
    for b in page.get_text("dict", sort=True)["blocks"]:
        for l in b.get("lines", []):
            spans = [s for s in l["spans"] if s["text"].strip()]
            if not spans:
                continue
            main = max(spans, key=lambda s: len(s["text"].strip()))["size"]
            text = ""
            for s in l["spans"]:
                t = s["text"]
                sup = (s["flags"] & 1) or (t.strip() and s["size"] < 0.8 * main)
                text += f"^{t.strip()}^" if sup and t.strip() else t
            text = re.sub(r"\s+", " ", text).strip()
            if l["bbox"][1] > H - 60 and re.fullmatch(r"\d+", text):
                continue  # page number
            bold = all("bold" in s["font"].lower() or "medi" in s["font"].lower()
                       or s["flags"] & 16 for s in spans)
            out.append({"text": text, "size": round(main, 1), "bold": bool(bold), "y": round(l["bbox"][1])})
    return out


def section_texts(lines: list[dict]) -> dict:
    """Text under each section heading ('keywords', 'abstract', ...), headings found as bold short lines
    or as an inline 'Keywords:' prefix."""
    sections, current = {}, "header"
    for ln in lines:
        t = ln["text"]
        m = SECTION.match(t.replace("*", ""))
        if m and (ln["bold"] or len(t) < 25 or t.lower().startswith("keywords:")):
            current = m.group(1).lower().rstrip("s") if m.group(1).lower() != "keywords" else "keywords"
            if current == "keyword":
                current = "keywords"
            rest = t[m.end():].lstrip(" :")
            sections.setdefault(current, [])
            if rest:
                sections[current].append(rest)
            continue
        sections.setdefault(current, []).append(t)
    return sections


def join(lines: list[str]) -> str:
    text = ""
    for t in lines:
        if text.endswith("-") and not text.endswith(" -"):
            text = text[:-1] + t  # hyphenated line break
        else:
            text = f"{text} {t}" if text else t
    return text.strip()


def main() -> None:
    doc = pymupdf.open(BOOK)
    toc = json.loads(TOC.read_text(encoding="utf-8"))
    drafts = []
    for k, e in enumerate(toc):
        first = FRONT + e["page"] - FIRST_PRINTED
        last = FRONT + toc[k + 1]["page"] - FIRST_PRINTED - 1 if k + 1 < len(toc) else doc.page_count - 1
        lines = [ln for i in range(first, last + 1) for ln in lines_of(doc[i])]
        sec = section_texts(lines)
        header = sec.get("header", [])
        # drop the title lines: the largest font at the top of the header
        top = max((ln["size"] for ln in lines[:8]), default=0)
        header_lines = [ln["text"] for ln in lines if ln["text"] in header and ln["size"] < top - 0.5]
        drafts.append({
            "key": e.get("id") or e.get("key"),
            "title": e["title"],
            "toc_authors": e["authors"],
            "pages": [e["page"], e["page"] + last - first],
            "header": header_lines,
            "keywords": join(sec.get("keywords", [])),
            "abstract": join(sec.get("abstract", [])),
        })
    OUT.write_text(json.dumps(drafts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{OUT.name}: {len(drafts)} abstracts")
    for d in drafts:
        if not d["keywords"] or not d["abstract"]:
            print("  missing section:", d["key"], d["title"][:50], "keywords" if not d["keywords"] else "", "abstract" if not d["abstract"] else "")


if __name__ == "__main__":
    main()
