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
# Kilograms are never turned into barrels (that needs the oil's density) nor liters into proof liters (that needs
# the alcohol strength), and net kilograms never into kilograms of a content, of sugars or of clean wool (that needs
# the share of the content): the stored files state none of these, so such a line is listed with that reason.
LITERS_PER_BARREL = 42 * 3.785411784
CENSUS_UNITS = {"kg": {"KG": 1.0, "T": 1000.0}, "each": {"NO": 1.0}, "doz.": {"DOZ": 1.0, "NO": 1 / 12},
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
                                                      "clean kg": "clean kilogram"})
# What a Census unit would need to measure a rate's unit, where only a fact the files do not state is missing.
MISSING_FACT = {("bbl", "KG"): "the stored files state no density to turn kilograms into barrels",
                ("bbl", "T"): "the stored files state no density to turn tons into barrels",
                ("pf.liter", "L"): "the stored files state no alcohol strength to turn liters into proof liters",
                ("kg content", "KG"): "the stored files state no metal content to turn kilograms into content kilograms",
                ("kg sugars", "KG"): "the stored files state no sugar content to turn kilograms into kilograms of sugars",
                ("kg sugars", "L"): "the stored files state no sugar content to turn liters into kilograms of sugars",
                ("clean kg", "KG"): "the stored files state no clean yield to turn greasy kilograms into clean ones"}

_CENSUS_UNIT = (r"(?P<unit%d> each|/kg on [a-z]+ content|/kg of total sugars|/clean kg|/kg|/ ?liter|/doz\.|/bbl"
                r"|/pf\. ?liter(?: on ethyl alcohol content)?|/pr\.|/m2|/line/ ?gross|/gross|/thousand"
                r"|/1,?000(?: pins)?)")
_CENSUS_AMOUNT = r"(?:(?P<cents%d>[0-9]+(?:\.[0-9]+)?)¢|\$(?P<dollars%d>[0-9]+(?:\.[0-9]+)?))"
CENSUS_SPECIFIC = re.compile("^" + (_CENSUS_AMOUNT + _CENSUS_UNIT) % (1, 1, 1)
                             + "(?: ?\\+ ?" + (_CENSUS_AMOUNT + _CENSUS_UNIT) % (2, 2, 2) + ")?" + _PERCENT + "$")
CENSUS_PART_REASON = ("the rate is per kg of a part of the goods (drained weight, the contents or the container) "
                      "that Census does not report")
NOT_PER_CENSUS_UNIT = ("the rate is not one or two amounts per kg, item, dozen, liter, barrel, proof liter, pair, "
                       "square meter, gross, thousand or kg of a content, alone or plus a percentage")
TWO_CONTENTS = ("the rate charges two contents (%s) but Census reports one content quantity, so the share of each "
                "is not known")


# How much less of a group's trade the averages with AVE by subheading may cover than those with AVE by code and
# still be the ones a country scenario starts from, in percentage points of the group's imports
# (tariffatlas/spark/unit_values_hts8.py writes the choice to ordinary_rates.csv as scenario_basis).
SCENARIO_TOLERANCE = 1.0


def _unit(text):
    """The CENSUS_UNITS key of a unit as the rate writes it (" each", "/pf. liter on ethyl alcohol content", ...)."""
    text = " ".join(text.strip().lstrip("/").split())
    if text.startswith("kg on "):
        return "kg content"
    if text.startswith("pf."):
        return "pf.liter"
    return {"kg of total sugars": "kg sugars", "clean kg": "clean kg", "line/ gross": "line/gross", "1,000 pins": "thousand",
            "1000": "thousand", "1,000": "thousand", "1000 pins": "thousand"}.get(text, text.replace(" ", ""))


def census_rate_parts(text):
    """{parts: [(unit, dollars per unit)], ad_valorem, reason} of an ordinary rate's text, with the units of
    CENSUS_UNITS: one or two amounts per unit and the percentage added (0 when there is none). reason is '' when
    the rate can be converted; otherwise parts is [] and ad_valorem None. '22.1¢/pf. liter on ethyl alcohol content'
    is a rate per proof liter: a proof liter is itself a measure of the ethyl alcohol in the goods. A rate on two
    metal contents (0.7¢/kg on copper content + 0.7¢/kg on lead content) is refused: Census counts one CKG quantity
    per line, which cannot be both."""
    found = CENSUS_SPECIFIC.match(" ".join(text.split()))
    if not found:
        reason = CENSUS_PART_REASON if PART_OF_GOODS.search(text) else NOT_PER_CENSUS_UNIT
        return {"parts": [], "ad_valorem": None, "reason": reason}
    parts = []
    for n in (1, 2):
        if found.group("unit%d" % n):
            cents, dollars = found.group("cents%d" % n), found.group("dollars%d" % n)
            parts.append((_unit(found.group("unit%d" % n)), float(cents) / 100 if cents else float(dollars)))
    if [u for u, _ in parts].count("kg content") > 1:
        metals = " and ".join(re.findall(r"on ([a-z]+) content", text))
        return {"parts": [], "ad_valorem": None, "reason": TWO_CONTENTS % metals}
    return {"parts": parts, "ad_valorem": float(found.group("percent") or 0.0), "reason": ""}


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
