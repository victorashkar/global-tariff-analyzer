"""The WCO's correlation tables between editions of the Harmonized System, read into pairs of 6-digit codes.

Every five years or so the HS is amended: subheadings are split, merged, moved or deleted. A WTO Schedule is printed
in the edition it was last transposed to (the CTS page of each says which: "Harmonized System version HS 2007"),
while US exports by code (UN Comtrade) are reported in HS2022. A code the Schedule's edition does not print finds no
bound line unless the edition is converted.

The World Customs Organization publishes, for each amendment, Table II "correlating the <old> version to the <new>
version of the Harmonized System": each old subheading that changed, with the new subheading or subheadings its
goods went to, a new one marked "ex" when it takes only part of them. The WTO links the same tables from its
reference nomenclatures (ttd.wto.org/en/resources/reference-nomenclatures, documents G/MA/W/76, 105, 122 and 164).
A subheading the table does not name did not change and keeps its code.

The tables are PDFs with two columns. `pages` keeps each page's text as pypdf lays it out (columns kept apart by
spaces); `parse` reads them back:

* the page's column header ("HS 2002 ... HS 2007", "Version 2007 ... Version 2012") sets where the new column starts;
* a code in the old column opens an entry, and every code of the new column until the next entry belongs to it,
  also on the next page (an entry printed across a page break);
* some entries have words or a heading in the old column ("Applicable subheadings, in particular in headings 84.13,
  ...", "30.04"): parts of many codes that went to a new one. They are not pairs of codes and are kept apart
  (`Parsed.skipped`), with the new codes they name;
* three new codes are misprinted in the 2017-2022 table: "0712,34" and "8549,29" with a comma, and "28933.34" for
  2933.34 (between 2933.33 and 2933.35 under 2933.39). The printed text is kept with the code read, and the
  misprint is noted.

`relations` gives each pair its type within its table: 1:1 (the old code went to one new code that took from no
other), 1:n (split), n:1 (merged) or n:n. A code that is not in the table carries on under its own number, so a new
code also takes from itself when its number existed in the old edition and the table does not name it.

The code lists of each edition (to check the walk ends on live HS2022 codes) are UN Comtrade's classification
references H2 to H6 (comtradeapi.un.org/files/v1/app/reference/H6.json), public files that need no key.
"""
import io
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field

from . import http

EDITIONS = ("HS2002", "HS2007", "HS2012", "HS2017", "HS2022")
LATEST = "HS2022"
_WCO = "https://www.wcoomd.org/-/media/wco/public/global/pdf/topics/nomenclature/instruments-and-tools/"
# (old edition, new edition, URL of Table II as the WCO publishes it). Each is the revision that includes the
# corrigenda to Table II published before it (its first page says which).
TABLES = (
    ("HS2002", "HS2007", _WCO + "hs-nomenclature-older-edition/2007/correlations-2002-2007/"
                                "hs_correlation2007_table_ii_e_rev4cor.pdf"),
    ("HS2007", "HS2012", _WCO + "hs-nomenclature-2012/correlations-2007-2012/ii_trp0712rev3eng_fr.pdf"),
    ("HS2012", "HS2017", _WCO + "hs-nomenclature-2017/2016/table_ii_trp1217_en_rev1.pdf"),
    ("HS2017", "HS2022", _WCO + "hs-nomenclature-2022/table-ii_en.pdf"),
)
CODE_LISTS = {"HS2002": "H2", "HS2007": "H3", "HS2012": "H4", "HS2017": "H5", "HS2022": "H6"}
REFERENCE = "https://comtradeapi.un.org/files/v1/app/reference/%s.json"
TEXTS = "wco_table_ii.jsonl"
CODES = "hs6_codes.csv"
SEED_FIELDS = ["from_edition", "to_edition", "from_hs6", "to_hs6", "partial", "relation", "from_printed",
               "to_printed", "page", "source_file", "source_url", "note"]
# Misprints of the new column, read as the code they stand for (see the module's docstring).
MISPRINTS = {"28933.34": "293334"}

_HEADER = re.compile(r"(?:HS|Version)\s*(\d{4})")
_CODE = re.compile(r"(ex\s?)?(\d{4,5}[.,]\d{2})(?![\d.,]*\d)")
_HEADING = re.compile(r"^\d{2}\.\d{2}$")
_WORDS = re.compile(r"^(?:Applicable subheadings|Sous-positions applicables)")


def table_key(old, new):
    return "%s-%s" % (old[2:], new[2:])


def pages(pdf_bytes):
    """[text of each page] of a Table II PDF, laid out in columns, trailing spaces cut."""
    import pypdf                                    # imported here: only the refresh reads PDFs
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    return ["\n".join(line.rstrip() for line in page.extract_text(extraction_mode="layout").splitlines())
            for page in reader.pages]


@dataclass
class Parsed:
    pairs: list = field(default_factory=list)       # {page, from_printed, to_printed, from_hs6, to_hs6, partial, note}
    skipped: list = field(default_factory=list)     # {page, old (words or a heading), to_printed, to_hs6}


def _hs6(printed):
    number = printed[2:].strip() if printed.startswith("ex") else printed
    if number in MISPRINTS:
        return MISPRINTS[number], "misprinted %s in the table, read as %s.%s" % (
            number, MISPRINTS[number][:4], MISPRINTS[number][4:])
    digits = number.replace(".", "").replace(",", "")
    return digits, ("printed %s with a comma" % number) if "," in number else ""


def _entries(texts):
    """[(page, entry, [new code match])] in the order printed, where entry is {"from_printed"} or {"words"}, or None
    for new codes that continue the entry before them (an entry printed across a page break)."""
    found, split = [], None
    for number, text in enumerate(texts, 1):
        block = []                                  # the lines of one paragraph: (owner or None, [new code match])
        for line in text.splitlines() + [""]:
            header = list(_HEADER.finditer(line))
            if len(header) == 2:
                split = (header[0].end() + header[1].start()) // 2
            codes = list(_CODE.finditer(line)) if split is not None and len(header) != 2 else []
            left = line[:split].strip() if split is not None else ""
            old = [m for m in codes if m.start() < split]
            owner = ({"from_printed": old[0].group(0)} if old else
                     {"words": left} if left and (_HEADING.match(left) or _WORDS.match(left)) else None)
            new = [m for m in codes if m.start() >= split]
            if owner or new:
                block.append((owner, new))
                continue
            # A line with neither ends the paragraph. A new code goes to the entry on its line or the nearest above
            # in the paragraph; above the paragraph's first entry (an old code printed beside the middle of its new
            # codes, as 0303.80 in the 2007-2012 table), to that first entry.
            first = next((o for o, _ in block if o), None)
            above = None
            for owner, new in block:
                above = owner or above
                if new:
                    found.append((number, above or first, new))
            block = []
    return found


def parse(texts):
    """Parsed pairs of one Table II from the text of its pages (`pages`), in the order printed."""
    out, current = Parsed(), None
    for number, entry, new in _entries(texts):
        current = entry or current
        if current is None:
            raise ValueError("page %d: %s has no old code" % (number, new[0].group(0)))
        for m in new:
            printed = m.group(0)
            to_hs6, note = _hs6(printed)
            if "words" in current:
                out.skipped.append({"page": number, "old": current["words"], "to_printed": printed, "to_hs6": to_hs6})
                continue
            from_hs6, from_note = _hs6(current["from_printed"])
            out.pairs.append({"page": number, "from_printed": current["from_printed"], "to_printed": printed,
                              "from_hs6": from_hs6, "to_hs6": to_hs6, "partial": int(bool(m.group(1))),
                              "note": "; ".join(n for n in (from_note, note) if n)})
    return out


def relations(pairs, old_codes):
    """{(from_hs6, to_hs6): '1:1' | '1:n' | 'n:1' | 'n:n'} of one table's pairs. A new code also takes from its own
    number when that number is in the old edition (`old_codes`) and the table does not name it as an old code."""
    named = {p["from_hs6"] for p in pairs}
    out_of, into = defaultdict(set), defaultdict(set)
    for p in pairs:
        out_of[p["from_hs6"]].add(p["to_hs6"])
        into[p["to_hs6"]].add(p["from_hs6"])
    for new in list(into):
        if new in old_codes and new not in named:
            into[new].add(new)
    return {(p["from_hs6"], p["to_hs6"]): "%s:%s" % ("n" if len(into[p["to_hs6"]]) > 1 else "1",
                                                     "n" if len(out_of[p["from_hs6"]]) > 1 else "1")
            for p in pairs}


def seed_rows(stored, codes):
    """Rows of warehouse/seeds/hs_correlations.csv (SEED_FIELDS) from the stored pages ({table key: [text]}) and the
    code lists ({edition: set of 6-digit codes}): one per pair of old and new code, in the order printed."""
    rows = []
    for old, new, url in TABLES:
        parsed = parse(stored[table_key(old, new)])
        kinds = relations(parsed.pairs, codes.get(old, set()))
        seen = set()
        for p in parsed.pairs:
            key = (p["from_hs6"], p["to_hs6"])
            if key in seen:                         # printed twice (an entry repeated across a page break)
                continue
            seen.add(key)
            rows.append({"from_edition": old, "to_edition": new, "from_hs6": p["from_hs6"], "to_hs6": p["to_hs6"],
                         "partial": p["partial"], "relation": kinds[key], "from_printed": p["from_printed"],
                         "to_printed": p["to_printed"], "page": p["page"],
                         "source_file": "data/hs/%s" % TEXTS, "source_url": url, "note": p["note"]})
    return rows


def read_stored(path):
    """{table key: [page text]} from data/hs/wco_table_ii.jsonl."""
    out = defaultdict(list)
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            out[record["table"]].append((record["page"], record["text"]))
    return {key: [text for _, text in sorted(found)] for key, found in out.items()}


def fetch_tables(pause=1.0, get=http.get):
    """[{table, from_edition, to_edition, page, url, text}] of the four Table II, fetched from the WCO."""
    records = []
    for old, new, url in TABLES:
        body = get(url, pause=pause, agent=BROWSER)
        if not body.startswith(b"%PDF"):
            raise http.FetchError("%s is not a PDF" % url)
        for number, text in enumerate(pages(body), 1):
            records.append({"table": table_key(old, new), "from_edition": old, "to_edition": new, "page": number,
                            "url": url, "text": text})
    return records


def fetch_codes(pause=1.0, get=http.get):
    """[{edition, hs6}] of every 6-digit code of each edition, from UN Comtrade's classification references."""
    rows = []
    for edition, name in CODE_LISTS.items():
        found = json.loads(get(REFERENCE % name, pause=pause).decode("utf-8-sig"))["results"]
        codes = sorted({r["id"] for r in found if re.fullmatch(r"\d{6}", r["id"])})
        if len(codes) < 4000:
            raise http.FetchError("%s lists only %d codes of 6 digits" % (REFERENCE % name, len(codes)))
        rows += [{"edition": edition, "hs6": code} for code in codes]
    return rows


# The WCO's site answers 403 to scripts' default agents.
BROWSER = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 "
           "Safari/537.36")
