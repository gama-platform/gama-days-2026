"""Build metadata.json, the HAL metadata of each abstract.

Inputs:
  metadata.draft.json  title, keywords, abstract text (extract_metadata.py)
  authors.txt          authors, affiliations, emails, notes (reviewed by hand)
Output:
  metadata.json        one record per abstract, in book order

Checks: every abstract has authors; every affiliation number used is defined
and every defined affiliation is used; every email appears in that abstract's
printed header. Notes ("!" lines) are printed as the list of open points.
Run: python build_metadata.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFT = HERE / "metadata.draft.json"
AUTHORS = HERE / "authors.txt"
OUT = HERE / "metadata.json"


def read_authors() -> dict[str, dict]:
    records: dict[str, dict] = {}
    rec = None
    for n, line in enumerate(AUTHORS.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("=="):
            key = line[2:].strip()
            rec = records.setdefault(key, {"affiliations": {}, "authors": [], "notes": []})
        elif rec is None:
            raise ValueError(f"authors.txt:{n}: entry before the first '== key'")
        elif line.startswith("@"):
            num, text = line[1:].split(" ", 1)
            rec["affiliations"][num] = text.strip()
        elif line.startswith("!"):
            rec["notes"].append(line[1:].strip())
        else:
            name, affs, email = (p.strip() for p in line.split("|"))
            forename, surname = (p.strip() for p in name.split("/"))
            rec["authors"].append({
                "forename": forename,
                "surname": surname,
                "affiliations": [a.strip() for a in affs.split(",") if a.strip()],
                "email": email or None,
            })
    return records


def main() -> None:
    drafts = json.loads(DRAFT.read_text(encoding="utf-8"))
    reviewed = read_authors()
    problems, notes, out = [], [], []
    for d in drafts:
        key = d["key"]
        r = reviewed.get(key)
        if not r or not r["authors"]:
            problems.append(f"{key}: no authors in authors.txt")
            continue
        used = {a for au in r["authors"] for a in au["affiliations"]}
        for a in sorted(used - r["affiliations"].keys()):
            problems.append(f"{key}: affiliation {a} used but not defined")
        for a in sorted(r["affiliations"].keys() - used):
            problems.append(f"{key}: affiliation {a} defined but not used")
        header = " ".join(d["header"]).lower()
        for au in r["authors"]:
            email = au["email"]
            local = email.split("@")[0].lower() if email else ""
            if email and email.lower() not in header and local not in header:
                problems.append(f"{key}: email {email} not in the printed header")
        notes += [f"{key} ({d['title'][:50]}): {t}" for t in r["notes"]]
        out.append({
            "key": key,
            "title": d["title"],
            "pages": d["pages"],
            "language": "en",
            "authors": r["authors"],
            "affiliations": r["affiliations"],
            "keywords": [k.strip() for k in re.split(r"[;,]", d["keywords"]) if k.strip()],
            "abstract": d["abstract"],
        })
    for k in reviewed.keys() - {d["key"] for d in drafts}:
        problems.append(f"{k}: in authors.txt but not in the book")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{OUT.name}: {len(out)} abstracts, {sum(len(r['authors']) for r in out)} authorships")
    print(f"\nproblems ({len(problems)}):", *problems, sep="\n  ")
    print(f"\nnotes to check ({len(notes)}):", *notes, sep="\n  ")


if __name__ == "__main__":
    main()
