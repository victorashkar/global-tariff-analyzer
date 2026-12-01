"""Column 1 duty rates as the schedule prints them.

    Free                       nothing
    5%                         ad valorem: a share of the customs value
    2.4¢/kg                    specific: an amount per unit, whatever the goods are worth
    30.9¢/kg + 14.9%           compound: both

A specific rate weighs more on cheap goods than on dear ones, so it only becomes a
percentage for a given value and quantity: the ad valorem equivalent.
"""
import re
from dataclasses import dataclass

UNITS = {"kg": "kg", "liter": "liter", "l": "liter", "each": "each", "no": "each",
         "doz": "dozen", "dozen": "dozen", "pr": "pair", "pair": "pair", "m2": "m2", "m²": "m2"}
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
SPECIFIC = re.compile(r"(?:(?P<cents>\d+(?:\.\d+)?)\s*¢|\$\s*(?P<dollars>\d+(?:\.\d+)?))\s*(?:/|per )?\s*(?P<unit>[a-z²2.]+)")


class RateError(ValueError):
    """The rate text is not one this module reads; the message is meant for the user."""


@dataclass(frozen=True)
class DutyRate:
    ad_valorem: float = 0.0          # fraction of customs value
    specific: float = 0.0            # US dollars per unit
    unit: str = ""

    @property
    def kind(self):
        if self.specific and self.ad_valorem:
            return "compound"
        if self.specific:
            return "specific"
        return "ad valorem" if self.ad_valorem else "free"

    def duty(self, value, quantity=None):
        if self.specific and quantity is None:
            raise RateError("A rate per %s needs the quantity in %s." % (self.unit, self.unit))
        return self.ad_valorem * value + self.specific * (quantity or 0.0)

    def equivalent(self, value, quantity=None):
        """Ad valorem equivalent, as a fraction of customs value."""
        return self.duty(value, quantity) / value


def parse(text):
    """DutyRate from schedule text. A "+" joins at most one specific and one ad valorem part."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not cleaned:
        raise RateError("Enter the ordinary duty rate, for example Free, 5% or 2.4¢/kg + 5%.")
    if cleaned == "free":
        return DutyRate()
    share = specific = None
    unit = ""
    for part in re.split(r"\s*\+\s*", cleaned):
        percent = PERCENT.fullmatch(part)
        amount = SPECIFIC.fullmatch(part)
        if percent and share is None:
            share = float(percent.group(1)) / 100
        elif amount and specific is None and amount["unit"].rstrip(".") in UNITS:
            specific = float(amount["cents"]) / 100 if amount["cents"] else float(amount["dollars"])
            unit = UNITS[amount["unit"].rstrip(".")]
        else:
            raise RateError("Cannot read the rate %r. Write it like Free, 5%%, 2.4¢/kg, $1.50 each "
                            "or 2.4¢/kg + 5%%." % text.strip())
    return DutyRate(share or 0.0, specific or 0.0, unit)
