"""Ad valorem equivalents of bound duties set per 100 kg (Switzerland's Schedule), so they can be averaged.

Most of Switzerland's bound duties are francs per 100 kg gross ("8.00 Fr./100 kg brut"), not a percentage, so they
cannot be averaged with the others, and 36% of what Switzerland buys from the US sat on such lines. A line's ad
valorem equivalent (AVE) is its duty over what 100 kg of the goods cost, with the WTO's formula (TN/MA/20, 16 January
2007, paragraph 6, "AVE = (SP / (UV x XR)) x 100"):

    unit value     = US exports to Switzerland under the code (UN Comtrade, flow X, FOB dollars) / their net weight
                     (kg), x 100: dollars per 100 kg
    exchange rate  = francs per dollar, the IMF's annual period average of the export year (IMF.STA:ER, XDC_USD,
                     PA_RT), as TN/MA/20 paragraph 19 asks
    AVE (percent)  = 100 x francs per 100 kg / (dollars per 100 kg x francs per dollar)

So a line bound at 100.00 Fr./100 kg brut, on goods the US sold at $2,000 per 100 kg, at 0.8 francs a dollar, is
100 / (2,000 x 0.8) = 6.25%.

Which weight (the `basis` of each line), in the order of the WTO's guidelines:

    reported    the code's own net weight as Comtrade reports it, not estimated, on at least US$7,500 of trade
                (TN/MA/20 paragraph 12(b) sets aside lines below that, and 12(a) and (c) those whose data are
                missing or unreliable)
    heading     otherwise the unit value of the code's 4-digit heading, over the codes of the heading whose weight
                is reported on at least US$7,500: TN/MA/20 paragraph 13(b), "use the IDB import unit value of a higher
                level related tariff line (e.g. if the HS 8 digit tariff line trade is missing, then use the HS 6
                digit import unit values)"
    estimated   otherwise the code's own weight as Comtrade estimates it (or reported on less than US$7,500): not one
                of the WTO's steps, the last one taken here, kept apart like `heading`
    (none)      no weight at all: no AVE, with the reason

The three are kept apart: every figure that averages them says how much of the trade rests on each, and the reported
ones are also averaged alone (the mart bound_rates_by_group).

Limits, said wherever the figures are shown: the duty is per 100 kg gross ("brut"), Comtrade's weight is net, so the
unit value per gross kg is lower than per net kg and the AVE here is a little too low for goods sold in heavy
packaging; the unit value is FOB, where TN/MA/20 paragraph 18 asks for CIF, which makes the AVE a little too high;
and it is the unit value of what the US sells, not of what Switzerland buys from everyone.

Where a code is placed on the Schedule's lines: the Schedule (HS2007) prints the code, or one code it prints ends on
it through the WCO's correlation tables (the walk of tariffatlas/sql/bound_chain_walk.sql). A code several printed
codes merged into has no single line and gets no AVE (reason 'merged codes'), as it has no single bound either.

The same lines and AVEs come from the PySpark job tariffatlas/spark/bound_unit_aves.py (data/wto/bound_unit_aves.csv)
and the dbt model int_bound_unit_aves, which a dbt test holds to the Spark file within a cent; this module is the plain
Python of the three, and tests hold it to the Spark file.
"""
import csv
import re
from pathlib import Path

WEIGHTS = "us_exports_bound_weights.csv"
WEIGHT_FIELDS = ["partner", "year", "hs6", "value_usd", "net_wgt_kg", "net_wgt_estimated"]
RATES = "bound_exchange_rates.csv"
RATE_FIELDS = ["place", "currency", "year", "national_per_usd", "source"]
OUTPUT = "bound_unit_aves.csv"
FIELDS = ["place", "schedule", "hs6", "line", "matched", "bound_text", "duty_per_100kg", "currency", "year",
          "national_per_usd", "value_usd", "net_wgt_kg", "net_wgt_estimated", "basis", "unit_value_per_100kg", "ave",
          "reason"]
# The Schedules whose duties per 100 kg are converted: the place, the currency the duty is in and how it is printed.
UNIT_SCHEDULES = {"CHE": {"place": "CHE", "currency": "CHF", "text": r"^([0-9]+(?:\.[0-9]+)?) Fr\./100 kg brut$"}}
# TN/MA/20 paragraph 12(b): lines with less trade than this are set aside (there over three years; here one year).
THRESHOLD_USD = 7500.0
BASES = ("reported", "heading", "estimated")
REASONS = {"no weight": "Comtrade gives no weight for the code and its heading has no reported one",
           "no exchange rate": "the IMF gives no exchange rate for the year"}
EXCHANGE_SOURCE = "IMF, Exchange Rates (IMF.STA:ER), XDC_USD, PA_RT: national currency per US dollar, period average"


def duty_per_100kg(schedule, bound_text):
    """The duty of a line printed per 100 kg (francs for Switzerland's), or None for any other duty."""
    spec = UNIT_SCHEDULES.get(schedule)
    found = re.match(spec["text"], bound_text or "") if spec else None
    return float(found.group(1)) if found else None


def _csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _number(text):
    return float(text) if text not in ("", None) else None


def reported(weight):
    """Whether a code's weight is Comtrade's own report (not estimated), on at least THRESHOLD_USD of trade."""
    return (weight["net_wgt_kg"] or 0) > 0 and not weight["net_wgt_estimated"] and \
        weight["value_usd"] >= THRESHOLD_USD


def heading_values(weights):
    """{(place, 4-digit heading): (dollars, kg)} over the codes with a reported weight (`reported`)."""
    out = {}
    for w in weights:
        if reported(w):
            key = (w["partner"], w["hs6"][:4])
            value, kg = out.get(key, (0.0, 0.0))
            out[key] = (value + w["value_usd"], kg + w["net_wgt_kg"])
    return out


def unit_value(weight, headings):
    """(basis, dollars per 100 kg) of one code, in the order of the module's docstring; (None, None) without one."""
    if reported(weight):
        return "reported", 100 * weight["value_usd"] / weight["net_wgt_kg"]
    heading = headings.get((weight["partner"], weight["hs6"][:4]))
    if heading:
        return "heading", 100 * heading[0] / heading[1]
    if (weight["net_wgt_kg"] or 0) > 0:
        return "estimated", 100 * weight["value_usd"] / weight["net_wgt_kg"]
    return None, None


def ave(duty, unit_value_per_100kg, national_per_usd):
    """TN/MA/20's formula, in percent: duty per 100 kg in national currency over the dollars of 100 kg at the rate."""
    return 100 * duty / (unit_value_per_100kg * national_per_usd)


def read_weights(data):
    """[{partner, year, hs6, value_usd, net_wgt_kg, net_wgt_estimated}] of data/wto/us_exports_bound_weights.csv."""
    path = Path(data) / "wto" / WEIGHTS
    if not path.exists():
        return []
    return [dict(r, year=int(r["year"]), value_usd=float(r["value_usd"]), net_wgt_kg=_number(r["net_wgt_kg"]),
                 net_wgt_estimated=r["net_wgt_estimated"] == "true") for r in _csv(path)]


def read_rates(data):
    """{(place, year): (currency, national currency per dollar)} of data/wto/bound_exchange_rates.csv."""
    path = Path(data) / "wto" / RATES
    if not path.exists():
        return {}
    return {(r["place"], int(r["year"])): (r["currency"], float(r["national_per_usd"])) for r in _csv(path)}


def placed_lines(data, chain):
    """{(place, hs6): (matched, [(line, bound_text)])} for the codes of the weights file: the lines of the Schedule
    the code falls on ('direct', or 'correlation' from one printed code), or ('merged codes', []) from several.
    `chain(edition, hs6)` gives the HS2022 codes an older code ends on (bound_conversion.BoundConversion.chain)."""
    wto = Path(data) / "wto"
    places = {r["place"]: r["schedule"] for r in _csv(wto / "bound_places.csv") if r["schedule"] in UNIT_SCHEDULES}
    editions = {r["schedule"]: r["hs_edition"] for r in _csv(wto / "bound_editions.csv")}
    printed = {}
    for r in _csv(wto / "bound_lines.csv"):
        if r["schedule"] in places.values():
            lines = printed.setdefault((r["schedule"], r["hs6"]), [])
            if r["line"] not in [line for line, _ in lines]:
                lines.append((r["line"], r["bound_text"]))
    ends = {}
    for (schedule, old), _ in printed.items():
        for hs2022, _path in chain(editions[schedule], old):
            ends.setdefault((schedule, hs2022), []).append(old)
    out = {}
    for w in read_weights(data):
        schedule = places.get(w["partner"])
        if schedule is None or w["value_usd"] <= 0:
            continue
        if (schedule, w["hs6"]) in printed:
            out[(w["partner"], w["hs6"])] = ("direct", printed[(schedule, w["hs6"])])
            continue
        old = ends.get((schedule, w["hs6"]), [])
        if len(old) == 1:
            out[(w["partner"], w["hs6"])] = ("correlation", printed[(schedule, old[0])])
        elif len(old) > 1:
            out[(w["partner"], w["hs6"])] = ("merged codes", [])
    return out


def unit_aves(data, chain):
    """[row of FIELDS] for every line bound per 100 kg that US exports fall on, sorted by place, code and line, with
    its AVE or the reason it has none. A code several printed codes merged into has no line of its own and no row: the
    mart counts its dollars with the duties per unit left unconverted."""
    weights = read_weights(data)
    rates = read_rates(data)
    headings = heading_values(weights)
    by_code = {(w["partner"], w["hs6"]): w for w in weights}
    out = []
    for (place, hs6), (matched, lines) in sorted(placed_lines(data, chain).items()):
        w = by_code[(place, hs6)]
        currency, rate = rates.get((place, w["year"]), (UNIT_SCHEDULES[place]["currency"], None))
        common = {"place": place, "schedule": place, "hs6": hs6, "currency": currency, "year": w["year"],
                  "national_per_usd": rate, "value_usd": w["value_usd"], "net_wgt_kg": w["net_wgt_kg"],
                  "net_wgt_estimated": w["net_wgt_estimated"]}
        if matched == "merged codes":
            continue
        for line, text in lines:
            duty = duty_per_100kg(place, text)
            if duty is None:
                continue
            basis, value = unit_value(w, headings)
            row = dict(common, line=line, matched=matched, bound_text=text, duty_per_100kg=duty, basis=basis or "",
                       unit_value_per_100kg=value, ave=None, reason="")
            if basis is None:
                row["reason"] = "no weight"
            elif rate is None:
                row["reason"] = "no exchange rate"
            else:
                row["ave"] = ave(duty, value, rate)
            out.append(row)
    return out


def write(rows, path):
    """The rows in FIELDS order: dollars to the cent, kg to 3 places, the unit value to 4, the AVE to 6 and the rate to 10."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(FIELDS)
        for r in rows:
            out.writerow([format_field(f, r[f]) for f in FIELDS])


def format_field(field, value):
    if value is None:
        return ""
    if field in ("value_usd", "duty_per_100kg"):
        return "%.2f" % value
    if field == "net_wgt_kg":
        return "%.3f" % value
    if field == "unit_value_per_100kg":
        return "%.4f" % value
    if field == "ave":
        return "%.6f" % value
    if field == "national_per_usd":
        return "%.10f" % value
    if field == "net_wgt_estimated":
        return "true" if value else "false"
    return value


def read_output(path):
    """The rows of a bound_unit_aves.csv, numbers as floats (None where blank)."""
    numbers = ("duty_per_100kg", "national_per_usd", "value_usd", "net_wgt_kg", "unit_value_per_100kg", "ave")
    return [dict(r, year=int(r["year"]), **{f: _number(r[f]) for f in numbers}) for r in _csv(path)]


# -- The refresh steps (scripts/refresh.py bound_unit_aves, the Airflow task bound_unit_aves) ------------------------

def unit_places(data):
    """The places whose Schedule has a line bound per 100 kg, from data/wto/bound_lines.csv and bound_places.csv."""
    wto = Path(data) / "wto"
    schedules = {r["schedule"] for r in _csv(wto / "bound_lines.csv")
                 if r["schedule"] in UNIT_SCHEDULES and duty_per_100kg(r["schedule"], r["bound_text"]) is not None}
    return sorted(r["place"] for r in _csv(wto / "bound_places.csv") if r["schedule"] in schedules)


def fetch_weights(data, codes, partners, year, fetch, cache=None, pause=5.0, log=print):
    """US exports by code to the places of `unit_places`, with their net weights and Comtrade's estimate flag
    (sources/comtrade.fetch_records, flow X; the same calls bound_refresh.exports makes, so a cached refresh asks
    for nothing new), written to data/wto/us_exports_bound_weights.csv; the rows."""
    rows = []
    for place in unit_places(data):
        if not partners.get(place):
            raise ValueError("%s has no Comtrade partner code in data/comtrade/partner_codes.csv" % place)
        found = fetch(place, year, codes, pause=pause, log=log, cache=cache, partner=partners[place], flow="X")
        rows += [{"partner": place, "year": year, "hs6": hs6, "value_usd": round(r["value_usd"]),
                  "net_wgt_kg": "" if r["net_wgt_kg"] is None else "%.3f" % r["net_wgt_kg"],
                  "net_wgt_estimated": "true" if r.get("net_wgt_estimated") else "false"}
                 for hs6, r in sorted(found.items()) if r["value_usd"] > 0]
    _write(Path(data) / "wto" / WEIGHTS, rows, WEIGHT_FIELDS)
    return rows


def fetch_rates(data, year, fetch, log=print):
    """The IMF's period-average rate of each place's currency per dollar in `year` (sources/imf.
    fetch_exchange_rates), written to data/wto/bound_exchange_rates.csv; the rows. ValueError when one is missing."""
    places = unit_places(data)
    found = fetch(places, year) if places else {}
    rows = []
    for place in places:
        if (place, year) not in found:
            raise ValueError("the IMF gives no %d exchange rate for %s" % (year, place))
        rows.append({"place": place, "currency": UNIT_SCHEDULES[place]["currency"], "year": year,
                     "national_per_usd": repr(found[(place, year)]), "source": EXCHANGE_SOURCE})
        log("  %s %d: %s %s per US dollar" % (place, year, found[(place, year)], UNIT_SCHEDULES[place]["currency"]))
    _write(Path(data) / "wto" / RATES, rows, RATE_FIELDS)
    return rows


def _write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def summary(rows):
    """{basis: lines} of the rows, with the lines that have no AVE by reason."""
    out = {}
    for r in rows:
        key = r["basis"] if r["ave"] is not None else "none: " + r["reason"]
        out[key] = out.get(key, 0) + 1
    return out
