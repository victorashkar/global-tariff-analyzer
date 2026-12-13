"""The parts of an ordinary rate written per unit, and the Comtrade quantity each unit needs.

A specific rate charges an amount per unit (1.9¢/kg, $1.12 each, 9.9¢/liter); a compound rate adds a percentage of
the value (30.9¢/kg + 14.9%). To compare them with ad valorem rates, the amount per unit is divided by the unit
value of the goods, the ad valorem equivalent (AVE) used by the WTO and WITS:

    unit value  = trade / quantity, in dollars per unit of the rate
    AVE         = amount per unit / unit value x 100  +  the ad valorem part, in percent

Only four units are converted, and only from a quantity that is really in that unit:

    /kg       the net weight Comtrade gives with each code (always in kilograms)
    each      Comtrade's quantity when its unit code is 5 (u, number of items)
    /doz.     Comtrade's quantity when its unit code is 11 (12u, dozens), or 5 (items) divided by 12
    /liter    Comtrade's quantity when its unit code is 7 (l, liters)

Anything else (a rate per kg of a part of the goods, per pair, per barrel, per proof liter, on the case of a watch)
is not converted: the line stays apart with the reason.
"""
import re

# unit of the rate -> {Comtrade quantity unit code: items of that code in one unit of the rate}. kg has none: it
# uses the net weight. A dozen is 12 items, so a quantity counted in items is divided by 12.
UNITS = {"kg": {}, "each": {5: 1}, "doz.": {11: 1, 5: 12}, "liter": {7: 1}}
UNIT_NAMES = {"kg": "kilogram", "each": "item", "doz.": "dozen", "liter": "liter"}

_AMOUNT = r"(?:(?P<cents>[0-9]+(?:\.[0-9]+)?)¢|\$(?P<dollars>[0-9]+(?:\.[0-9]+)?))"
_UNIT = r"(?P<unit> each|/kg|/ ?liter|/doz\.)"
_PERCENT = r"(?: ?\+ ?(?P<percent>[0-9]+(?:\.[0-9]+)?)%)?"
SPECIFIC = re.compile("^" + _AMOUNT + _UNIT + _PERCENT + "$")
PART_OF_GOODS = re.compile(r"/kg (on|of) ")

NOT_PER_UNIT = "the rate is not an amount per kg, item, dozen or liter, alone or plus a percentage"
PART_REASON = ("the rate is per kg of a part of the goods (drained weight, sugar or metal content, the container), "
               "which Comtrade does not report")


def rate_parts(text):
    """{unit, specific_usd, ad_valorem, reason} of an ordinary rate's text. unit is a key of UNITS, specific_usd the
    dollars per unit, ad_valorem the percentage added (0 for a purely specific rate); reason is '' when the rate can
    be converted, and says why not otherwise (all the other fields are then None)."""
    text = " ".join(text.split())
    found = SPECIFIC.match(text)
    if not found:
        reason = PART_REASON if PART_OF_GOODS.search(text) else NOT_PER_UNIT
        return {"unit": None, "specific_usd": None, "ad_valorem": None, "reason": reason}
    cents, dollars = found.group("cents"), found.group("dollars")
    unit = found.group("unit").strip().lstrip("/").replace(" ", "")
    return {"unit": unit, "specific_usd": float(cents) / 100 if cents else float(dollars),
            "ad_valorem": float(found.group("percent") or 0.0), "reason": ""}


def unit_quantity(unit, net_wgt_kg, qty, qty_unit_code):
    """(quantity in the rate's unit, '') or (None, reason) for one 6-digit code's Comtrade figures. Never guessed: a
    quantity in another unit than the rate's is refused, not converted by an assumed weight per item."""
    from .sources.comtrade import QUANTITY_UNITS
    if unit == "kg":
        if not net_wgt_kg or net_wgt_kg <= 0:
            return None, "Comtrade gives no net weight for this code"
        return net_wgt_kg, ""
    per = UNITS[unit].get(qty_unit_code)
    if per is None and qty_unit_code in (None, -1):
        return None, "the rate is per %s but Comtrade gives no quantity unit for this code" % UNIT_NAMES[unit]
    if per is None:
        name = QUANTITY_UNITS.get(qty_unit_code, "code %s" % qty_unit_code)
        return None, "the rate is per %s but Comtrade reports this code in %s (unit code %s)" % (
            UNIT_NAMES[unit], name, qty_unit_code)
    if not qty or qty <= 0:
        return None, "Comtrade gives no quantity for this code"
    return qty / per, ""


def ave(specific_usd, ad_valorem, trade_usd, quantity):
    """(unit value in dollars per unit, AVE in percent) of a line: AVE = specific / (trade / quantity) x 100 + the
    ad valorem part."""
    unit_value = trade_usd / quantity
    return unit_value, specific_usd / unit_value * 100 + ad_valorem


# -- From Census quantities, by 8-digit subheading ----------------------------------------------------------------
#
# Census prints the quantity of every 10-digit line in the units the schedule names for it (KG, NO, DOZ, L, PFL
# proof liters, BBL barrels, PRS pairs, M2 square meters, GRS gross, THS thousands, CKG content kilograms, ...), so
# tariffatlas/spark/unit_values_hts8.py also converts rates per barrel, proof liter, pair, square meter, gross,
# thousand and kilogram of a content, and rates of two amounts (4.4¢/liter + 31.4¢/pf. liter). A part is measured by
# a Census unit only when one unit of the rate is a fixed number of that unit:
#
#     kg          KG, or T (a metric ton is 1,000 kg)
#     t           T, or KG / 1,000 (the schedule's t is the metric ton)
#     kg contents KG, or T: a rate per kg "on entire contents of container" is charged on the goods with their
#                 packing liquid but without the can, which is what Census's net kilograms weigh
#     each        NO
#     doz.        DOZ, or NO / 12
#     liter       L
#     bbl         BBL, or L / 158.987294928 (a barrel is 42 US gallons of 3.785411784 liters, by definition)
#     pf.liter    PFL
#     pr.         PRS, or DPR x 12 (dozen pairs)
#     m2          M2
#     gross       GRS, or DOZ / 12, or NO / 144 (a gross is 144 items)
#     line/gross  GRL (gross lines: gross times the button's size in lines, the unit of a rate per line per gross)
#     thousand    THS, or NO / 1,000 (the rate's "1,000 pins" or "1000" bulbs is a thousand items)
#     kg content  CKG (content kilograms: the kg of the metal the statistical line names, as the rate names it)
#     kg sugars   KTS (kilograms of total sugars)
#     clean kg    CYK (clean yield kilograms of wool)
#
# Two forms are measured line by line instead (census_line_rules): a rate on two metal contents, whose 10-digit
# lines each report one metal's content kilograms (2620.19.60.10 Cu kg, .20 Pb kg), and the watch rates on the
# case, strap and battery, whose 10-digit lines each report one part of the watch with its own value.
#
# Kilograms are never turned into barrels (that needs the oil's density) nor liters into proof liters (that needs
# the alcohol strength), and net kilograms never into kilograms of a content, of sugars or of clean wool (that needs
# the share of the content): the stored files state none of these, so such a line is listed with that reason.
LITERS_PER_BARREL = 42 * 3.785411784
CENSUS_UNITS = {"kg": {"KG": 1.0, "T": 1000.0}, "t": {"T": 1.0, "KG": 0.001},
                "kg contents": {"KG": 1.0, "T": 1000.0}, "each": {"NO": 1.0}, "doz.": {"DOZ": 1.0, "NO": 1 / 12},
                "liter": {"L": 1.0}, "bbl": {"BBL": 1.0, "L": 1 / LITERS_PER_BARREL}, "pf.liter": {"PFL": 1.0},
                "pr.": {"PRS": 1.0, "DPR": 12.0}, "m2": {"M2": 1.0},
                "gross": {"GRS": 1.0, "DOZ": 1 / 12, "NO": 1 / 144}, "line/gross": {"GRL": 1.0},
                "thousand": {"THS": 1.0, "NO": 1 / 1000}, "kg content": {"CKG": 1.0}, "kg sugars": {"KTS": 1.0},
                "clean kg": {"CYK": 1.0}}
CENSUS_UNIT_NAMES = dict(UNIT_NAMES, bbl="barrel", **{"pf.liter": "proof liter", "pr.": "pair",
                                                      "m2": "square meter", "gross": "gross",
                                                      "line/gross": "line per gross", "thousand": "thousand",
                                                      "kg content": "kilogram of a metal content",
                                                      "kg sugars": "kilogram of total sugars",
                                                      "clean kg": "clean kilogram", "t": "metric ton",
                                                      "kg contents": "kilogram of the entire contents of the "
                                                                     "container"})
# What a Census unit would need to measure a rate's unit, where only a fact the files do not state is missing.
MISSING_FACT = {("bbl", "KG"): "the stored files state no density to turn kilograms into barrels",
                ("bbl", "T"): "the stored files state no density to turn tons into barrels",
                ("pf.liter", "L"): "the stored files state no alcohol strength to turn liters into proof liters",
                ("kg content", "KG"): "the stored files state no metal content to turn kilograms into content kilograms",
                ("kg sugars", "KG"): "the stored files state no sugar content to turn kilograms into kilograms of sugars",
                ("kg sugars", "L"): "the stored files state no sugar content to turn liters into kilograms of sugars",
                ("clean kg", "KG"): "the stored files state no clean yield to turn greasy kilograms into clean ones"}

_CENSUS_UNIT = (r"(?P<unit%d> each|/kg on entire contents of container|/kg on [a-z]+ content|/kg of total sugars|/clean kg|/kg|/ ?liter|/doz\.|/bbl"
                r"|/pf\. ?liter(?: on ethyl alcohol content)?|/pr\.|/m2|/line/ ?gross|/gross|/thousand"
                r"|/1,?000(?: pins)?|/t)")
_CENSUS_AMOUNT = r"(?:(?P<cents%d>[0-9]+(?:\.[0-9]+)?)¢|\$(?P<dollars%d>[0-9]+(?:\.[0-9]+)?))"
CENSUS_SPECIFIC = re.compile("^" + (_CENSUS_AMOUNT + _CENSUS_UNIT) % (1, 1, 1)
                             + "(?: ?\\+ ?" + (_CENSUS_AMOUNT + _CENSUS_UNIT) % (2, 2, 2) + ")?" + _PERCENT + "$")
CENSUS_PART_REASON = ("the rate is per kg of a part of the goods (drained weight, the contents or the container) "
                      "that Census does not report")
DRAINED_REASON = ("the rate is per kg of drained weight (the solids without their packing liquid), but Census "
                  "reports the net weight of the whole contents, liquid included, and the stored files state no "
                  "drained share")
CONTAINER_REASON = ("the rate is per kg of the contents and the container together, but Census reports the net "
                    "weight without the container, and the stored files state no container weight")
NOT_PER_CENSUS_UNIT = ("the rate is not one or two amounts per kg, ton, item, dozen, liter, barrel, proof liter, "
                       "pair, square meter, gross, thousand or kg of a content, alone or plus a percentage, nor a "
                       "rate on metal contents or on the parts of a watch")
TWO_CONTENTS = ("the rate charges two contents (%s) but the schedule names no 10-digit line for each content, so "
                "Census's content kilograms cannot be split between them")
WATCH_HEADING_REASON = ("the rate charges a percentage on parts of the goods; Census reports each part on a line of "
                        "its own only for watches and watch movements (headings 9101, 9102 and 9108), and the stored "
                        "files name no part lines for this subheading")
UNNAMED_LINE = ("Census reports a line of this subheading that the rate's parts do not name, or in another unit than "
                "the one its amount needs")

# The two forms measured line by line (census_line_rules).
#
# Metal contents: a subheading charged on two metals (0.7¢/kg on copper content + 0.7¢/kg on lead content) has a
# 10-digit line per metal whose unit names it (2620.19.60.10 "Cu kg", .20 "Pb kg", .30 "Zn kg", .40 "Ag g"), each
# reporting that metal's content kilograms (CKG) for the same goods. A metal's amount is charged on its own line;
# the lines of metals the rate does not charge add only their value. The value of the goods is the sum over lines.
METAL_SYMBOLS = {"Cu": "copper", "Pb": "lead", "Zn": "zinc", "Ag": "silver", "Au": "gold", "Ni": "nickel",
                 "Co": "cobalt", "Mo": "molybdenum", "W": "tungsten", "Sn": "tin"}
#
# Watches (9101 pocket and other watches, 9102 wrist watches, 9108 watch movements): the schedule charges an amount
# per watch plus a percentage of the value of the case, the strap, band or bracelet and the battery, and Census
# reports each part on its own statistical line, all counted in NO: suffix 10 the movement (one per watch, so its
# count is the number of watches; it carries the percentage when the rate charges "the movement" or "the movement
# and case" together), 20 the case, 30 the strap, band or bracelet, and then the battery (30 when there is no strap,
# 40 when there is). A rate on "the case and strap" charges its percentage on both lines. The stored schedule
# (data/hts/chapters.jsonl) prints no statistical lines under these subheadings, so this layout is the one the
# stored Census file shows: tests/test_unit_values_hts8.py checks that every 9101, 9102 and 9108 line it holds has
# a suffix the subheading's rate names.
WATCH_HEADINGS = ("9101", "9102", "9108")
WATCH_PART = re.compile(r"^(?P<percent>[0-9]+(?:\.[0-9]+)?)% on (?:the )?(?P<part>movement and case|movement|"
                        r"case and strap, band or bracelet|case|strap, band or bracelet|battery)$")
WATCH_EACH = re.compile("^" + _AMOUNT + " each$")


def _watch_parts(text):
    """[(part, dollars per unit, percent)] of a watch rate ("$1.75 each + 4.8% on the case + 2.2% on the strap,
    band or bracelet"), one per statistical line in the order of their suffixes; None when the text is another form.
    The movement comes first, with the amount per watch."""
    terms = [t.strip() for t in re.split(r"\s*\+\s*", " ".join(text.split()))]
    each = WATCH_EACH.match(terms[0])
    if each:
        terms = terms[1:]
    found = [WATCH_PART.match(t) for t in terms]
    if not terms or not all(found):
        return None
    percent = {m.group("part"): float(m.group("percent")) for m in found}
    amount = 0.0
    if each:
        amount = float(each.group("cents")) / 100 if each.group("cents") else float(each.group("dollars"))
    both = percent.get("case and strap, band or bracelet")
    lines = [("movement", amount, percent.get("movement and case", percent.get("movement", 0.0)))]
    if "case" in percent or both is not None:
        lines.append(("case", 0.0, percent.get("case", both)))
    if "strap, band or bracelet" in percent or both is not None:
        lines.append(("strap, band or bracelet", 0.0, percent.get("strap, band or bracelet", both)))
    if "battery" in percent:
        lines.append(("battery", 0.0, percent["battery"]))
    return lines


# How much less of a group's trade the averages with AVE by subheading may cover than those with AVE by code and
# still be the ones a country scenario starts from, in percentage points of the group's imports
# (tariffatlas/spark/unit_values_hts8.py writes the choice to ordinary_rates.csv as scenario_basis).
SCENARIO_TOLERANCE = 1.0


def _unit(text):
    """The CENSUS_UNITS key of a unit as the rate writes it (" each", "/pf. liter on ethyl alcohol content", ...)."""
    text = " ".join(text.strip().lstrip("/").split())
    if text == "kg on entire contents of container":
        return "kg contents"
    if text.startswith("kg on "):
        return "kg content"
    if text.startswith("pf."):
        return "pf.liter"
    return {"kg of total sugars": "kg sugars", "clean kg": "clean kg", "line/ gross": "line/gross", "1,000 pins": "thousand",
            "1000": "thousand", "1,000": "thousand", "1000 pins": "thousand"}.get(text, text.replace(" ", ""))


def census_rate_parts(text):
    """{parts: [(unit, dollars per unit)], ad_valorem, reason, lines} of an ordinary rate's text, with the units of
    CENSUS_UNITS: one or two amounts per unit and the percentage added (0 when there is none). reason is '' when
    the rate can be converted; otherwise parts is [] and ad_valorem None. '22.1¢/pf. liter on ethyl alcohol content'
    is a rate per proof liter: a proof liter is itself a measure of the ethyl alcohol in the goods.

    lines is [] for a rate measured over all of a subheading's lines alike. For the two forms measured line by line
    it holds [(part, dollars per unit, percent of the part's value)]: the metals of a rate on two contents (part is
    the metal) and the parts of a watch (movement, case, strap, band or bracelet, battery); parts then gives the
    amounts for display and census_line_rules places each part on its statistical line."""
    flat = " ".join(text.split())
    watch = _watch_parts(flat)
    if watch is not None:
        amount = watch[0][1]
        return {"parts": [("each", amount)] if amount else [], "ad_valorem": 0.0, "reason": "", "lines": watch}
    found = CENSUS_SPECIFIC.match(flat)
    if not found:
        if PART_OF_GOODS.search(flat):
            reason = DRAINED_REASON if "drained weight" in flat else \
                CONTAINER_REASON if "contents and container" in flat else CENSUS_PART_REASON
        else:
            reason = NOT_PER_CENSUS_UNIT
        return {"parts": [], "ad_valorem": None, "reason": reason, "lines": []}
    parts = []
    for n in (1, 2):
        if found.group("unit%d" % n):
            cents, dollars = found.group("cents%d" % n), found.group("dollars%d" % n)
            parts.append((_unit(found.group("unit%d" % n)), float(cents) / 100 if cents else float(dollars)))
    percent = float(found.group("percent") or 0.0)
    if [u for u, _ in parts].count("kg content") > 1:
        metals = re.findall(r"on ([a-z]+) content", flat)
        return {"parts": parts, "ad_valorem": percent, "reason": "",
                "lines": [(metal, usd, 0.0) for metal, (_, usd) in zip(metals, parts)]}
    return {"parts": parts, "ad_valorem": percent, "reason": "", "lines": []}


RULE_FIELDS = ("sub8", "suffix", "usd", "percent", "census_unit", "slot", "missing", "reason")


def census_line_rules(lines):
    """Rows of RULE_FIELDS for every subheading of the schedule whose ordinary rate is measured line by line.

    lines: {code (digits), unit, general} of the schedule (TariffBook's tariff_line). Each row says what one
    statistical suffix of the subheading owes: usd per unit of quantity 1 (which must then be in census_unit) plus
    percent of the line's value; slot is 1 or 2 for the part whose quantity the row counts (0 for none). missing is
    the reason given when a partner's Census lines include none that carries an amount. A subheading the rule cannot
    place has one row with suffix '' and the reason."""
    lines = list(lines)
    rates = {}
    for line in lines:
        if len(line["code"]) >= 8 and line["general"].strip():
            rates.setdefault(line["code"][:8], line["general"].strip())
    units = {}
    for line in lines:
        if len(line["code"]) == 10 and line["unit"]:
            units.setdefault(line["code"][:8], {})[line["code"][8:]] = line["unit"].split(",")[0].strip()
    out = []
    for sub8, text in sorted(rates.items()):
        parsed = census_rate_parts(text)
        if not parsed["lines"]:
            continue
        if parsed["parts"] and parsed["parts"][0][0] == "kg content":
            charged = {metal: (usd, n) for n, (metal, usd, _) in enumerate(parsed["lines"], 1)}
            named = {}
            for suffix, unit in sorted(units.get(sub8, {}).items()):
                symbol = unit.split()[0]
                named[suffix] = METAL_SYMBOLS.get(symbol) if unit.endswith(" kg") else None
            if not all(metal in named.values() for metal in charged):
                out.append((sub8, "", None, None, None, None, None, TWO_CONTENTS % " and ".join(charged)))
                continue
            missing = "Census reports no line for the %s content of this subheading from this partner, which the " \
                      "rate's amounts are charged on" % " or the ".join(charged)
            for suffix, metal in sorted(named.items()):
                usd, slot = charged.get(metal, (0.0, 0))
                out.append((sub8, suffix, usd, 0.0, "CKG" if slot else "", slot, missing, ""))
            continue
        if sub8[:4] not in WATCH_HEADINGS:
            out.append((sub8, "", None, None, None, None, None, WATCH_HEADING_REASON))
            continue
        missing = "Census reports no movement line (suffix 10) of this subheading from this partner, so the " \
                  "number of watches the amount each is charged on is not known"
        for n, (part, usd, percent) in enumerate(parsed["lines"], 1):
            out.append((sub8, "%d0" % n, usd, percent, "NO" if usd else "", 1 if usd else 0, missing, ""))
    return out


def census_factor(unit, unit1, unit2):
    """(slot, factor): which of a Census line's two quantities (1 or 2) measures the rate's unit, and the number of
    rate units in one Census unit; (None, None) when neither does."""
    for slot, census_unit in ((1, unit1), (2, unit2)):
        if census_unit in CENSUS_UNITS[unit]:
            return slot, CENSUS_UNITS[unit][census_unit]
    return None, None


def census_reason(unit, units):
    """Why a rate per `unit` has no quantity among Census lines reported in `units` (a sorted list of unit codes)."""
    text = "the rate is per %s but Census reports this subheading in %s" % (
        CENSUS_UNIT_NAMES[unit], ", ".join(units) or "no unit")
    facts = [MISSING_FACT[(unit, u)] for u in units if (unit, u) in MISSING_FACT]
    return text + ("; " + facts[0] if facts else "")
