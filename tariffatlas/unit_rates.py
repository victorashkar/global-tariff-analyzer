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
