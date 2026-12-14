# Plan: fix off-template abstracts, rebuild the book, deposit each abstract on HAL

Status (2026-12-14): **steps A and B done** (commit de4313d). Next: step C
(HAL), planned below.

Step B results (2026-12-14):
- Re-typeset with the template (`reformatted/<id>/abstract.tex`, compiled with
  **pdflatex**: under LuaLaTeX the class's T1 Times drops ł/ś):
  - Kimbangi 760375, Dziedzic 769697, Soulé 775244, Carles 769765: body
    text to 10pt;
  - Szurlej (key `szurlej` in `toc.json`): full template;
  - Stolte 769659: "A./B./C." and "…" removed.
- Figures are vector crops of the originals (`fig*.pdf`).
- Word check against the originals: same words, apart from hyphenation,
  restored ligatures (Carles) and the removed placeholders.
- Czajka 772398: blank page dropped (`originals/772398.pdf` = its first page).
- Kakeu Tuekam: accepted as is (decision 2026-12-14).
- Also re-typeset: Huong Ngan Vu 769635 (was Computer Modern, another class)
  and Sabaj 771973 (placeholder "Additional material" removed; superscripts
  fixed; missing spaces "resourcesagainst", "emotionalexperience",
  "traveltimes" kept as submitted).
- Final check: every abstract follows the template, except the accepted
  cases (page counts; Kakeu Tuekam).

Step A results:
- `toc.json` now has an `id` field per entry (Sciencesconf id; `null` for
  Szurlej, whose pages carry no embedded file).
- The book has 57 abstracts and grew from 89 to 93 abstract pages.
- `build_book.py` assembles submission by submission (`reformatted/` →
  `originals/` → `abstracts.pdf`), recomputes page numbers and stamps its own
  number and rule.
- Huynh: `reformatted/765298/abstract.tex` merges the accepted abstract text
  with the QR-code "Additional material" of the December resubmission. The
  leftover template "A." before the author's name is dropped.
- Numbers are skipped on 18 pages and rules on 5, where the author's content
  runs into the margin. Those are mostly abstracts on the B list; also
  printed p. 3 (Pierre), whose title starts at the very top of the page.
  `check_abstracts.py` should also check the margins.

Three stages, in order:
- **A.** bring the authors' new versions into the book
- **B.** re-typeset the abstracts that don't follow the template
  (`public/Style-GamaDays2026.zip`, `gamadays.cls`)
- **C.** export each abstract as its own PDF and batch-deposit them on HAL
  through the API

## Decisions

- **Layout only.** Authors' text is kept word for word. Nothing is shortened,
  even past the 500-word limit (Le Goff ≈523, Delattre ≈593), and missing items
  such as an email are not filled in.
- **Images are optional and can go anywhere.**
- **Page count is not an issue** (decided 2026-12-14). Abstracts may run to
  2–3 pages, with or without figures. Only blank pages are removed.
- **References:** kept at the end as an unnumbered `\subsection*{References}`
  in `\small`. This is a default; the template has no references section.
- **No author sign-off** before republishing.
- **Page numbers change** and are recomputed. The website's contents page
  (`src/pages/book.astro`) reads `src/data/book.json`, which `build_book.py`
  regenerates from `toc.json`.
- **Huynh (Next-Generation Infrastructure): keep the version already in the
  book.** The 2026-12 resubmission (`latex(1).zip`, a 3-page report with
  numbered sections) is not used.
- **HAL: batch deposit through the API** (SWORD), one HAL record per abstract.
  Basis for depositing on the authors' behalf: the CfP states "All accepted
  abstracts will be published on the HAL open archive".

## A. New versions from authors (received 2026-12-14)

| Abstract | Printed p. | File in `~/Downloads` | Pages now | Note |
|---|---|---|---|---|
| Boton – livestock feed allocation | 4 | `XB_Abstract_submitted_to_the_Gama_Days-4.pdf` | 1 → 2 (figure) | |
| Lesquoy – MAELIA–STICS coupling | 8 | `Gama_days___coupling_STICS-1.pdf` | 1 → 2 (figure) | |
| Lesquoy – Learning in and with GAMA | 54 | `Learning_in_and_with_GAMA___GAMA_days_2026-2.pdf` | 1 → 2 (figure) | |
| Proverbio – green corridors BDI | 67 | `Proverbio_abstract.pdf` | 1 → 1 | an `originals/` file may already cover this id (restored text, commit b0f9c0b); the new file replaces it |
| Biré – PHU CU 2050 | 62 | `Bire_LNthuyDuong_gamadays2026_cameraready.pdf` | 1 → 2 (figure) | fix title in `toc.json` ("Of interactive simulations and bureaucrats…" → "PHU CU 2050: an attempt at unveiling hydraulic uncertainties using an interactive simulation") |
| Delattre – BioChains | 28 | `abstract_hadrien_delattre_gama_days(1).docx` | 2 → 2 (figure) | convert to PDF with Word (`SaveAs2`, format 17); fixes its "2 pages without a figure" flag |

All six follow the template (Biré uses Liberation Serif, a Times look-alike:
accepted).

Steps:
1. **Map each submission to its Sciencesconf id.** In `abstracts.pdf`, each
   page embeds the author's PDF as a form XObject with
   `/PTEX.FileName (./<id>.pdf)`. Group the pages by id and match the new
   files by title. Write the mapping into `toc.json` (new field `id`); stages
   B and C need it too.
2. **Copy the files into `book/originals/<id>.pdf`.** Keep the downloaded file
   names in a small `originals/SOURCES.md`, since `originals/` is gitignored.
3. **Variable page count in `build_book.py`.** Today `use_original()` swaps
   page for page inside Sciencesconf's frame, which can't handle 1 → 2.
   Instead:
   - Rebuild the abstracts part submission by submission. Source priority:
     `reformatted/<id>.pdf` (stage B), then `originals/<id>.pdf`, then the
     embedded pages of `abstracts.pdf`.
   - For the last source, draw only the embedded form XObject on a fresh A4
     page. That drops Sciencesconf's number and rule without regex surgery.
     Draw a whole `originals/` or `reformatted/` file as is.
   - Recompute each abstract's first printed page and rewrite the `page`
     fields in `toc.json`.
   - Stamp our own page number at the bottom centre and a rule on each
     abstract's first page. If the number would sit on content (the check in
     `number_clashes()`), skip it.
   - The contents, bookmarks, page labels and `book.json` follow from
     `toc.json` as today.
4. **Check the rebuilt book:**
   - the six new versions appear in place;
   - the page count goes up by 4 (four abstracts grow from 1 to 2 pages);
   - contents links land on the right pages;
   - `npm run dev` → `/book` shows the new page numbers.

## B. Abstracts to re-typeset

9 abstracts to re-typeset, plus 1 blank page to drop (status 2026-12-14,
checked on the book rebuilt after stage A; page count is not an issue). Pages
are printed page numbers in that book; the PDF page is 2 higher.

| Printed p. | Id | Abstract | Problem |
|---|---|---|---|
| 18–19 | 760375 | Kimbangi – Traffic jam, Kinshasa | body text 9pt, title 14pt |
| 34–35 | 769635 | Huong Ngan Vu – Evacuation Scenarios, 2020 Flood | Computer Modern, different class, own page numbers |
| 45 | 769697 | Dziedzic – Iterated Prisoner's Dilemma | body text 8pt, indented paragraphs |
| 50–51 | 775244 | Soulé – GAMAX | body text 9pt |
| 74–75 | 769275 | Kakeu Tuekam – SBDI Architecture | Abstract before Keywords, extra "Results" section, 9pt (source: `originals/769275.pdf`) |
| 80–81 | 771973 | Sabaj – Autistic Spatial Experience | Additional material still the template placeholder text |
| 83–84 | (none) | Szurlej – Habit Formation (SAS) | Computer Modern 11pt, no Keywords / Abstract headings, indented paragraphs |
| 85 | 769659 | Stolte – SIMBA | template placeholders left in ("A./B./C." before names, "…" line) |
| 87 | 769765 | Carles – TsunaWAVE | Calibri 12pt, Keywords inline |
| 46–47 | 772398 | Czajka – From Relief Camp to Slum or City | blank second page only: drop it, no re-typesetting |

Szurlej has no Sciencesconf id in `abstracts.pdf`. For `reformatted/`, give
it an id from the Sciencesconf admin, or key that entry by a name in
`toc.json`.

Minor, not on the list: Pierre (p. 3) has its title against the top edge of
the page.

Steps (all in `book/`):
1. **Detect: `check_abstracts.py`.**
   - Group pages by Sciencesconf id. For each submission, check:
     - body font is Times (Times New Roman / Nimbus Roman / Liberation Serif)
       at 10pt;
     - Keywords → Abstract → (Additional material) are present as headings,
       in that order;
     - no blank page;
     - no template placeholder text is left ("(Obligatory.)", "(Optional.)",
       "A. Name…").
   - Write `flagged.json`: id, title, pages and reasons. Step 1 regenerates
     the list above, so trust its output over the tables.
   - How the check works (prototyped with PyMuPDF): font and size per text
     span; a heading is a short, all-bold line; a figure is an embedded image
     or a cluster of vector drawings. Ignore our own stamped page number.
2. **Extract: `extract_abstract.py <id>`.**
   - Draft `reformatted/<id>/abstract.tex` on `\documentclass{gamadays}`:
     title, authors with `\up{}` affiliation numbers, affiliations, emails,
     keywords, abstract paragraphs, additional material, references.
   - Figures: crop each figure's region from the original into a vector PDF
     (`show_pdf_page` with a clip rect), then `\includegraphics` it with its
     caption.
   - Each draft needs a manual pass against the original: text extraction
     loses italics, maths, superscripts and some ligatures (TsunaWAVE
     extracts as "evacua<on").
3. **Typeset.**
   - Put `gamadays.cls` in `book/`, unchanged from the zip.
   - `lualatex` each draft and copy the result to `reformatted/<id>.pdf`.
     Stage A's build then picks it up first.
4. **Verify.**
   - Run `check_abstracts.py` on the rebuilt book: the 9 must pass.
   - Word diff each original against its reformatted version: the words must
     match apart from hyphenation and ligatures.
   - Make a contact sheet of the changed pages for a visual check.

`reformatted/` holds hand-reviewed sources, so commit it. `abstracts.pdf` and
`originals/` stay gitignored.

## C. HAL: one PDF and one record per abstract, deposited by API

### C1. Isolate each abstract: `export_abstracts.py`
- For every submission, write `hal/<id>.pdf` from the same source priority as
  the book (`reformatted/` → `originals/` → the embedded form XObject on a
  fresh page). No book page numbers, rules or cover.
- Write `hal/<id>.json` with the metadata the deposit needs: title, authors
  (in order), affiliations per author, keywords, abstract text, language, and
  the corresponding author's email.
- Metadata source, in order of preference:
  1. a metadata export of the accepted submissions from the Sciencesconf admin
     (CSV/XML: titles, authors, affiliations, keywords, abstract);
  2. otherwise extracted from each PDF's header and Keywords / Abstract
     sections, then reviewed by hand.

### C2. Check before depositing: `check_hal.py`
- **Account:** the SWORD docs only ask for "a valid depositor account"; no
  special right is named. Confirm with one production request carrying
  `X-test: 1` (dry run: authenticated and validated, nothing stored).
  Credentials come from environment variables `HAL_LOGIN` / `HAL_PASSWORD`,
  never from a file in the repo.
- **Duplicates:** search the HAL API
  (`api.archives-ouvertes.fr/search/?q=title_t:"…"`) for each title. Authors
  may already have deposited their abstract; skip those and list them.
  SWORD also refuses a duplicate title by default (`ForceDoublonByTitle: 0`).
- **Affiliations:** match each affiliation to a HAL structure (AuréHAL,
  `api.archives-ouvertes.fr/ref/structure/?q=…`), preferably through its ROR
  id. Write `hal/structures.csv` (affiliation text → structure id or "new")
  for a manual review. This is the slow part.
- **Done 2026-12-14:** account OK (HTTP 200 on the SWORD service document).
  5 abstracts already on HAL (`hal/duplicates.csv`): 766239, 769658, 766128,
  767475, 764830, left out of the batch. Affiliations decided in
  `hal/structures_chosen.csv`: 89 lines linked to existing HAL structures
  (`docids`, space-separated when a line names two units), 24 lines → 18 new
  structures (`new_name`, attached to `new_parent` when that is in HAL).
- **C1 and dry run done 2026-12-14:** `export_abstracts.py` → `hal/pdf/<key>.pdf`;
  `deposit_hal.py --test` accepted every depositable abstract. Duplicate search
  redone with all title words: 7 already on HAL (adds 772136 hal-05808188,
  769924 hal-05866774). 768531 (Biegel) refused: HAL needs at least one
  affiliated author; on hold until his affiliation is known. New structures
  without a parent must be type "institution".
- **Deposited 2026-12-14:** 49 abstracts, hal-05907630 (763144, first, checked
  by hand) to hal-05907683, listed in `hal/deposits.csv`; awaiting HAL
  moderation. Left: 768531 (Biegel, affiliation to confirm), collection
  GAMADAYS2026 (email to hal.support@ccsd.cnrs.fr).

### C3. Deposit: `deposit_hal.py` (HAL SWORD API)
Facts from https://api.archives-ouvertes.fr/docs/sword and its COMM example
(`/documents/comm.xml`), read 2026-12-14:
- POST to `https://api.archives-ouvertes.fr/sword/hal`. Test instance:
  `https://api-preprod.archives-ouvertes.fr/sword/hal` (probably needs its own
  account), or `X-test: 1` on production.
- HTTP Basic auth. Headers:
  - `Packaging: http://purl.org/net/sword-types/AOfr`;
  - `Content-Type: application/zip`;
  - `Content-Disposition: attachment; filename=meta.xml`.
- The zip holds `meta.xml` (HAL TEI) and the PDF. The TEI refers to the file
  with `<ref type="file" target="<id>.pdf" subtype="author" n="1"/>`.
- Answer: `201 Created`, an Atom entry with the HAL id (`hal-0…`), URL and
  version. Status: `GET …/sword/<halid>v<version>` (accept / verify / update…).
  Replace: `PUT …/sword/<halid>`. Delete: only before acceptance.
- TEI per abstract:
  - title, authors with affiliations (`#struct-n` → `listOrg`, ROR /
    structure ids), keywords, abstract, language `en`;
  - `halTypology` COMM;
  - `halDomain`: default `info.info-ma` (multi-agent systems); to confirm,
    some abstracts may also fit `info.info-mo` or a thematic domain;
  - notes: audience international, peer reviewed by the programme committee,
    no proceedings, not invited, not popular;
  - meeting: "GAMA Days 2026", start 2026-11-23, end 2026-11-25, online,
    country FR (organiser IRD / UMMISCO).
- Licence: CC BY. The licence field isn't in the SWORD docs: take it from
  the full schema (`hal.archives-ouvertes.fr/documents/aofr.xsd`).
- Order of runs:
  1. `X-test: 1` dry run on all 57;
  2. 1–2 real deposits, checked on HAL;
  3. the rest.
  Log each result (HAL id or error) to `hal/deposits.csv`, so a rerun skips
  what's already deposited.
- Depositor and owners: the account running the script is the depositor of
  all 57. `On-Behalf-Of` (login / idHAL / ORCID) can name authors' accounts,
  but their HAL logins are mostly unknown. Authors can ask for ownership
  sharing afterwards.

### C4. Open points
- Ask CCSD (hal.support@ccsd.cnrs.fr) for a "GAMADAYS2026" collection
  grouping the deposits. The SWORD docs show no collection parameter; a
  collection usually gathers records by a rule (e.g. conference title).
- The CfP statement ("All accepted abstracts will be published on the HAL
  open archive") is the basis for depositing on the authors' behalf. HAL
  moderation may still ask for the authors' agreement.
- Figures in abstracts: assumed publishable under the authors' own deposit
  terms (CC BY).
- Optional: deposit the whole book as one proceedings item, in addition to
  the abstracts.
- Not chosen: Sciencesconf's built-in "Export of papers to HAL". Its docs say
  only full texts are exported, not abstracts.
