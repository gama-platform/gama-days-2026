"""Checks before depositing the abstracts on HAL (step C2 of REFORMAT_PLAN.md).

1. Account: if HAL_LOGIN and HAL_PASSWORD are set, fetch the SWORD service
   document with them (HTTP 200 = the account can use SWORD). Skipped otherwise.
2. Duplicates: search HAL for each title (all its longer words), keep hits
   whose normalized title is the same. Output: duplicates.csv.
3. Affiliations: query AuréHAL for each distinct affiliation (any word,
   acronym and name boosted), keep the best valid or incoming structures as
   candidates. They are suggestions only; Output: structures.csv, for a
   manual choice in its "chosen" column (structure docid, or "new").

Run: python check_hal.py   (reads metadata.json)
"""
import base64
import csv
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.archives-ouvertes.fr"
SERVICE_DOC = API + "/sword/servicedocument"
UA = {"User-Agent": "gamadays-book-hal-check/1.0"}
CANDIDATES = 3
STOP = {"of", "the", "and", "de", "la", "le", "des", "du", "for", "in", "et", "d", "l", "f"}


def get_json(path: str, params: dict) -> dict:
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def norm(s: str) -> str:
    s = re.sub(r"['’]", "", s)  # "Hanoi's" -> "Hanois", else the phrase search misses it
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def check_account() -> str:
    login, password = os.environ.get("HAL_LOGIN"), os.environ.get("HAL_PASSWORD")
    if not login or not password:
        return "skipped (HAL_LOGIN / HAL_PASSWORD not set)"
    token = base64.b64encode(f"{login}:{password}".encode()).decode()
    req = urllib.request.Request(SERVICE_DOC, headers={**UA, "Authorization": f"Basic {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return f"OK (HTTP {r.status})"
    except urllib.error.HTTPError as e:
        return f"FAILED (HTTP {e.code})"


def check_duplicates(records: list[dict]) -> list[dict]:
    rows = []
    for r in records:
        words = norm(r["title"])
        # every longer word of the title (a phrase search misses "Hanoi's")
        terms = [w for w in re.split(r"[^a-z0-9]+", norm(r["title"].replace("'", " ").replace("’", " ")))
                 if len(w) > 3]
        res = get_json("/search/", {
            "q": " AND ".join(f"title_t:{w}" for w in terms),
            "fl": "halId_s,title_s,docType_s,authFullName_s,producedDateY_i,uri_s",
            "rows": 20, "wt": "json"})
        for d in res["response"]["docs"]:
            if any(norm(t) == words for t in d.get("title_s", [])):
                rows.append({"key": r["key"], "title": r["title"], "halId": d["halId_s"],
                             "docType": d.get("docType_s", ""),
                             "year": d.get("producedDateY_i", ""),
                             "authors": "; ".join(d.get("authFullName_s", [])),
                             "url": d.get("uri_s", "")})
    return rows


def structure_query(aff: str) -> str:
    """Any word may match; acronyms and names weigh more than the full text."""
    words = [w for w in norm(aff).split() if w not in STOP and not w.isdigit()]
    if not words:
        return ""
    w = " OR ".join(words)
    return f"acronym_t:({w})^4 OR name_t:({w})^2 OR text:({w})"


def check_structures(records: list[dict]) -> list[dict]:
    uses: dict[str, list[str]] = {}
    for r in records:
        for text in r["affiliations"].values():
            uses.setdefault(text, []).append(r["key"])
    rows = []
    for text, keys in sorted(uses.items(), key=lambda kv: -len(kv[1])):
        q = structure_query(text)
        docs = get_json("/ref/structure/", {
            "q": q,
            "fq": "valid_s:(VALID OR INCOMING)",
            "fl": "docid,label_s,type_s,valid_s,country_s,score",
            "rows": CANDIDATES, "wt": "json"})["response"]["docs"] if q else []
        row = {"affiliation": text, "abstracts": " ".join(keys), "chosen": ""}
        for i in range(CANDIDATES):
            d = docs[i] if i < len(docs) else {}
            row[f"cand{i + 1}_docid"] = d.get("docid", "")
            row[f"cand{i + 1}"] = (f"{d['label_s']} ({d.get('type_s', '')}, "
                                  f"{d.get('country_s', '')}, {d.get('valid_s', '')})") if d else ""
        rows.append(row)
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    records = json.loads((HERE / "metadata.json").read_text(encoding="utf-8"))
    print("account:", check_account())
    dups = check_duplicates(records)
    write_csv(HERE / "duplicates.csv", dups)
    print(f"duplicates: {len(dups)} hit(s) for {len({d['key'] for d in dups})} abstract(s)")
    for d in dups:
        print(f"  {d['key']}: {d['halId']} {d['docType']} {d['year']} {d['authors'][:60]}")
    structs = check_structures(records)
    write_csv(HERE / "structures.csv", structs)
    print(f"affiliations: {len(structs)} distinct, "
          f"{sum(1 for s in structs if s['cand1_docid'])} with a candidate -> structures.csv")


if __name__ == "__main__":
    main()
