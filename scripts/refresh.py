"""Download every stored dataset again from its public source.

    python scripts/refresh.py              all datasets
    python scripts/refresh.py hts fedreg   only those
    python scripts/refresh.py fedreg_texts read again the whole text of each stored Federal Register document an
                                           earlier collection cut short, without searching again, and split every
                                           document into its body and annexes (document_parts.jsonl)
    python scripts/refresh.py bound        WTO bound rates and binding coverage computed by WITS (data/wits/bound.csv)
    python scripts/refresh.py chapters     HTS chapters 1 to 97 (about 5 MB)
    python scripts/refresh.py notes        US notes 50 and 52 to chapter 99 (a 14 MB PDF), and from the same PDF the
                                           code lists of the product-list duties (notes 16, 20, 31, 33, 37 to 40)
    python scripts/refresh.py partners     Comtrade's code for each partner (data/comtrade/partner_codes.csv)
    python scripts/refresh.py comtrade     US imports by 6-digit code from every partner (slow: see below)
    python scripts/refresh.py census       US imports from Canada and Mexico by 6-digit code, program claimed and
                                           rate provision, one file per month from April 2025 to the latest Census
                                           has published; only months not stored yet are read, each from two
                                           monthly Census files of up to 300 MB (kept in the ignored .cache/census)
    python scripts/refresh.py census_monthly_hts10 the same monthly files by 10-digit number in the 13 chapters
                                           where the car, wood, steel and aluminum derivative and truck
                                           lists name lines of 8 and 10 digits (same cache)
    python scripts/refresh.py census_hts10_all the same monthly files by 10-digit number in every chapter (01 to
                                           97), the latest 12 months only, for note 52's covered shares by line
                                           (same cache; a month that leaves the window is deleted)
    python scripts/refresh.py census_units the value and quantities (with their units) of US imports of every
                                           10-digit line under a subheading with a rate per unit, from every
                                           country, all of 2025, from the December Census file (same cache)
    python scripts/refresh.py census_hts10 the value of US imports from every country by 10-digit line in chapters
                                           44, 87 and 94 (where the passenger-vehicle and wood lists name their
                                           codes), and the same lines by 6-digit code, all of 2025, same file
    python scripts/refresh.py census_quota the partner's 2025 imports, with the number of vehicles, of every 10-digit
                                           line under the subheadings of a list's tariff-rate quota (note 33(i):
                                           the UK's cars under 9903.94.31), from the December file (same cache)
    python scripts/refresh.py census_quota_monthly the same lines month by month through 2025, from each monthly
                                           file's year to date less the one before (same cache), for filling the
                                           quota in order of entry, 25,000 a quarter and 100,000 a year
    python scripts/refresh.py census_quota_year the same lines month by month through the latest month of 2026, the
                                           quota's own year, with the UK's totals by 6-digit code and month (same
                                           cache); 2025's months stand in only for the months not yet published
    python scripts/refresh.py comtrade_totals every partner's total over all goods in 2023 at CIF and at FOB (one
                                           Comtrade call), for the reconciliation with the IMF
    python scripts/refresh.py census_totals each country's 2023 and 2025 imports on every basis Census publishes
                                           (general and for consumption; customs value, charges, CIF) and the
                                           general imports CIF of HTS chapters 98 and 99, from the December files
    python scripts/refresh.py census_charges every country's 2023 and 2025 general imports by 10-digit line at customs
                                           value, import charges (freight and insurance to the US port) and CIF,
                                           from the December files (same cache), for freight by code
    python scripts/refresh.py trade_notes  what the IMF says about its US series (valuation, overlap, derivation)
                                           and Census's definitions of what its totals count (data/imf/notes.json)
    python scripts/refresh.py adcvd        Commerce's AD/CVD orders in force and the HTS codes of their scopes
    python scripts/refresh.py rates        each producer's and exporter's deposit rate under those orders, from the
                                           final results of the latest reviews and the order notices (slow)
    python scripts/refresh.py usmca        USMCA Annexes 4-A and 4-B (product-specific rules of origin, the table of
                                           Party-specific tariff items) and Articles 4.11-4.12, from the Chapter 4 PDF
    python scripts/refresh.py usmca_appendix  the Appendix to Annex 4-B (core parts of Table A.1, steel and aluminum,
                                           labor value content of passenger vehicles and light trucks), same PDF
    python scripts/refresh.py fta_origin   the product-specific rules of origin of KORUS (Annex 6-A) and CAFTA-DR
                                           (Annex 4.1), their de minimis articles and exceptions, from USTR's PDFs,
                                           KORUS Annex 4-B, Appendix 4-B-1 and Article 4.2.8 (short supply, sets),
                                           and the dbt seeds fta_origin_rules, korus_short_supply and
                                           korus_textile_provisions read from them
    python scripts/refresh.py fta_amendments  the KORUS rule changes USTR's annex does not print yet: Proclamation
                                           10053 and USTR's notice of its date (Federal Register API, page by
                                           page), Annex VI of USITC Publication 5060, the page of HTSUS General
                                           Note 33 printing the rule today and KORUS Article 4.2.3 to 4.2.5, and
                                           the dbt seeds fta_rule_amendments and fta_rule_amendment_quotes
    python scripts/refresh.py hts_changes  the four USITC change records of the schedule (2005 Supplement 1, 2007,
                                           2017 and 2022) the concordance of USMCA Section C's renumbered US lines
                                           cites, as text (data/hts/change_records/)
    python scripts/refresh.py wto_notifications  the notices partners filed with the WTO since 2025 proposing to
                                           suspend concessions against US goods (Article 12.5 of the Agreement on
                                           Safeguards), each read whole from its PDF on docs.wto.org with its status
                                           and product list, and US exports by 6-digit code (Comtrade, 2025) to every
                                           place a notice with a product list taxes (slow: about 13 calls a place)
    python scripts/refresh.py eurostat_cn8 each EU member's imports from the US in 2025 by 8-digit CN line
                                           (Eurostat's Comext, one call a member, no key), so that the EU's lists
                                           are matched line by line instead of by 6-digit code
    python scripts/refresh.py census_exports_sb8  US exports to each EU member in 2025 by 8-digit Schedule B line and
                                           by 6-digit code (Census's December export file, about 150 MB, kept in
                                           .cache/census), and the dbt seed schedule_b_cn_lines matching Schedule B's
                                           lines to the CN lines (labels from Eurostat's CN codelist), so that the
                                           EU's lists are also measured on the US side
    python scripts/refresh.py bound_lines  the final bound duty of every tariff line of twelve WTO Schedules (the
                                           EU, Japan, China, India, Canada, Mexico, Korea, Brazil, Switzerland,
                                           Australia, Viet Nam, Taiwan) from the WTO's Consolidated Tariff
                                           Schedules (slow: about 6,170 pages of 25 rows; each Schedule staged in
                                           .cache/bound_schedules, and bound_lines.csv written only when all twelve
                                           came in, else data/wto/bound_gaps.csv says which did not and why), US
                                           exports by 6-digit code (Comtrade, 2025) to the places they bind, and
                                           the PySpark job bound_rates, which averages them by product group
    python scripts/refresh.py bound_unit_aves  ad valorem equivalents of Switzerland's bound duties per 100 kg: US
                                           exports by code with their net weights (Comtrade, the bound_lines calls,
                                           cached), the IMF's franc per dollar of 2025 and the PySpark job
                                           bound_unit_aves (bound_lines runs it too)
    python scripts/refresh.py hs_correlation  the WCO's Table II correlating each HS edition to the next (2002 to
                                           2022, four PDFs, stored as text by page), the pairs of 6-digit codes read
                                           from them as the dbt seed hs_correlations, and each edition's codes from
                                           UN Comtrade's classification references (five public files)
    python scripts/refresh.py events       the event study of 12 and of 49 US industries; the raw French returns go
                                           to the ignored .cache/french only
    python scripts/refresh.py placebo      the same study on random days outside every event window, any such day,
                                           days matched to the market move and days matched to each industry's own
                                           prior volatility, and for the pre-event window the real windows
                                           shifted together by one offset, back before the actions and on after
                                           them, and moved on group by group (each group of windows that share
                                           days by its own offset), from that cache, for both sets
    python scripts/refresh.py history      only record the stored data in data/history/ (dbt, DuckDB) and write the
                                           Tableau extract data/tableau/tariff_history.hyper from it
    python scripts/refresh.py tableau      the same step under the name of what it leaves for Tableau users

Each dataset is written with an entry in data/manifest.json: where it came from,
when, how many records, and what could not be fetched. A failed fetch leaves the
previous file alone and is reported; it never produces a made-up figure.

After the schedule, the Federal Register or WITS is refreshed, the dbt project in warehouse/ records the
stored data in data/history/ with the refresh dates of the manifest (see scripts/warehouse.py), and the
tables dbt built for Tableau are written into data/tableau/tariff_history.hyper with the Hyper API (see
scripts/tableau_extract.py). That step needs `pip install -r warehouse/requirements.txt`.

`comtrade` runs the steps of tariffatlas/trade_refresh.py in order: each partner with its own retries, then
the merge, the manifest entry and the history. airflow/dags/refresh_trade.py runs the same steps as one
Airflow task per partner; see the README. `events placebo` runs the steps of tariffatlas/market_refresh.py in
order: fetch, events, the four placebo designs (the fourth once per side, back and on), then the check of shared
days in SQL and numpy that writes the placebo files; airflow/dags/refresh_markets.py runs the same steps with the
five design tasks in parallel.
"""
import csv
import datetime
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tariffatlas import bound_refresh, bound_unit_aves, countries, market_refresh, trade_refresh, wto_refresh  # noqa: E402
from tariffatlas.customs import rates                                   # noqa: E402
from tariffatlas.paths import CACHE, DATA, ROOT                          # noqa: E402
from tariffatlas.tariff_book import company_key                           # noqa: E402
from tariffatlas.sources import (adcvd, census, census_exports, comtrade, cts, deposit_rates, fedreg, fta_amendments, fta_rules, french, hts, hts_changes,  # noqa: E402
                                 eurostat, hs_correlation, http, imf, list_notes, notes, usmca, wits, worldbank, wto)
from tariffatlas.store import US                                         # noqa: E402

ATLAS = ROOT / "tariffatlas" / "web" / "static" / "vendor" / "countries-50m.json"
MANIFEST = DATA / "manifest.json"
PAUSE = 0.15
# A reporter's newest year is sometimes listed before its tables are published.
YEARS_BACK = 3


def today():
    return datetime.date.today().isoformat()


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                    encoding="utf-8")


def record(name, **entry):
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    manifest[name] = dict(entry, retrieved=today())
    write_json(MANIFEST, manifest)


def registry():
    return read_csv(DATA / "countries.csv")


def refresh_countries():
    shapes = json.loads(ATLAS.read_text())["objects"]["countries"]["geometries"]
    latest = wits.parse_latest_years(http.get_text(wits.AVAILABILITY_URL))
    known = wits.parse_countries(http.get_text(wits.COUNTRIES_URL))
    rows = countries.build_registry([(s.get("id"), s["properties"]["name"]) for s in shapes],
                                    known, latest)
    write_csv(DATA / "countries.csv", rows, ["iso3", "numeric", "name", "wits_code", "wits_year"])
    record("countries", source="World Bank WITS country metadata", url=wits.COUNTRIES_URL,
           files=["data/countries.csv"], records=len(rows),
           licence="World Bank terms of use; cite WITS")


def newest_table(reporter, partner, first_year):
    """(year, rows) for the newest year that has a tariff average, else the newest with trade."""
    fallback = None
    for year in range(first_year, first_year - YEARS_BACK, -1):
        rows = wits.fetch_profile(reporter, year, partner, pause=PAUSE)
        if any(r["mfn_weighted"] is not None or r["ahs_weighted"] is not None for r in rows):
            return year, rows
        if rows and fallback is None:
            fallback = (year, rows)
    return fallback or (None, [])


def refresh_wits(log=print):
    out, gaps = [], []
    places = [r for r in registry() if r["wits_code"]]
    us_year = int(next(r["wits_year"] for r in places if r["iso3"] == US))
    jobs = []
    for place in places:
        own_year = int(place["wits_year"] or us_year)
        jobs.append((place["wits_code"], "WLD", own_year, place["iso3"], "WLD"))
        if place["iso3"] != US:
            jobs.append((place["wits_code"], US, own_year, place["iso3"], US))
            jobs.append((US, place["wits_code"], us_year, US, place["iso3"]))
    for i, (reporter, partner, year, rep_iso, part_iso) in enumerate(jobs):
        gap = {"reporter": rep_iso, "partner": part_iso}
        try:
            found, rows = newest_table(reporter, partner, year)
        except (http.FetchError, ValueError) as exc:
            gaps.append(dict(gap, reason="could not be fetched: %s" % exc))
            continue
        if not rows:
            gaps.append(dict(gap, reason="WITS publishes no table for %d to %d"
                             % (year - YEARS_BACK + 1, year)))
            continue
        if all(r["mfn_weighted"] is None and r["ahs_weighted"] is None for r in rows):
            gaps.append(dict(gap, reason="WITS publishes trade values but no tariff averages"))
        for row in rows:
            out.append(dict(row, reporter=rep_iso, partner=part_iso, year=found))
        if i % 50 == 0:
            log("wits %d of %d" % (i, len(jobs)))
    if len(out) < 5000:
        raise SystemExit("only %d WITS rows; refusing to replace the stored file" % len(out))
    fields = ["reporter", "partner", "year", "group", "import_kusd", "ahs_simple",
              "ahs_weighted", "mfn_simple", "mfn_weighted", "mfn_duty_free_share", "ahs_duty_free_share"]
    write_csv(DATA / "wits" / "tariffs.csv", out, fields)
    write_csv(DATA / "wits" / "gaps.csv", gaps, ["reporter", "partner", "reason"])
    record("wits", source="World Bank WITS, country profile tables (UNCTAD TRAINS / WTO IDB tariffs)",
           url=wits.BASE, files=["data/wits/tariffs.csv", "data/wits/gaps.csv"],
           records=len(out), gaps=len(gaps), licence="World Bank terms of use; cite WITS")


def refresh_bound():
    """Bound rates as WITS computes them (World Development Indicators): for each reporter and group, the
    latest year with a bound average, with that year's binding coverage and MFN simple average."""
    reporters = [r["iso3"] for r in registry()]
    rows = wits.fetch_bound(reporters, pause=PAUSE)
    if len(rows) < 300:
        raise SystemExit("only %d bound-rate rows; refusing to replace the stored file" % len(rows))
    write_csv(DATA / "wits" / "bound.csv", rows,
              ["reporter", "product_group", "year", "bound_simple", "bound_lines_share", "mfn_simple"])
    record("wits_bound", source="World Bank World Development Indicators computed with WITS from the WTO IDB and "
                                "CTS databases: bound rate (simple mean), binding coverage and MFN simple mean",
           url=wits.bound_url("TM.TAX.MRCH.BR.ZS"), page=wits.BOUND_PAGE,
           indicators=[code for _, _, code in wits.bound_indicators()], files=["data/wits/bound.csv"],
           records=len(rows), gaps=len(set(reporters) - {r["reporter"] for r in rows}), licence="CC BY 4.0")


def refresh_hts():
    names = {r["name"]: r["iso3"] for r in registry()}
    release, rows = hts.fetch(names)
    write_json(DATA / "hts" / "chapter99.json", {"release": release, "headings": rows})
    record("hts", source="USITC Harmonized Tariff Schedule, %s, headings 9903" % release["description"],
           url=hts.EXPORT_URL, files=["data/hts/chapter99.json"], records=len(rows),
           gaps=sum(r["kind"] == "unread" for r in rows), licence="US government work")


def refresh_chapters():
    """Chapters 1 to 97 as one JSON line per row. The count of rate texts the duty reader cannot compute is the gap."""
    release, rows = hts.fetch_chapters()
    codes = [r["htsno"] for r in rows if r["htsno"]]
    if len(codes) < 20000:
        raise SystemExit("only %d numbered lines; refusing to replace the stored file" % len(codes))
    if len(set(codes)) != len(codes):
        raise SystemExit("the export repeats a code; refusing to replace the stored file")
    path = DATA / "hts" / "chapters.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows),
                    encoding="utf-8")
    unread = [r["htsno"] for r in rows if r["general"] and not rates.readable(r["general"])]
    record("chapters", source="USITC Harmonized Tariff Schedule, %s, chapters 1 to 97" % release["description"],
           url=hts.CHAPTERS_URL, files=["data/hts/chapters.jsonl"], records=len(codes), gaps=len(unread),
           release=release, licence="US government work")


LIST_FIELDS = ["list_key", "heading", "note", "subdivision", "what", "quote", "condition", "not_subject_to",
               "exclusive_with", "excludes", "statement"]
LIST_CODE_FIELDS = ["list_key", "heading", "title", "entry", "hts_prefix"]


def refresh_notes():
    """US notes 50 and 52 to chapter 99, cut out of the chapter 99 PDF (about 14 MB) and stored as text; then the
    code lists of the product-list duties from the same PDF (refresh_lists)."""
    release = hts.current_release(http.get_text(hts.RELEASE_LIST_URL))
    full = notes.pdf_text(notes.fetch())
    text = notes.excerpt(full)
    chapter = json.loads((DATA / "hts" / "chapter99.json").read_text(encoding="utf-8"))
    rows = notes.parse(text, {h["htsno"]: h["description"] for h in chapter["headings"]})
    if len(rows) < 1000:
        raise SystemExit("only %d list entries; refusing to replace the stored file" % len(rows))
    (DATA / "hts" / "notes_50_52.txt").write_text(text, encoding="utf-8")
    write_note52_lists(rows)
    record("notes", source="USITC Harmonized Tariff Schedule, %s, chapter 99, US notes 50 and 52" % release["description"],
           url=notes.PDF_URL, files=["data/hts/notes_50_52.txt", "data/hts/note52_lists.csv"], records=len(rows), release=release,
           licence="US government work")
    refresh_lists(full, release)


def write_note52_lists(rows):
    """Note 52's entries as CSV for the dbt project (stg_note52_lists), from the rows of notes.parse."""
    write_csv(DATA / "hts" / "note52_lists.csv", notes.note52_rows(rows), notes.NOTE52_FIELDS)


def refresh_lists(full, release):
    """The code lists behind the product-list headings (notes 16, 20, 31, 33, 37 to 40 and 43; sources/list_notes.py):
    the excerpt as text, one row per list (with the sentence that narrows it, the headings its goods are not
    subject to, the headings it is mutually exclusive with, the lists whose codes it leaves out and, for a list
    the user has to state a condition for, that condition) and one row per code as CSV for the dbt project (the
    models stg_lists and stg_list_codes)."""
    try:
        text = list_notes.excerpt(full)
        rows = list_notes.parse(text)
        narrowed = list_notes.conditions(text)
        apart = list_notes.not_subject_to(text)
        alone = list_notes.exclusive(text)
        without = list_notes.excludes(text)
        stated = list_notes.statements(text)
    except list_notes.ListError as exc:
        raise http.FetchError("the product lists could not be read: %s" % exc)
    found = {r["list_key"] for r in rows}
    if found != {key for key, *_ in list_notes.LISTS} or len(rows) < 10000:
        raise SystemExit("%d codes in %d lists; refusing to replace the stored files" % (len(rows), len(found)))
    what = {key: title for key, _, _, _, title, _, _ in list_notes.LISTS}
    lists = {r["list_key"]: dict(list_key=r["list_key"], heading=r["heading"], note=r["note"],
                                 subdivision=r["subdivision"], what=what[r["list_key"]], quote=r["quote"],
                                 condition=narrowed.get(r["list_key"], ""),
                                 not_subject_to=" ".join(apart.get(r["list_key"], [])),
                                 exclusive_with=" ".join(alone.get(r["list_key"], [])),
                                 excludes=" ".join(without.get(r["list_key"], [])),
                                 statement=stated.get(r["list_key"], ""))
             for r in rows}
    try:
        quotas = list_notes.quotas(text)
    except list_notes.ListError as exc:
        raise http.FetchError("the quotas of the product lists could not be read: %s" % exc)
    (DATA / "hts" / "notes_lists.txt").write_text(text, encoding="utf-8")
    write_csv(DATA / "hts" / "lists.csv", list(lists.values()), LIST_FIELDS)
    write_csv(DATA / "hts" / "quotas.csv", quotas, list_notes.QUOTA_FIELDS)
    write_csv(DATA / "hts" / "list_codes.csv", [{k: r[k] for k in LIST_CODE_FIELDS} for r in rows], LIST_CODE_FIELDS)
    record("lists", source="USITC Harmonized Tariff Schedule, %s, chapter 99, code lists of US notes 16(c), 20(b), "
                           "(d), (f) and (s), 31(b) to (l), 33(b) and (g), 37(b), (d) and (f), 38(b), (c), (i) and "
                           "(j), 39(b), 40(c) and 43(c) and (d)" % release["description"],
           url=notes.PDF_URL, files=["data/hts/notes_lists.txt", "data/hts/lists.csv", "data/hts/list_codes.csv",
                                     "data/hts/quotas.csv"], records=len(rows),
           release=release, licence="US government work")


def refresh_usmca():
    """USMCA Chapter 4, from its PDF: Annex 4-A and Sections A and B of Annex 4-B as text, the table of Section C
    (which national lines each Party-specific tariff item stands for) in pypdf's layout mode, and Articles 4.11
    (Accumulation) and 4.12 (De Minimis)."""
    data = usmca.fetch()
    full = usmca.pdf_text(data)
    text = usmca.excerpt(full)
    rules = usmca.parse(text)
    if len(rules) < 900:
        raise SystemExit("only %d rules read; refusing to replace the stored file" % len(rules))
    table = usmca.section_c_excerpt(data)
    items = usmca.parse_section_c(table)
    if len(items) < 100:
        raise SystemExit("only %d Party-specific tariff items read; refusing to replace the stored file" % len(items))
    folder = DATA / "usmca"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "chapter4_annexes.txt").write_text(text, encoding="utf-8")
    (folder / "annex_4b_section_c.txt").write_text(table, encoding="utf-8")
    (folder / "articles_4_11_4_12.txt").write_text(usmca.articles_excerpt(full), encoding="utf-8")
    alternatives = [a for rule in rules for a in rule["alternatives"]]
    record("usmca", source="USMCA Chapter 4 (Rules of Origin), Annex 4-A, Annex 4-B Sections A, B and C, and "
                           "Articles 4.11 and 4.12, USTR",
           url=usmca.PDF_URL, files=["data/usmca/chapter4_annexes.txt", "data/usmca/annex_4b_section_c.txt",
                                     "data/usmca/articles_4_11_4_12.txt"], records=len(rules),
           gaps=sum(not a["parsed"] for a in alternatives), items=len(items), licence="US government work")


def refresh_usmca_texts():
    """The two texts the origin check quotes beside Chapter 4: the passages of HTSUS General Note 11 that give the US
    lines of the three Party-specific tariff items Section C leaves out (8483.50.aa, 8529.90.cc, 8702.90.bb), and
    Article 6.1 of Chapter 6 (de minimis by weight for textile and apparel goods)."""
    # hts.usitc.gov answers 403 to our user agent and 200 to Python's own, as the USITC file archive does.
    notes_text = usmca.pdf_text(http.get(usmca.GENERAL_NOTE_11_URL, timeout=180, agent=None))
    chapter6 = usmca.pdf_text(http.get(usmca.CHAPTER_6_URL, timeout=120))
    excerpt = usmca.general_note_11_excerpt(notes_text)
    article = usmca.chapter6_excerpt(chapter6)
    folder = DATA / "usmca"
    (folder / "general_note_11_items.txt").write_text(excerpt, encoding="utf-8")
    (folder / "chapter6_article_6_1.txt").write_text(article, encoding="utf-8")
    record("usmca_general_note_11", source="HTSUS General Note 11 (USMCA), three passages naming the US lines of "
                                           "tariff items 8483.50.aa, 8529.90.cc and 8702.90.bb, USITC",
           url=usmca.GENERAL_NOTE_11_URL, files=["data/usmca/general_note_11_items.txt"],
           records=len(usmca.GENERAL_NOTE_11_PASSAGES), licence="US government work")
    record("usmca_chapter6", source="USMCA Chapter 6 (Textile and Apparel Goods), Article 6.1 paragraphs 1 to 3, USTR",
           url=usmca.CHAPTER_6_URL, files=["data/usmca/chapter6_article_6_1.txt"], records=3,
           licence="US government work")


def refresh_usmca_appendix():
    """The Appendix to Annex 4-B, from the same Chapter 4 PDF: Articles 1, 3, 6 and 7 and Tables A.1 and A.2, the four
    tests of a passenger vehicle or light truck (regional value content, core parts, steel and aluminum, labor value
    content). warehouse/seeds/automotive_core_parts.csv and automotive_thresholds.csv quote the stored text."""
    excerpt = usmca.appendix_excerpt(usmca.pdf_text(usmca.fetch()))
    parts = usmca.core_parts(excerpt)
    if len(parts) < 10:
        raise SystemExit("only %d core parts read from Table A.1; refusing to replace the stored file" % len(parts))
    (DATA / "usmca" / "appendix_automotive.txt").write_text(excerpt, encoding="utf-8")
    record("usmca_appendix", source="USMCA Chapter 4, Appendix to Annex 4-B (Provisions Related to the Product-Specific "
                                    "Rules of Origin for Automotive Goods), Articles 1, 3, 6 and 7 and Tables A.1 and "
                                    "A.2, USTR",
           url=usmca.PDF_URL, files=["data/usmca/appendix_automotive.txt"], records=len(parts),
           licence="US government work")


def refresh_fta_origin():
    """KORUS Annex 6-A and CAFTA-DR Annex 4.1 (Part II, the product-specific rules), KORUS Annex 4-A (Section XI, the
    rules of chapters 50 to 63), the de minimis article of each (KORUS 6.6, CAFTA-DR 4.6) with its exceptions (Annex
    6-B, Annex 4.6), and the de minimis by weight of a textile or apparel good (CAFTA-DR Article 3.25.7 and 3.25.8,
    KORUS Article 4.2.7), CAFTA-DR Article 3.25.9 on sets, and for KORUS's short supply and sets Annex 4-B, Appendix 4-B-1, Article 4.2.8 and ITA's
    statement that Annex 4-B has ceased to apply, and the accumulation articles (KORUS 6.5, CAFTA-DR 4.5) with CAFTA-DR
    Appendix 4.1-B (cumulation with Canadian and Mexican materials in chapter 62), stored in data/fta_origin/texts.jsonl; then the rules read from
    the stored text, one row per way to qualify, as the dbt seed warehouse/seeds/fta_origin_rules.csv, Appendix
    4-B-1's lists as the seed korus_short_supply and the provisions quoted as the seed korus_textile_provisions."""
    texts = {key: fta_rules.pdf_text(fta_rules.fetch(url)) for key, url in fta_rules.CHAPTER_URLS.items()}
    records, rows = [], []
    for agreement, annex in fta_rules.ANNEXES.items():
        text = fta_rules.excerpt(fta_rules.pdf_text(fta_rules.fetch(annex.url)), agreement)
        rules = fta_rules.parse(text)
        if len(rules) < 500:
            raise SystemExit("only %d %s rules read; refusing to replace the stored file" % (len(rules), agreement))
        records.append({"agreement": agreement, "passage": annex.name.split(" (")[0] + ", Part II", "url": annex.url,
                        "text": text})
        rows += fta_rules.seed_rows(agreement, rules)
    # KORUS's textile rules: Section XI of Annex 4-A, numbered after Annex 6-A's rules.
    textile = fta_rules.textile_excerpt(fta_rules.pdf_text(fta_rules.fetch(fta_rules.TEXTILE_ANNEX.url)))
    rules = fta_rules.parse_textile(textile)
    if len(rules) < 80:
        raise SystemExit("only %d KORUS Annex 4-A rules read; refusing to replace the stored file" % len(rules))
    records.append({"agreement": "KORUS", "passage": fta_rules.TEXTILE_PASSAGE, "url": fta_rules.TEXTILE_ANNEX.url,
                    "text": textile})
    start = 1 + max(r["rule"] for r in rows if r["agreement"] == "KORUS")
    rows += fta_rules.seed_rows("KORUS", rules, fta_rules.TEXTILE_PASSAGE, start)
    for agreement, label, source, start, end in fta_rules.PASSAGES:
        records.append({"agreement": agreement, "passage": label, "url": fta_rules.CHAPTER_URLS[source],
                        "text": fta_rules.passage(texts[source], start, end)})
    agreement, label, url = fta_rules.ITA_KOREA
    records.append({"agreement": agreement, "passage": label, "url": url,
                    "text": fta_rules.ita_paragraph(http.get_text(url))})
    appendix = next(r["text"] for r in records if r["passage"] == "Appendix 4-B-1")
    write_csv(ROOT / "warehouse" / "seeds" / "korus_short_supply.csv", fta_rules.short_supply_rows(appendix),
              fta_rules.SHORT_SUPPLY_FIELDS)
    write_csv(ROOT / "warehouse" / "seeds" / "korus_textile_provisions.csv", fta_rules.textile_provision_rows(),
              fta_rules.TEXTILE_PROVISION_FIELDS)
    folder = DATA / "fta_origin"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "texts.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                                        encoding="utf-8")
    write_csv(ROOT / "warehouse" / "seeds" / "fta_origin_rules.csv", rows, fta_rules.SEED_FIELDS)
    record("fta_origin", source="KORUS Annex 6-A (Specific Rules of Origin) Part II, Annex 4-A (Specific Rules of "
                                "Origin for Textile or Apparel Goods) Section XI, Article 4.2.7, Article 4.2.8, Annex 4-B, "
                                "Appendix 4-B-1, Article 6.5, Article 6.6 and Annex 6-B; "
                                "CAFTA-DR Annex 4.1 (Specific Rules of Origin) Part II and Appendix 4.1-B, Article 4.5, "
                                "Article 4.6, Annex 4.6 and Article 3.25.7, 3.25.8 and 3.25.9, USTR",
           url=fta_rules.ANNEXES["KORUS"].url, urls=[annex.url for annex in fta_rules.ANNEXES.values()]
           + [fta_rules.TEXTILE_ANNEX.url] + sorted(fta_rules.CHAPTER_URLS.values()) + [fta_rules.ITA_KOREA[2]],
           files=["data/fta_origin/texts.jsonl", "warehouse/seeds/fta_origin_rules.csv",
                  "warehouse/seeds/korus_short_supply.csv", "warehouse/seeds/korus_textile_provisions.csv"],
           records=len({(r["agreement"], r["rule"]) for r in rows}), gaps=sum(not r["parsed"] for r in rows),
           licence="US government work")


def refresh_partners():
    """Comtrade's partner code for each place of the registry, from its reference list of partner areas."""
    rows = comtrade.partner_codes(http.get_text(comtrade.REFERENCE), registry())
    write_csv(DATA / "comtrade" / "partner_codes.csv", rows, ["iso3", "partner_code", "comtrade_name"])
    record("partners", source="UN Comtrade reference list of partner areas", url=comtrade.REFERENCE,
           files=["data/comtrade/partner_codes.csv"], records=len(rows),
           gaps=sum(r["partner_code"] == "" for r in rows), licence="UN Comtrade terms of use; cite UN Comtrade")


def refresh_comtrade(only=None):
    """US imports by 6-digit code from every partner in data/comtrade/partner_codes.csv, for the year of the
    WITS tables the scenario scales; the codes asked for are every 6-digit code of the stored chapters 1 to 97.
    The same steps as the Airflow DAG, in order, with the same retries per partner, and the same TRADE_PAUSE,
    TRADE_RETRIES, TRADE_RETRY_DELAY, TRADE_MAX_RETRY_DELAY and TRADE_CACHE_DIR variables."""
    entry = trade_refresh.refresh(DATA, only=only, **trade_refresh.settings(os.environ, ROOT))
    print("  comtrade: %d of %d partners, %d records, %d gaps (data/comtrade/gaps.csv)"
          % (len(entry["partners"]), entry["partners_asked"], entry["records"], entry["gaps"]))


def latest_census_month(cache, today=None):
    """(year, month) of the latest monthly file Census has published: the newest month whose zip is in the cache
    or answers at its address, looking back from the month before today (a month's file appears about five weeks
    after it ends)."""
    today = today or datetime.date.today()
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    while (year, month) >= census.FIRST:
        if (cache / ("IMDB%02d%02d.ZIP" % (year % 100, month))).exists() or http.exists(census.monthly_url(year, month)):
            return year, month
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    raise http.FetchError("no Census monthly file from %d-%02d on" % census.FIRST)


def refresh_census(force=False):
    """US imports for consumption from Canada and Mexico by 6-digit code, special program claimed and rate
    provision, one file per month from April 2025 (census.FIRST) to the latest Census has published, from its
    monthly U.S. Imports of Merchandise files: each month is its file's year to date less the file before it
    (census.one_month). A month already stored is not read again unless force; so each new file adds one month.
    The zips stay in .cache/census; data/census/usmca_monthly/ keeps the sums."""
    cache = CACHE / "census"
    folder = DATA / "census" / census.MONTHLY_FOLDER
    last = latest_census_month(cache)
    to_date = {}

    def by_code(year, month):
        if (year, month) not in to_date:
            to_date[year, month] = census.by_code(census.detail(census.detail_lines(census.fetch(year, month, cache))))
        return to_date[year, month]

    months = census.months_after(census.FIRST, last)
    for year, month in months:
        path = folder / census.monthly_name(year, month)
        if path.exists() and not force:
            continue
        before = census.previous(year, month)
        rows = census.one_month(year, month, by_code(year, month), by_code(*before) if before else None)
        if {r["partner"] for r in rows} != set(census.PARTNERS):
            raise http.FetchError("the Census file of %d-%02d holds no line for %s" % (
                year, month, sorted(set(census.PARTNERS) - {r["partner"] for r in rows})))
        write_csv(path, rows, census.MONTHLY_FIELDNAMES)
        print("  census: %d-%02d, %d rows" % (year, month, len(rows)))
    files = ["data/census/%s/%s" % (census.MONTHLY_FOLDER, census.monthly_name(y, m)) for y, m in months]
    records = sum(len(read_csv(ROOT / f)) for f in files)
    record("census", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption from "
                            "Canada and Mexico by HTS code, program indicator and rate provision, by month",
           url=census.PAGE, files=files, records=records,
           months="%d-%02d to %d-%02d" % (census.FIRST + last),
           monthly_files=[census.monthly_url(y, m) for y, m in [(2025, 3)] + months],
           rate_provisions=census.CODES_PAGE, programs=census.PROGRAMS_PAGE, layout=census.LAYOUT,
           licence="US government work")


def check_claim_chapters(data=None):
    """census.CLAIM_CHAPTERS, after checking that the stored lists (data/hts/list_codes.csv) name their lines of 8
    and 10 digits in those chapters and no other; FetchError naming the difference otherwise."""
    found = census.claim_chapters(read_csv(Path(data or DATA) / "hts" / "list_codes.csv"))
    if found != census.CLAIM_CHAPTERS:
        raise http.FetchError(
            "the lists of census.CLAIM_LISTS name lines of 8 and 10 digits in chapters %s, but census.CLAIM_CHAPTERS "
            "is %s: set both it and the dbt var usmca_line_chapters to the chapters found, then read every month "
            "again" % (", ".join(found), ", ".join(census.CLAIM_CHAPTERS)))
    return found


def refresh_census_monthly_hts10(force=False, cache=None, data=None, last=None):
    """The monthly files of refresh_census by 10-digit number, in census.CLAIM_CHAPTERS (every chapter where the
    passenger-vehicle, wood, steel and aluminum derivative and truck lists name lines of 8 and 10 digits), one file
    per month from April 2025 to the latest Census has published (data/census/usmca_monthly_hts10/YYYY-MM.csv): each month is its file's year to date less the file
    before it, line by line. A month already stored is not read again unless force, or unless the stored files were
    read for other chapters than census.CLAIM_CHAPTERS (the manifest's `chapters`): then every month is read again,
    since a month missing a chapter would leave that chapter's codes without lines. Same zips as refresh_census.

    The stored lists (data/hts/list_codes.csv) must name their lines of 8 and 10 digits in census.CLAIM_CHAPTERS
    alone (census.claim_chapters); a list that has come to name a line in another chapter raises FetchError before
    anything is read, as the chapter must first be added there and to the dbt var usmca_line_chapters."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    folder = data / "census" / census.HTS10_MONTHLY_FOLDER
    check_claim_chapters(data)
    stored = json.loads((data / "manifest.json").read_text()) if (data / "manifest.json").exists() else {}
    read_for = stored.get("census_monthly_hts10", {}).get("chapters")
    force = force or (read_for is not None and read_for != list(census.CLAIM_CHAPTERS))
    last = last or latest_census_month(cache)
    to_date = {}

    def by_line(year, month):
        if (year, month) not in to_date:
            lines = census.detail_lines(census.fetch(year, month, cache), census.CLAIM_CHAPTERS)
            to_date[year, month] = census.by_line(census.detail(lines), census.CLAIM_CHAPTERS)
        return to_date[year, month]

    months = census.months_after(census.FIRST, last)
    for year, month in months:
        path = folder / census.monthly_name(year, month)
        if path.exists() and not force:
            continue
        before = census.previous(year, month)
        rows = census.one_month(year, month, by_line(year, month), by_line(*before) if before else None, "hts10")
        write_csv(path, rows, census.HTS10_MONTHLY_FIELDNAMES)
        to_date.pop(before, None)
        print("  census_monthly_hts10: %d-%02d, %d rows" % (year, month, len(rows)), flush=True)
    files = ["data/census/%s/%s" % (census.HTS10_MONTHLY_FOLDER, census.monthly_name(y, m)) for y, m in months]
    records = sum(len(read_csv(data.parent / f)) for f in files)
    record("census_monthly_hts10", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for "
                                          "consumption from Canada and Mexico by 10-digit HTS number, program "
                                          "indicator and rate provision, in the chapters "
                                          "of the 8- and 10-digit lines of US notes 16, 33, 37 and 38, by month",
           url=census.PAGE, files=files, records=records, chapters=list(census.CLAIM_CHAPTERS),
           months="%d-%02d to %d-%02d" % (census.FIRST + tuple(last)),
           monthly_files=[census.monthly_url(y, m) for y, m in [(2025, 3)] + months],
           rate_provisions=census.CODES_PAGE, programs=census.PROGRAMS_PAGE, layout=census.LAYOUT,
           licence="US government work")
    return files


def refresh_census_hts10_all(force=False, cache=None, data=None, last=None, chapters=None):
    """The monthly files of refresh_census by 10-digit number in every chapter (census.ALL_CHAPTERS, or `chapters`),
    for the latest census.ALL_MONTHS months only (data/census/usmca_monthly_hts10_all/YYYY-MM.csv): each month is
    its file's year to date less the file before it, line by line, as in refresh_census_monthly_hts10. A month
    already stored is not read again unless force, or unless the stored files were read for other chapters (the
    manifest's `chapters`); a stored month that has left the window is deleted, so the folder holds the 12 months
    the covered shares are measured over and no more. Same zips as refresh_census (.cache/census, a volume of its
    own in docker compose)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    chapters = tuple(chapters or census.ALL_CHAPTERS)
    folder = data / "census" / census.HTS10_ALL_FOLDER
    stored = json.loads((data / "manifest.json").read_text()) if (data / "manifest.json").exists() else {}
    read_for = stored.get("census_hts10_all", {}).get("chapters")
    force = force or (read_for is not None and read_for != list(chapters))
    last = tuple(last or latest_census_month(cache))
    months = census.latest_months(last, census.ALL_MONTHS)
    countries = list(census.PARTNERS.values())
    to_date = {}

    def by_line(year, month):
        if (year, month) not in to_date:
            lines = census.detail_lines(census.fetch(year, month, cache), chapters, countries)
            to_date[year, month] = census.by_line(census.detail(lines), chapters)
        return to_date[year, month]

    for year, month in months:
        path = folder / census.monthly_name(year, month)
        if path.exists() and not force:
            continue
        before = census.previous(year, month)
        rows = census.one_month(year, month, by_line(year, month), by_line(*before) if before else None, "hts10")
        write_csv(path, rows, census.HTS10_MONTHLY_FIELDNAMES)
        to_date.pop(before, None)
        print("  census_hts10_all: %d-%02d, %d rows" % (year, month, len(rows)), flush=True)
    kept = {census.monthly_name(y, m) for y, m in months}
    for old in sorted(folder.glob("*.csv")):
        if old.name not in kept:
            old.unlink()
            print("  census_hts10_all: %s left the window, deleted" % old.name, flush=True)
    files = ["data/census/%s/%s" % (census.HTS10_ALL_FOLDER, census.monthly_name(y, m)) for y, m in months]
    records = sum(len(read_csv(data.parent / f)) for f in files)
    first = months[0]
    record("census_hts10_all", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption "
                                      "from Canada and Mexico by 10-digit HTS number, program indicator and rate "
                                      "provision, in every chapter, the latest 12 months",
           url=census.PAGE, files=files, records=records, chapters=list(chapters),
           months="%d-%02d to %d-%02d" % (first + last),
           monthly_files=[census.monthly_url(y, m) for y, m in
                          ([census.previous(*first)] if census.previous(*first) else []) + months],
           rate_provisions=census.CODES_PAGE, programs=census.PROGRAMS_PAGE, layout=census.LAYOUT,
           licence="US government work")
    return files


def refresh_census_units():
    """US imports for consumption in 2025 (the December file's year to date) by country and 10-digit number, with
    both quantities and their units, for the 10-digit lines under every 8-digit subheading whose ordinary rate is
    not ad valorem: what tariffatlas/spark/unit_values_hts8.py turns into a unit value per subheading."""
    from tariffatlas.store import Store
    from tariffatlas.spark.ordinary_rates import AD_VALOREM
    import re
    archive = census.fetch(census.UNITS_YEAR, census.UNITS_MONTH, CACHE / "census")
    subheadings = {code[:8] for code, rate in Store().book.rate_lines()
                   if rate.strip() != "Free" and not re.match(AD_VALOREM, rate.strip())}
    countries_by_code = census_countries(archive)
    units = census.concordance(census.zipped_lines(archive, census.CONCORD))
    rows = census.unit_lines(census.detail_lines(archive), units, countries_by_code, subheadings)
    path = DATA / "census" / "imports_hts10_units.csv"
    write_csv(path, rows, census.UNIT_FIELDNAMES)
    record("census_units", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption "
                                  "by country and 10-digit HTS number with quantities 1 and 2 and their units",
           url=census.PAGE, files=["data/census/imports_hts10_units.csv"], records=len(rows),
           year=census.UNITS_YEAR, months="%d-01 to %d-12" % (census.UNITS_YEAR, census.UNITS_YEAR),
           monthly_files=[census.monthly_url(census.UNITS_YEAR, census.UNITS_MONTH)], layout=census.LAYOUT,
           subheadings=len(subheadings), countries=len(set(countries_by_code.values())),
           licence="US government work")
    print("  census_units: %d rows, %d partners, %d subheadings asked for" % (
        len(rows), len({r["partner"] for r in rows}), len(subheadings)))


def refresh_census_quota(cache=None, data=None):
    """The partner's US imports for consumption in 2025 (the December file's year to date) of every 10-digit line under
    the subheadings a tariff-rate quota of a list names (data/hts/quotas.csv: note 33(i), the United Kingdom's
    passenger vehicles under 9903.94.31), with both quantities and their units: how many vehicles the year brought
    against the quota's 100,000 (the dbt model int_list_quotas)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    quotas = read_csv(data / "hts" / "quotas.csv")
    archive = census.fetch(census.UNITS_YEAR, census.UNITS_MONTH, cache)
    countries_by_code = census_countries(archive)
    units = census.concordance(census.zipped_lines(archive, census.CONCORD))
    rows = []
    for quota in quotas:
        partner = {code: iso3 for code, iso3 in countries_by_code.items() if iso3 == quota["partner"]}
        found = census.unit_lines(census.detail_lines(archive), units, partner, set(quota["subheadings"].split()))
        if not found:
            raise http.FetchError("the Census file holds no line of %s under the quota of %s"
                                  % (quota["partner"], quota["heading"]))
        rows += [dict(r, heading=quota["heading"]) for r in found]
    write_csv(data / "census" / census.QUOTA_FILE, rows, census.QUOTA_FIELDNAMES)
    record("census_quota", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption by "
                                  "10-digit HTS number with quantities and their units, of the partner and subheadings "
                                  "each tariff-rate quota of data/hts/quotas.csv names",
           url=census.PAGE, files=["data/census/" + census.QUOTA_FILE], records=len(rows),
           year=census.UNITS_YEAR, months="%d-01 to %d-12" % (census.UNITS_YEAR, census.UNITS_YEAR),
           monthly_files=[census.monthly_url(census.UNITS_YEAR, census.UNITS_MONTH)], layout=census.LAYOUT,
           quotas=[q["heading"] for q in quotas], licence="US government work")
    print("  census_quota: %d lines, %d vehicles" % (len(rows), sum(r["quantity1"] for r in rows)))
    return rows


def refresh_census_quota_monthly(cache=None, data=None, last_month=12):
    """The partner's US imports for consumption of every 10-digit line under the subheadings of each tariff-rate quota
    of data/hts/quotas.csv, month by month through `last_month` of census.QUOTA_MONTHLY_YEAR (each monthly file's year
    to date less the one before it, census.quota_month), with the number of vehicles and the value: what the dbt mart
    quota_fill_monthly fills the quota with in order of entry, 25,000 a quarter and 100,000 a year (note 33(i)). On
    Snowflake the file replaces the rows of RAW.CENSUS_QUOTA_MONTHLY (dbt run-operation load_census_quota_monthly)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    quotas = read_csv(data / "hts" / "quotas.csv")
    year = census.QUOTA_MONTHLY_YEAR
    rows, files, before = [], [], {}
    for month in range(1, last_month + 1):
        archive = census.fetch(year, month, cache)
        countries_by_code = census_countries(archive)
        units = census.concordance(census.zipped_lines(archive, census.CONCORD))
        to_date = {}
        for quota in quotas:
            partner = {code: iso3 for code, iso3 in countries_by_code.items() if iso3 == quota["partner"]}
            to_date[quota["heading"]] = census.unit_lines(
                census.detail_lines(archive, [census.QUOTA_CHAPTER]), units, partner,
                set(quota["subheadings"].split()), year=year, month=month)
            found = census.quota_month(quota["heading"], year, month, to_date[quota["heading"]],
                                       before.get(quota["heading"]))
            rows += found
            print("  census_quota_monthly: %s %d-%02d, %d lines, %d vehicles" % (
                quota["heading"], year, month, len(found), sum(r["quantity1"] for r in found)), flush=True)
        before = to_date
        files.append(census.monthly_url(year, month))
    if not rows:
        raise http.FetchError("the Census files hold no line under any quota in %d" % year)
    write_csv(data / "census" / census.QUOTA_MONTHLY_FILE, rows, census.QUOTA_MONTHLY_FIELDNAMES)
    record("census_quota_monthly", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for "
                                          "consumption by 10-digit HTS number with quantity 1, of the partner and "
                                          "subheadings each tariff-rate quota of data/hts/quotas.csv names, by month "
                                          "(each file's year to date less the file before it)",
           url=census.PAGE, files=["data/census/" + census.QUOTA_MONTHLY_FILE], records=len(rows), year=year,
           months="%d-01 to %d-%02d" % (year, year, last_month), monthly_files=files, layout=census.LAYOUT,
           quotas=[q["heading"] for q in quotas], licence="US government work")
    print("  census_quota_monthly: %d rows, %d vehicles" % (len(rows), sum(r["quantity1"] for r in rows)))
    return rows


def refresh_census_quota_year(cache=None, data=None, last=None):
    """The same lines as refresh_census_quota_monthly for census.QUOTA_YEAR, the quota's own year (note 33(i)'s
    100,000 a year and 25,000 a quarter run from January 1, 2026), month by month through the latest month Census has
    published (or `last`, a (year, month)), with the same partner's totals by 6-digit code and month read in the same
    pass, which a dbt test holds the lines to. The dbt mart quota_fill_monthly fills the quota with these months and
    takes 2025's only for the months not yet published. On Snowflake the 10-digit file replaces the rows of
    RAW.CENSUS_QUOTA_YEAR (dbt run-operation load_census_quota_year)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    quotas = read_csv(data / "hts" / "quotas.csv")
    year = census.QUOTA_YEAR
    last = tuple(last or latest_census_month(cache))
    if last < (year, 1):
        raise http.FetchError("Census has published no month of %d yet (latest %d-%02d)" % ((year,) + last))
    last_month = 12 if last[0] > year else last[1]
    rows, totals, files, before, before_hs6 = [], [], [], {}, {}
    for month in range(1, last_month + 1):
        archive = census.fetch(year, month, cache)
        countries_by_code = census_countries(archive)
        units = census.concordance(census.zipped_lines(archive, census.CONCORD))
        to_date, to_date_hs6 = {}, {}
        for quota in quotas:
            heading, subheadings = quota["heading"], set(quota["subheadings"].split())
            partner = {code: iso3 for code, iso3 in countries_by_code.items() if iso3 == quota["partner"]}
            to_date[heading] = census.unit_lines(census.detail_lines(archive, [census.QUOTA_CHAPTER]), units, partner,
                                                 subheadings, year=year, month=month)
            to_date_hs6[heading] = census.quota_hs6(census.detail_lines(archive, [census.QUOTA_CHAPTER]), partner,
                                                    {s[:6] for s in subheadings}, year, month)
            found = census.quota_month(heading, year, month, to_date[heading], before.get(heading))
            rows += found
            totals += census.quota_hs6_month(heading, year, month, to_date_hs6[heading], before_hs6.get(heading))
            print("  census_quota_year: %s %d-%02d, %d lines, %d vehicles" % (
                heading, year, month, len(found), sum(r["quantity1"] for r in found)), flush=True)
        before, before_hs6 = to_date, to_date_hs6
        files.append(census.monthly_url(year, month))
    write_csv(data / "census" / census.QUOTA_YEAR_FILE, rows, census.QUOTA_MONTHLY_FIELDNAMES)
    write_csv(data / "census" / census.QUOTA_YEAR_HS6_FILE, totals, census.QUOTA_HS6_FIELDNAMES)
    record("census_quota_year", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption "
                                       "by 10-digit HTS number with quantity 1, and by 6-digit code, of the partner and "
                                       "subheadings each tariff-rate quota of data/hts/quotas.csv names, by month of "
                                       "the quota's own year (each file's year to date less the file before it)",
           url=census.PAGE, files=["data/census/" + census.QUOTA_YEAR_FILE, "data/census/" + census.QUOTA_YEAR_HS6_FILE],
           records=len(rows), year=year, months="%d-01 to %d-%02d" % (year, year, last_month), monthly_files=files,
           layout=census.LAYOUT, quotas=[q["heading"] for q in quotas], licence="US government work")
    print("  census_quota_year: %d rows through %d-%02d, %d vehicles" % (
        len(rows), year, last_month, sum(r["quantity1"] for r in rows)))
    return rows


def census_countries(archive):
    """{Census country code: ISO3} of one monthly zip's COUNTRY.TXT, by the names of data/countries.csv and of
    Comtrade's partner list."""
    names = {r["name"].upper(): r["iso3"] for r in read_csv(DATA / "countries.csv")}
    for r in read_csv(DATA / "comtrade" / "partner_codes.csv"):
        names.setdefault(r["comtrade_name"].upper(), r["iso3"])
    return census.country_codes(census.zipped_lines(archive, census.COUNTRIES), names)


def refresh_census_hts10(cache=None, data=None):
    """US imports for consumption in 2025 (the December file's year to date) from every country by 10-digit line
    of chapters 44, 87 and 94, and the same lines by 6-digit code: what the dbt models stg_census_hts10,
    int_vehicles_wood_lines and vehicles_wood_off_lists read to take passenger vehicles and wood products out of the
    country-wide scenarios. On Snowflake the 10-digit file is appended to RAW.CENSUS_HTS10 by one COPY INTO
    (dbt run-operation load_census_hts10)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    archive = census.fetch(census.LISTS_YEAR, census.LISTS_MONTH, cache)
    countries_by_code = census_countries(archive)
    lines, totals = census.chapter_lines(census.detail_lines(archive), countries_by_code)
    folder = data / "census"
    write_csv(folder / census.HTS10_FILE, lines, census.HTS10_FIELDNAMES)
    write_csv(folder / census.HS6_FILE, totals, census.HS6_FIELDNAMES)
    record("census_hts10", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), imports for consumption "
                                  "by country and 10-digit HTS number, chapters 44, 87 and 94, and the same lines "
                                  "by 6-digit code",
           url=census.PAGE, files=["data/census/" + census.HTS10_FILE, "data/census/" + census.HS6_FILE],
           records=len(lines), hs6_records=len(totals), chapters=list(census.LIST_CHAPTERS),
           year=census.LISTS_YEAR, months="%d-01 to %d-12" % (census.LISTS_YEAR, census.LISTS_YEAR),
           monthly_files=[census.monthly_url(census.LISTS_YEAR, census.LISTS_MONTH)], layout=census.LAYOUT,
           countries=len({r["partner"] for r in lines}), licence="US government work")
    print("  census_hts10: %d lines, %d six-digit totals, %d partners" % (
        len(lines), len(totals), len({r["partner"] for r in lines})))
    return len(lines)


def refresh_comtrade_totals():
    """Every partner's US imports in the year of the stored codes over all goods, at CIF and at FOB, in one call
    (trade_refresh.fetch_totals): the dbt mart comtrade_imf_reconciliation steps from the IMF's figure to the codes
    with them."""
    rows = trade_refresh.fetch_totals(DATA, cache=trade_refresh.settings(os.environ, ROOT)["cache"])
    record("comtrade_totals", source="UN Comtrade, US imports over all goods (cmdCode=TOTAL) by partner, CIF and "
                                     "FOB values (public preview API)",
           url=comtrade.totals_url(trade_refresh.YEAR), files=["data/comtrade/totals.csv"], records=len(rows),
           year=trade_refresh.YEAR, licence="UN Comtrade terms of use; cite UN Comtrade")
    print("  comtrade_totals: %d partners and the world" % (len(rows) - 1))


def refresh_census_totals(cache=None, data=None):
    """Each country's US imports in 2023 and 2025 (the December files' year to date) on every basis Census
    publishes, with the general imports CIF of HTS chapters 98 and 99 (census.country_totals)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    rows, files = [], []
    for year in census.TOTALS_YEARS:
        archive = census.fetch(year, 12, cache)
        countries_by_code = census.totals_countries(census.zipped_lines(archive, census.COUNTRIES),
                                                    census_countries(archive))
        rows += census.country_totals(census.zipped_lines(archive, census.COUNTRY_TOTALS),
                                      census.special_lines(archive), countries_by_code, year)
        files.append(census.monthly_url(year, 12))
    write_csv(data / "census" / census.TOTALS_FILE, rows, census.TOTALS_FIELDNAMES)
    record("census_totals", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), each country's general "
                                   "imports and imports for consumption at customs value, charges and CIF value "
                                   "(IMP_CTY.TXT), and the general imports CIF of HTS chapters 98 and 99 "
                                   "(IMP_DETL.TXT)",
           url=census.PAGE, files=["data/census/" + census.TOTALS_FILE], records=len(rows),
           years=list(census.TOTALS_YEARS), monthly_files=files, layout=census.LAYOUT, licence="US government work")
    print("  census_totals: %d rows" % len(rows))
    return rows


def refresh_census_charges(cache=None, data=None):
    """Every country's US general imports in 2023 and 2025 (the December files' year to date) by 10-digit line at
    customs value, import charges and CIF value (census.charge_lines): what the dbt models stg_census_charges and
    int_census_charges_hs6 and the Spark job freight_by_code read to give each partner and 6-digit code its own
    FOB / CIF. On Snowflake the file is appended to RAW.CENSUS_CHARGES by one COPY INTO (dbt run-operation
    load_census_charges)."""
    cache, data = Path(cache or CACHE / "census"), Path(data or DATA)
    rows, files = [], []
    for year in census.CHARGES_YEARS:
        archive = census.fetch(year, 12, cache)
        countries_by_code = census.totals_countries(census.zipped_lines(archive, census.COUNTRIES),
                                                    census_countries(archive))
        found = census.charge_lines(census.detail_lines(archive), countries_by_code, year)
        print("  census_charges: %d, %d lines" % (year, len(found)), flush=True)
        rows += found
        files.append(census.monthly_url(year, 12))
    write_csv(data / "census" / census.CHARGES_FILE, rows, census.CHARGES_FIELDNAMES)
    record("census_charges", source="US Census Bureau, U.S. Imports of Merchandise (IMDB), general imports by "
                                    "country and 10-digit HTS number at customs value, import charges and CIF value "
                                    "(IMP_DETL.TXT)",
           url=census.PAGE, files=["data/census/" + census.CHARGES_FILE], records=len(rows),
           years=list(census.CHARGES_YEARS), monthly_files=files, layout=census.LAYOUT,
           countries=len({r["partner"] for r in rows}), licence="US government work")
    return rows


def refresh_trade_notes():
    """What the IMF publishes about its US import series (the attributes of the data message and the codelists that
    explain them) and Census's definitions of what its totals count, in data/imf/notes.json."""
    series = imf.series_notes(http.get_text(imf.notes_url()))
    codes = {}
    for attribute, codelist in imf.CODELISTS.items():
        text = http.get_text(imf.CODELIST % codelist)
        wanted = set(series["series"][imf.NOTES_PARTNERS[0]].get(attribute) or []) if attribute == "DERIVATION_TYPE" \
            else {series["indicator"].get(attribute) or series["series"][imf.NOTES_PARTNERS[0]].get(attribute)}
        if attribute == "VALUATION":
            wanted.add("FOB")
        for code in sorted(wanted):
            name, description = imf.code_text(text, code)
            codes["%s=%s" % (attribute, code)] = {"name": name, "description": description, "codelist": codelist}
    notes = {"imf": dict(series, codes=codes, url=imf.notes_url(), codelist_url=imf.CODELIST % "<codelist>"),
             "census": {"url": census.GUIDE,
                        "definitions": census.definitions(census.guide_text(http.get_text(census.GUIDE)))},
             "retrieved": today()}
    write_json(DATA / "imf" / "notes.json", notes)
    record("trade_notes", source="IMF IMTS data message attributes and codelists for US imports; US Census Bureau, "
                                 "Guide to Foreign Trade Statistics, section 2",
           url=imf.notes_url(), files=["data/imf/notes.json"], records=len(codes) + len(notes["census"]["definitions"]),
           licence="IMF terms for statistical data; US government work")
    print("  trade_notes: %d IMF codes, %d Census definitions" % (len(codes), len(notes["census"]["definitions"])))


def refresh_adcvd(log=print):
    """ITA's AD/CVD case list and, for each open case, the Federal Register notice that prints its scope.
    Gaps are the open cases the lookup cannot find, each with its reason, kept in data/adcvd/gaps.csv."""
    cases_text, documents, failures = adcvd.fetch(log=log, cache=ROOT / ".cache" / "adcvd", pause=0.05)
    names = {r["name"]: r["iso3"] for r in registry()}
    orders, gaps = adcvd.parse(cases_text, documents, names)
    if len(orders) < 500:
        raise SystemExit("only %d orders with HTS numbers; refusing to replace the stored files" % len(orders))
    folder = DATA / "adcvd"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "cases.json").write_text(cases_text, encoding="utf-8")
    (folder / "notices.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n"
                                                  for d in documents), encoding="utf-8")
    failed = {f["case_number"]: f["reason"] for f in failures}
    gaps = [dict(g, reason="%s (%s)" % (g["reason"], failed[g["case_number"]]) if g["case_number"] in failed
                 else g["reason"]) for g in gaps]
    write_csv(folder / "gaps.csv", gaps, ["case_number", "country", "iso3", "reason"])
    record("adcvd", source="ITA AD/CVD case list (the data behind access.trade.gov/adcvd) and ITA notices in the "
                           "Federal Register", url=adcvd.CASES_URL, page=adcvd.SEARCH_PAGE, notices_url=adcvd.FR_API,
           files=["data/adcvd/cases.json", "data/adcvd/notices.jsonl", "data/adcvd/gaps.csv"],
           open_cases=len(adcvd.open_cases(cases_text)), records=len(orders), notices=len(documents),
           codes=sum(len(o["codes"]) for o in orders), gaps=len(gaps), failures=len(failures),
           licence="US government work")


def refresh_deposit_rates(log=print):
    """For each order with a stored scope, the final results of its three newest reviews and its order
    notice, cut to their rate tables, period, cash deposit section, the paragraphs that state a rate in words
    and the appendix (or the sentence) that lists the companies not examined one by one, and the final
    determination an order notice with no rates points to (data/adcvd/rate_notices.jsonl). Cases
    with no rate read are kept in data/adcvd/rate_gaps.csv with the reason."""
    cases_text = (DATA / "adcvd" / "cases.json").read_text(encoding="utf-8")
    documents = [json.loads(line) for line in (DATA / "adcvd" / "notices.jsonl").read_text(encoding="utf-8").splitlines()]
    orders, _ = adcvd.parse(cases_text, documents, {r["name"]: r["iso3"] for r in registry()})
    countries = {o["case_number"]: o["country"] for o in orders}
    kept, failures = deposit_rates.fetch(sorted(countries), ROOT / ".cache" / "adcvd", log=log, countries=countries,
                                         pause=0.05)
    notices, rates, gaps = deposit_rates.parse(kept, countries)
    if len({n["case_number"] for n in notices}) < len(countries) // 2:
        raise SystemExit("rates read for only %d of %d orders; refusing to replace the stored file"
                         % (len({n["case_number"] for n in notices}), len(countries)))
    folder = DATA / "adcvd"
    (folder / "rate_notices.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n"
                                                       for d in kept), encoding="utf-8")
    failed = {f["case_number"]: f["reason"] for f in failures}
    found = {c for d in kept for c in d["cases"]}
    gaps = [dict(g, reason=failed.get(g["case_number"]) or (g["reason"] if g["case_number"] in found else
            "no final results of a review and no order notice in the Federal Register's online text")) for g in gaps]
    write_csv(folder / "rate_gaps.csv", gaps, ["case_number", "reason"])
    record("deposit_rates", source="Final results of administrative reviews and order notices of ITA in the Federal "
                                   "Register", url=adcvd.FR_API, page=adcvd.SEARCH_PAGE,
           files=["data/adcvd/rate_notices.jsonl", "data/adcvd/rate_gaps.csv"], orders=len(countries),
           cases=len({n["case_number"] for n in notices}), notices=len(kept),
           records=len({(r["case_number"], r["document_number"], company_key(r["exporter"]), company_key(r["producer"]))
                        for r in rates}),
           appendix_companies=len({(a["case_number"], a["document_number"], a["position"])
                                   for a in deposit_rates.appendix_companies(kept, notices)}),
           appendix_names=len(deposit_rates.appendix_companies(kept, notices)),
           pointed_to=len([d for d in kept if d.get("pointed_from")]),
           text_rates=len([r for r in rates if r["source"] == "text"]),
           gaps=len(gaps), failures=len(failures), licence="US government work")


FEDREG = DATA / "federal_register"


def write_documents(documents):
    """documents.jsonl, one document a line with its whole text, and document_parts.jsonl, one line per part (the body
    and each annex) with the document number, title and character range of the part in that text."""
    FEDREG.mkdir(parents=True, exist_ok=True)
    (FEDREG / "documents.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n"
                                                    for d in documents), encoding="utf-8")
    parts = [p for d in documents for p in fedreg.document_parts(d)]
    (FEDREG / "document_parts.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n"
                                                         for p in parts), encoding="utf-8")
    return parts


def fedreg_entry(documents, parts):
    return dict(files=["data/federal_register/documents.jsonl", "data/federal_register/document_parts.jsonl"],
                records=len(documents), truncated=sum(bool(d.get("text_truncated")) for d in documents),
                parts=len(parts), annexes=sum(p["part"] != fedreg.BODY for p in parts),
                longest_text=max(d["text_chars"] for d in documents))


def refresh_fedreg(log=print):
    documents, failures = fedreg.fetch_collection(log=log, pause=0.05)
    if len(documents) < 50:
        raise SystemExit("only %d documents; refusing to replace the stored file" % len(documents))
    parts = write_documents(documents)
    record("fedreg", source="Federal Register API", url=fedreg.API, gaps=len(failures), failures=failures,
           queries={k: dict(v) for k, v in fedreg.QUERIES.items()}, since=fedreg.SINCE,
           licence="US government work", **fedreg_entry(documents, parts))


def refresh_fedreg_texts(log=print):
    """The whole text of the documents stored cut short, read again; the collection and its date stay the same."""
    stored = read_jsonl(FEDREG / "documents.jsonl")
    documents, failures = fedreg.complete_texts(stored, log=log, pause=0.2)
    if failures:
        raise http.FetchError("%d texts could not be read again: %s" % (len(failures), failures[0]["reason"]))
    parts = write_documents(documents)
    manifest = json.loads(MANIFEST.read_text())
    manifest["fedreg"].update(fedreg_entry(documents, parts), texts_completed=today())
    write_json(MANIFEST, manifest)


def refresh_worldbank():
    data, rows = worldbank.fetch(), []
    for place in registry():
        row = {"iso3": place["iso3"]}
        for field, series in data.items():
            years = [y for (iso, y) in series if iso == place["iso3"]]
            row[field] = series[place["iso3"], max(years)] if years else ""
            row[field.split("_")[0] + "_year"] = max(years) if years else ""
        rows.append(row)
    write_csv(DATA / "worldbank" / "economy.csv", rows,
              ["iso3", "gdp_usd", "gdp_year", "exports_usd", "exports_year"])
    record("worldbank", source="World Bank World Development Indicators",
           url="https://api.worldbank.org/v2/", files=["data/worldbank/economy.csv"],
           records=len(rows), gaps=sum(r["gdp_usd"] == "" for r in rows), licence="CC BY 4.0")


def refresh_imf():
    """US imports from each partner by year. Partners the map does not know are listed as gaps, not dropped quietly."""
    series = imf.fetch()
    known = {r["iso3"] for r in registry()}
    if imf.WORLD not in series:
        raise SystemExit("the IMF answer has no world total; refusing to replace the stored file")
    rows, unmatched = [], []
    for code, values in sorted(series.items()):
        if code == imf.WORLD:
            iso3 = "WLD"
        elif code in known:
            iso3 = code
        else:
            if not imf.is_aggregate(code):
                unmatched.append(code)
            continue
        rows += [{"partner": iso3, "year": year, "imports_usd": "%.0f" % value}
                 for year, value in sorted(values.items())]
    missing = sorted(known - {r["partner"] for r in rows} - {"USA"})
    write_csv(DATA / "imf" / "us_imports.csv", rows, ["partner", "year", "imports_usd"])
    record("imf", source="IMF International Trade in Goods (IMTS), US imports by partner",
           url=imf.DATASET_URL, query=imf.url(), files=["data/imf/us_imports.csv"], records=len(rows),
           gaps=len(missing), missing=missing, unmatched=unmatched,
           licence="IMF terms for statistical data: reuse with attribution "
                   "(Source: International Monetary Fund, IMTS)")


FRENCH_CACHE = CACHE / "french"


def compute_events(returns):
    """The stored event study of one set of industries from its returns (market_refresh.compute_events)."""
    return market_refresh.compute_events(returns, DATA)


def compute_placebo(returns):
    """The four placebo designs of one set (the fourth on the pre-event window only), against the set's stored study."""
    return market_refresh.compute_placebo(returns, DATA)


def refresh_events():
    """Download the French files (factors, 12 and 49 industries) and compute both event studies. The raw returns go
    to the ignored cache only; results are stored. The same steps as the fetch and events tasks of
    airflow/dags/refresh_markets.py."""
    print("  downloaded: %s" % market_refresh.fetch(FRENCH_CACHE))
    print("  events in the data, by set of industries: %s" % market_refresh.run_events(DATA, FRENCH_CACHE))


def refresh_placebo():
    """The event study on random days outside every event window, drawn from any such day, matched to
    the market move, matched to each industry's own prior volatility and (pre-event window) the real windows shifted
    together by one offset, back and on, and moved on group by group, for both sets of industries. Reads the returns
    the events step cached (downloading them if the cache is empty). The six design tasks (shifted back, shifted on
    and moved on group by group are three) run one
    after the other, then the check of shared days in SQL and numpy, and only then are the files written: the steps of the
    Airflow DAG without Airflow."""
    if french.cached(FRENCH_CACHE) is None:
        market_refresh.fetch(FRENCH_CACHE)
    for key in market_refresh.DESIGNS:
        print("  placebo design %s: averages below 5%% in the real study, by set: %s"
              % (key, market_refresh.run_design(DATA, FRENCH_CACHE, key)))
    print("  checked and written: %s" % market_refresh.check(DATA, FRENCH_CACHE))
    for size in market_refresh.SIZES:
        out = json.loads(market_refresh.placebo_file(DATA, size).read_text())
        print("  %d industries, placebo: %d runs on %d candidate days; %d of %d averages passed in the real study, "
              "as many or more in %.1f%% of runs" % (size, out["runs"], out["candidate_days"], out["passed"]["real"],
                                                     out["passed"]["tested"],
                                                     100 * out["passed"]["share_at_least_real"]))
        print("    matched to the market move: event days by decile %s; at least one average below 5%% in %.1f%% of "
              "runs" % ({d: n for d, n in out["matched"]["events_by_decile"].items()},
                        100 * (1 - out["matched"]["passed"]["runs_by_count"].get("0", 0) / out["runs"])))
        print("    matched to each industry's own volatility: at least one average below 5%% in %.1f%% of runs"
              % (100 * (1 - out["volatility_matched"]["passed"]["runs_by_count"].get("0", 0) / out["runs"])))
        pre = out["pre_event"]
        print("    pre-event window: %d runs on %d candidate days; %d of %d averages passed in the real study, "
              "as many or more in %.1f%% of runs" % (pre["runs"], pre["candidate_days"], pre["passed"]["real"],
                                                     pre["passed"]["tested"],
                                                     100 * pre["passed"]["share_at_least_real"]))
        print("    pre-event window shifted together, draws by side: %s" % pre["shifted_draws"])
        for key, side in market_refresh.placebo.SIDES.items():
            shifted = pre[key]
            if not shifted["draws"]:
                closest = shifted["closest"]
                print("      %s: no offset fits (%d trading days follow the last real window); the closest, %+d, "
                      "moves %d of %d windows off the candidate days"
                      % (side, shifted["trading_days_after_last_window"], closest["offset"], closest["windows_off"],
                         closest["windows"]))
                continue
            print("      %s: %d offsets allowed (%d to %d trading days), shared days of every draw %s; at least one "
                  "average below 5%% in %.1f%% of runs; mean share of placebo averages beyond the real one %.3f, "
                  "%d of %d averages with under 2.5%% beyond"
                  % (side, shifted["offsets_allowed"], shifted["offset_range"][0], shifted["offset_range"][1],
                     shifted["shared_days_every_draw"],
                     100 * (1 - shifted["passed"]["runs_by_count"].get("0", 0) / pre["runs"]),
                     shifted["beyond"]["mean_share"], shifted["beyond"]["under_2_5_percent"],
                     shifted["beyond"]["averages"]))
        print_grouped(pre)


def print_grouped(pre):
    """One line on the design that moves each group of pre-event windows on by its own offset."""
    grouped = pre[market_refresh.placebo.GROUPED]
    head = ("      on, group by group: %d groups of %s windows, offsets per group %s; the groups need %d days, %d are "
            "free" % (grouped["groups"], grouped["windows_by_group"], grouped["offsets_by_group"],
                      grouped["room"]["days_needed"], grouped["room"]["days_free"]))
    if grouped["draws"]:
        print(head + "; %d runs (%d combinations, %d tries), shared days of every draw %s; mean share of placebo "
              "averages beyond the real one %.3f, %d of %d averages with under 2.5%% beyond"
              % (grouped["draws"], grouped["combinations_drawn"], grouped["tries"], grouped["shared_days_every_draw"],
                 grouped["beyond"]["mean_share"], grouped["beyond"]["under_2_5_percent"],
                 grouped["beyond"]["averages"]))
    elif grouped.get("closest"):
        print(head + "; no draw fits: the closest of %d tries, offsets %s, leaves %d of %d groups sharing a day"
              % (grouped["closest"]["tries"], grouped["closest"]["offsets"], grouped["closest"]["groups_clashing"],
                 grouped["groups"]))
    else:
        print(head + "; no draw fits: %d groups have no offset" % grouped["groups_without_offset"])


def refresh_history():
    """Record the stored data in data/history/ with dbt on DuckDB (scripts/warehouse.py), then write the Tableau
    extract from the tables dbt built (scripts/tableau_extract.py) and the CSV files of the Power BI model
    (data/powerbi/). The CSV files are written only after every
    dbt test passed, so a failure keeps the history and the extract as they were."""
    for module, package in (("dbt", "dbt-duckdb"), ("tableauhyperapi", "tableauhyperapi")):
        if importlib.util.find_spec(module) is None:
            raise http.FetchError("%s is not installed: pip install -r warehouse/requirements.txt" % package)
    import tableau_extract
    import warehouse
    try:
        changes, counts = tableau_extract.build(powerbi_dir=warehouse.POWERBI)
    except (warehouse.WarehouseError, tableau_extract.ExtractError) as exc:
        raise http.FetchError(str(exc))
    print("  history: %d changes between the first and the last recorded date" % len(changes))
    print("  tableau: %s, %s" % (tableau_extract.EXTRACT.relative_to(ROOT),
                                 ", ".join("%s %d rows" % kv for kv in counts.items())))

def refresh_fta_amendments():
    """The KORUS rule changes made after USTR printed Annex 4-A (sources/fta_amendments.py): the documents that made
    them, one record per printed page, in data/fta_origin/amendments.jsonl, and the seeds of the amended ways and of
    the quotes behind them. Refuses to write when a quote of the seed is not on its stored page."""
    records = fta_amendments.fetch_records()
    pages = {(r["source"], r["page"]): fta_amendments.flat(r["text"]) for r in records}
    missing = [q for q in fta_amendments.quote_rows() if q["quote"] not in pages.get((q["source"], q["page"]), "")]
    if missing:
        raise SystemExit("not found on their stored pages: %s" % ", ".join(q["role"] for q in missing))
    folder = DATA / "fta_origin"
    (folder / "amendments.jsonl").write_text(
        "".join(json.dumps({k: r[k] for k in fta_amendments.RECORD_FIELDS}, ensure_ascii=False) + "\n" for r in records),
        encoding="utf-8")
    write_csv(ROOT / "warehouse" / "seeds" / "fta_rule_amendments.csv", fta_amendments.amendment_rows(),
              fta_amendments.AMENDMENT_FIELDS)
    write_csv(ROOT / "warehouse" / "seeds" / "fta_rule_amendment_quotes.csv", fta_amendments.quote_rows(),
              fta_amendments.QUOTE_FIELDS)
    record("fta_amendments", source="Proclamation 10053 (85 FR 39821) and USTR's notice 2024-14094 (89 FR 54950), "
                                    "Federal Register API; USITC Publication 5060, Annex VI; HTSUS General Note 33; "
                                    "KORUS Article 4.2",
           url=fta_amendments.document_url("2020-14448"),
           urls=[fta_amendments.document_url(n) for _, n in fta_amendments.DOCUMENTS]
           + [fta_amendments.PUBLICATION_5060, fta_amendments.GENERAL_NOTES, fta_amendments.KORUS_CHAPTER_4],
           files=["data/fta_origin/amendments.jsonl", "warehouse/seeds/fta_rule_amendments.csv",
                  "warehouse/seeds/fta_rule_amendment_quotes.csv"],
           records=len(fta_amendments.AMENDMENTS), pages=len(records), licence="US government work")


def refresh_hts_changes():
    """The USITC change records the Section C concordance cites (hts_changes.RECORDS), each stored whole as the text
    pypdf reads from its PDF. A record whose text has no entry of a line of chapters 1 to 97 is refused."""
    folder = DATA.joinpath(*hts_changes.FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    files, entries = [], 0
    for key, about in hts_changes.RECORDS.items():
        text = hts_changes.pdf_text(hts_changes.fetch(key))
        found = sum(1 for raw in text.splitlines() if hts_changes.ENTRY.match(raw.strip()))
        if not found:
            raise SystemExit("no entries read from %s; refusing to replace the stored file" % about["url"])
        (folder / (key + ".txt")).write_text(text, encoding="utf-8")
        files.append("data/hts/change_records/%s.txt" % key)
        entries += found
    record("hts_changes", source="USITC, change records of the Harmonized Tariff Schedule (2005 Supplement 1, 2007, "
                                 "2017 Basic and 2022 editions)",
           urls={key: about["url"] for key, about in hts_changes.RECORDS.items()}, files=files, records=entries,
           licence="US government work")


def refresh_wto_notifications():
    """The WTO notices of proposed suspension of concessions against US goods (wto_refresh.notices) and US exports by
    code to the places whose notice lists products (wto_refresh.exports), then the history, whose mart
    partner_measures_on_us matches the two."""
    records, missing = wto_refresh.notices(DATA, today(), pages=wto_refresh.search_pages())
    rows = wto_refresh.exports(DATA, records, cache=trade_refresh.settings(os.environ, ROOT)["cache"])
    against = [r for r in records if r.get("against_us")]
    record("wto_notifications",
           source="WTO, Council for Trade in Goods: immediate notifications under Article 12.5 of the Agreement on "
                  "Safeguards of proposed suspension of concessions and other obligations referred to in paragraph 2 "
                  "of Article 8 (G/L and G/SG/N/12 documents, read from their public PDF on docs.wto.org)",
           url=wto.SEARCH % "*", files=["data/wto/" + f for f in (wto_refresh.NOTICES, wto_refresh.NOTICES_CSV,
                                                                    wto_refresh.LINES)],
           records=len(records), against_us=len(against), lines=sum(len(r["lines"]) for r in against),
           since=wto.SINCE.isoformat(), gaps=missing, licence="WTO documents, public (unrestricted)")
    record("us_exports", source="UN Comtrade, US exports by 6-digit HS code to each place a WTO notice with a "
                                "product list taxes, FOB (public preview API, flow X)",
           url="%s?reporterCode=%d&period=%d&flowCode=X" % (comtrade.PREVIEW, comtrade.USA, wto_refresh.EXPORT_YEAR), files=["data/wto/" + wto_refresh.EXPORTS],
           records=len(rows), year=wto_refresh.EXPORT_YEAR, partners=wto_refresh.listed_places(records),
           licence="UN Comtrade terms of use; cite UN Comtrade")
    print("  wto_notifications: %d notices read, %d against the US, %d US export rows" % (
        len(records), len(against), len(rows)))


def refresh_eurostat_cn8():
    """Each EU member's imports from the US by 8-digit CN line in the year US exports are scored on
    (wto_refresh.cn_lines), then the history, whose mart partner_measures_on_us splits each listed code by them."""
    rows, confidential = wto_refresh.cn_lines(DATA)
    record("eurostat_cn8",
           source="Eurostat, Comext dataset %s (EU trade since 1988 by HS2-4-6 and CN8): each EU member's imports "
                  "from the United States by 8-digit Combined Nomenclature line, in euros (public SDMX 2.1 API)"
                  % eurostat.DATASET,
           url=eurostat.QUERY % ("{reporter}", wto_refresh.EXPORT_YEAR, wto_refresh.EXPORT_YEAR),
           files=["data/eurostat/" + wto_refresh.CN_LINES], records=len(rows), year=wto_refresh.EXPORT_YEAR,
           partners=list(eurostat.REPORTERS), confidential_eur=confidential,
           licence="Eurostat copyright notice: reuse authorised, source acknowledged")
    print("  eurostat_cn8: %d CN lines of %d members" % (len(rows), len({r["partner"] for r in rows})))


def refresh_census_exports_sb8(cache=None):
    """US exports to each EU member in the year US exports are scored on, by 8-digit Schedule B line and by 6-digit
    code (wto_refresh.sb_lines, from Census's December export file), and the dbt seed schedule_b_cn_lines built from
    the file's Schedule B descriptions, Eurostat's CN labels and the stored CN lines and notice lines; then the
    history, whose mart partner_measures_on_us gives each listed code's share on the US side beside the CN side."""
    from tariffatlas import schedule_b
    cache = Path(cache or CACHE)
    year = wto_refresh.EXPORT_YEAR
    archive = census_exports.fetch(year, census_exports.MONTH, cache / "census")
    lines, codes, kinds = wto_refresh.sb_lines(DATA, archive, year)
    concordance = census_exports.concordance(census_exports.zipped_lines(archive, census_exports.CONCORD))
    codelist = cache / "eurostat" / "cxt_nc.xml"
    if not codelist.exists():
        codelist.parent.mkdir(parents=True, exist_ok=True)
        codelist.write_bytes(http.get(eurostat.CODELIST, timeout=600, retries=2))
    seed = schedule_b.rows(concordance, read_csv(DATA / "eurostat" / wto_refresh.CN_LINES),
                           read_csv(DATA / "wto" / wto_refresh.LINES), eurostat.labels(codelist.read_bytes()))
    schedule_b.write(ROOT / "warehouse" / "seeds" / "schedule_b_cn_lines.csv", seed)
    record("census_exports_sb8",
           source="US Census Bureau, U.S. Exports of Domestic and Foreign Merchandise (EXDB), December %d file: "
                  "exports to each EU member, domestic and foreign, by 10-digit Schedule B number, year to date, "
                  "summed to 8-digit lines and to 6-digit codes; Schedule B descriptions from its CONCORD.TXT; CN "
                  "labels from Eurostat's codelist %s" % (year, eurostat.NC_CODELIST),
           url=census_exports.monthly_url(year, census_exports.MONTH), page=census_exports.PAGE,
           layout=census_exports.LAYOUT, codelist=eurostat.CODELIST,
           files=["data/census/" + census_exports.EXPORTS_SB8, "data/census/" + census_exports.EXPORTS_HS6,
                  "warehouse/seeds/schedule_b_cn_lines.csv"],
           records=len(lines), codes=len(codes), seed_rows=len(seed), year=year,
           months="%d-01 to %d-12" % (year, year), partners=list(census_exports.DESTINATIONS),
           domestic_usd=kinds.get("domestic", 0), foreign_usd=kinds.get("foreign", 0),
           licence="US government work; Eurostat copyright notice: reuse authorised, source acknowledged")
    print("  census_exports_sb8: %d Schedule B lines, %d codes, %d seed rows" % (len(lines), len(codes), len(seed)))


def refresh_hs_correlation():
    """The WCO's four Table II (HS2002 to HS2007, 2007 to 2012, 2012 to 2017, 2017 to 2022), stored page by page as
    data/hs/wco_table_ii.jsonl; the code lists of the five editions (data/hs/hs6_codes.csv); and the pairs of old and
    new 6-digit codes read from the stored pages, the dbt seed warehouse/seeds/hs_correlations.csv."""
    records = hs_correlation.fetch_tables()
    codes = hs_correlation.fetch_codes()
    by_edition = {}
    for r in codes:
        by_edition.setdefault(r["edition"], set()).add(r["hs6"])
    stored = {}
    for r in records:
        stored.setdefault(r["table"], []).append(r["text"])
    rows = hs_correlation.seed_rows(stored, by_edition)
    if len(rows) < 3000:
        raise SystemExit("only %d pairs read; refusing to replace the stored file" % len(rows))
    folder = DATA / "hs"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / hs_correlation.TEXTS).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                                               encoding="utf-8")
    write_csv(folder / hs_correlation.CODES, codes, ["edition", "hs6"])
    write_csv(ROOT / "warehouse" / "seeds" / "hs_correlations.csv", rows, hs_correlation.SEED_FIELDS)
    record("hs_correlation", source="World Customs Organization, Correlation Tables, Table II correlating each version "
                                    "of the Harmonized System to the next (2002-2007, 2007-2012, 2012-2017, "
                                    "2017-2022), as linked from the WTO's reference nomenclatures; code lists of each "
                                    "edition from UN Comtrade's classification references H2 to H6",
           url=hs_correlation.TABLES[-1][2], urls=[url for _, _, url in hs_correlation.TABLES]
           + [hs_correlation.REFERENCE % name for name in hs_correlation.CODE_LISTS.values()],
           files=["data/hs/" + hs_correlation.TEXTS, "data/hs/" + hs_correlation.CODES,
                  "warehouse/seeds/hs_correlations.csv"],
           records=len(rows), pages=len(records), codes={e: len(c) for e, c in sorted(by_edition.items())},
           licence="WCO correlation tables, quoted with the source; UN Comtrade terms of use")
    print("  hs_correlation: %d pairs from %d pages; codes %s" % (
        len(rows), len(records), {e: len(c) for e, c in sorted(by_edition.items())}))


def refresh_bound_lines():
    """The bound duty of every tariff line of bound_refresh.SCHEDULES (the WTO's Consolidated Tariff Schedules), each
    Schedule staged in .cache/bound_schedules and merged into data/wto/bound_lines.csv only when all came in (else
    bound_refresh.Incomplete, a FetchError, keeps the stored files), then refresh_bound_rates."""
    bound_refresh.lines(DATA, CACHE / "bound_schedules", cache=CACHE / "cts")
    refresh_bound_unit_aves()
    refresh_bound_rates()


def refresh_bound_unit_aves():
    """On the merged data/wto/bound_lines.csv: US exports by code with their net weights to the places whose Schedule
    has lines bound per 100 kg (Switzerland; the Comtrade calls bound_lines makes, so a cached refresh asks for
    nothing new), the IMF's exchange rate of the export year, the manifest entry, then the PySpark job
    bound_unit_aves (Java 17 or 21), whose file the history's test holds the model int_bound_unit_aves to. The
    Airflow task bound_unit_aves runs this after bound_merge."""
    import subprocess
    year = wto_refresh.EXPORT_YEAR
    settings = trade_refresh.settings(os.environ, ROOT)
    weights = bound_unit_aves.fetch_weights(DATA, trade_refresh.codes_asked(DATA), dict(trade_refresh.partners(DATA)),
                                            year, comtrade.fetch_records, cache=settings["cache"],
                                            pause=settings["pause"])
    rates = bound_unit_aves.fetch_rates(DATA, year, lambda places, first: imf.fetch_exchange_rates(places, first))
    record("bound_unit_aves",
           source="US exports by 6-digit HS code with their net weight and Comtrade's flag for an estimated weight "
                  "(UN Comtrade, public preview API, flow X, FOB); national currency per US dollar, annual period "
                  "average (IMF, Exchange Rates, IMF.STA:ER, XDC_USD, PA_RT); the method of the WTO's draft "
                  "guidelines TN/MA/20 (16 January 2007)",
           url=imf.EXCHANGE_DATASET_URL,
           guidelines="WTO, TN/MA/20 (16 January 2007), Draft guidelines for the conversion of non-ad valorem duties "
                      "of non-agricultural products into ad valorem equivalents: paragraphs 6, 12, 13(b), 18 and 19",
           files=["data/wto/" + bound_unit_aves.WEIGHTS, "data/wto/" + bound_unit_aves.RATES,
                  "data/wto/" + bound_unit_aves.OUTPUT],
           places=bound_unit_aves.unit_places(DATA), weight_rows=len(weights), year=year,
           rates={r["place"]: {"currency": r["currency"], "national_per_usd": float(r["national_per_usd"])}
                  for r in rates},
           licence="UN Comtrade terms of use; IMF data, public; cite UN Comtrade and the IMF")
    done = subprocess.run([sys.executable, "-m", "tariffatlas.spark.bound_unit_aves"], cwd=ROOT, capture_output=True,
                          text=True)
    if done.returncode:
        raise SystemExit("the Spark job bound_unit_aves failed: %s" % done.stderr[-2000:])
    print("  bound_unit_aves: %d weight rows; %s" % (len(weights), done.stdout.strip()))


def _stored_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def refresh_bound_rates():
    """On the merged data/wto/bound_lines.csv and bound_editions.csv: US exports by code to the places the Schedules
    bind that us_exports_hs6.csv does not hold, the manifest entry, then the PySpark job bound_rates (Java 17 or 21),
    whose file the history's test holds the mart bound_rates_by_group to. The Airflow task bound_lines runs this after
    bound_merge."""
    import subprocess
    lines = _stored_rows(DATA / "wto" / bound_refresh.LINES)
    editions = _stored_rows(DATA / "wto" / bound_refresh.EDITIONS)
    exports = bound_refresh.exports(DATA, cache=trade_refresh.settings(os.environ, ROOT)["cache"])
    kinds = {k: sum(r["kind"] == k for r in lines) for k in ("ad valorem", "non ad valorem", "unbound")}
    record("bound_lines",
           source="WTO, Consolidated Tariff Schedules (CTS): the final bound duty of every tariff line of Part I "
                  "(Section I-A, agricultural products, and Section II, other products), read from the public "
                  "pages of WTO Tariff & Trade Data; US exports by 6-digit HS code from UN Comtrade (public preview "
                  "API, flow X, FOB)",
           url=cts.PAGE % ("{member}", "{part}"),
           files=["data/wto/bound_lines.csv", "data/wto/bound_places.csv", "data/wto/" + bound_refresh.EDITIONS,
                  "data/wto/" + bound_refresh.EXPORTS, "data/wto/" + bound_refresh.GAPS],
           records=len(lines), kinds=kinds, editions={r["schedule"]: r["hs_edition"] for r in editions}, schedules={m: code for m, (code, _) in bound_refresh.SCHEDULES.items()},
           export_rows=len(exports), year=wto_refresh.EXPORT_YEAR,
           licence="WTO data, public; UN Comtrade terms of use; cite the WTO and UN Comtrade")
    done = subprocess.run([sys.executable, "-m", "tariffatlas.spark.bound_rates"], cwd=ROOT, capture_output=True,
                          text=True)
    if done.returncode:
        raise SystemExit("the Spark job bound_rates failed: %s" % done.stderr[-2000:])
    print("  bound_lines: %d lines (%s), %d export rows; %s" % (len(lines), kinds, len(exports),
                                                               done.stdout.strip()))


# Datasets whose refresh records the history afterwards. comtrade, notes and census have no snapshot, but the marts
# scenario_list_coverage and usmca_claimed_share are built from them and kept with their date.
SNAPSHOTTED = {"hts", "fedreg", "chapters", "wits", "bound", "comtrade", "notes", "census", "census_hts10",
               "census_monthly_hts10", "census_hts10_all", "census_quota", "census_quota_monthly", "census_quota_year", "wto_notifications", "eurostat_cn8",
               "census_exports_sb8",
               "bound_lines", "bound_unit_aves", "hs_correlation"}

STEPS = {"countries": refresh_countries, "wits": refresh_wits, "bound": refresh_bound, "hts": refresh_hts, "chapters": refresh_chapters,
         "notes": refresh_notes, "partners": refresh_partners, "comtrade": refresh_comtrade, "census": refresh_census, "census_units": refresh_census_units,
         "census_hts10": refresh_census_hts10, "census_quota": refresh_census_quota,
         "census_quota_monthly": refresh_census_quota_monthly, "census_quota_year": refresh_census_quota_year,
         "census_monthly_hts10": refresh_census_monthly_hts10, "census_hts10_all": refresh_census_hts10_all, "comtrade_totals": refresh_comtrade_totals,
         "census_totals": refresh_census_totals,
         "census_charges": refresh_census_charges, "trade_notes": refresh_trade_notes, "adcvd": refresh_adcvd,
         "rates": refresh_deposit_rates, "usmca": refresh_usmca, "usmca_texts": refresh_usmca_texts,
         "usmca_appendix": refresh_usmca_appendix, "fta_origin": refresh_fta_origin, "fta_amendments": refresh_fta_amendments, "hts_changes": refresh_hts_changes,
         "wto_notifications": refresh_wto_notifications, "eurostat_cn8": refresh_eurostat_cn8,
         "census_exports_sb8": refresh_census_exports_sb8,
         "bound_lines": refresh_bound_lines, "bound_unit_aves": refresh_bound_unit_aves, "hs_correlation": refresh_hs_correlation,
         "fedreg": refresh_fedreg, "fedreg_texts": refresh_fedreg_texts, "worldbank": refresh_worldbank, "imf": refresh_imf, "events": refresh_events,
         "placebo": refresh_placebo, "history": refresh_history, "tableau": refresh_history}


def main(argv):
    unknown = [a for a in argv if a not in STEPS]
    if unknown:
        raise SystemExit("unknown dataset %s; choose from %s" % (unknown, ", ".join(STEPS)))
    names = list(argv or STEPS)
    if SNAPSHOTTED & set(names) and "history" not in names and "tableau" not in names:
        names.append("history")
    if "history" in names and "tableau" in names:
        names.remove("tableau")
    failed = []
    for name in names:
        print("refreshing %s" % name, flush=True)
        try:
            STEPS[name]()
        except http.FetchError as exc:
            failed.append(name)
            print("  FAILED, stored copy kept: %s" % exc)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
