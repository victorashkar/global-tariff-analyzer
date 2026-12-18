"""The steps of `scripts/refresh.py wto_notifications` and of the Airflow task of the same name.

1. `notices`: read every G/L notice of sources/wto.SYMBOLS, and any newer one the WTO's search lists, from its PDF on
   docs.wto.org; write data/wto/notices.jsonl (each notice whole, with what was read from it),
   data/wto/notices.csv (the notices against the United States) and data/wto/notice_lines.csv (their product lines).
2. `exports`: US exports by 6-digit HS code in EXPORT_YEAR to every place a notice with a product list taxes
   (UN Comtrade, flow X, FOB), data/wto/us_exports_hs6.csv: the weights the dbt mart partner_measures_on_us shares
   and averages by.
3. `cn_lines` (`scripts/refresh.py eurostat_cn8` and the Airflow task of the same name): each EU member's imports
   from the US in EXPORT_YEAR by 8-digit CN line (Eurostat's Comext, sources/eurostat.py),
   data/eurostat/imports_from_us_cn8.csv: how each 6-digit code's trade divides between the lines the EU lists and
   the lines it does not, so that the mart counts only the listed lines' part of a code instead of all of it.
4. `sb_lines` (`scripts/refresh.py census_exports_sb8` and the Airflow task of the same name): US exports to each EU
   member in EXPORT_YEAR by 8-digit Schedule B line and by 6-digit code (Census's export file for December, whose
   year to date is the whole year; sources/census_exports.py), data/census/exports_sb8.csv and exports_hs6.csv: the
   same split read on the US side, through the seed schedule_b_cn_lines.

A notice that cannot be read keeps its stored record; a run that reads none, or a partner whose exports or CN lines
cannot be fetched, stops before anything is written over.
"""
import csv
import json
from pathlib import Path

from . import trade_refresh
from .sources import census_exports, comtrade, eurostat, http, wto

FOLDER = ("wto",)
NOTICES = "notices.jsonl"
NOTICES_CSV = "notices.csv"
LINES = "notice_lines.csv"
EXPORTS = "us_exports_hs6.csv"
LINE_FIELDS = ["symbol", "member", "annex", "code", "line", "hs6", "extra_rate"]
EXPORT_FIELDS = ["partner", "year", "hs6", "value_usd"]
CN_FOLDER = ("eurostat",)
CN_LINES = "imports_from_us_cn8.csv"
# US exports of the latest full year Comtrade holds when the notices were read (2025): the trade a list reaches now.
EXPORT_YEAR = 2025


def folder(data):
    return Path(data).joinpath(*FOLDER)


def stored(data):
    """{symbol: record} of data/wto/notices.jsonl, {} before the first refresh."""
    path = folder(data) / NOTICES
    if not path.exists():
        return {}
    return {r["symbol"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def _write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def search_pages(fetch=http.get_text, log=print):
    """The WTO's search pages of G/SG/N/12 notices, one per member of wto.SEARCHED; a page that cannot be read is
    reported and left out (the stored list of symbols still holds)."""
    pages = []
    for member in wto.SEARCHED:
        try:
            pages.append(fetch(wto.SEARCH % member, pause=1.0))
        except http.FetchError as exc:
            log("  search for %s not read: %s" % (member.upper(), exc))
    return pages


def notices(data, retrieved, fetch_text=wto.fetch_text, pages=None, log=print):
    """Read the notices and write the three files; return (records, symbols not read)."""
    known = stored(data)
    wanted = list(wto.SYMBOLS) + wto.new_symbols(pages or [])
    records, missing = [], []
    for symbol in wanted:
        try:
            records.append(wto.read(symbol, fetch_text(symbol), retrieved))
        except (http.FetchError, ValueError) as exc:
            missing.append(symbol)
            log("  %s not read (%s); stored copy kept" % (symbol, exc))
            if symbol in known:
                records.append(known[symbol])
    if not any(r.get("against_us") for r in records):
        raise http.FetchError("no notice against the United States was read; the stored files are kept")
    out = folder(data)
    out.mkdir(parents=True, exist_ok=True)
    (out / NOTICES).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records),
                               encoding="utf-8")
    _write_csv(out / NOTICES_CSV, wto.notices_csv(records), wto.NOTICE_FIELDS)
    _write_csv(out / LINES, wto.lines_csv(records), LINE_FIELDS)
    for r in records:
        if r.get("against_us"):
            log("  %s %s (%s): %s, %d product lines" % (r["symbol"], r["member"], r["circulated"], r["status"],
                                                         len(r["lines"])))
    return records, missing


def listed_places(records):
    """The places taxed by a notice against the US that lists products, in the order of wto.MEMBERS."""
    places = []
    for r in records:
        if r.get("against_us") and r.get("lines"):
            places += [p for p in r["places"] if p not in places]
    return places


def exports(data, records, year=EXPORT_YEAR, cache=None, pause=trade_refresh.PAUSE, log=print,
            fetch=comtrade.fetch_records):
    """US exports by 6-digit code to every place of `listed_places`, written to data/wto/us_exports_hs6.csv; the
    rows. Codes are those of the stored schedule (trade_refresh.codes_asked), the same set US imports are asked by."""
    data = Path(data)
    codes = trade_refresh.codes_asked(data)
    partners = dict(trade_refresh.partners(data))
    rows = []
    for iso3 in listed_places(records):
        if not partners.get(iso3):
            raise http.FetchError("%s has no Comtrade partner code in data/comtrade/partner_codes.csv" % iso3)
        found = fetch(iso3, year, codes, pause=pause, log=log, cache=cache, partner=partners[iso3], flow="X")
        rows += [{"partner": iso3, "year": year, "hs6": hs6, "value_usd": round(r["value_usd"])}
                 for hs6, r in sorted(found.items()) if r["value_usd"] > 0]
        log("  %s: US exports under %d codes in %d" % (iso3, sum(1 for r in found.values() if r["value_usd"] > 0),
                                                       year))
    _write_csv(folder(data) / EXPORTS, rows, EXPORT_FIELDS)
    return rows


def cn_lines(data, year=EXPORT_YEAR, members=wto.EU, fetch=eurostat.fetch, log=print):
    """Each member's imports from the US in `year` by 8-digit CN line, written to data/eurostat/imports_from_us_cn8.csv
    once every member has been read (a member that cannot be read stops the step and the stored file is kept);
    (rows, {member: confidential euros})."""
    rows, confidential = [], {}
    for iso3 in members:
        lines, hidden = fetch(iso3, year)
        rows += lines
        confidential[iso3] = round(hidden)
        log("  %s: %d CN lines, EUR %.0f, EUR %.0f confidential" % (iso3, len(lines),
                                                                     sum(r["value_eur"] for r in lines), hidden))
    out = Path(data).joinpath(*CN_FOLDER)
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / CN_LINES, rows, eurostat.FIELDS)
    return rows, confidential


def sb_lines(data, archive, year=EXPORT_YEAR, destinations=census_exports.DESTINATIONS, log=print):
    """US exports to each destination in `year` by 8-digit Schedule B line and by 6-digit code, read from the December
    export file `archive` (its year to date) and written to data/census/exports_sb8.csv and exports_hs6.csv once every
    destination has lines (else ValueError, and the stored files are kept); (lines, codes, {kind: dollars})."""
    detail = census_exports.detail(
        census_exports.zipped_lines(archive, census_exports.DETAIL, set(destinations.values())), destinations, year)
    lines, codes = census_exports.by_line(detail, year), census_exports.by_code(detail, year)
    missing = sorted(set(destinations) - {r["partner"] for r in lines})
    if missing:
        raise ValueError("no Schedule B line of US exports to %s in %d" % (", ".join(missing), year))
    kinds = {}
    for r in detail:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + r["value_usd"]
    for iso3 in destinations:
        log("  %s: %d Schedule B lines, $%d" % (iso3, sum(r["partner"] == iso3 for r in lines),
                                                sum(r["value_usd"] for r in codes if r["partner"] == iso3)))
    out = Path(data) / "census"
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / census_exports.EXPORTS_SB8, lines, census_exports.LINE_FIELDS)
    _write_csv(out / census_exports.EXPORTS_HS6, codes, census_exports.CODE_FIELDS)
    return lines, codes, kinds
