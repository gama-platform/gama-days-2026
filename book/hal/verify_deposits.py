"""Check every HAL deposit listed in deposits.csv.

For each deposit:
- package: the PDF in packages/<key>.zip shows the abstract's title on its
  first page and has the abstract's page count; meta.xml carries the title,
  authors (in order), affiliations, keywords and abstract of metadata.json;
- HAL: status of the deposit through SWORD (verify = awaiting moderation,
  accept = online, replace = changes asked by the moderators).
Also: every depositable abstract deposited once, no HAL id used twice.

Credentials: HAL_LOGIN / HAL_PASSWORD. Run: python verify_deposits.py
"""
import base64
import csv
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import fitz

from check_hal import norm

HERE = Path(__file__).resolve().parent
API = "https://api.archives-ouvertes.fr/sword/"
TEI = {"t": "http://www.tei-c.org/ns/1.0"}


def hal_status(hal_id: str, token: str) -> str:
    req = urllib.request.Request(API + hal_id, headers={"Authorization": f"Basic {token}",
                                                         "User-Agent": "gamadays-book-hal-check/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
    status = re.search(r"<status>(.*?)</status>", body)
    comment = re.search(r"<comment>(.*?)</comment>", body, re.S)
    return (status.group(1) if status else "?") + (f" ({comment.group(1).strip()})" if comment and comment.group(1).strip() else "")


def check_package(rec: dict) -> list[str]:
    errs = []
    with zipfile.ZipFile(HERE / "packages" / f"{rec['key']}.zip") as z:
        tei = ET.fromstring(z.read("meta.xml"))
        pdfs = [n for n in z.namelist() if n.endswith(".pdf")]
        pdf = fitz.open(stream=z.read(pdfs[0]), filetype="pdf")
    # PDF: right abstract, right length
    first_page = norm(pdf[0].get_text())
    title_words = norm(rec["title"]).split()[:8]
    if " ".join(title_words) not in first_page:
        errs.append("title not on the PDF's first page")
    want_pages = rec["pages"][1] - rec["pages"][0] + 1
    if pdf.page_count != want_pages:
        errs.append(f"PDF has {pdf.page_count} pages, expected {want_pages}")
    # TEI: same metadata
    bf = tei.find(".//t:biblFull", TEI)
    if norm(bf.findtext("t:titleStmt/t:title", "", TEI)) != norm(rec["title"]):
        errs.append("title differs")
    names = [(a.findtext(".//t:forename", "", TEI), a.findtext(".//t:surname", "", TEI))
             for a in bf.findall("t:titleStmt/t:author", TEI)]
    if names != [(a["forename"], a["surname"]) for a in rec["authors"]]:
        errs.append("authors differ")
    ids = {o.get("{http://www.w3.org/XML/1998/namespace}id") for o in tei.findall(".//t:org", TEI)}
    for a in bf.findall("t:titleStmt/t:author", TEI):
        refs = [f.get("ref").lstrip("#") for f in a.findall("t:affiliation", TEI)]
        if any(r not in ids for r in refs):
            errs.append("affiliation reference without structure")
    if not any(a.findall("t:affiliation", TEI) for a in bf.findall("t:titleStmt/t:author", TEI)):
        errs.append("no affiliated author")
    for a, want in zip(bf.findall("t:titleStmt/t:author", TEI), rec["authors"]):
        if want["affiliations"] and not a.findall("t:affiliation", TEI):
            errs.append(f"{want['surname']}: affiliation lost")
    kw = [t.text for t in bf.findall(".//t:keywords/t:term", TEI)]
    if kw != rec["keywords"]:
        errs.append("keywords differ")
    if norm(bf.findtext(".//t:abstract", "", TEI)) != norm(rec["abstract"]):
        errs.append("abstract differs")
    return errs


def main() -> None:
    records = {r["key"]: r for r in json.loads((HERE / "metadata.json").read_text(encoding="utf-8"))}
    with (HERE / "deposits.csv").open(encoding="utf-8-sig") as f:
        deposits = list(csv.DictReader(f))
    with (HERE / "duplicates.csv").open(encoding="utf-8-sig") as f:
        on_hal = {r["key"] for r in csv.DictReader(f)}
    token = base64.b64encode(f"{os.environ['HAL_LOGIN']}:{os.environ['HAL_PASSWORD']}".encode()).decode()

    problems = []
    keys = [d["key"] for d in deposits]
    hal_ids = [d["hal_id"] for d in deposits]
    for k in {k for k in keys if keys.count(k) > 1}:
        problems.append(f"{k}: deposited more than once")
    for h in {h for h in hal_ids if hal_ids.count(h) > 1}:
        problems.append(f"{h}: HAL id used twice")
    missing = set(records) - set(keys) - on_hal
    statuses = {}
    for d in deposits:
        rec = records[d["key"]]
        for e in check_package(rec):
            problems.append(f"{d['key']} ({d['hal_id']}): {e}")
        statuses[d["hal_id"]] = s = hal_status(d["hal_id"], token)
        print(f"{d['key']:8} {d['hal_id']}  {s:10} {rec['title'][:60]}")
    counts = {}
    for s in statuses.values():
        counts[s] = counts.get(s, 0) + 1
    print(f"\n{len(deposits)} deposits, HAL status: {counts}")
    print(f"not deposited (and not already on HAL): {sorted(missing)}")
    print(f"problems ({len(problems)}):", *problems, sep="\n  ")


if __name__ == "__main__":
    main()
