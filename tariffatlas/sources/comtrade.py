"""UN Comtrade: US imports from one partner by 6-digit HS code, through the public preview API.

The preview needs no key and returns at most 500 records a call, so the codes are asked for in
batches. `primaryValue` is the value in dollars as Comtrade publishes it: for US imports the CIF value (the
`cifvalue` of the same row, freight and insurance to the US port included), not the customs value the US
appraises duty on (`fobvalue`): US imports of bottled water (220110) from Fiji in 2023 are 351,902 in
`primaryValue` and `cifvalue` and 242,854 in `fobvalue`. `partner_totals` keeps both for each partner's total.
Only the totals are kept: all customs procedures (C00), all modes of transport (0), no second
partner (0). With each code's value the answer gives its net weight in kilograms (`netWgt`, which Comtrade
sometimes estimates, saying so in `isNetWgtEstimated`) and a quantity (`qty`) in the unit its `qtyUnitCode` names
(QUANTITY_UNITS); both are kept, with the flag, because a rate per kilogram or per item needs them to become a
percentage (tariffatlas/spark/unit_values.py, and for bound rates per 100 kg tariffatlas/bound_unit_aves.py, which
keeps the lines whose weight is estimated apart).
"""
import hashlib
import json
import time

from . import http

PREVIEW = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
USA = 842
# Comtrade's numeric codes (ISO 3166 numeric) of the partners stored.
PARTNERS = {"CAN": 124, "MEX": 484, "CHN": 156}
BATCH = 450
LIMIT = 500
PAGE = "https://comtradeplus.un.org/TradeFlow"
REFERENCE = "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json"


# Places whose trade Comtrade records under another area than their own code. Taiwan has code 158 in the
# reference list, but trade with it is recorded as 490, "Other Asia, nes": US imports of laptops (847130) in
# 2023 are $2,092,159,370 from 490 and nothing from 158.
RECORDED_AS = {"TWN": 490}


def partner_codes(reference, registry):
    """[{iso3, partner_code, comtrade_name}] for every place of the registry but the US, from Comtrade's
    reference list of partner areas (REFERENCE). Groups and codes that ended are skipped. Where one ISO code
    has two current Comtrade codes (France 250 and 251, Switzerland 756 and 757, Norway 578 and 579), trade
    is recorded under the one that is not the ISO number, the one that takes in the attached territories
    (Monaco, Liechtenstein, Svalbard). A place with no current code is returned with an empty code."""
    current = {}
    for area in json.loads(reference)["results"]:
        if area.get("isGroup") or area.get("entryExpiredDate"):
            continue
        current.setdefault(area.get("PartnerCodeIsoAlpha3"), []).append(area)
    out, by_code = [], {a["PartnerCode"]: a for areas in current.values() for a in areas}
    for place in registry:
        if place["iso3"] == "USA":
            continue
        if place["iso3"] in RECORDED_AS:
            area = by_code[RECORDED_AS[place["iso3"]]]
            out.append({"iso3": place["iso3"], "partner_code": area["PartnerCode"],
                        "comtrade_name": area["PartnerDesc"].strip()})
            continue
        areas = current.get(place["iso3"], [])
        if len(areas) > 1:
            areas = [a for a in areas if "%03d" % a["PartnerCode"] != place["numeric"]] or areas
        area = areas[0] if len(areas) == 1 else None
        out.append({"iso3": place["iso3"], "partner_code": area["PartnerCode"] if area else "",
                    "comtrade_name": area["PartnerDesc"].strip() if area else ""})
    return out


# Comtrade's quantity units (reference/QuantityUnits.json), the ones US imports are reported in. The quantity of a
# code is in one unit; the net weight is always in kilograms.
QUANTITY_UNITS = {-1: "N/A", 2: "m²", 3: "1000 kWh", 4: "m", 5: "u", 6: "2u", 7: "l", 8: "kg", 9: "1000u",
                  10: "U (jeu/pack)", 11: "12u", 12: "m³", 13: "carat"}
UNITS_REFERENCE = "https://comtradeapi.un.org/files/v1/app/reference/QuantityUnits.json"


def url(partner, year, codes, flow="M"):
    """The preview's address for US imports (flow M) or exports (flow X) with one partner, the codes listed."""
    return "%s?reporterCode=%d&period=%d&partnerCode=%d&flowCode=%s&cmdCode=%s" % (
        PREVIEW, USA, year, partner, flow, ",".join(codes))


def _amount(value):
    """A quantity or weight as a float, None when Comtrade gives none."""
    return None if value is None else float(value)


def records(text):
    """[{hs6, value_usd, net_wgt_kg, net_wgt_estimated, qty, qty_unit_code}] of one answer, totals only; FetchError
    when the API refused. A missing weight or quantity is None; net_wgt_estimated is True where Comtrade marks the
    weight as its own estimate (isNetWgtEstimated); qty_unit_code is -1 when Comtrade has no unit for the code."""
    answer = json.loads(text)
    if "data" not in answer:
        raise http.FetchError("Comtrade answered without data: %s" % (answer.get("message") or answer))
    out = []
    for row in answer["data"]:
        if (row.get("customsCode") in ("C00", None) and row.get("motCode") in (0, None)
                and row.get("partner2Code") in (0, None) and len(str(row["cmdCode"])) == 6):
            unit = row.get("qtyUnitCode")
            out.append({"hs6": str(row["cmdCode"]), "value_usd": float(row["primaryValue"]),
                        "net_wgt_kg": _amount(row.get("netWgt")),
                        "net_wgt_estimated": bool(row.get("isNetWgtEstimated")), "qty": _amount(row.get("qty")),
                        "qty_unit_code": -1 if unit is None else int(unit)})
    return out


# Comtrade's chapter 99, "commodities not specified according to kind": HS has no chapter 99 of its own, and Comtrade
# puts there what a reporter declares outside chapters 1 to 97. The US reports there the goods of its own chapters
# 98 and 99 (US goods returned after repair or assembly abroad and other special entries). It is asked for as the
# two-digit code, which has no 6-digit codes under it in the preview.
UNSPECIFIED = "99"


def chapter_total(text):
    """Dollars of one answer for cmdCode=99, totals only (all procedures, all modes, no second partner); 0.0
    when Comtrade answers with no row, which is how it says there was no such trade. FetchError when refused."""
    answer = json.loads(text)
    if "data" not in answer:
        raise http.FetchError("Comtrade answered without data: %s" % (answer.get("message") or answer))
    return sum(float(row["primaryValue"]) for row in answer["data"]
               if str(row.get("cmdCode")) == UNSPECIFIED and row.get("customsCode") in ("C00", None)
               and row.get("motCode") in (0, None) and row.get("partner2Code") in (0, None))


# Each partner's total over all goods (cmdCode=TOTAL): one call for every partner at once, since the US has fewer
# partners (about 230) than the preview's 500 records. It is what reconciles the IMF's figure with the codes.
TOTAL = "TOTAL"


def totals_url(year):
    return "%s?reporterCode=%d&period=%d&flowCode=M&cmdCode=%s" % (PREVIEW, USA, year, TOTAL)


def partner_totals(text):
    """{Comtrade partner code: {"cif_usd", "fob_usd"}} of one answer for cmdCode=TOTAL, totals only (all
    procedures, all modes, no second partner); code 0 is the world. FetchError when the API refused."""
    answer = json.loads(text)
    if "data" not in answer:
        raise http.FetchError("Comtrade answered without data: %s" % (answer.get("message") or answer))
    out = {}
    for row in answer["data"]:
        if (str(row.get("cmdCode")) == TOTAL and row.get("customsCode") in ("C00", None)
                and row.get("motCode") in (0, None) and row.get("partner2Code") in (0, None)):
            out[int(row["partnerCode"])] = {"cif_usd": float(row["cifvalue"] or 0),
                                            "fob_usd": float(row["fobvalue"] or 0)}
    return out


def fetch_totals(year, pause=5.0, log=print, cache=None, waits=()):
    """partner_totals of US imports in `year`: one call, kept in `cache` like every other answer."""
    return partner_totals(_answer(totals_url(year), cache, pause, waits, log, check=partner_totals))


def parse(text):
    """[(hs6, value in dollars)] of one answer; FetchError when the API refused."""
    return [(r["hs6"], r["value_usd"]) for r in records(text)]


def _answer(address, cache, pause, waits, log, check=None):
    """Text of one answer, from the cache when an earlier run got it. The preview throttles hard (HTTP 429,
    then 403 for some minutes), so a refused call waits and tries again. `check` (default `parse`) reads the
    answer once before it is kept, so a refusal is never cached."""
    path = cache / (hashlib.sha1(address.encode()).hexdigest() + ".json") if cache else None
    if path is not None and path.exists():
        return path.read_text(encoding="utf-8")
    for wait in list(waits) + [None]:
        try:
            text = http.get_text(address, pause=pause, retries=0)
            (check or parse)(text)
            break
        except http.FetchError as exc:
            if wait is None or not any(code in str(exc) for code in ("429", "403", "quota")):
                raise
            log("  refused (%s); waiting %d s" % (str(exc)[-40:], wait))
            time.sleep(wait)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return text


def fetch_records(iso3, year, codes, pause=5.0, log=print, cache=None,
                  waits=(60, 120, 300, 600, 900, 900, 900), partner=None, flow="M"):
    """{hs6: record of `records`} of US imports from one partner (flow="X": US exports to it), asking for `codes` in
    batches. `partner` is its Comtrade code (default: PARTNERS). A batch that reaches the preview's 500-record limit
    is asked again in halves. For exports `value_usd` is the FOB value, as the US reports its exports."""
    found, partner = {}, partner or PARTNERS[iso3]
    pending = [sorted(codes)[i:i + BATCH] for i in range(0, len(codes), BATCH)]
    while pending:
        batch = pending.pop(0)
        rows = records(_answer(url(partner, year, batch, flow), cache, pause, waits, log))
        if len(rows) >= LIMIT:
            half = len(batch) // 2
            pending[:0] = [batch[:half], batch[half:]]
            continue
        found.update((r["hs6"], r) for r in rows)
        log("  %s %d: %s to %s, %d with trade" % (iso3, year, batch[0], batch[-1], len(rows)))
    return found


def fetch_unspecified(partner, year, pause=5.0, log=print, cache=None, waits=()):
    """Dollars of US imports from one partner (its Comtrade code) in chapter 99 in `year`: one call, kept in
    `cache` like every other answer."""
    return chapter_total(_answer(url(partner, year, [UNSPECIFIED]), cache, pause, waits, log, check=chapter_total))


def fetch(iso3, year, codes, pause=5.0, log=print, cache=None, waits=(60, 120, 300, 600, 900, 900, 900),
          partner=None):
    """{hs6: dollars} of US imports from one partner (see fetch_records)."""
    return {hs6: r["value_usd"] for hs6, r in
            fetch_records(iso3, year, codes, pause, log, cache, waits, partner).items()}
