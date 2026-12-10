"""Column 1 duty rates as the schedule prints them.

    Free                       nothing
    5%                         ad valorem: a share of the customs value
    2.4¢/kg                    specific: an amount per unit, whatever the goods are worth
    30.9¢/kg + 14.9%           compound: both

A specific rate weighs more on cheap goods than on dear ones, so it only becomes a
percentage for a given value and quantity: the ad valorem equivalent.

The rate can be typed, or looked up by HTS code in the stored schedule (`lookup`). The
schedule prints it on the 8-digit subheading; a 10-digit statistical line takes its parent's.
"""
import re
from dataclasses import dataclass

from ..tariff_book import digits

UNITS = {"kg": "kg", "liter": "liter", "liters": "liter", "l": "liter", "pf.liter": "proof liter",
         "each": "each", "no": "each", "doz": "dozen", "dozen": "dozen", "pr": "pair", "pair": "pair",
         "m2": "m2", "m²": "m2", "m3": "m3", "t": "t", "bbl": "barrel", "gross": "gross", "head": "head",
         "1000": "thousand", "thousand": "thousand"}
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
SPECIFIC = re.compile(r"(?:(?P<cents>\d+(?:\.\d+)?)\s*¢|\$\s*(?P<dollars>\d+(?:\.\d+)?))\s*(?:/|per )?\s*"
                      r"(?P<unit>[a-z²0-9.]+)")
# Countries whose goods pay the column 2 rate (HTS general note 3(b)): Cuba and North Korea, and Russia and
# Belarus since normal trade relations with them were suspended in April 2022 (Public Law 117-110).
COLUMN_2 = {"CUB": "Cuba", "PRK": "North Korea", "RUS": "Russia", "BLR": "Belarus"}
CODE_FIELD = "HTS code"
PUBLIC_URL = "https://hts.usitc.gov/search?query="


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
        raise RateError("Enter the ordinary duty rate, for example Free, 5% or 2.4¢/kg + 5%, or an HTS code.")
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


def readable(text):
    """Whether `parse` can compute this rate text."""
    try:
        parse(text)
        return True
    except RateError:
        return False


@dataclass(frozen=True)
class ScheduleRate:
    """Where a looked-up rate came from."""
    code: str                 # the line typed, as the schedule prints it
    line: object              # tariff_book.Line typed
    rate_line: object         # the line that prints the rate: the same one, or its 8-digit parent
    column: str               # "general" or "column 2"
    text: str                 # the rate as printed
    agreements: tuple         # ((program, rate, name), ...) printed for the origin's agreements
    citation: str

    @property
    def inherited(self):
        return self.rate_line.code != self.line.code

    @property
    def url(self):
        return PUBLIC_URL + self.rate_line.htsno

    def rule(self):
        where = "HTS %s" % self.code
        if self.inherited:
            where += ", rate printed on its 8-digit line %s" % self.rate_line.htsno
        column = "column 1 general" if self.column == "general" else "column 2"
        return "%s (%s): %s; %s" % (where, column, self.text, self.citation)


def headings_below(book, code, limit=8):
    found = book.starting_with(code, limit)
    return "; ".join("%s %s (%s)" % (htsno, description.split(" > ")[-1], general or "rate on the line above")
                     for htsno, description, unit, general in found)


def lookup(book, code, origin=None):
    """(DutyRate, ScheduleRate) for an HTS code typed by the user. RateError names the field when the code does
    not lead to a rate this program can compute."""
    typed = (code or "").strip()
    number = digits(typed)
    if not re.fullmatch(r"\d+", number) or len(number) not in (4, 6, 8, 10):
        raise RateError("%s: %r is not a code. Write 8 or 10 digits, for example 0805.10.00 or 0805.10.00.20."
                        % (CODE_FIELD, typed))
    if not "01" <= number[:2] <= "97":
        raise RateError("%s: only chapters 1 to 97 are stored; %s is in chapter %s. Type the rate instead."
                        % (CODE_FIELD, typed, number[:2]))
    line = book.line(number)
    if line is None:
        nearby = headings_below(book, number[:6]) or headings_below(book, number[:4])
        raise RateError("%s: %s is not in chapters 1 to 97 of %s.%s" % (
            CODE_FIELD, typed, book.release["description"], " Lines nearby: %s." % nearby if nearby else ""))
    if len(number) < 8:
        raise RateError("%s: %s is a heading; rates are set on its 8-digit lines: %s." % (
            CODE_FIELD, line.htsno, headings_below(book, number)))
    rate_line = line if line.general else book.parent(number)
    if rate_line is None:
        raise RateError("%s: %s prints no rate, and neither does an 8-digit line above it. Type the rate."
                        % (CODE_FIELD, line.htsno))
    column = "column 2" if origin in COLUMN_2 else "general"
    text = rate_line.column_2 if column == "column 2" else rate_line.general
    try:
        rate = parse(text)
    except RateError:
        raise RateError("%s: the %s rate of %s is %r, which this program cannot compute. Type the rate that "
                        "applies to these goods instead." % (CODE_FIELD, column, rate_line.htsno, text))
    agreements = tuple(book.special_for(rate_line.code, origin)) if origin else ()
    return rate, ScheduleRate(line.htsno, line, rate_line, column, text, agreements, book.citation())
