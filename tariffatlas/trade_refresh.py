"""US imports by 6-digit code for every partner, one partner at a time.

The Comtrade preview throttles hard: after a few dozen calls it answers HTTP 429, then 403 for some minutes.
A refresh of every partner therefore cannot be one loop that stops at the first refusal. It is split into
steps that know nothing of any scheduler:

    fetch_partner   one partner: its CSV under data/comtrade/partners/, or a note saying why not
    merge           every partner CSV into data/comtrade/us_imports_hs6.csv, the others into gaps.csv
    record_manifest the manifest entry: partners asked, partners got, gaps with their reasons
    fetch_chapter99 each partner's total in Comtrade's chapter 99 (goods not specified), one call each
    fetch_totals    every partner's total over all goods at CIF and at FOB (customs value), one call for all
    coverage_report each partner's codes against its IMF total, and how much of the gap chapter 99 explains

airflow/dags/refresh_trade.py runs fetch_partner as one Airflow task per partner, so a refused partner is
retried on its own with a growing wait while the others go on. scripts/refresh.py runs the same steps in
order without Airflow, with the same retries (`with_retries`). Each Comtrade answer is kept in the per-call
cache (.cache/comtrade), so a retry or a rerun only asks for the batches it does not have yet.
"""
import csv
import datetime
import json
import os
import re
import time
from pathlib import Path

from .sources import comtrade, http

YEAR = 2023
# Retry policy of one partner, the same with and without Airflow: 6 retries after the first try, waiting
# 2, 4, 8, 16, 30 and 30 minutes. The preview's 403 lasts some minutes, so shorter waits only add refusals.
RETRIES = 6
RETRY_DELAY = 120
MAX_RETRY_DELAY = 1800
PAUSE = 5.0
# The pause between calls, the retry policy and the answer cache can be set from the environment (the Docker
# image of docs/HOW_IT_WORKS.md does): name -> (setting, how to read it, default). Unset or empty keeps the default.
ENVIRONMENT = {"TRADE_PAUSE": ("pause", float, PAUSE), "TRADE_RETRIES": ("retries", int, RETRIES),
               "TRADE_RETRY_DELAY": ("retry_delay", int, RETRY_DELAY),
               "TRADE_MAX_RETRY_DELAY": ("max_retry_delay", int, MAX_RETRY_DELAY)}
# The value in dollars, the net weight in kilograms and the quantity in the unit Comtrade's code names
# (comtrade.QUANTITY_UNITS); a weight or quantity Comtrade does not give is left blank.
FIELDS = ["partner", "year", "hs6", "value_usd", "net_wgt_kg", "qty", "qty_unit_code"]
GAP_FIELDS = ["partner", "partner_code", "reason"]
# The year whose IMF figures rank the partners: the latest full year stored in data/imf/us_imports.csv.
RANK_YEAR = 2025
# A partner's Comtrade codes are checked against its IMF total of the same year; a share further than this from
# 1 is flagged in coverage_report.csv.
TOLERANCE = 0.05
# The report's columns, at CIF first, as Comtrade counts, then at FOB, the customs value the IMF's US figure is.
# share_cif is the codes alone over the IMF total; chapter99_usd is what Comtrade puts in its chapter 99
# ("commodities not specified according to kind") for the partner, which no code of chapters 1 to 97 asks for;
# chapter99_share_of_gap is the part of the shortfall (IMF total minus the codes) that chapter 99 accounts for, at
# most all of it; share_with_chapter99_cif is the codes and chapter 99 together over the IMF total, flagged_cif is
# set on that and reason_cif is the largest bridge of the dbt mart comtrade_imf_reconciliation
# (data/comtrade/comtrade_imf_reconciliation.csv) for a partner flagged at CIF.
# fob_to_cif is the partner's FOB / CIF over all goods (the dbt model int_valuation_basis,
# data/comtrade/valuation_basis.csv), which chapter 99 is multiplied by (chapter99_fob_usd); comtrade_fob_usd is the
# codes at FOB, each code times its own FOB / CIF from Census's import charges (data/comtrade/freight_by_code.csv,
# the Spark job freight_by_code; the partner's ratio where Census has no line or the file is missing), and
# codes_fob_to_cif is comtrade_fob_usd / comtrade_usd; share_fob and share_with_chapter99_fob the same shares at FOB, and `flagged` is set on share_with_chapter99_fob:
# like for like, freight and insurance no longer decide it. reason, reason_usd and unexplained_usd are filled for a
# partner flagged at FOB: the mart's largest bridge once valuation is taken out (is_reason_fob), in dollars, and the
# dollars no stored figure explains.
REPORT_FIELDS = ["rank", "partner", "year", "codes", "comtrade_usd", "imf_usd", "share_cif", "chapter99_usd",
                 "chapter99_share_of_gap", "share_with_chapter99_cif", "flagged_cif", "reason_cif", "fob_to_cif",
                 "codes_fob_to_cif", "comtrade_fob_usd", "chapter99_fob_usd", "share_fob", "share_with_chapter99_fob", "flagged", "reason",
                 "reason_usd", "unexplained_usd", "note"]
RECONCILIATION = "comtrade_imf_reconciliation.csv"
VALUATION_BASIS = "valuation_basis.csv"
FREIGHT_BY_CODE = "freight_by_code.csv"
# What each bridge that can be a reason means, for the note.
REASONS = {
    "partner_attribution": "Comtrade's area for the partner takes in %s, which the IMF counts on its own",
    "revision_vintage": "Comtrade's copy of the US customs value differs from the IMF's, sent at another time",
    "valuation_basis": "Comtrade counts CIF, with freight and insurance to the US port; the IMF the customs value",
    "unexplained_remainder": "no stored figure explains it",
}
CHAPTER99_FIELDS = ["partner", "partner_code", "year", "chapter99_usd", "reason"]
# data/comtrade/totals.csv: each partner's total over all goods in `year`, at CIF (what primaryValue, and so every
# stored code, is) and at FOB (the customs value the US appraises duty on); WLD is the world.
TOTALS_FIELDS = ["partner", "partner_code", "year", "cif_usd", "fob_usd"]


class Refused(http.FetchError):
    """Comtrade refused for now (throttled or out of quota): worth trying again later."""


class Unusable(http.FetchError):
    """An answer that waiting will not change (a bad address, a reply that is not Comtrade's): no retry."""


def is_throttle(message):
    return any(sign in message for sign in ("429", "403", "quota"))


def plain_reason(message):
    """A gap's reason in a line a reader can take in: the Comtrade address (thousands of characters, since it lists
    every code of the batch) becomes the batch's first and last code, and a throttle is named as such. A partner whose
    last try was refused this way is one Comtrade turned away for as long as the run kept asking, not one without
    trade; any other message is kept as it is."""
    found = re.search(r"https?://\S*?cmdCode=([0-9,]+)\S*", message)
    if found:
        codes = found.group(1).split(",")
        batch = ("chapter %s" % codes[0] if codes == [comtrade.UNSPECIFIED] else
                 "the batch of %d codes %s to %s" % (len(codes), codes[0], codes[-1]))
        message = message.replace(found.group(0), "Comtrade's answer for " + batch)
    if is_throttle(message):
        message += "; the preview refused every retry of the run (it throttles calls from one machine)"
    return message


def settings(environ, root):
    """{pause, retries, retry_delay, max_retry_delay, cache} from TRADE_* variables in `environ`, with the
    defaults above and the cache in <root>/.cache/comtrade. A value that is not a number, or is negative,
    stops with a message naming the variable instead of starting a run of hours on a wrong setting."""
    out = {}
    for name, (key, kind, default) in ENVIRONMENT.items():
        text = (environ.get(name) or "").strip()
        try:
            value = kind(text) if text else default
        except ValueError:
            raise ValueError("%s must be a %s, not %r" % (name, "whole number" if kind is int else "number", text))
        if value < 0:
            raise ValueError("%s must not be negative, not %r" % (name, text))
        out[key] = value
    out["cache"] = Path(environ.get("TRADE_CACHE_DIR") or Path(root) / ".cache" / "comtrade")
    return out


def codes_asked(data):
    """Every 6-digit code of the stored chapters 1 to 97."""
    codes = set()
    with (data / "hts" / "chapters.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            number = json.loads(line)["htsno"].replace(".", "")
            if len(number) >= 6:
                codes.add(number[:6])
    return codes


def partners(data):
    """[(iso3, Comtrade code or None)] of every partner in data/comtrade/partner_codes.csv, in file order."""
    return [(r["iso3"], int(r["partner_code"]) if r["partner_code"] else None)
            for r in _read(data / "comtrade" / "partner_codes.csv")]


def recorded(data, year):
    """{iso3: US imports in dollars in `year`} as the IMF publishes them (data/imf/us_imports.csv), without the
    world total."""
    path = data / "imf" / "us_imports.csv"
    if not path.exists():
        return {}
    return {r["partner"]: float(r["imports_usd"]) for r in _read(path)
            if int(r["year"]) == year and r["partner"] != "WLD" and r["imports_usd"]}


def ranked(asked, imports):
    """`asked` ([(iso3, code)]) largest US imports first; partners without an IMF figure last, by ISO code."""
    return sorted(asked, key=lambda p: (p[0] not in imports, -imports.get(p[0], 0.0), p[0]))


def choose(asked, imports, environ):
    """The partners a run fetches, in import order, from TRADE_PARTNERS and TRADE_TOP_N in `environ`.

    Both unset or empty: every partner (the DAG's behaviour before either existed). TRADE_TOP_N=40: the 40
    largest by `imports`. TRADE_PARTNERS=GBR,FRA: those. Both: the top N and the named ones together. A code
    that is not a partner, or a TRADE_TOP_N that is not a positive whole number, stops with a message instead of
    starting a run of hours on a typo."""
    order = ranked(asked, imports)
    named = {p.strip().upper() for p in (environ.get("TRADE_PARTNERS") or "").split(",") if p.strip()}
    unknown = sorted(named - {iso3 for iso3, _ in asked})
    if unknown:
        raise ValueError("TRADE_PARTNERS names %s, not in data/comtrade/partner_codes.csv" % ", ".join(unknown))
    text = (environ.get("TRADE_TOP_N") or "").strip()
    try:
        top = int(text) if text else None
    except ValueError:
        top = 0
    if top is not None and top < 1:
        raise ValueError("TRADE_TOP_N must be a whole number above 0, not %r" % text)
    if not named and top is None:
        return order
    first = {iso3 for iso3, _ in order[:top]} if top else set()
    return [p for p in order if p[0] in first | named]


def chapter99_path(data):
    return data / "comtrade" / "chapter99.csv"


def fetch_chapter99(data, asked, year=YEAR, cache=None, pause=PAUSE, log=print):
    """Ask Comtrade for each partner's chapter 99 total, one call a partner, and write data/comtrade/chapter99.csv;
    return its rows. `asked` is [(iso3, code)], in the order to ask (largest first).

    A refusal stops the loop at once: the file is written with the partners got so far, the refused one with the
    refusal as its reason and the rest "not fetched yet", and Refused is raised so that the caller (Airflow or
    with_retries) tries again later. The answers already got are in `cache`, so the next try asks only from the
    refused partner on. A partner without a code, or an answer that waiting will not change, gets its reason and
    the loop goes on."""
    out, refused = [], None
    for iso3, code in asked:
        row = {"partner": iso3, "partner_code": code or "", "year": year, "chapter99_usd": "", "reason": ""}
        out.append(row)
        if refused is not None:
            row["reason"] = "not fetched yet"
            continue
        if code is None:
            row["reason"] = "Comtrade's reference list has no current partner code for %s" % iso3
            continue
        try:
            row["chapter99_usd"] = "%.0f" % comtrade.fetch_unspecified(code, year, pause=pause, log=log, cache=cache)
        except http.FetchError as exc:
            row["reason"] = str(exc)
            if is_throttle(str(exc)):
                refused = Refused(str(exc))
    _write(chapter99_path(data), out, CHAPTER99_FIELDS)
    if refused is not None:
        raise refused
    return out


def totals_path(data):
    return data / "comtrade" / "totals.csv"


def fetch_totals(data, year=YEAR, cache=None, pause=PAUSE, log=print):
    """Ask Comtrade once for every partner's total over all goods in `year` (cmdCode=TOTAL), at CIF and at FOB,
    and write data/comtrade/totals.csv; return its rows. Partners are named by data/comtrade/partner_codes.csv, and
    Comtrade's areas that no partner there has (\"other Asia, nes\" is Taiwan's and is named) are left out; code 0
    is stored as WLD. A refusal raises Refused and leaves the stored file alone."""
    names = {int(code): iso3 for iso3, code in partners(data) if code is not None}
    names[0] = "WLD"
    try:
        found = comtrade.fetch_totals(year, pause=pause, log=log, cache=cache)
    except http.FetchError as exc:
        raise (Refused if is_throttle(str(exc)) else Unusable)(str(exc)) from exc
    rows = sorted(({"partner": names[code], "partner_code": code, "year": year, "cif_usd": "%.0f" % v["cif_usd"],
                    "fob_usd": "%.0f" % v["fob_usd"]} for code, v in found.items() if code in names),
                  key=lambda r: r["partner"])
    _write(totals_path(data), rows, TOTALS_FIELDS)
    return rows


def chapter99(data, year=YEAR):
    """{iso3: chapter 99 dollars} of chapter99.csv for `year`, the partners with an answer only."""
    path = chapter99_path(data)
    return {r["partner"]: float(r["chapter99_usd"]) for r in (_read(path) if path.exists() else [])
            if int(r["year"]) == year and r["chapter99_usd"] != ""}


def gap_explained(codes_usd, imf_usd, chapter99_usd, tolerance=TOLERANCE):
    """(chapter 99's share of the gap or None, codes and chapter 99 over the IMF total, flagged) for one partner.

    The gap is the IMF total minus the codes. Chapter 99 accounts for min(chapter 99, gap) / gap of it; where the
    codes already reach the IMF total there is no gap to explain (None). The flag is on what is left once chapter
    99 is added: (codes + chapter 99) / IMF total further than `tolerance` from 1."""
    gap = imf_usd - codes_usd
    part = min(chapter99_usd, gap) / gap if gap > 0 else None
    whole = (codes_usd + chapter99_usd) / imf_usd
    return part, whole, abs(whole - 1) > tolerance


def reasons(data, year=YEAR):
    """{partner: {"bridge", "label", "usd", "unexplained_usd", "places", "fob": {"bridge", "label", "usd"}}} from
    comtrade_imf_reconciliation.csv: each partner's reason at CIF (the bridge the mart marks is_reason), its reason
    at FOB (is_reason_fob, one of bridges 1, 2 and 7) and its unexplained remainder; {} without the file."""
    path = data / "comtrade" / RECONCILIATION
    out = {}
    for r in (_read(path) if path.exists() else []):
        if int(r["year"]) != year:
            continue
        entry = out.setdefault(r["partner"], {})
        if r["bridge"] == "unexplained_remainder":
            entry["unexplained_usd"] = int(r["usd"])
        if r["bridge"] == "partner_attribution":
            entry["places"] = r["note"]
        if r["is_reason"] == "true":
            entry.update(bridge=r["bridge"], label=r["label"], usd=int(r["usd"]))
        if r.get("is_reason_fob") == "true":
            entry["fob"] = {"bridge": r["bridge"], "label": r["label"], "usd": int(r["usd"])}
    for entry in out.values():
        if "fob" in entry:
            entry["fob"].update(unexplained_usd=entry.get("unexplained_usd", 0), places=entry.get("places"))
    return out


def valuation_basis(data, year=YEAR):
    """{partner: {"fob_to_cif", "freight_usd"}} from data/comtrade/valuation_basis.csv, the dbt model
    int_valuation_basis: FOB / CIF over all goods and the dollars of freight and insurance between them; {} without
    the file."""
    path = data / "comtrade" / VALUATION_BASIS
    return {r["partner"]: {"fob_to_cif": float(r["fob_to_cif"]), "freight_usd": int(r["freight_usd"])}
            for r in (_read(path) if path.exists() else []) if int(r["year"]) == year}


def codes_at_fob(data, year=YEAR):
    """{partner: (Comtrade value of the codes with a ratio, the same codes at FOB)} from
    data/comtrade/freight_by_code.csv: each code times its own FOB / CIF; {} without the file."""
    path = data / "comtrade" / FREIGHT_BY_CODE
    out = {}
    for r in (_read(path) if path.exists() else []):
        if int(r["year"]) == year and r["fob_to_cif"] != "":
            cif, fob = out.get(r["partner"], (0.0, 0.0))
            out[r["partner"]] = (cif + float(r["value_usd"]), fob + float(r["value_fob_usd"]))
    return out


def dollars(amount):
    return "%s$%s" % ("-" if amount < 0 else "", "{:,}".format(abs(amount)))


def reason_note(reason):
    """The part of a flagged partner's note that says why: the largest bridge in dollars and what it means, then the
    unexplained remainder in dollars."""
    meaning = REASONS[reason["bridge"]]
    if "%s" in meaning:
        meaning = meaning % (reason.get("places") or "another place")
    return "%s, %s (%s); unexplained remainder %s" % (
        reason["label"].split(" (")[0].lower(), dollars(reason["usd"]), meaning, dollars(reason["unexplained_usd"]))


def explain(share, part, whole, flagged, tolerance=TOLERANCE, reason=None, basis=""):
    """The report's note for a partner with a chapter 99 figure: which of three cases it is.

    Below the IMF total after chapter 99 (flagged): part of the trade is unexplained, the case worth a new fetch.
    Above it (flagged): Comtrade records more than the IMF, so nothing is missing from the download; the two
    publications differ. Not flagged: chapter 99 closed the gap the codes left, or there was none to close.
    `reason` (an entry of `reasons`) names why a flagged partner differs, in dollars (reason_note); `basis` (" at
    FOB") says on which valuation the shares were taken."""
    if flagged:
        if whole < 1:
            head = "%.2f%% below the IMF total%s after chapter 99" % ((1 - whole) * 100, basis)
            return "%s: %s" % (head, reason_note(reason) if reason else "part of the trade is unexplained")
        head = "%.2f%% above the IMF total%s with chapter 99" % ((whole - 1) * 100, basis)
        return "%s: %s" % (head, reason_note(reason) if reason else
                           "nothing is missing; no reconciliation is stored to say why Comtrade counts more")
    if part is None:
        return "the codes already reach the IMF total"
    if abs(share - 1) <= tolerance:
        return ""
    if part < 1:
        return "chapter 99 explains %.1f%% of the gap; the %.2f%% left is within %d%%" % (
            part * 100, (1 - whole) * 100, round(tolerance * 100))
    return "chapter 99 closes the gap the codes leave"


def freight_note(whole_cif, whole_fob, freight_usd):
    """The note of a partner flagged at CIF but not at FOB: freight and insurance made the difference."""
    side = "above" if whole_cif > 1 else "below"
    return ("flagged at CIF only: %.2f%% %s the IMF total with chapter 99 at CIF, %.2f%% %s at FOB; Comtrade's CIF "
            "total is %s above its FOB total (freight and insurance to the US port, which the customs value leaves "
            "out)" % (abs(whole_cif - 1) * 100, side, abs(whole_fob - 1) * 100, "above" if whole_fob > 1 else "below",
                      dollars(freight_usd)))


def coverage_report(data, year=YEAR, rank_year=RANK_YEAR, tolerance=TOLERANCE):
    """Write data/comtrade/coverage_report.csv and return its rows: for each partner in us_imports_hs6.csv, the
    dollars its Comtrade codes add up to over the IMF's figure for US imports from it in the same year, at CIF and at
    FOB.

    The codes asked are the 6-digit codes of HTS chapters 1 to 97, so goods entered under chapter 98 (US goods
    returned, repairs) are not among them; Comtrade has them in its chapter 99, read from chapter99.csv. The share
    of the gap chapter 99 explains is given (gap_explained). Comtrade's values are CIF and the IMF's US figure is the
    customs value (about FOB), so each code is also multiplied by its own FOB / CIF from Census's import charges
    (`codes_at_fob`, data/comtrade/freight_by_code.csv) and chapter 99 by the partner's FOB / CIF over all goods
    (`valuation_basis`, the dbt model int_valuation_basis), which also stands for any code freight_by_code.csv
    gives no ratio (all of them when the file is missing): a partner is flagged (`flagged`) when the codes and
    chapter 99 at FOB are further than `tolerance` from the IMF total, and flagged_cif keeps the flag at CIF beside
    it. Without a chapter 99 figure the flags are on the codes alone, with a note saying so; without a stored ratio,
    `flagged` is the flag at CIF, with a note saying so. A flagged partner's reason is the largest bridge of the dbt
    mart comtrade_imf_reconciliation (`reasons`): at CIF among partner attribution, revision vintage, valuation
    basis and the unexplained remainder, at FOB among the same less valuation basis, with its dollars and the
    unexplained remainder. Rows are in the order of the partners' imports in `rank_year`, and `rank` is the
    partner's place among every IMF partner that year (blank without a figure)."""
    trade, codes = {}, {}
    path = data / "comtrade" / "us_imports_hs6.csv"
    for r in (_read(path) if path.exists() else []):
        if int(r["year"]) == year:
            trade[r["partner"]] = trade.get(r["partner"], 0.0) + float(r["value_usd"])
            codes[r["partner"]] = codes.get(r["partner"], 0) + 1
    imf, ranking, unspecified = recorded(data, year), recorded(data, rank_year), chapter99(data, year)
    why, basis, by_code = reasons(data, year), valuation_basis(data, year), codes_at_fob(data, year)
    order = [iso3 for iso3, _ in ranked([(p, None) for p in trade], ranking)]
    place = {iso3: n + 1 for n, (iso3, _) in enumerate(ranked([(p, None) for p in ranking], ranking))}
    out = []
    for iso3 in order:
        total, extra, ratio = imf.get(iso3), unspecified.get(iso3), basis.get(iso3)
        share = trade[iso3] / total if total else None
        row = dict.fromkeys(REPORT_FIELDS, "")
        row.update({"rank": place.get(iso3, ""), "partner": iso3, "year": year, "codes": codes[iso3],
                    "comtrade_usd": "%.0f" % trade[iso3], "imf_usd": "%.0f" % total if total else "",
                    "share_cif": "%.4f" % share if share is not None else "",
                    "chapter99_usd": "%.0f" % extra if extra is not None else ""})
        if ratio is not None:
            covered, at_fob = by_code.get(iso3, (0.0, 0.0))
            codes_fob = at_fob + (trade[iso3] - covered) * ratio["fob_to_cif"]
            row.update(fob_to_cif="%.4f" % ratio["fob_to_cif"], codes_fob_to_cif="%.4f" % (codes_fob / trade[iso3]),
                       comtrade_fob_usd="%.0f" % codes_fob,
                       chapter99_fob_usd="%.0f" % (extra * ratio["fob_to_cif"]) if extra is not None else "")
        if share is None:
            row["note"] = "the IMF has no figure for %d" % year
            out.append(row)
            continue
        entry = why.get(iso3, {})
        if extra is None:
            part, whole_cif = None, share
            flagged_cif = abs(share - 1) > tolerance
            head = "no chapter 99 figure; flagged on the codes alone"
        else:
            part, whole_cif, flagged_cif = gap_explained(trade[iso3], total, extra, tolerance)
            row.update(chapter99_share_of_gap="%.4f" % part if part is not None else "",
                       share_with_chapter99_cif="%.4f" % whole_cif)
            head = ""
        row["flagged_cif"] = "yes" if flagged_cif else "no"
        if flagged_cif and "bridge" in entry:
            row["reason_cif"] = entry["bridge"]
        if ratio is None:
            reason = entry if flagged_cif and "bridge" in entry else None
            row["flagged"] = row["flagged_cif"]
            note = ("no valuation basis stored; flagged at CIF: " if extra is not None else "") + (
                explain(share, part, whole_cif, flagged_cif, tolerance, reason) if extra is not None else "")
        else:
            share_fob = codes_fob / total
            whole_fob = (codes_fob + (extra or 0) * ratio["fob_to_cif"]) / total
            flagged = abs(whole_fob - 1) > tolerance
            row.update(share_fob="%.4f" % share_fob, flagged="yes" if flagged else "no")
            if extra is not None:
                row["share_with_chapter99_fob"] = "%.4f" % whole_fob
            reason = entry.get("fob") if flagged else None
            if reason:
                row.update(reason=reason["bridge"], reason_usd=reason["usd"], unexplained_usd=reason["unexplained_usd"])
            if flagged:
                note = explain(share_fob, part, whole_fob, True, tolerance, reason, " at FOB")
            elif flagged_cif:
                note = freight_note(whole_cif, whole_fob, ratio["freight_usd"])
            else:
                note = explain(share, part, whole_cif, False, tolerance) if extra is not None else ""
        row["note"] = "; ".join(x for x in (head, note) if x)
        out.append(row)
    _write(data / "comtrade" / "coverage_report.csv", out, REPORT_FIELDS)
    return out


def partner_folder(data):
    return data / "comtrade" / "partners"


def _note(data, iso3):
    return partner_folder(data) / ("%s.failed.txt" % iso3)


def fetch_partner(iso3, code, data, year=YEAR, codes=None, cache=None, pause=PAUSE, log=print):
    """Fetch one partner's US imports by code and write partners/<iso3>.csv; return the number of rows.

    No waiting inside: a refusal raises Refused at once, so the caller (Airflow or with_retries) decides
    when to try again. Every answer already got stays in `cache`, so the next try starts where this one
    stopped. Each failure leaves partners/<iso3>.failed.txt with its reason for the merge step; a success
    removes it. The CSV is replaced only by a complete new answer.
    """
    codes = codes_asked(data) if codes is None else codes
    folder = partner_folder(data)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if code is None:
            raise http.FetchError("Comtrade's reference list has no current partner code for %s" % iso3)
        found = comtrade.fetch_records(iso3, year, codes, pause=pause, log=log, cache=cache, waits=(), partner=code)
    except http.FetchError as exc:
        message = str(exc)
        _note(data, iso3).write_text(message + "\n", encoding="utf-8")
        raise (Refused if is_throttle(message) else Unusable)(message) from exc
    rows = [{"partner": iso3, "year": year, "hs6": hs6, "value_usd": "%.0f" % r["value_usd"],
             "net_wgt_kg": _amount(r["net_wgt_kg"]), "qty": _amount(r["qty"]), "qty_unit_code": r["qty_unit_code"]}
            for hs6, r in sorted(found.items())]
    partial = folder / ("%s.csv.partial" % iso3)
    _write(partial, rows, FIELDS)
    os.replace(partial, folder / ("%s.csv" % iso3))
    if _note(data, iso3).exists():
        _note(data, iso3).unlink()
    return len(rows)


def merge(data, asked, year=YEAR):
    """Join the partner CSVs of `year` into us_imports_hs6.csv; list every partner asked without one in
    gaps.csv with its reason. Return (rows written, partners got, gaps). A failed partner never stops it."""
    folder, rows, got, gaps = partner_folder(data), [], [], []
    for iso3, code in sorted(asked, key=lambda p: p[0]):
        path, note = folder / ("%s.csv" % iso3), _note(data, iso3)
        own = _read(path) if path.exists() else None
        if own is None or any(int(r["year"]) != year for r in own):
            reason = (plain_reason(note.read_text(encoding="utf-8").strip()) if note.exists()
                      else "not fetched yet" if own is None else "the stored answer is for another year")
            gaps.append({"partner": iso3, "partner_code": code or "", "reason": reason})
            continue
        got.append(iso3)
        rows += own
    if not got:
        raise http.FetchError("no partner was fetched; the stored file is kept")
    _write(data / "comtrade" / "us_imports_hs6.csv", rows, FIELDS)
    _write(data / "comtrade" / "gaps.csv", gaps, GAP_FIELDS)
    return len(rows), got, gaps


def record_manifest(data, asked, got, gaps, rows, codes, year=YEAR, today=None):
    """Write the comtrade entry of data/manifest.json."""
    path = data / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    manifest["comtrade"] = {
        "source": "UN Comtrade, US imports by 6-digit HS code (public preview API)", "url": comtrade.PREVIEW,
        "page": comtrade.PAGE, "files": ["data/comtrade/us_imports_hs6.csv", "data/comtrade/gaps.csv"],
        "records": rows, "year": year, "codes_asked": codes, "partners_asked": len(asked),
        "partners": sorted(got), "gaps": len(gaps),
        "licence": "UN Comtrade terms of use; cite UN Comtrade",
        "retrieved": today or datetime.date.today().isoformat()}
    path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return manifest["comtrade"]


def waits(retries=RETRIES, delay=RETRY_DELAY, most=MAX_RETRY_DELAY):
    """Seconds waited before each retry: the delay doubles every time, up to `most`."""
    return [min(delay * 2 ** n, most) for n in range(retries)]


def with_retries(step, retries=RETRIES, delay=RETRY_DELAY, most=MAX_RETRY_DELAY, sleep=time.sleep, log=print):
    """Run step() until it succeeds, waiting between tries as Airflow would with exponential backoff.
    Only Refused is tried again; the last refusal is raised."""
    for wait in waits(retries, delay, most) + [None]:
        try:
            return step()
        except Refused as exc:
            if wait is None:
                raise
            log("  refused (%s); trying again in %d s" % (str(exc)[-60:], wait))
            sleep(wait)


def refresh(data, cache=None, year=YEAR, only=None, sleep=time.sleep, pause=PAUSE, log=print, retries=RETRIES,
            retry_delay=RETRY_DELAY, max_retry_delay=MAX_RETRY_DELAY):
    """Every step in order, without Airflow. Returns the manifest entry. `only` limits the partners fetched;
    every partner is merged, so the stored CSVs of the others are kept. A partner whose answers are all in
    `cache` costs no call, so a second run over the same cache asks only for the partners still missing."""
    asked = partners(data)
    codes = codes_asked(data)
    for iso3, code in [p for p in ranked(asked, recorded(data, RANK_YEAR)) if not only or p[0] in only]:
        try:
            with_retries(lambda: fetch_partner(iso3, code, data, year, codes, cache, pause, log),
                         retries, retry_delay, max_retry_delay, sleep=sleep, log=log)
        except http.FetchError as exc:
            log("  %s left out: %s" % (iso3, exc))
    rows, got, gaps = merge(data, asked, year)
    entry = record_manifest(data, asked, got, gaps, rows, len(codes), year)
    try:
        with_retries(lambda: fetch_chapter99(data, got_in_order(asked, got, data=data), year, cache, pause, log),
                     retries, retry_delay, max_retry_delay, sleep=sleep, log=log)
    except http.FetchError as exc:
        log("  chapter 99 incomplete: %s" % exc)
    coverage_report(data, year)
    return entry


def got_in_order(asked, got, imports=None, data=None):
    """The partners of `asked` ([(iso3, code)]) that are in `got`, largest US imports first (`imports`, or the
    IMF figures of RANK_YEAR in `data`)."""
    imports = imports if imports is not None else recorded(data, RANK_YEAR) if data is not None else {}
    return [p for p in ranked(asked, imports) if p[0] in set(got)]


def _amount(value):
    """A weight or quantity as written: at most three decimals, no trailing zeros, blank when unknown."""
    return "" if value is None else ("%.3f" % value).rstrip("0").rstrip(".")


def _read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
