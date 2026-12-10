"""Which chapter 99 duties sit on one shipment, and how they add up.

Two rules come from the schedule's own text:

* An additive heading adds its points to the ordinary duty. A total heading tops the
  ordinary duty up to its rate and adds nothing when that duty is already higher.
* Goods on most section 232 lists are kept out of the country-wide section 301 actions.
  The schedule does that with the exception headings in SECTION_232_EXCEPTION.
* Goods on the lists of US notes 50 and 52 are kept out of the country-wide headings those
  lists name. With an HTS code, a listed code (or a code under a listed one) loses the layer by
  itself, and the worksheet quotes the note and the entry. Lists with a condition (civil
  aircraft, pharmaceutical use, goods entered free under USMCA) need the importer to claim the
  exception heading, since a code cannot show the condition is met.

One question the stored text does not settle: whether two country-wide headings that
name one country (Brazil) add up. `two_headings` picks "largest" or "add".
"""
from dataclasses import dataclass

from .. import tariff_book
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
    counted: bool = True      # False when an exception, a list or the largest-heading rule took it off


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
    9903.05.93 for Canada. Their goods lists and conditions are read from US note 52 (and note 50
    for Brazil): see `listed` and the table exemption."""
    return [h for h in exception_choices(store, iso3) if h["countries"]]


def _claimable(store, iso3, exemption):
    heading = next((h for h in store.headings if h["htsno"] == exemption.heading), None)
    return heading is not None and (not heading["countries"] or store.applies_to(heading, iso3))


def listed(store, iso3, code, heading):
    """(unconditional, conditional) list entries of notes 50 and 52 that take this code out of the
    heading, kept to those whose exception heading can apply to this origin."""
    found = [e for e in store.book.exemptions(code, heading["htsno"]) if _claimable(store, iso3, e)]
    return [e for e in found if not e.condition_text], [e for e in found if e.condition_text]


def quote(exemption, code=None):
    """The note and list entry that removed a layer, in the worksheet's words."""
    if exemption.hts_prefix and (code is None or tariff_book.digits(code).startswith(exemption.hts_prefix)):
        what = "entry %s in the list of %s" % (exemption.entry, exemption.where)
    else:
        what = exemption.where
    return "%s, heading %s: \u201c%s\u201d" % (what, exemption.heading, exemption.source_quote)


def conditional_notes(store, iso3, code, exception=None):
    """Worksheet notes for list entries that hold this code but need a condition the importer claims."""
    if not code:
        return []
    out = []
    for heading in store.country_wide(iso3):
        unconditional, conditional = listed(store, iso3, code, heading)
        if unconditional:
            continue
        for e in {e.heading: e for e in reversed(conditional)}.values():
            if e.heading == exception:
                continue
            out.append("Heading %s removes %s for goods that are %s (%s, entry %s). If these goods are, claim "
                       "exception heading %s; the code alone cannot show it." % (
                           e.heading, heading["htsno"], e.condition_text.rstrip("."), e.where,
                           e.entry if e.hts_prefix else "any code", e.heading))
    return out


def _pick(choices, htsno, what):
    for heading in choices:
        if heading["htsno"] == htsno:
            return heading
    raise StackingError("Heading %s is not a live %s for this origin." % (htsno, what))


def layers(store, iso3, ordinary_percent, product_lists=(), exception=None, two_headings="largest", code=None):
    """Layers for goods of one origin, zero layers included so that each can be explained.

    code: the HTS code of the goods, when known; it decides the unconditional lists of notes 50 and 52.
    """
    if two_headings not in TWO_HEADINGS:
        raise StackingError("Two country-wide headings can be combined as 'largest' or 'add'.")
    chosen = [_pick(product_list_choices(store, iso3), number, "product-list heading")
              for number in dict.fromkeys(product_lists)]
    excepted = {}
    if exception:
        heading = _pick(exception_choices(store, iso3), exception, "exception heading")
        excepted[heading["program"]["id"]] = _claimed(store, heading, code)
    on_232 = [h for h in chosen if h["program"]["id"] in EXCEPTED_LISTS]
    if on_232:
        for program, number in SECTION_232_EXCEPTION.items():
            excepted.setdefault(program, "heading %s keeps goods under %s out of this action"
                                % (number, on_232[0]["htsno"]))
    out = [_layer(h, ordinary_percent, "") for h in chosen]
    wide = [_layer(h, ordinary_percent, excepted.get(h["program"]["id"], "") or _on_list(store, iso3, code, h))
            for h in store.country_wide(iso3)]
    if two_headings == "largest":
        wide = _keep_largest(wide)
    return out + wide


def _claimed(store, heading, code):
    """Why a claimed exception heading removes a layer, quoting its note when the note is read."""
    why = "you claimed exception heading %s" % heading["htsno"]
    entries = store.book.exemptions_of(heading["htsno"], code or "")
    return "%s: %s" % (why, quote(entries[0], code or "")) if entries else why


def _on_list(store, iso3, code, heading):
    if not code:
        return ""
    unconditional, _ = listed(store, iso3, code, heading)
    return "HTS %s is out of this heading's reach: %s" % (code, quote(unconditional[0])) if unconditional else ""


def _layer(heading, ordinary_percent, excluded):
    if excluded:
        return Layer(heading, 0.0, excluded, counted=False)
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
    return [layer if layer is largest or not layer.points else Layer(layer.heading, 0.0, why, counted=False)
            for layer in wide]
