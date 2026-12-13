"""Any number of product lists at once: the exclusive parts of a set of lists and what a good in each part pays.

A set of n lists cuts the trade on any of them into 2^n - 1 exclusive parts: the goods on exactly these lists of the
set and on no other list of it. A part is written as a bitmask over the set's lists in number order: the lowest
heading is bit 1, the next 2, then 4, 8 and 16. A good on lists 1, 2 and 4 of a set of four is in part 1 + 2 + 8 = 11.
Each good sits in one part only, so the parts add up to the trade on any list of the set with nothing counted twice.

What a good in a part pays comes from the pair rules of the dbt model int_list_pair_rules (the proclamations' rules
of the seed stacking_rules first, then the headings' exceptions and the notes' "not subject to"), folded over the
lists of the part. The dbt models int_list_set_parts and list_set_overlap fold them in SQL; the Spark job
tariffatlas/spark/list_sets.py and the country page fold them here, and the tests hold the two to each other.

    fold(part, rules)          the rule of one part: on_part, charged, one_of, cap_heading
    points(rule, effective)    what a good in the part pays above column 1, from each list's effective points
    claimed(claim, pair, eff)  which heading of a 'one of the two' pair the importer claims

Where a good is on two lists that pay "one of the two" (Proclamation 10984, clauses (9) and (12): passenger vehicles
against trucks, car parts against truck parts), the importer of record declares which heading applies. The claim is
'higher' (the larger rate, the most the good could owe, and what the app charged before it could be chosen), 'lower'
(the smaller, what an importer who may choose would declare) or a heading number (that heading wherever it is one of
the pair, the larger elsewhere).
"""
from itertools import combinations

CLAIMS = ("higher", "lower")
RULES = ("one only", "all add", "the others add", "one of the two", "one of two, plus the others", "cap, then add",
         "not settled")


def members(mask, headings):
    """The headings of a part: those of `headings` (the set, in number order) whose bit is in `mask`."""
    return tuple(h for i, h in enumerate(headings) if mask >> i & 1)


def mask_of(part, headings):
    """The bitmask of a part (some headings of the set) over the set's headings in number order."""
    return sum(1 << headings.index(h) for h in part)


def masks(n):
    """The 2^n - 1 parts of a set of n lists, smallest first: 1, 2, 3, ..."""
    return range(1, 1 << n)


def fold(part, rules):
    """{on_part, charged, one_of, cap_heading} of a part (headings in number order); rules: {(a, b): on_both} of
    int_list_pair_rules, a before b in number order, 'A only' keeping a and 'B only' keeping b.

    A list is not charged when another list of the part leaves it out ('A only' or 'B only' against it). The rest:
    'not settled' when any pair of the part is, when every list is left out, or when the lists charged have more than
    one 'one of the two' pair, more than one 'cap, then add' pair, or one of each; else 'one only', 'one of the two'
    (or 'one of two, plus the others' with more charged), 'cap, then add', 'all add' or 'the others add' (one left
    out). one_of: the two headings of a 'one of the two' pair among those charged; cap_heading: the cap of a
    'cap, then add' pair."""
    part = tuple(sorted(part))
    pairs = [(a, b, rules[a, b]) for a, b in combinations(part, 2)]
    left_out = {a for a, b, rule in pairs if rule == "B only"} | {b for a, b, rule in pairs if rule == "A only"}
    charged = tuple(h for h in part if h not in left_out)
    among = [(a, b, rule) for a, b, rule in pairs if a in charged and b in charged]
    one_of = [(a, b) for a, b, rule in among if rule == "one of the two"]
    caps = [a for a, b, rule in among if rule == "cap, then add"]
    if (any(rule == "not settled" for _, _, rule in pairs) or not charged or len(one_of) > 1 or len(caps) > 1
            or (one_of and caps)):
        on_part = "not settled"
    elif len(charged) == 1:
        on_part = "one only"
    elif one_of:
        on_part = "one of two, plus the others" if len(charged) > 2 else "one of the two"
    elif caps:
        on_part = "cap, then add"
    else:
        on_part = "all add" if len(charged) == len(part) else "the others add"
    return {"on_part": on_part, "charged": charged, "one_of": one_of[0] if len(one_of) == 1 else (),
            "cap_heading": caps[0] if len(caps) == 1 else ""}


def claimed(claim, pair, effective):
    """The heading of a 'one of the two' pair (two headings) the importer claims: the named heading when claim is one
    of the pair, the one of smaller points when claim is 'lower', else the one of larger points (of equal points, the
    first). effective: {heading: points}."""
    first, second = pair
    if claim in pair:
        return claim
    if claim == "lower":
        return second if effective[second] < effective[first] else first
    return second if effective[second] > effective[first] else first


def points(rule, effective, claim="higher"):
    """Points a good in a part pays above its column 1 rate: the lists charged added, less the one of a mutually
    exclusive pair the importer does not claim (claimed: by default the larger is charged); the largest list of the
    part where on_part is 'not settled'. effective: {heading: points above column 1} of every list of the part
    (impact.effective_extra: a rate of kind 'total' adds max(0, points - column 1), a cap the same, so the others come
    on top of it)."""
    if rule["on_part"] == "not settled":
        return max(effective.values())
    total = sum(effective[h] for h in rule["charged"])
    if rule["one_of"]:
        kept = claimed(claim, tuple(rule["one_of"]), effective)
        total -= sum(effective[h] for h in rule["one_of"] if h != kept)
    return total


def without(part, heading):
    """The part with one heading taken out: where a good of the part does not meet the stated condition of that
    heading's list, it is on the other lists of the part only (empty when the part was that list alone)."""
    return tuple(h for h in part if h != heading)


def effective(rate_kind, points_, column_1):
    """The points a list adds above a good's column 1 rate (in percent): an additive rate its points, a rate of kind
    'total' max(0, points - column 1)."""
    return max(0.0, points_ - column_1) if rate_kind == "total" else points_
