"""Step C1: cut the book into one PDF per abstract, for the HAL deposit.

Reads public/book-gamadays2026-en.pdf and metadata.json (printed pages),
writes pdf/<key>.pdf (gitignored) with title and authors in the PDF metadata.
Run: python export_abstracts.py
"""
import json
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[1] / "public" / "book-gamadays2026-en.pdf"
OUT = HERE / "pdf"
FRONT = 4  # cover + contents pages before printed page 2
FIRST_PRINTED = 2


def main() -> None:
    records = json.loads((HERE / "metadata.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    book = fitz.open(BOOK)
    total = 0
    for r in records:
        first, last = (FRONT + p - FIRST_PRINTED for p in r["pages"])
        doc = fitz.open()
        doc.insert_pdf(book, from_page=first, to_page=last)
        doc.set_metadata({
            "title": r["title"],
            "author": "; ".join(f"{a['forename']} {a['surname']}" for a in r["authors"]),
            "subject": "GAMA Days 2026, book of abstracts",
            "keywords": "; ".join(r["keywords"]),
        })
        path = OUT / f"{r['key']}.pdf"
        doc.save(path, garbage=4, deflate=True)
        total += path.stat().st_size
        print(f"{r['key']}: pages {r['pages'][0]}-{r['pages'][1]}, {path.stat().st_size / 1e6:.1f} MB")
    print(f"{len(records)} PDFs, {total / 1e6:.0f} MB in {OUT}")


if __name__ == "__main__":
    main()
