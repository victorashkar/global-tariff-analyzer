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

A cap is applied as a line of its own, before the additions a proclamation puts after it (the rules
"cap, then add" of the seed stacking_rules, store.caps). Heading 9903.08.24 holds a certified drone of
the EU, Japan, Korea, Switzerland, Liechtenstein or Taiwan at "no higher than 15 percent ad valorem,
including any duty rate under Column 1" (Proclamation 11055, clause (4)). Without the certification the
drone would pay heading 9903.08.21 (100%) or 9903.08.22 (25%), which clause (1) charges "unless a lower
rate of duty applies pursuant to clause (4)", so the cap line is

    MIN(the drone duty without the cap, cap - column 1 rate), and never below 0

and that heading, when chosen too, is not counted (note 43(a): no more than one of 9903.08.21 to .26).
An addition the rule names (the car parts list, 9903.94.05) comes after the cap at its full points,
since clause (3) adds the drone duty to any other duty.

Two headings a proclamation makes "one of the two" (the rules of that name in stacking_rules: passenger vehicles
against trucks, car parts against truck parts, Proclamation 10984, clauses (9) and (12)) are not both charged. The
importer of record declares which applies; `claim` is 'higher' (the larger, the most the goods can owe), 'lower' or
one of the two headings, and the other is shown and not counted.

A heading whose note gives a condition no code can show (the certified drones of note 43(d), certified truck parts,
chassis, cranes) may be met by part of a shipment only: `condition_share` is the part of the value the importer
states meets it. That part pays the heading; the rest pays the heading the condition would replace where the note
names one (note 43(a)'s mutually exclusive drone headings: for a cap, the duty without the cap), else nothing of it:

    points = share x the heading's points + (1 - share) x the replaced heading's points
"""
from dataclasses import dataclass

from .. import tariff_book
from ..impact import effective_extra

SECTION_232_EXCEPTION = {"s301-brazil": "9903.05.07", "s301-forced-labor": "9903.05.90"}
EXCEPTED_LISTS = frozenset(["s232-metals", "s232-autos", "s232-trucks", "s232-wood", "s232-pharma", "s232-chips"])
TOTAL_TWIN = "rate of duty under column 1 equal to or greater than"
TWO_HEADINGS = ("largest", "add")


CLAIMS = ("higher", "lower")
ONE_OF_THE_TWO = "one of the two"


class StackingError(ValueError):
    """The chosen headings cannot apply to this shipment; the message is for the user."""


@dataclass(frozen=True)
class Layer:
    """One heading and what it adds, in points of customs value. `why` explains a zero."""
    heading: dict
    points: float
    why: str
    counted: bool = True      # False when an exception, a list or the largest-heading rule took it off
    cap: float = None         # a cap that counts the column 1 rate (15 for 9903.08.24); None on other layers
    uncapped: float = None    # with a cap: the points the goods would pay without it
    uncapped_heading: str = ""  # with a cap: the heading those points are printed on
    share: float = None       # a heading on a stated condition met by part of the value: that part (0 to 1)
    quota: object = None      # quota.Split of the UK's car quota on the within and the beyond line, else None
    quota_part: str = ""      # "within" (9903.94.31) or "beyond" (9903.94.01)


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


def layers(store, iso3, ordinary_percent, product_lists=(), exception=None, two_headings="largest", code=None,
           claim="higher", condition_share=1.0, quota_split=None):
    """Layers for goods of one origin, zero layers included so that each can be explained.

    code: the HTS code of the goods, when known; it decides the unconditional lists of notes 50 and 52. claim: the
    heading claimed on a 'one of the two' pair (_claimed_of_two); condition_share: the part of the value that meets
    the condition of a heading on a stated condition (_shared); quota_split: the quota.Split of a UK car under note
    33(i)'s quota (_quota), or None.
    """
    if two_headings not in TWO_HEADINGS:
        raise StackingError("Two country-wide headings can be combined as 'largest' or 'add'.")
    chosen = [_pick(product_list_choices(store, iso3), number, "product-list heading")
              for number in dict.fromkeys(product_lists)]
    claim = (claim or "higher").strip().lower()
    if claim not in CLAIMS and claim not in [h["htsno"] for h in chosen]:
        raise StackingError("Heading claimed: %r is not 'higher', 'lower' or one of the product-list headings chosen."
                            % claim)
    if not 0 <= condition_share <= 1:
        raise StackingError("Share meeting the condition must be from 0 to 100 percent.")
    excepted = {}
    if exception:
        heading = _pick(exception_choices(store, iso3), exception, "exception heading")
        excepted[heading["program"]["id"]] = _claimed(store, heading, code)
    on_232 = [h for h in chosen if h["program"]["id"] in EXCEPTED_LISTS]
    if on_232:
        for program, number in SECTION_232_EXCEPTION.items():
            excepted.setdefault(program, "heading %s keeps goods under %s out of this action"
                                % (number, on_232[0]["htsno"]))
    out = _capped(store, iso3, [_layer(h, ordinary_percent, "") for h in chosen], ordinary_percent, code)
    out = _shared(store, iso3, out, condition_share, code)
    out = _claimed_of_two(store, out, claim)
    out = _quota(store, out, quota_split)
    wide = [_layer(h, ordinary_percent, excepted.get(h["program"]["id"], "") or _on_list(store, iso3, code, h))
            for h in store.country_wide(iso3)]
    if two_headings == "largest":
        wide = _keep_largest(wide)
    return out + wide


CAP_THEN_ADD = "cap, then add"
REPLACED_BY_CAP = ("unless a lower rate of duty applies pursuant to clause (4) or (6) of this proclamation")


def uncapped_heading(store, iso3, cap, chosen=(), code=None):
    """The heading a good under a cap would pay without it: one of the cap's mutually exclusive headings
    (stg_lists.exclusive_with, note 43(a)) that adds points and reaches this origin. The one chosen with the cap,
    if any; else those whose list names the code, else all of them; of several, the lowest rate (a drone of
    8806.21 to .23 or .91 to .93 pays 100 with thermal imaging and 25 without, a fact the code does not show)."""
    rivals = set(store.stored_lists.get(cap["htsno"], {}).get("exclusive_with", "").split())
    live = [h for h in store.headings if h["htsno"] in rivals and h["kind"] == "additive"
            and h["program"]["status"] == "in force" and (not h["countries"] or store.applies_to(h, iso3))]
    picked = [h for h in chosen if h["htsno"] in rivals and h["kind"] == "additive"]
    if picked:
        return picked[0]
    number = tariff_book.digits(code or "")
    named = [h for h in live if number and any(number.startswith(p) for p in store.list_entries.get(h["htsno"], []))]
    pool = named or live
    return min(pool, key=lambda h: (h["points"], h["htsno"])) if pool else None


def _capped(store, iso3, out, ordinary_percent, code):
    """The chosen list layers with each cap of store.caps() worked out as a line of its own: the cap first, the
    heading it replaces (not counted) before it, the additions its rules put after it next, the rest as chosen."""
    caps = store.caps()
    if not any(layer.heading["htsno"] in caps for layer in out):
        return out
    chosen = [layer.heading for layer in out]
    first, middle, after = [], [], []
    replaced, added = {}, {}
    for layer in out:
        number = layer.heading["htsno"]
        if number not in caps:
            continue
        rules, rule = caps[number], caps[number][0]
        source = "%s, %s: “%s”" % (rule["citation"], rule["clause"], rule["quote"])
        without = uncapped_heading(store, iso3, layer.heading, chosen, code)
        before = without["points"] if without else layer.heading["points"]
        room = layer.heading["points"] - (ordinary_percent or 0.0)
        points = max(0.0, min(before, room))
        why = ("cap: the column 1 rate (%g%%) and this heading together no higher than %g%%: MIN(%g points of heading "
               "%s without the cap, %g - %g = %g) = %g points; %s" % (
                   round(ordinary_percent or 0.0, 4), layer.heading["points"], before,
                   without["htsno"] if without else number, layer.heading["points"], round(ordinary_percent or 0.0, 4),
                   round(room, 4), round(points, 4), source))
        middle.append(Layer(layer.heading, points, why, cap=layer.heading["points"], uncapped=before,
                            uncapped_heading=without["htsno"] if without else ""))
        if without is not None and without in chosen:
            replaced[without["htsno"]] = Layer(
                without, 0.0, "the cap of heading %s takes its place: note 43(a) puts an article under no more than "
                "one of these headings, and the proclamation charges this rate “%s”" % (number, REPLACED_BY_CAP),
                counted=False)
        for other in rules:
            added[other["heading_b"]] = (
                "adds %%g points after the cap of heading %s (%s, %s: the cap counts the column 1 rate and the "
                "capped duty only, and clause (3) adds that duty to any other)" % (number, other["citation"],
                                                                                    other["clause"]))
    for layer in out:
        number = layer.heading["htsno"]
        if number in caps:
            continue
        if number in replaced:
            first.append(replaced[number])
        elif number in added and layer.counted and layer.heading["kind"] == "additive":
            after.append(Layer(layer.heading, layer.points, added[number] % layer.points))
        else:
            after.append(layer)
    return first + middle + after


def stated(store, heading):
    """Whether a heading's note gives a condition no code can show (store.stored_lists' statement)."""
    return bool(store.stored_lists.get(heading["htsno"], {}).get("statement"))


def _shared(store, iso3, out, share, code):
    """The layers with each counted heading on a stated condition charged on `share` of the value at its own points
    and on the rest at the points of the heading it replaces (uncapped_heading: for a cap, the duty without it; for
    note 43(d)'s British heading, the uncertified drone heading); unchanged at share 1. A replaced heading chosen too
    is not counted, since its points are in this line."""
    if share >= 1 or not any(layer.counted and stated(store, layer.heading) for layer in out):
        return out
    chosen = [layer.heading for layer in out]
    taken, gone = [], {}
    for layer in out:
        heading = layer.heading
        if not (layer.counted and stated(store, heading)):
            taken.append(layer)
            continue
        if layer.cap is not None:
            rest, rest_heading = layer.uncapped, layer.uncapped_heading
        else:
            other = uncapped_heading(store, iso3, heading, chosen, code)
            rest, rest_heading = (other["points"], other["htsno"]) if other else (0.0, "")
            if other is not None and other in chosen:
                gone[other["htsno"]] = heading["htsno"]
        points = share * layer.points + (1 - share) * rest
        why = ("%g%% of the value is stated to meet the condition of US note %s%s and pays %g points; the other "
               "%g%% pays %s: %g x %g + %g x %g = %g points; %s" % (
                   round(share * 100, 4), store.stored_lists[heading["htsno"]]["note"],
                   store.stored_lists[heading["htsno"]]["subdivision"], round(layer.points, 4),
                   round((1 - share) * 100, 4),
                   ("heading %s's %g points, which the condition would replace" % (rest_heading, rest)
                    if rest_heading else "nothing of this heading"),
                   round(share, 4), round(layer.points, 4), round(1 - share, 4), rest, round(points, 4), layer.why))
        taken.append(Layer(heading, points, why, cap=layer.cap,
                           uncapped=rest if layer.cap is not None or rest_heading else 0.0,
                           uncapped_heading=rest_heading, share=share))
    return [layer if layer.heading["htsno"] not in gone else Layer(
        layer.heading, 0.0, "the part of the value that does not meet the condition of heading %s pays this "
        "heading's points in that heading's line" % gone[layer.heading["htsno"]], counted=False) for layer in taken]


def one_of_the_two_rules(store):
    """{frozenset of two headings: rule row} of the seed stacking_rules whose rule is 'one of the two'."""
    return {frozenset((r["heading_a"], r["heading_b"])): r for r in store.stacking_rules
            if r["on_both"] == ONE_OF_THE_TWO}


def _claimed_of_two(store, out, claim):
    """The layers with the heading not claimed of each 'one of the two' pair chosen shown and not counted: of two
    headings a proclamation makes mutually exclusive, the importer declares one. 'higher' keeps the one of more
    points, 'lower' the one of fewer (of equal points, the first chosen), a heading number that heading."""
    rules = one_of_the_two_rules(store)
    counted = [layer for layer in out if layer.counted]
    dropped = {}
    for i, first in enumerate(counted):
        for second in counted[i + 1:]:
            rule = rules.get(frozenset((first.heading["htsno"], second.heading["htsno"])))
            if rule is None or first.heading["htsno"] in dropped or second.heading["htsno"] in dropped:
                continue
            if claim == second.heading["htsno"]:
                kept = second
            elif claim == first.heading["htsno"]:
                kept = first
            elif claim == "lower":
                kept = second if second.points < first.points else first
            else:
                kept = second if second.points > first.points else first
            other = second if kept is first else first
            how = ("named" if claim == kept.heading["htsno"] else "the %s of the two" % claim)
            dropped[other.heading["htsno"]] = (
                "one of the two: the importer claims heading %s (%s) instead; %s, %s: \u201c%s\u201d" % (
                    kept.heading["htsno"], how, rule["citation"], rule["clause"], rule["quote"]))
    return [layer if layer.heading["htsno"] not in dropped else
            Layer(layer.heading, 0.0, dropped[layer.heading["htsno"]], counted=False) for layer in out]


def _quota(store, out, split):
    """The chosen list layers with the quota heading and the passenger-vehicle list it lowers replaced by two lines
    at the place of the first of them: the quota heading's points on the cars within the quota and the list's on the
    cars beyond it, each over all the vehicles (quota.Split). Unchanged when split is None."""
    if split is None:
        return out
    numbers = {split.heading: "within", LIST_HEADING: "beyond"}
    by_number = {h["htsno"]: h for h in store.headings if h["htsno"] in numbers}
    taken, placed = [], False
    for layer in out:
        if layer.heading["htsno"] not in numbers:
            taken.append(layer)
            continue
        if placed:
            continue
        placed = True
        for number, part in numbers.items():
            heading = by_number[number]
            count = split.within if part == "within" else split.beyond
            taken.append(Layer(heading, heading["points"] * count / split.vehicles,
                               split.why(part, heading["points"]), quota=split, quota_part=part))
    return taken


LIST_HEADING = "9903.94.01"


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
