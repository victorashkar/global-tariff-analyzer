"""Turns the stored figures for one country into a scenario, its effects and who is exposed."""
from . import impact, list_sets
from .customs.stacking import EXCEPTED_LISTS, SECTION_232_EXCEPTION, named_exceptions
from .store import TRIPLE_PARTS, US, WORLD

# Which French-library industry makes, sells or uses each WITS product group in the US.
# This mapping is an assumption of the project: WITS groups and industry portfolios
# are built for different purposes, and several groups belong to two industries.
PRODUCERS = {
    "Animal": ["NoDur"], "Vegetable": ["NoDur"], "Food Products": ["NoDur"], "Minerals": ["Other"],
    "Fuels": ["Enrgy"], "Chemicals": ["Chems", "Hlth"], "Plastic or Rubber": ["Manuf"],
    "Hides and Skins": ["NoDur"], "Wood": ["Manuf"], "Textiles and Clothing": ["NoDur"],
    "Footwear": ["NoDur"], "Stone and Glass": ["Manuf"], "Metals": ["Manuf"],
    "Mach and Elec": ["BusEq", "Manuf"], "Transportation": ["Durbl", "Manuf"],
    "Miscellaneous": ["Durbl", "Other"]}
BUYERS = {
    "Animal": ["NoDur", "Shops"], "Vegetable": ["NoDur", "Shops"], "Food Products": ["Shops"],
    "Minerals": ["Manuf"], "Fuels": ["Enrgy", "Utils"], "Chemicals": ["Hlth", "Manuf"],
    "Plastic or Rubber": ["Manuf"], "Hides and Skins": ["Shops"], "Wood": ["Manuf", "Other"],
    "Textiles and Clothing": ["Shops"], "Footwear": ["Shops"], "Stone and Glass": ["Other"],
    "Metals": ["Manuf", "Durbl"], "Mach and Elec": ["BusEq", "Shops"],
    "Transportation": ["Durbl", "Shops"], "Miscellaneous": ["Shops"]}

DISCLAIMER = ("This is an analysis with stated assumptions, for learning. It is not a forecast and "
              "not investment advice.")


def default_heading(store, iso3):
    """The country-wide heading used for the starting scenario, or None.

    Where two country-wide headings name one country, the stored text does not settle
    whether they add up, so the larger one is used and both are shown.
    """
    headings = store.country_wide(iso3)
    return max(headings, key=lambda h: h["points"]) if headings else None


def starting_duty(store, iso3, points):
    """(heading or None, kind, points, basis). points=None uses the live country-wide heading."""
    if points is not None:
        return None, "additive", points, "rate you entered"
    heading = default_heading(store, iso3)
    if heading is None:
        return None, "additive", 0.0, "no live country-wide heading names this country"
    return heading, heading["kind"], heading["points"], "heading %s" % heading["htsno"]


def usable_rate(row):
    """(old rate in percent, which measure) preferring the applied trade-weighted average."""
    for field in ("ahs_weighted", "ahs_simple"):
        if row[field] is not None:
            return row[field], field
    return None, None


def excepted_groups(heading):
    """{product group: reason} that the heading's own action does not reach.

    The exception for section 232 goods covers articles of steel, aluminum and copper, which
    are nearly all of the WITS group Metals. It also covers passenger vehicles and wood products, but
    the groups Transportation, Wood and Miscellaneous hold much else (aircraft, pulp, paper, metal
    furniture) and stay in, charged on their share off those lists only (vehicles_wood_fields).
    """
    number = SECTION_232_EXCEPTION.get(heading["program"]["id"]) if heading else None
    if number is None:
        return {}
    return {"Metals": "heading %s keeps steel, aluminum and copper goods out of this action; they pay "
                      "section 232 duties instead" % number}


# Share of the trade on a conditional list taken to meet the condition where no range is drawn (the
# diversion pages): the centre of impact.US_IMPORTS["condition_met"].
CONDITION_MET = impact.US_IMPORTS["condition_met"].mid


# The section 232 headings whose goods a country-wide heading leaves out by an exception heading of
# SECTION_232_EXCEPTION (9903.05.90: "passenger vehicles ... and light trucks; ... wood products") and whose code
# lists name 8- and 10-digit lines that trade by 6-digit code cannot separate: passenger vehicles and light trucks
# (US note 33(b)) and the three wood-product lists (note 37(b), (d) and (f)). The dbt model int_vehicles_wood_lines
# names the same four headings.
VEHICLES_WOOD_HEADINGS = ("9903.94.01", "9903.76.01", "9903.76.02", "9903.76.03")


def vehicles_wood_fields(store, iso3, heading):
    """{product group: {vehicles_wood_share, off_vehicles_wood, ...}} of the mart vehicles_wood_off_lists: the share
    of each group's trade on the passenger-vehicle and wood-product lists (each 6-digit code split by Census's
    10-digit lines) and the share off them, which the country-wide duty reaches. {} when the heading does not leave
    section 232 goods out (it has no exception heading in SECTION_232_EXCEPTION) or the mart has no row."""
    if heading is None or heading.get("program", {}).get("id") not in SECTION_232_EXCEPTION:
        return {}
    rows = store.vehicles_wood(iso3) if hasattr(store, "vehicles_wood") else {}
    return {group: {"vehicles_wood_share": 1.0 - row["off_lists_share"], "off_vehicles_wood": row["off_lists_share"],
                    "vehicles_usd": row["vehicles_usd"], "wood_usd": row["wood_usd"],
                    "vehicles_wood_year": row["census_year"]}
            for group, row in rows.items()}


def off_vehicles_wood(on_share, removed=0.0):
    """Share of the trade the country-wide duty still charges that is off the passenger-vehicle and wood lists.
    on_share: the group's share on those lists; removed: the share of the group already cut out as a listed slice
    of one of those lists the country-wide duty does not stack on (the scenario's own list part), so not charged
    twice nor taken out twice. Of the rest, 1 - removed, what is still on the lists is on_share - removed:

        off = 1 - max(0, on_share - removed) / (1 - removed)

    With no list part this is 1 - on_share."""
    rest = 1.0 - removed
    if rest <= 1e-12:
        return 1.0
    return 1.0 - max(0.0, on_share - removed) / rest


def with_vehicles_wood(group, removed=0.0):
    """The group with off_vehicles_wood set for the listed share already removed (off_vehicles_wood above); the
    group unchanged when it has no share on the lists."""
    if "vehicles_wood_share" not in group:
        return group
    return dict(group, off_vehicles_wood=off_vehicles_wood(group["vehicles_wood_share"], removed))


def code_coverage(store, iso3, heading):
    """{product group: shares} of the heading's reach, from data/comtrade/covered_shares.csv.

    That file is written by the Spark job tariffatlas/spark/covered_shares.py from US imports by HTS code and
    the lists of notes 50 and 52. For each group: cover_high, the share left once the lists that the code
    alone decides are taken out, and cover_low, the share left if every conditional list (civil aircraft,
    pharmaceutical use, USMCA) were met as well. {} when the file has no row for this partner and heading:
    then the flat coverage assumption applies. cover_basis says how the group's codes were measured: '10-digit
    lines' (Canada and Mexico: the dollars of the listed lines in Census's monthly files of every chapter, lines_share
    of the group's trade) or 'even split' (each code's trade split evenly over its 8-digit subheadings).

    Where the heading leaves section 232 goods out (every country-wide heading stored does, by 9903.05.07 or
    9903.05.90), the groups holding chapters 44, 87 and 94 also carry the share on the passenger-vehicle and wood
    lists and off them (vehicles_wood_fields): impact.group_coverage charges the country-wide duty on the share off
    them only, since those goods pay their own section 232 heading instead.
    """
    if heading is None:
        return {}
    off = vehicles_wood_fields(store, iso3, heading)
    return {group: {"cover_high": row["covered_share"], "cover_low": row["covered_share_if_conditions_met"],
                    "code_trade": row["imports_usd"], "code_year": row["year"], "cover_basis": row.get("basis", "even split"),
                    "lines_share": row.get("lines_usd", 0.0) / row["imports_usd"] if row["imports_usd"] else 0.0,
                    **off.get(group, {})}
            for group, row in store.covered_shares(iso3, heading["htsno"]).items()}


# The window of months the country page and the two diversion pages read the USMCA claimed share over (the dbt
# mart usmca_claimed_share_recent): one full year, the latest 12 months held. Claims have moved a lot since 2025
# (Canada's fell from 84.4% of its trade in December 2025 to 69.4% in October 2026), so pooling every month gives
# old months as much say as the latest; a full year still counts each calendar month once. The pages also show
# the lost sales (or diverted trade) under every month pooled and under the weighted window, each with its share.
SCENARIO_WINDOW = "latest 12 months"
USMCA_WINDOWS = ("all months", "latest 12 months", "weighted")


def usmca_scope(part, second):
    """Which trade of the mart usmca_claimed_share_recent the scenario's USMCA condition is read on: the trade
    the country-wide duty can reach and the condition can lift. With no product list, the trade off note 52's
    unconditional lists (CLAIMS_OFF_LISTS: goods on them owe no country-wide duty, claimed or not); with one list,
    the trade off that list; with two, the trade off both ('A+B', the lower heading first)."""
    if part and second:
        return "+".join(sorted((part["heading"], second["heading"])))
    return part["heading"] if part else CLAIMS_OFF_LISTS


def with_claims(cover, claims, scope):
    """cover (code_coverage) with each group's USMCA claims added where the mart has the group: claimed_share
    replaces the condition_met assumption for that group (impact.group_coverage). claimed_months: the months of
    Census imports the share is of."""
    out = {}
    for group, shares in cover.items():
        row = claims.get(group)
        out[group] = shares if row is None else dict(
            shares, claimed_share=row["claimed_share"], claimed_usd=row["claimed_usd"],
            claimed_base_usd=row["imports_usd"], claimed_scope=scope, claimed_months=row.get("months", ""))
    return out


def usmca_windows(store, iso3, inbound, kind, points, excepted, cover, part, second, pair, scope):
    """[{window, months, weighting, claimed_usd, imports_usd, share, lost_sales, used}] for each window of
    USMCA_WINDOWS: the central lost sales of the import side with every group's claimed share read over that window
    of months, on the same scope, and the share over the groups the scenario reaches with a claimed share (claimed
    dollars over imports, both as the mart weighs them). used is true for SCENARIO_WINDOW, the one the page's
    figures use. A window the mart has no row for is left out."""
    out = []
    for window in USMCA_WINDOWS:
        claims = store.usmca_recent(iso3, scope, window)
        if not claims:
            continue
        groups, _ = build_groups(inbound, kind, points, excepted, with_claims(cover, claims, scope), part, second,
                                 pair)
        rows = [claims[g["group"]] for g in groups if "claimed_share" in g]
        claimed, imports = sum(r["claimed_usd"] for r in rows), sum(r["imports_usd"] for r in rows)
        first = next(iter(claims.values()))
        out.append({"window": window, "months": first["months"], "weighting": first["weighting"],
                    "claimed_usd": claimed, "imports_usd": imports, "share": claimed / imports if imports else None,
                    "lost_sales": impact.central(groups, import_ranges(groups))["lost_sales"],
                    "used": window == SCENARIO_WINDOW})
    return out


def import_ranges(groups):
    """The assumptions of the import side: impact.US_IMPORTS, less condition_met when every group with code-level
    shares has its own claimed share (Canada and Mexico), so that no range is drawn or shown for it. A group whose
    covered share is the same whether or not the conditions are met (Fuels, which note 52's lists take whole) needs
    none: the condition changes nothing there."""
    coded = [g for g in groups if "cover_high" in g and g["cover_high"] != g["cover_low"]]
    if coded and all("claimed_share" in g for g in coded):
        return {k: r for k, r in impact.US_IMPORTS.items() if k != "condition_met"}
    return impact.US_IMPORTS


def covered(group, coverage):
    """(share of the group the duty reaches, where it comes from) at the central condition_met."""
    if "cover_high" in group:
        return impact.group_coverage(group, coverage, CONDITION_MET), "trade by code"
    return coverage, "assumed"


def read_share(text):
    """The share of a stated list's trade that meets its condition, from the percent typed in the form field
    'Share meeting the condition': None when the field is not sent at all (a link from before the field existed,
    taken as all of it), else a fraction from 0 to 1. Raises ValueError naming the field when it is empty, not a
    number or outside 0 to 100."""
    if text is None:
        return None
    cleaned = text.strip().rstrip("%").strip()
    if not cleaned:
        raise ValueError("Share meeting the condition: enter a percent from 0 to 100 (the share of the listed "
                         "trade the condition holds for).")
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError("Share meeting the condition: %r is not a number; enter a percent from 0 to 100." % text)
    if not 0 <= value <= 100:
        raise ValueError("Share meeting the condition: %s%% is outside 0 to 100." % cleaned)
    return value / 100


def read_claim(text, headings=()):
    """The heading an importer claims where a good on two chosen lists pays 'one of the two' (list_sets.claimed):
    'higher' (the default, and the reading when the field is blank), 'lower', or one of the headings chosen. Raises
    ValueError naming the field for anything else."""
    claim = (text or "").strip().lower() or "higher"
    if claim in list_sets.CLAIMS or claim in headings:
        return claim
    raise ValueError("Heading claimed: %r is not 'higher', 'lower' or one of the lists chosen (%s)."
                     % (text, ", ".join(headings) or "none chosen"))


def list_part(store, iso3, heading, heading_points=None, country_wide=None, stated=False, share=1.0):
    """The product-list part of a scenario: the live list heading chosen, its rate and, per group, the share of
    the partner's trade its list names (store.list_parts, from the dbt mart scenario_list_coverage).

    A list whose note gives a condition no code can show (part["statement"]: parts certified for US truck
    production, 9903.74.09) is taken only when the user states it (stated); share is then the part of the listed
    trade that meets the condition (0 to 1, all of it by default), condition_share on the part. The rest of that
    trade is charged as if off the list: by the other lists chosen, or by the country-wide duty alone.

    points: the heading's own rate unless heading_points is given. stacks: whether the country-wide duty is also
    charged on the listed goods. The section 232 lists are kept out of the country-wide actions by the exception
    headings of SECTION_232_EXCEPTION, so there it does not; the section 301 lists on China stack."""
    part = store.list_part(iso3, heading)
    if part is None:
        raise ValueError("No live product list in the stored data reaches %s under heading %s."
                         % (store.name(iso3), heading))
    if part.get("statement") and not stated:
        raise ValueError("Heading %s applies only to goods the user states meet its note: \"%s\" Tick the box to "
                         "state it, or choose another list." % (heading, part["statement"]))
    points = part["points"] if heading_points is None else heading_points
    if points < 0 or points > 1000:
        raise ValueError("The list duty must be between 0 and 1000 points.")
    wide = country_wide["program"]["id"] if country_wide else None
    stacks = not (part["program_id"] in EXCEPTED_LISTS and wide in SECTION_232_EXCEPTION)
    share = 1.0 if share is None else share
    if not 0 <= share <= 1:
        raise ValueError("Share meeting the condition: %g%% is outside 0 to 100." % (share * 100))
    return dict(part, points=points, stacks=stacks, typed=heading_points is not None,
                stated=bool(part.get("statement")), condition_share=share if part.get("statement") else 1.0)


def list_pair(store, iso3, first, second):
    """Two product-list parts at once: the second part, chosen with list_part, beside the first, and their
    overlap (store.list_overlap, from the dbt mart list_pair_overlap). The pair carries what a good on both
    lists pays: a proclamation's rule where one sets it (the seed stacking_rules; truck parts against car parts),
    else both rates added, or the rate of one heading alone when the other's text excepts it or its own note says
    its goods are not subject to the other, or one of the two when the note makes them mutually exclusive (the
    one the importer claims, both_points); where nothing settles it, the larger rate, said so on the page. A list
    taken on a stated condition is paired where the mart pairs it, which it does only where a proclamation settles
    what a good on both pays (the certified drones of note 43(d) against the car parts list)."""
    if second["heading"] == first["heading"]:
        raise ValueError("Choose two different product lists.")
    overlap = store.list_overlap(iso3, first["heading"], second["heading"])
    stated = next((p["heading"] for p in (first, second) if p.get("stated")), None)
    if overlap is None and stated:
        raise ValueError("Heading %s is taken on a stated condition, and the stored marts pair such a list only where "
                         "a proclamation settles what a good on both lists pays; none does for headings %s and %s. "
                         "Take it alone or with another list." % (stated, first["heading"], second["heading"]))
    if overlap is None:
        raise ValueError("The stored data has no trade of %s on either list of headings %s and %s."
                         % (store.name(iso3), first["heading"], second["heading"]))
    return dict(overlap, stacks=first["stacks"] and second["stacks"])


def claimed_points(claim, headings, points):
    """The points of the heading of a 'one of the two' pair the importer claims (list_sets.claimed): headings and
    points of the pair, in the same order."""
    effective = dict(zip(headings, points))
    return effective[list_sets.claimed(claim, tuple(headings), effective)]


def both_points(pair, first_points, second_points, claim="higher", headings=None):
    """Points a good on both lists pays, by the pair's rule. 'one of the two': the heading the importer claims
    (claim: 'higher', 'lower' or a heading of the pair; headings: the pair's, by default pair's first and second),
    the same either way for truck and car parts at 25 each, but not for a Japanese or EU electric truck of 8704.60
    (25 as a truck, 15% in all as a passenger vehicle); 'not settled': the larger. 'cap, then add': the points are
    those above the ordinary rate (impact.effective_extra), so the cap's are already max(0, cap - ordinary) and the
    other's come on top of them."""
    if pair["on_both"] == "one of the two":
        names = headings or (pair.get("first", "first"), pair.get("second", "second"))
        return claimed_points(claim, names, (first_points, second_points))
    return {"both add": first_points + second_points, "first only": first_points, "second only": second_points,
            "cap, then add": first_points + second_points,
            "not settled": max(first_points, second_points)}[pair["on_both"]]


def list_triple(store, iso3, first, second, third):
    """Three product-list parts at once: the third, chosen with list_part, beside the first two, and the seven
    parts their lists cut each group's trade into (store.list_triple, from the dbt mart list_triple_overlap). Each
    pair of the three pays its own rule (as list_pair), and a good on all three the rule the mart reads from the
    three pairs (on_all_three): a heading another of the three leaves out is not charged, the others add, one of a
    mutually exclusive pair is charged (the one the importer claims), or a cap comes first."""
    headings = [first["heading"], second["heading"], third["heading"]]
    if len(set(headings)) < 3:
        raise ValueError("Choose three different product lists.")
    triple = store.list_triple(iso3, *headings)
    if triple is None:
        raise ValueError("Headings %s, %s and %s name no good of %s in common in the stored data (or a pair of them "
                         "is not one the stored rules settle), so a third list adds nothing two at a time would not "
                         "show; choose two of them." % (*headings, store.name(iso3)))
    return dict(triple, kind="triple", parts=(first, second, third),
                stacks=first["stacks"] and second["stacks"] and third["stacks"])


def all_three_points(triple, points, claim="higher"):
    """Points a good on all three lists pays, by the set's rule; points: the three effective points in the order
    chosen. The headings charged add (a cap's points are already those above the ordinary rate, so the others come
    on top of them), less the one of a 'one of the two' pair the importer does not claim (the smaller by default,
    so the larger is charged, as for two lists). 'not settled': the largest of the three."""
    if triple["on_all_three"] == "not settled":
        return max(points)
    total = sum(points[r] for r in triple["charged"])
    if triple["one_of"]:
        names = [triple["headings"][r] for r in triple["one_of"]]
        kept = claimed_points(claim, names, [points[r] for r in triple["one_of"]])
        total -= sum(points[r] for r in triple["one_of"]) - kept
    return total


def triple_slices(triple, group, parts, old_percent, claim="higher"):
    """[(roles, share, rate, stacks)] of one group's seven parts (store.TRIPLE_PARTS: each list only, each pair only,
    all three), [] when the mart has no row for the group. A part on one list pays that list's points, a part on two
    the pair's rule (both_points), a part on all three all_three_points. parts: the three list parts in the order
    chosen (points, rate_kind, stacks)."""
    row = triple["groups"].get(group)
    if not row:
        return []
    points = [impact.effective_extra(p["points"], p["rate_kind"], old_percent) for p in parts]
    return [(roles, row["parts"][roles]["share"], triple_paid(triple, roles, points, claim) / 100,
             all(parts[r]["stacks"] for r in roles)) for roles in TRIPLE_PARTS]


def triple_paid(triple, roles, points, claim="higher"):
    """The points a good on the lists of roles (one, two or all three of a set of three) pays."""
    if len(roles) == 1:
        return points[roles[0]]
    if len(roles) == 2:
        return both_points({"on_both": triple["rules"][roles]}, points[roles[0]], points[roles[1]], claim,
                           (triple["headings"][roles[0]], triple["headings"][roles[1]]))
    return all_three_points(triple, points, claim)


def list_set(store, iso3, parts):
    """Four or more product-list parts at once (parts: list_part's, in the order chosen) and the exclusive parts their
    lists cut each group's trade into (store.list_set, from the dbt mart list_set_overlap): 15 for four lists, 31 for
    five. A good in a part pays the pair rules folded over the part's lists (list_sets.fold, as the mart folds them):
    a list another of the part leaves out is not charged, the others add, one of a mutually exclusive pair is
    charged (the one the importer claims), or a cap comes first."""
    headings = [p["heading"] for p in parts]
    if len(set(headings)) < len(headings):
        raise ValueError("Choose %d different product lists." % len(headings))
    found = store.list_set(iso3, headings)
    if found is None:
        raise ValueError("Headings %s name no good of %s in common in the stored data (or a pair of them is not one "
                         "the stored rules settle), so list %d adds nothing fewer lists would not show; choose fewer "
                         "of them." % (", ".join(headings), store.name(iso3), len(headings)))
    return dict(found, kind="set", parts=tuple(parts), stacks=all(p["stacks"] for p in parts))


def set_slices(found, group, parts, old_percent, claim="higher"):
    """[(roles, share, rate, stacks)] of one group's exclusive parts (list_set), [] when the mart has no row for the
    group. A part's rate is list_sets.points of its rule with each list's effective points (impact.effective_extra:
    a rate of kind 'total' adds what it is above the group's ordinary rate)."""
    row = found["groups"].get(group)
    if not row:
        return []
    points = [impact.effective_extra(p["points"], p["rate_kind"], old_percent) for p in parts]
    return [(roles, row["parts"][roles]["share"], set_paid(found, roles, points, parts, claim) / 100,
             all(parts[r]["stacks"] for r in roles)) for roles in found["combos"] if roles in row["parts"]]


def set_paid(found, roles, points, parts, claim="higher"):
    """The points a good in the part of roles pays (list_sets.points of the part's rule). A claimed heading is turned
    into its role, as the set's rules name roles. A part no group of the set has trade in has no rule in the mart:
    one list alone pays its own points; more, the largest (as 'not settled')."""
    rule = found["rules"].get(roles)
    if rule is None:
        rule = {"on_part": "one only" if len(roles) == 1 else "not settled", "charged": roles, "one_of": ()}
    headings = [p["heading"] for p in parts]
    key = headings.index(claim) if claim in headings else claim
    return list_sets.points(rule, {r: points[r] for r in roles}, key)


def meet_condition(slices, stated, share, paid, paired=None):
    """The slices [(roles, share, rate, stacks)] with the part of a list taken on a stated condition that does not
    meet it moved off that list. stated: the role of that list (None: no such list, slices unchanged); share: the
    part of its listed trade that meets the condition; paid(roles) -> (rate, stacks) of the other lists of a part.
    paired(roles) -> (share of the group, rate, stacks) of the slice's goods that fall to the list's paired heading
    when they do not meet the condition (int_condition_pairs: an uncertified drone to 9903.08.21 or 9903.08.22), or
    None where no paired heading names any of them.

    Each part on the stated list splits: share of it stays and pays the part's rule; of the 1 - share that does not
    meet the condition, the goods a paired heading names pay that heading (with the other lists of the part, by the
    paired heading's rule with them), and the rest is on the other lists of the part only and pays theirs, or, where
    the part was the stated list alone, leaves the lists and pays the country-wide duty with the rest of the group.
    At share 1 nothing moves; at 0 the stated list is charged on nothing. A paired slice's roles are the other lists
    of the part after PAIRED, so that code reading the roles of the lists skips it."""
    if stated is None or share >= 1:
        return slices
    out = []
    for roles, part, rate, stacks in slices:
        if stated not in roles:
            out.append((roles, part, rate, stacks))
            continue
        if share > 0:
            out.append((roles, part * share, rate, stacks))
        rest = tuple(r for r in roles if r != stated)
        found = paired(roles) if paired else None
        on_paired = min(found[0], part) if found else 0.0
        if on_paired > 0:
            out.append((PAIRED + rest, on_paired * (1 - share), found[1], found[2]))
        if rest and part - on_paired > 0:
            out.append((rest, (part - on_paired) * (1 - share), *paid(rest)))
    return out


# The first role of a slice charged at a stated list's paired heading (meet_condition): no list of the scenario.
PAIRED = ("paired",)


def list_roles(roles):
    """The roles of the scenario's lists in a slice's roles (without PAIRED)."""
    return tuple(r for r in roles if r != PAIRED[0])


def paired_points(points, lower, claim="higher"):
    """The points of the heading a good falls to when it does not meet a list's condition: where two headings could
    take it ('one of the two', a drone code with thermal imaging or without), the lower when the importer claims
    'lower', else the higher (the mart's paired_points and paired_points_lower)."""
    if claim == "lower" and lower is not None:
        return lower
    return points or 0.0


def paired_paid(rule, paired, other, claim="higher"):
    """Points a good under a list's paired heading pays beside one other list of its part (other: that list's
    effective points), by the paired heading's rule with it (int_condition_pair_rules): 'both add' and 'cap, then add'
    add the two, 'paired only' and 'other only' charge one, 'one of the two' the one the importer claims (the higher
    unless 'lower'), 'not settled' the larger."""
    if rule == "paired only":
        return paired
    if rule == "other only":
        return other
    if rule == "one of the two":
        return min(paired, other) if claim == "lower" else max(paired, other)
    if rule in ("both add", "cap, then add"):
        return paired + other
    return max(paired, other)


def with_quota(slices, role, within, quota_points, rate_of):
    """The slices with the goods of a list's tariff-rate quota that fit within it charged at the quota's points in
    place of the list's (note 33(i): the UK's cars, 7.5 within 100,000 vehicles a year, 25 beyond). role: the role of
    the quota's list (None: slices unchanged); within(roles) -> the share of the group of the slice's goods within
    the quota; rate_of(roles, points) -> (rate, stacks) of the slice's rule with the quota list at those points."""
    if role is None:
        return slices
    out = []
    for roles, part, rate, stacks in slices:
        inside = min(within(roles), part) if role in roles else 0.0
        if inside > 0:
            out.append((roles, inside, *rate_of(roles, quota_points)))
        if part - inside > 0 or inside <= 0:
            out.append((roles, part - inside, rate, stacks))
    return out


def single_extras(part, row, points, met, old_percent):
    """The fields one list adds where its goods are not all charged at its own rate: the paired heading of a list
    taken on a stated condition (the share that does not meet it and that a paired heading names, paired_share, at
    paired_points, with uncertified_share, all of the listed share that does not meet it), and a list's tariff-rate
    quota for the partner (within_quota_share at quota_points, the rest of the list at its own points). Either gives
    list_slices, the slices impact charges in place of the one of list_share; {} where neither applies."""
    imports = row["imports_usd"]
    slices, out = [], {}
    if part.get("stated") and met < 1 and (row.get("paired_usd") or 0) > 0 and imports:
        paired = paired_points(row.get("paired_points"), row.get("paired_points_lower"), part.get("claim", "higher"))
        paired_share = row["covered_share"] * min(1.0, row["paired_usd"] / row["covered_usd"]) * (1 - met)
        out.update(paired_share=paired_share, paired_points=paired, paired_headings=row.get("paired_headings", ""),
                   paired_rate_share=paired_share * paired / 100, uncertified_share=row["covered_share"] * (1 - met))
        slices = [(row["covered_share"] * met, points / 100, part["stacks"]),
                  (paired_share, paired / 100, part["stacks"])]
        out["slice_names"] = ["meeting the condition", "under " + (row.get("paired_headings") or "the paired heading")]
    elif part.get("stated") and met < 1:
        out.update(paired_share=0.0, paired_points=None, paired_headings=row.get("paired_headings", ""),
                   paired_rate_share=0.0, uncertified_share=row["covered_share"] * (1 - met))
    within = row.get("within_quota_usd") or 0.0
    if within > 0 and imports and not slices:
        quota = impact.effective_extra(row["quota_points"], row.get("quota_rate_kind") or "additive", old_percent)
        inside = row["covered_share"] * min(1.0, within / row["covered_usd"])
        out.update(within_quota_share=inside, quota_points=quota, quota_heading=row.get("quota_heading", ""),
                   quota_fill=row.get("quota_fill"), quota_list_points=points, quota_list_share=row["covered_share"],
                   quota_year=row.get("quota_year"), quota_months=row.get("quota_months") or "")
        slices = [(inside, quota / 100, part["stacks"]), (row["covered_share"] - inside, points / 100, part["stacks"])]
        out["slice_names"] = ["within the quota of %s" % row.get("quota_heading", ""), "beyond the quota"]
    if slices:
        kept = [i for i, s in enumerate(slices) if s[0] > 0]
        out["list_slices"] = [slices[i] for i in kept]
        out["slice_names"] = [out["slice_names"][i] for i in kept]
    return out


def takes_out(part):
    """Whether a list part is one of the passenger-vehicle and wood lists (VEHICLES_WOOD_HEADINGS) that the
    country-wide duty does not stack on: its listed slice is then the trade the vehicles and wood shares take out
    of the country-wide duty already (off_vehicles_wood)."""
    return part["heading"] in VEHICLES_WOOD_HEADINGS and not part["stacks"]


def pair_paired(pair, row, stated, points, parts, claim):
    """paired(roles) for meet_condition on two lists (list_pair): the share of the group, rate and stacks of the goods
    of a part with the stated list that fall to its paired heading, from the mart's dollars of that part
    (row["paired"]); beside the other list, the paired heading's rule with it (pair["paired_on_both"]). None where no
    list of the pair is stated."""
    if stated is None or not row.get("paired"):
        return None
    side = pair["stated_side"]
    other = 1 - stated

    def found(roles):
        key = "both" if len(roles) == 2 else side + "_only"
        usd, high, low = row["paired"].get(key, (0.0, None, None))
        if not usd or high is None or not row[key + "_usd"]:
            return None
        share = row[key + "_share"] * min(1.0, usd / row[key + "_usd"])
        mine = paired_points(high, low, claim)
        if len(roles) == 1:
            return share, mine / 100, parts[stated]["stacks"]
        return (share, paired_paid(pair["paired_on_both"], mine, points[other], claim) / 100,
                parts[stated]["stacks"] and parts[other]["stacks"])
    return found


def set_paired(found, imports, stated, points, parts, claim):
    """paired(roles) for meet_condition on a set of lists (list_set): as pair_paired, from the set mart's paired
    dollars of each part and its paired_on_part ('one only' on the stated list alone, else the paired heading's rule
    with the one other list of the part)."""
    if stated is None:
        return None

    def of(roles):
        row = found.get(roles)
        if not row or not row.get("paired_usd") or row.get("paired_points") is None:
            return None
        mine = paired_points(row["paired_points"], row["paired_points_lower"], claim)
        if not imports or not row["usd"]:
            return None
        share = row["share"] * min(1.0, row["paired_usd"] / row["usd"])
        others = [r for r in roles if r != stated]
        if not others:
            return share, mine / 100, parts[stated]["stacks"]
        if len(others) > 1:
            return share, max([mine] + [points[r] for r in others]) / 100, all(parts[r]["stacks"] for r in roles)
        return (share, paired_paid(row["paired_on_part"], mine, points[others[0]], claim) / 100,
                all(parts[r]["stacks"] for r in roles))
    return of


def list_fields(part, group, old_percent, second=None, pair=None, claim=None):
    """The list fields of one group, {} when the part names none of its trade. With a second part and the pair,
    the group's trade on either list is cut into three slices (list_slices): first only, second only, both. With a
    set of three as pair (list_triple), into the seven parts of triple_slices; with a set of four or more (list_set),
    into its exclusive parts. claim: the heading the importer claims on a 'one of the two' pair (read_claim), by
    default the pair's own claim (analyse sets it), else 'higher'.

    A list taken on a stated condition charges only its condition_share of each part it is in (meet_condition);
    list_share is then the share of the group a list charges, union_share the share on any of the lists, and
    condition_share the share used."""
    if second is None:
        row = (part or {}).get("groups", {}).get(group)
        if not row or row["covered_share"] <= 0:
            return {}
        points = impact.effective_extra(part["points"], part["rate_kind"], old_percent)
        met = part.get("condition_share", 1.0)
        share = row["covered_share"] * met
        out = {"list_share": share, "list_rate": points / 100, "list_points": points,
               "list_stacks": part["stacks"], "list_codes": row["codes_named"],
               "union_share": row["covered_share"], "condition_share": met,
               "vehicles_wood_listed": share if takes_out(part) else 0.0}
        return dict(out, **single_extras(part, row, points, met, old_percent))
    claim = claim or pair.get("claim", "higher")
    parts = pair["parts"] if pair.get("kind") in ("set", "triple") else (part, second)
    points = [impact.effective_extra(p["points"], p["rate_kind"], old_percent) for p in parts]
    stated = next((i for i, p in enumerate(parts) if p.get("stated")), None)
    met = parts[stated].get("condition_share", 1.0) if stated is not None else 1.0
    paired, within, quota_role, rate_of = None, None, None, None
    if pair.get("kind") == "set":
        raw = set_slices(pair, group, parts, old_percent, claim)

        def paid(roles):
            return set_paid(pair, roles, points, parts, claim) / 100, all(parts[r]["stacks"] for r in roles)
        found = pair["groups"].get(group, {}).get("parts", {})
        paired = set_paired(found, pair["groups"].get(group, {}).get("imports_usd"), stated, points, parts, claim)
        quota_role = pair.get("quota_role") if pair.get("quota_heading") else None
        quota = impact.effective_extra(pair["quota_points"], "additive", old_percent) if quota_role is not None else 0

        def within(roles):
            row = found.get(roles)
            return row["share"] * min(1.0, row["within_quota_usd"] / row["usd"]) if row and row["usd"] else 0.0

        def rate_of(roles, _):
            at = list(points)
            at[quota_role] = quota
            return set_paid(pair, roles, at, parts, claim) / 100, all(parts[r]["stacks"] for r in roles)
    elif pair.get("kind") == "triple":
        raw = triple_slices(pair, group, parts, old_percent, claim)

        def paid(roles):
            return triple_paid(pair, roles, points, claim) / 100, all(parts[r]["stacks"] for r in roles)
    else:
        row = pair["groups"].get(group)
        both = both_points(pair, points[0], points[1], claim)
        raw = [((0,), row["first_only_share"], points[0] / 100, part["stacks"]),
               ((1,), row["second_only_share"], points[1] / 100, second["stacks"]),
               ((0, 1), row["both_share"], both / 100, pair["stacks"])] if row else []

        def paid(roles):
            return points[roles[0]] / 100, parts[roles[0]]["stacks"]
        if row:
            paired = pair_paired(pair, row, stated, points, parts, claim)
            quota_role = {"first": 0, "second": 1}.get(pair.get("quota_side"))
            quota = impact.effective_extra(pair["quota_points"], "additive", old_percent) \
                if quota_role is not None else 0
            names = {(0,): "first_only", (1,): "second_only", (0, 1): "both"}

            def within(roles):
                key = names[roles]
                usd = row[key + "_usd"]
                return row[key + "_share"] * min(1.0, row["quota"].get(key, 0.0) / usd) if usd else 0.0

            def rate_of(roles, _):
                at = [quota if i == quota_role else points[i] for i in range(2)]
                if len(roles) == 1:
                    return at[roles[0]] / 100, parts[roles[0]]["stacks"]
                return both_points(pair, at[0], at[1], claim) / 100, pair["stacks"]
    if not raw:
        return {}
    extras = {}
    if quota_role is not None:
        inside = sum(min(within(roles), share) for roles, share, _, _ in raw if quota_role in roles)
        extras.update(within_quota_share=inside, quota_points=quota,
                      quota_heading=pair.get("quota_heading", ""), quota_list_points=points[quota_role],
                      quota_list_share=parts[quota_role]["groups"].get(group, {}).get("covered_share", 0.0),
                      quota_year=parts[quota_role]["groups"].get(group, {}).get("quota_year"),
                      quota_months=parts[quota_role]["groups"].get(group, {}).get("quota_months") or "")
    charged = with_quota(raw, quota_role, within, quota, rate_of) if quota_role is not None else raw
    slices = meet_condition(charged, stated, met, paid, paired)
    if stated is not None and met < 1:
        on_paired = [(share, rate) for roles, share, rate, _ in slices if roles[:1] == PAIRED]
        rows = parts[stated].get("groups", {})
        extras.update(paired_share=sum(share for share, _ in on_paired),
                      paired_rate_share=sum(share * rate for share, rate in on_paired),
                      paired_headings=next(iter(rows.values()), {}).get("paired_headings", "") if rows else "",
                      uncertified_share=sum(share for roles, share, _, _ in raw if stated in roles) * (1 - met))
    listed = sum(share for roles, share, _, stacks in slices
                 if any(takes_out(parts[r]) for r in list_roles(roles)) and not stacks)
    common = {"list_share": sum(share for roles, share, _, _ in slices if roles[:1] != PAIRED),
              "union_share": sum(s for _, s, _, _ in raw),
              "condition_share": met, "list_slices": [(share, rate, stacks) for _, share, rate, stacks in slices],
              "vehicles_wood_listed": listed, **extras}
    if pair.get("kind") == "set":
        n = len(parts)
        by_count = {k: sum(share for roles, share, _, _ in raw if len(roles) == k) for k in range(1, n + 1)}
        every = [(share, rate) for roles, share, rate, _ in raw if len(roles) == n]
        return dict(common, list_points=points[0], by_count=by_count,
                    all_lists_share=every[0][0] if every else 0.0, all_points=every[0][1] * 100 if every else None,
                    set_slices=slices)
    if pair.get("kind") == "triple":
        shares = [share for _, share, _, _ in raw]
        return dict(common, list_points=raw[0][2] * 100, second_points=raw[1][2] * 100,
                    third_points=raw[2][2] * 100, all_points=raw[6][2] * 100, one_list_share=sum(shares[:3]),
                    two_lists_share=sum(shares[3:6]), all_three_share=shares[6])
    return dict(common, list_points=points[0], second_points=points[1], both_points=both,
                first_only_share=raw[0][1], second_only_share=raw[1][1], both_share=raw[2][1])


def condition_parts(groups, met):
    """[{group, certified_usd, uncertified_usd, paired_usd, paired_points, paired_duty_usd, off_usd}] of the groups a
    list taken on a stated condition reaches, when less than all of it meets the condition: the listed trade that
    meets it, the trade that does not, and of that the part a paired heading names (paired_usd, charged
    paired_points on the trade before any change in quantity, with any other chosen list's points on the same goods:
    paired_duty_usd) and the part none names, which pays only what goods off every list pay (off_usd)."""
    if met is None or met >= 1:
        return []
    out = []
    for g in groups:
        if "uncertified_share" not in g or not g["uncertified_share"]:
            continue
        uncertified = g["uncertified_share"] * g["imports"]
        paired = g.get("paired_share", 0.0) * g["imports"]
        duty = g.get("paired_rate_share", 0.0) * g["imports"]
        out.append({"group": g["group"], "certified_usd": uncertified * met / (1 - met),
                    "uncertified_usd": uncertified, "paired_usd": paired,
                    "paired_points": duty / paired * 100 if paired else None, "paired_duty_usd": duty,
                    "off_usd": max(0.0, uncertified - paired), "paired_headings": g.get("paired_headings", "")})
    return out


def quota_parts(groups):
    """[{group, within_usd, quota_points, within_duty_usd, beyond_usd, list_points, beyond_duty_usd, quota_year,
    quota_months}] of the groups a list's tariff-rate quota reaches: the goods of the list within the quota at the
    quota's points and the rest of the list at its own, each on the trade before any change in quantity and alone (a
    good also on another chosen list pays the pair's rule, which list_duty counts); quota_year is the year the share
    within was filled from and quota_months which of its months are Census's and which projected."""
    out = []
    for g in groups:
        if not g.get("within_quota_share"):
            continue
        within = g["within_quota_share"] * g["imports"]
        beyond = max(0.0, g.get("quota_list_share", 0.0) * g["imports"] - within)
        out.append({"group": g["group"], "quota_heading": g.get("quota_heading", ""), "within_usd": within,
                    "quota_points": g["quota_points"], "within_duty_usd": within * g["quota_points"] / 100,
                    "beyond_usd": beyond, "list_points": g.get("quota_list_points"),
                    "beyond_duty_usd": beyond * (g.get("quota_list_points") or 0.0) / 100,
                    "quota_year": g.get("quota_year"), "quota_months": g.get("quota_months") or ""})
    return out


def build_groups(table, kind, points, excepted=None, cover=None, part=None, second=None, pair=None):
    """(groups for the model, [(group, reason)] left out). cover: code_coverage, by group. part: list_part.

    A group the country-wide action excepts (Metals, under the section 232 exception) stays out, unless the
    list part names some of its trade: then it is kept with no country-wide duty and the list duty on its
    listed share. A group with a share on the passenger-vehicle and wood lists (code_coverage) is charged the
    country-wide duty off those lists only; when the list part is one of them, its listed slice is not taken out a
    second time (with_vehicles_wood)."""
    excepted, cover = excepted or {}, cover or {}
    groups, skipped = [], []
    for row in table.products():
        rate, measure = usable_rate(row)
        listed = list_fields(part, row["group"], rate, second, pair) if rate is not None else {}
        if row["group"] in excepted and not listed:
            skipped.append((row["group"], excepted[row["group"]]))
        elif not row["import_kusd"]:
            skipped.append((row["group"], "no trade reported"))
        elif rate is None:
            skipped.append((row["group"], "no tariff average reported"))
        else:
            extra = 0.0 if row["group"] in excepted else impact.effective_extra(points, kind, rate)
            groups.append(with_vehicles_wood(
                {"group": row["group"], "imports": row["import_kusd"] * 1000, "old_rate": rate / 100,
                 "extra_rate": extra / 100, "extra_points": extra, "measure": measure, **cover.get(row["group"], {}),
                 **listed}, listed.get("vehicles_wood_listed", 0.0)))
    return groups, skipped


# The columns of ordinary_rates.csv each basis reads: (simple average, weighted average, trade with an AVE).
AVERAGE_COLUMNS = {"subheading": ("simple_average_with_ave_hts8", "weighted_average_with_ave_hts8", "ave_hts8_usd"),
                   "code": ("simple_average_with_ave", "weighted_average_with_ave", "ave_usd"),
                   "ad valorem": ("simple_average", "weighted_average", None)}


def ordinary_basis(rates):
    """Which averages of one group's row of ordinary_rates.csv a scenario starts from: its scenario_basis
    ('subheading' or 'code', written by unit_values_hts8.py), else 'code' when the averages with AVE by code exist,
    else 'ad valorem'."""
    if not rates:
        return "ad valorem"
    if rates.get("scenario_basis") in ("subheading", "code"):
        return rates["scenario_basis"]
    return "code" if rates.get("weighted_average_with_ave") is not None else "ad valorem"


def groups_from_code_trade(store, iso3, kind, points, excepted=None, cover=None, part=None, second=None,
                           pair=None):
    """(groups, skipped) for a partner with no usable WITS table, from its trade by code.

    The imports of each group are its US imports by 6-digit code (UN Comtrade) added up by the Spark job
    (covered_shares.csv). WITS has no tariff average for the partner, so its old rate is the ordinary US rate
    weighted by its own imports over the 8-digit subheadings it sells (ordinary_rates.csv, written by
    tariffatlas/spark/ordinary_rates.py): right for a partner with no US trade agreement, such as Taiwan, whose
    goods pay the ordinary (MFN) rate. Rates per unit join that average as ad valorem equivalents; those it cannot
    convert are left out, not guessed. Each group starts from the averages ordinary_rates.csv names in
    scenario_basis (unit_values_hts8.py): those with AVE by 8-digit subheading, from Census's unit values, when they
    cover at least as much of the group's trade as those with AVE by 6-digit code, less SCENARIO_TOLERANCE points;
    otherwise those with AVE by code (Comtrade's unit values). Before those columns exist the averages with AVE by
    code are used, and before those the ad-valorem-only average. A group with none is skipped."""
    excepted, cover = excepted or {}, cover or {}
    own = store.ordinary_rates(iso3)
    groups, skipped = [], []
    for row in store.table(US, WORLD).products():
        shares, rates = cover.get(row["group"]), own.get(row["group"])
        basis = ordinary_basis(rates)
        rate = rates[AVERAGE_COLUMNS[basis][1]] if rates else None
        listed = list_fields(part, row["group"], rate, second, pair) if rate is not None else {}
        if row["group"] in excepted and not listed:
            skipped.append((row["group"], excepted[row["group"]]))
        elif not shares:
            skipped.append((row["group"], "no trade by code"))
        elif rate is None:
            skipped.append((row["group"], "no ordinary ad valorem rate or AVE on its trade by code"))
        else:
            extra = 0.0 if row["group"] in excepted else impact.effective_extra(points, kind, rate)
            converted = rates.get(AVERAGE_COLUMNS[basis][2]) or 0.0
            groups.append(with_vehicles_wood(
                {"group": row["group"], "imports": shares["code_trade"], "old_rate": rate / 100,
                 "extra_rate": extra / 100, "extra_points": extra, "measure": "own trade by code",
                 "simple_rate": rates[AVERAGE_COLUMNS[basis][0]],
                 "with_ave": basis != "ad valorem", "ave_basis": basis,
                 "other_share": (rates["other_usd"] - converted) / rates["imports_usd"], **shares,
                 **listed}, listed.get("vehicles_wood_listed", 0.0)))
    return groups, skipped


# The trade the diversion pages read the USMCA claims on: each group's trade off the unconditional lists of US
# note 52 (scope 'note52' of the dbt mart usmca_claimed_share). The covered share is the trade those lists leave,
# and the condition of 52(g) and (h) decides only whether that trade pays, so the share that meets it is the share
# of that same trade claimed: claimed off the lists / imports off the lists. The whole group's claimed share would
# also count claims on listed goods, which owe no country-wide duty either way.
CLAIMS_OFF_LISTS = "note52"


def inbound_groups(store, iso3, kind, points, excepted=None, part=None, second=None, pair=None,
                   window=SCENARIO_WINDOW):
    """(groups, skipped, source) of US imports from one partner, with the covered shares of its country-wide
    heading where the Spark job wrote them. source is "WITS" when the partner's WITS table has rates, "trade by
    code" when it has none but covered shares exist, and None (with no groups) when it has neither.

    For Canada and Mexico each group with trade off note 52's unconditional lists also carries claimed_share, the
    share of that trade entered free under USMCA (CLAIMS_OFF_LISTS) over the window of months of the mart
    usmca_claimed_share_recent (the latest 12 months unless another of USMCA_WINDOWS is given, as on the country
    page), which replaces the assumed share meeting the condition (impact.group_coverage); a group the mart has no
    such trade for keeps the assumption.

    part, second and pair (list_part, list_pair) add the list fields of build_groups, at the partner's own rate on
    each list, as the country page does."""
    cover = code_coverage(store, iso3, default_heading(store, iso3))
    claims = store.usmca_recent(iso3, CLAIMS_OFF_LISTS, window)
    if cover and claims:
        cover = with_claims(cover, claims, CLAIMS_OFF_LISTS)
    table = store.table(US, iso3)
    if table is not None and table.has_rates:
        return build_groups(table, kind, points, excepted, cover, part, second, pair) + ("WITS",)
    if cover:
        return groups_from_code_trade(store, iso3, kind, points, excepted, cover, part, second, pair) + \
            ("trade by code",)
    return [], [], None


def total_sales(table):
    """Dollars over every product group, whether or not the scenario reaches it."""
    return 1000 * sum(row["import_kusd"] or 0.0 for row in table.products())


def averaged(group, ranges):
    """Central effects of the group if its list duty were spread over all its trade (impact.averaged_extra)."""
    mid = {k: r.mid for k, r in ranges.items()}
    d = impact.averaged_extra(group, impact.group_coverage(group, mid["coverage"], mid.get("condition_met", 0.5)))
    return impact.slice_effect(group["imports"], group["old_rate"], d, mid["elasticity"], mid["pass_through"])


def run(groups, ranges, draws):
    per_group = []
    for g in groups:
        effect = impact.central([g], ranges)
        if g.get("list_share"):
            spread = averaged(g, ranges)
            effect = dict(effect, averaged_lost_sales=spread["lost_sales"], averaged_extra_duty=spread["extra_duty"])
        per_group.append(dict(g, **effect))
    per_group.sort(key=lambda g: -g["lost_sales"])
    before = sum(g["imports"] for g in groups)
    return {"groups": per_group, "before": before, "central": impact.central(groups, ranges),
            "band": impact.simulate(groups, ranges, draws=draws),
            "sensitivity": impact.sensitivity(groups, ranges),
            "assumptions": impact.describe(ranges)}


def exposure_by_industry(import_run, export_run):
    """Dollar amounts touching each US industry, through three channels. No sign is put on shares."""
    table = {}

    def add(mapping, group, amount, channel):
        industries = mapping[group]
        for name in industries:                      # shared groups are split equally
            row = table.setdefault(name, {"buyer_cost": 0.0, "protected_sales": 0.0,
                                          "lost_exports": 0.0})
            row[channel] += amount / len(industries)

    for g in (import_run or {}).get("groups", []):
        add(BUYERS, g["group"], g["buyer_cost"], "buyer_cost")
        add(PRODUCERS, g["group"], g["lost_sales"], "protected_sales")
    for g in (export_run or {}).get("groups", []):
        add(PRODUCERS, g["group"], g["lost_sales"], "lost_exports")
    rows = [dict(v, industry=k) for k, v in table.items()]
    return sorted(rows, key=lambda r: -(r["buyer_cost"] + r["protected_sales"] + r["lost_exports"]))


def analyse(store, iso3, points=None, retaliation=0.0, draws=4000, list_heading=None, list_points=None,
            second_list=None, list_stated=False, third_list=None, more_lists=(), condition_share=1.0, claim="higher"):
    """Scenario for one country. points=None uses the live country-wide heading. list_heading adds a
    product-list part: that heading's duty (list_points, or the heading's own rate) on the listed share of
    each group only. second_list adds a second list at its heading's own rate: the trade on both lists pays the
    two duties as a proclamation or the headings' texts and notes combine them (list_pair). list_stated: the user
    states the condition of a list whose note gives one no code can show (store.list_parts' statement). third_list,
    with a second list, adds a third at its heading's rate: each group's trade is cut into the seven parts of the
    three lists (list_triple), each paying the rule of the lists it is on. more_lists, with a third list, adds a fourth
    and further lists at their headings' rates: the trade is then cut into the 2^n - 1 exclusive parts of the n lists
    (list_set). The USMCA claims of Canada and Mexico are then read off the first two lists, the nearest scope the
    claims mart holds.

    condition_share: the part (0 to 1) of a stated list's trade that meets its condition (list_part, meet_condition);
    one list on a stated condition at a time. claim: the heading the importer claims where a good on two chosen lists
    pays 'one of the two' ('higher', 'lower' or a chosen heading, read_claim)."""
    heading, kind, points, basis = starting_duty(store, iso3, points)
    wide = default_heading(store, iso3)
    chosen = [h for h in (list_heading, second_list, third_list, *more_lists) if h]
    claim = read_claim(claim, chosen)

    def take(h, typed=None):
        return list_part(store, iso3, h, typed, wide, list_stated, condition_share)
    part = take(list_heading, list_points) if list_heading and iso3 != US else None
    second = take(second_list) if part and second_list else None
    third = take(third_list) if second and third_list else None
    more = [take(h) for h in more_lists] if third else []
    taken = [p for p in (part, second, third, *more) if p]
    stated = [p["heading"] for p in taken if p.get("stated")]
    if len(stated) > 1:
        raise ValueError("Headings %s are each taken on a stated condition; take one of them at a time, so that the "
                         "share meeting the condition belongs to one list." % " and ".join(stated))
    pair = list_pair(store, iso3, part, second) if second else None
    triple = list_triple(store, iso3, part, second, third) if third else None
    found = list_set(store, iso3, [part, second, third, *more]) if more else None
    lists = found or triple or pair
    if lists:
        lists["claim"] = claim
    elif part:
        part["claim"] = claim
    out = {"iso3": iso3, "kind": kind, "points": points, "basis": basis, "heading": heading,
           "list_part": part, "second_part": second, "list_pair": pair, "claim": claim,
           "condition_share": next((p["condition_share"] for p in taken if p.get("stated")), None),
           "stated_heading": stated[0] if stated else None,
           "third_part": third, "list_triple": triple, "more_parts": more, "list_set": found,
           "list_parts": store.list_parts(iso3),
           "exceptions": named_exceptions(store, iso3) if heading else [],
           "other_headings": [h for h in store.country_wide(iso3) if h is not heading],
           "retaliation": retaliation, "imports": None, "exports": None, "problems": [],
           "disclaimer": DISCLAIMER, "exposure_share_gdp": None, "lost_share_gdp": None,
           "code_level": None, "coverage_basis": None, "rates_from": None, "usmca": None, "usmca_scope": None,
           "usmca_windows": None}
    if iso3 == US:
        out["problems"].append("The United States does not charge tariffs on itself.")
        return dict(out, industries=[])

    inbound, outbound = store.table(US, iso3), store.table(iso3, US)
    if inbound is not None and inbound.has_rates:
        listed_by = default_heading(store, iso3)
        out.update(coverage_basis=listed_by, rates_from="WITS")
        cover = code_coverage(store, iso3, listed_by)
        out["code_level"] = next(iter(cover.values()))["code_year"] if cover else None
        scope = usmca_scope(part, second)
        claims = store.usmca_recent(iso3, scope, SCENARIO_WINDOW)
        if cover and claims:
            out.update(usmca=store.usmca_citation(SCENARIO_WINDOW, iso3), usmca_scope=scope,
                       usmca_windows=usmca_windows(store, iso3, inbound, kind, points, excepted_groups(heading),
                                                   cover, part, second, lists, scope))
            cover = with_claims(cover, claims, scope)
        groups, skipped = build_groups(inbound, kind, points, excepted_groups(heading), cover, part, second, lists)
        out["imports"] = dict(run(groups, import_ranges(groups), draws), skipped=skipped,
                              citation=store.citation(inbound))
        gdp = store.economy_figure(iso3, "gdp_usd")
        if gdp:
            out["exposure_share_gdp"] = total_sales(inbound) / gdp["value"]
            out["lost_share_gdp"] = out["imports"]["central"]["lost_sales"] / gdp["value"]
            out["gdp"] = gdp
    elif store.ordinary_rates(iso3) and code_coverage(store, iso3, default_heading(store, iso3)):
        listed_by = default_heading(store, iso3)
        cover = code_coverage(store, iso3, listed_by)
        year = next(iter(cover.values()))["code_year"]
        out.update(coverage_basis=listed_by, code_level=year, rates_from="trade by code")
        groups, skipped = groups_from_code_trade(store, iso3, kind, points, excepted_groups(heading), cover, part,
                                                 second, lists)
        out["imports"] = dict(run(groups, impact.US_IMPORTS, draws), skipped=skipped,
                              citation=store.ordinary_citation(iso3, year))
        gdp = store.economy_figure(iso3, "gdp_usd")
        if gdp:
            out["exposure_share_gdp"] = sum(g["imports"] for g in groups) / gdp["value"]
            out["lost_share_gdp"] = out["imports"]["central"]["lost_sales"] / gdp["value"]
            out["gdp"] = gdp
    else:
        out["problems"].append("US imports side not calculated: %s." % store.gap(US, iso3))
    if outbound is not None and outbound.has_rates:
        groups, skipped = build_groups(outbound, "additive", retaliation)
        out["exports"] = dict(run(groups, impact.US_EXPORTS, draws), skipped=skipped,
                              citation=store.citation(outbound))
    else:
        out["problems"].append("US exports side not calculated: %s." % store.gap(iso3, US))
    if part and out["imports"]:
        out["condition_parts"] = condition_parts(out["imports"]["groups"], out["condition_share"])
        out["quota_parts"] = quota_parts(out["imports"]["groups"])
        listed = [g for g in out["imports"]["groups"] if g.get("list_share")]
        out["list_summary"] = {
            "groups": len(listed),
            "listed_trade": sum(g["imports"] * g["list_share"] for g in listed),
            "list_duty": sum(g["list_duty"] for g in listed),
            "lost_sales": sum(g["lost_sales"] for g in listed),
            "averaged_lost_sales": sum(g["averaged_lost_sales"] for g in listed)}
        if found:
            out["list_summary"].update(
                all_lists_trade=sum(g["imports"] * g["all_lists_share"] for g in listed),
                counted_twice=sum(g["imports"] * sum(k * share for k, share in g["by_count"].items()) for g in listed))
        elif triple:
            out["list_summary"].update(
                all_three_trade=sum(g["imports"] * g["all_three_share"] for g in listed),
                counted_twice=sum(g["imports"] * (g["one_list_share"] + 2 * g["two_lists_share"]
                                                  + 3 * g["all_three_share"]) for g in listed))
        elif pair:
            out["list_summary"].update(
                both_trade=sum(g["imports"] * g["both_share"] for g in listed),
                counted_twice=sum(g["imports"] * (g["first_only_share"] + g["second_only_share"]
                                                  + 2 * g["both_share"]) for g in listed))
    out["industries"] = exposure_by_industry(out["imports"], out["exports"])
    return out
