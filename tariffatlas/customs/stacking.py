"""Which chapter 99 duties sit on one shipment, and how they add up.

Two rules come from the schedule's own text:

* An additive heading adds its points to the ordinary duty. A total heading tops the
  ordinary duty up to its rate and adds nothing when that duty is already higher.
* Goods on most section 232 lists are kept out of the country-wide section 301 actions.
  The schedule does that with the exception headings in SECTION_232_EXCEPTION.

One question the stored text does not settle: whether two country-wide headings that
name one country (Brazil) add up. `two_headings` picks "largest" or "add".
"""
from dataclasses import dataclass

from ..impact import effective_extra

SECTION_232_EXCEPTION = {"s301-brazil": "9903.05.07", "s301-forced-labor": "9903.05.90"}
EXCEPTED_LISTS = frozenset(["s232-metals", "s232-autos", "s232-trucks", "s232-wood", "s232-pharma", "s232-chips"])
TOTAL_TWIN = "rate of duty under column 1 equal to or greater than"
TWO_HEADINGS = ("largest", "add")


class StackingError(ValueError):
    """The chosen headings cannot apply to this shipment; the message is for the user."""


@dataclass(frozen=True)
class Layer:
    """One heading and what it adds, in points of customs value. `why` explains a zero."""
    heading: dict
    points: float
    why: str


def product_list_choices(store, iso3):
    """Live product-list headings that could cover goods of this origin."""
    return sorted((h for h in store.headings
                   if h["kind"] in ("additive", "total") and h["program"]["status"] == "in force"
                   and h["program"]["scope"] == "listed products"
                   and (not h["countries"] or h["countries"] == ["*"] or store.applies_to(h, iso3))),
                  key=lambda h: h["htsno"])


def exception_choices(store, iso3):
    """Exception headings of the country-wide actions on this origin. The twin of a total
    heading, for goods whose ordinary duty is already as high, is not one: nobody claims it."""
    programs = {h["program"]["id"] for h in store.country_wide(iso3)}
    return [h for h in store.headings
            if h["kind"] == "none" and h["program"]["id"] in programs and h["program"]["status"] == "in force"
            and TOTAL_TWIN not in h["description"] and (not h["countries"] or store.applies_to(h, iso3))]


def named_exceptions(store, iso3):
    """Exceptions of the country-wide actions written for this origin in particular, such as
    9903.05.93 for Canada. Their goods lists are in the notes, which this project does not read."""
    return [h for h in exception_choices(store, iso3) if h["countries"]]


def _pick(choices, htsno, what):
    for heading in choices:
        if heading["htsno"] == htsno:
            return heading
    raise StackingError("Heading %s is not a live %s for this origin." % (htsno, what))


def layers(store, iso3, ordinary_percent, product_lists=(), exception=None, two_headings="largest"):
    """Layers for goods of one origin, zero layers included so that each can be explained."""
    if two_headings not in TWO_HEADINGS:
        raise StackingError("Two country-wide headings can be combined as 'largest' or 'add'.")
    chosen = [_pick(product_list_choices(store, iso3), number, "product-list heading")
              for number in dict.fromkeys(product_lists)]
    excepted = {}
    if exception:
        heading = _pick(exception_choices(store, iso3), exception, "exception heading")
        excepted[heading["program"]["id"]] = "you claimed exception heading %s" % exception
    listed = [h for h in chosen if h["program"]["id"] in EXCEPTED_LISTS]
    if listed:
        for program, number in SECTION_232_EXCEPTION.items():
            excepted.setdefault(program, "heading %s keeps goods under %s out of this action"
                                % (number, listed[0]["htsno"]))
    out = [_layer(h, ordinary_percent, "") for h in chosen]
    wide = [_layer(h, ordinary_percent, excepted.get(h["program"]["id"], "")) for h in store.country_wide(iso3)]
    if two_headings == "largest":
        wide = _keep_largest(wide)
    return out + wide


def _layer(heading, ordinary_percent, excluded):
    if excluded:
        return Layer(heading, 0.0, excluded)
    points = effective_extra(heading["points"], heading["kind"], ordinary_percent)
    if heading["kind"] == "additive":
        return Layer(heading, points, "adds %g points to the ordinary duty" % points)
    if points:
        return Layer(heading, points, "tops the ordinary %g%% up to %g%%" % (round(ordinary_percent, 4), heading["points"]))
    return Layer(heading, 0.0, "the ordinary %g%% is already at or above %g%%"
                 % (round(ordinary_percent, 4), heading["points"]))


def _keep_largest(wide):
    live = [layer for layer in wide if layer.points]
    if len(live) < 2:
        return wide
    largest = max(live, key=lambda layer: layer.points)
    why = "the stored text does not say it adds to %s, and only the largest is used" % largest.heading["htsno"]
    return [layer if layer is largest or not layer.points else Layer(layer.heading, 0.0, why) for layer in wide]
