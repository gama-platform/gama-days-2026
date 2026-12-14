"""Step C3: deposit the abstracts on HAL through the SWORD API.

For each abstract of metadata.json not already on HAL (duplicates.csv):
build meta.xml (HAL TEI, type COMM) and a zip with meta.xml + pdf/<key>.pdf,
then POST it to HAL. Affiliations come from structures_chosen.csv: existing
HAL structures by docid, the others created as new structures (attached to
their parent institution when it is in HAL).

  python deposit_hal.py --test [KEY ...]   dry run (X-test: 1): HAL validates, stores nothing
  python deposit_hal.py --real KEY [KEY]   real deposit of these abstracts
  python deposit_hal.py --real all         real deposit of every abstract not yet deposited

Credentials: environment variables HAL_LOGIN and HAL_PASSWORD.
Outputs: packages/<key>.zip, responses/<key>.xml, dryrun.csv or deposits.csv
(real deposits are appended to deposits.csv and skipped on later runs).
"""
import argparse
import base64
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
SWORD = "https://api.archives-ouvertes.fr/sword/hal"
UA = "gamadays-book-hal-deposit/1.0"

MEETING = {"title": "GAMA Days 2026", "start": "2026-11-23", "end": "2026-11-25",
           "settlement": "Online", "country": "FR"}
DOMAIN = "info.info-ma"
LICENCE = "https://creativecommons.org/licenses/by/4.0/"


def x(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def load_structures() -> dict[str, dict]:
    """Affiliation text -> {"docids": [...], "new": (name, parent, country) or None}."""
    out = {}
    with (HERE / "structures_chosen.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            new = (r["new_name"], r["new_parent"], r["new_country"]) if r["new_name"] else None
            out[r["affiliation"]] = {"docids": r["docids"].split(), "new": new}
    return out


def author_xml(a: dict, refs: list[str], indent: str) -> str:
    lines = [f'{indent}<author role="aut">',
             f"{indent}  <persName>",
             f'{indent}    <forename type="first">{x(a["forename"])}</forename>',
             f"{indent}    <surname>{x(a['surname'])}</surname>",
             f"{indent}  </persName>"]
    if a.get("email"):
        lines.append(f"{indent}  <email>{x(a['email'])}</email>")
    lines += [f'{indent}  <affiliation ref="#{r}"/>' for r in refs]
    lines.append(f"{indent}</author>")
    return "\n".join(lines)


def build_tei(rec: dict, structures: dict, pdf_name: str) -> str:
    # structure references of each affiliation number, and the orgs to list
    orgs: dict[str, str] = {}
    refs_of: dict[str, list[str]] = {}
    for num, text in rec["affiliations"].items():
        s = structures[text]
        refs = []
        for d in s["docids"]:
            rid = f"struct-{d}"
            orgs.setdefault(rid, f'      <org type="laboratory" xml:id="{rid}"/>')
            refs.append(rid)
        if s["new"]:
            name, parent, country = s["new"]
            rid = "localStruct-" + re.sub(r"[^A-Za-z0-9]+", "-", f"{name}-{parent}").strip("-")
            rel = (f'\n        <listRelation><relation active="#struct-{parent}" type="direct"/></listRelation>'
                   if parent else "")
            kind = "laboratory" if parent else "institution"  # HAL wants a parent for a laboratory
            orgs.setdefault(rid, (
                f'      <org type="{kind}" xml:id="{rid}">\n'
                f"        <orgName>{x(name)}</orgName>\n"
                f'        <desc><address><country key="{country.upper()}"/></address></desc>{rel}\n'
                f"      </org>"))
            refs.append(rid)
        refs_of[num] = refs

    def authors(indent: str) -> str:
        return "\n".join(author_xml(a, [r for n in a["affiliations"] for r in refs_of[n]], indent)
                         for a in rec["authors"])

    back = ("\n    <back>\n      <listOrg type=\"structures\">\n" + "\n".join(orgs.values())
            + "\n      </listOrg>\n    </back>") if orgs else ""
    title = x(rec["title"])
    terms = "\n".join(f'              <term xml:lang="en">{x(k)}</term>' for k in rec["keywords"])
    m = MEETING
    return f"""<?xml version="1.0" encoding="utf-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:hal="http://hal.archives-ouvertes.fr/">
  <text>
    <body>
      <listBibl>
        <biblFull>
          <titleStmt>
            <title xml:lang="en">{title}</title>
{authors("            ")}
          </titleStmt>
          <editionStmt>
            <edition>
              <date type="whenProduced">{m["start"]}</date>
              <ref type="file" target="{pdf_name}" subtype="author" n="1"/>
            </edition>
          </editionStmt>
          <publicationStmt>
            <availability>
              <licence target="{LICENCE}"/>
            </availability>
          </publicationStmt>
          <notesStmt>
            <note type="audience" n="2"/>
            <note type="invited" n="0"/>
            <note type="popular" n="0"/>
            <note type="peer" n="1"/>
            <note type="proceedings" n="0"/>
          </notesStmt>
          <sourceDesc>
            <biblStruct>
              <analytic>
                <title xml:lang="en">{title}</title>
{authors("                ")}
              </analytic>
              <monogr>
                <meeting>
                  <title>{x(m["title"])}</title>
                  <date type="start">{m["start"]}</date>
                  <date type="end">{m["end"]}</date>
                  <settlement>{x(m["settlement"])}</settlement>
                  <country key="{m["country"]}"/>
                </meeting>
                <imprint/>
              </monogr>
            </biblStruct>
          </sourceDesc>
          <profileDesc>
            <langUsage>
              <language ident="en"/>
            </langUsage>
            <textClass>
              <keywords scheme="author">
{terms}
              </keywords>
              <classCode scheme="halDomain" n="{DOMAIN}"/>
              <classCode scheme="halTypology" n="COMM"/>
            </textClass>
            <abstract xml:lang="en">{x(rec["abstract"])}</abstract>
          </profileDesc>
        </biblFull>
      </listBibl>
    </body>{back}
  </text>
</TEI>
"""


def post(zip_path: Path, test: bool) -> tuple[int, str]:
    login, password = os.environ.get("HAL_LOGIN"), os.environ.get("HAL_PASSWORD")
    if not login or not password:
        sys.exit("HAL_LOGIN / HAL_PASSWORD not set")
    token = base64.b64encode(f"{login}:{password}".encode()).decode()
    headers = {
        "User-Agent": UA,
        "Authorization": f"Basic {token}",
        "Packaging": "http://purl.org/net/sword-types/AOfr",
        "Content-Type": "application/zip",
        "Content-Disposition": "attachment; filename=meta.xml",
    }
    if test:
        headers["X-test"] = "1"
    req = urllib.request.Request(SWORD, data=zip_path.read_bytes(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def summary(body: str) -> dict:
    """HAL id, URL and error text from the SWORD Atom response."""
    def tag(name):
        m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", body, re.S)
        return m.group(1).strip() if m else ""
    hal_id = tag("id")
    link = re.search(r'<link[^>]*rel="alternate"[^>]*href="([^"]+)"', body)
    err = " | ".join(re.sub(r"\s+", " ", t).strip()
                     for t in re.findall(r"<sword:verboseDescription>(.*?)</sword:verboseDescription>", body, re.S))
    if not err:
        err = " | ".join(re.sub(r"\s+", " ", t).strip() for t in re.findall(r"<summary[^>]*>(.*?)</summary>", body, re.S))
    return {"hal_id": hal_id, "url": link.group(1) if link else "", "message": err[:500]}


def main() -> None:
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--test", nargs="*", metavar="KEY")
    g.add_argument("--real", nargs="+", metavar="KEY")
    args = p.parse_args()
    keys = args.real or args.test
    args.test = args.test is not None

    records = json.loads((HERE / "metadata.json").read_text(encoding="utf-8"))
    with (HERE / "duplicates.csv").open(encoding="utf-8-sig") as f:
        on_hal = {r["key"] for r in csv.DictReader(f)}
    log = HERE / "deposits.csv"
    deposited = set()
    if log.exists():
        with log.open(encoding="utf-8-sig") as f:
            deposited = {r["key"] for r in csv.DictReader(f) if r["hal_id"]}
    todo = [r for r in records if r["key"] not in on_hal | deposited]
    if keys and keys != ["all"]:
        unknown = set(keys) - {r["key"] for r in todo}
        if unknown:
            sys.exit(f"not depositable (unknown, already on HAL or deposited): {sorted(unknown)}")
        todo = [r for r in todo if r["key"] in keys]

    structures = load_structures()
    for d in ("packages", "responses"):
        (HERE / d).mkdir(exist_ok=True)
    rows = []
    for rec in todo:
        key = rec["key"]
        pdf = HERE / "pdf" / f"{key}.pdf"
        pdf_name = f"gamadays2026-{key}.pdf"
        tei = build_tei(rec, structures, pdf_name)
        zip_path = HERE / "packages" / f"{key}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.xml", tei)
            z.write(pdf, pdf_name)
        status, body = post(zip_path, args.test)
        (HERE / "responses" / f"{key}{'.test' if args.test else ''}.xml").write_text(body, encoding="utf-8")
        s = summary(body)
        rows.append({"key": key, "status": status, **s, "title": rec["title"]})
        print(f"{key}: HTTP {status} {s['hal_id']} {s['url']} {s['message'][:200]}")

    out = HERE / ("dryrun.csv" if args.test else "deposits.csv")
    new_file = args.test or not out.exists()
    with out.open("w" if args.test else "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["key", "status", "hal_id", "url", "message", "title"])
        if new_file:
            w.writeheader()
        w.writerows(r for r in rows if args.test or r["hal_id"])
    ok = sum(1 for r in rows if 200 <= r["status"] < 300)
    print(f"{ok}/{len(rows)} accepted -> {out.name}")


if __name__ == "__main__":
    main()
