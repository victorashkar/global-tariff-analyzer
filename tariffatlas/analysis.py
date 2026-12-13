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
    then the flat coverage assumption applies.

    Where the heading leaves section 232 goods out (every country-wide heading stored does, by 9903.05.07 or
    9903.05.90), the groups holding chapters 44, 87 and 94 also carry the share on the passenger-vehicle and wood
    lists and off them (vehicles_wood_fields): impact.group_coverage charges the country-wide duty on the share off
    them only, since those goods pay their own section 232 heading instead.
    """
    if heading is None:
        return {}
    off = vehicles_wood_fields(store, iso3, heading)
    return {group: {"cover_high": row["covered_share"], "cover_low": row["covered_share_if_conditions_met"],
                    "code_trade": row["imports_usd"], "code_year": row["year"], **off.get(group, {})}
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


def list_part(store, iso3, heading, heading_points=None, country_wide=None, stated=False):
    """The product-list part of a scenario: the live list heading chosen, its rate and, per group, the share of
    the partner's trade its list names (store.list_parts, from the dbt mart scenario_list_coverage).

    A list whose note gives a condition no code can show (part["statement"]: parts certified for US truck
    production, 9903.74.09) is taken only when the user states it (stated); its share is then of every good the
    condition could reach.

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
    return dict(part, points=points, stacks=stacks, typed=heading_points is not None,
                stated=bool(part.get("statement")))


def list_pair(store, iso3, first, second):
    """Two product-list parts at once: the second part, chosen with list_part, beside the first, and their
    overlap (store.list_overlap, from the dbt mart list_pair_overlap). The pair carries what a good on both
    lists pays: a proclamation's rule where one sets it (the seed stacking_rules; truck parts against car parts),
    else both rates added, or the rate of one heading alone when the other's text excepts it or its own note says
    its goods are not subject to the other, or one of the two when the note makes them mutually exclusive; where
    nothing settles it, the larger rate, said so on the page. A list taken on a stated condition is not paired."""
    if second["heading"] == first["heading"]:
        raise ValueError("Choose two different product lists.")
    if first.get("stated") or second.get("stated"):
        raise ValueError("A list taken on a stated condition (heading %s) is offered as the scenario's only list."
                         % (first["heading"] if first.get("stated") else second["heading"]))
    overlap = store.list_overlap(iso3, first["heading"], second["heading"])
    if overlap is None:
        raise ValueError("The stored data has no trade of %s on either list of headings %s and %s."
                         % (store.name(iso3), first["heading"], second["heading"]))
    return dict(overlap, stacks=first["stacks"] and second["stacks"])


def both_points(pair, first_points, second_points):
    """Points a good on both lists pays, by the pair's rule. 'one of the two': one heading's points, the same
    either way for truck and car parts (25); where the two differ (drones with or without thermal imaging) the
    code cannot tell which, so the larger, as for 'not settled'. 'cap, then add': the points are those above the
    ordinary rate (impact.effective_extra), so the cap's are already max(0, cap - ordinary) and the other's come
    on top of them."""
    return {"both add": first_points + second_points, "first only": first_points, "second only": second_points,
            "cap, then add": first_points + second_points,
            "one of the two": max(first_points, second_points),
            "not settled": max(first_points, second_points)}[pair["on_both"]]


def list_triple(store, iso3, first, second, third):
    """Three product-list parts at once: the third, chosen with list_part, beside the first two, and the seven
    parts their lists cut each group's trade into (store.list_triple, from the dbt mart list_triple_overlap). Each
    pair of the three pays its own rule (as list_pair), and a good on all three the rule the mart reads from the
    three pairs (on_all_three): a heading another of the three leaves out is not charged, the others add, one of a
    mutually exclusive pair is charged, or a cap comes first. A list taken on a stated condition is not taken."""
    headings = [first["heading"], second["heading"], third["heading"]]
    if len(set(headings)) < 3:
        raise ValueError("Choose three different product lists.")
    stated = next((p["heading"] for p in (first, second, third) if p.get("stated")), None)
    if stated:
        raise ValueError("A list taken on a stated condition (heading %s) is offered as the scenario's only list."
                         % stated)
    triple = store.list_triple(iso3, *headings)
    if triple is None:
        raise ValueError("Headings %s, %s and %s name no good of %s in common in the stored data (or a pair of them "
                         "is not one the stored rules settle), so a third list adds nothing two at a time would not "
                         "show; choose two of them." % (*headings, store.name(iso3)))
    return dict(triple, kind="triple", parts=(first, second, third),
                stacks=first["stacks"] and second["stacks"] and third["stacks"])


def all_three_points(triple, points):
    """Points a good on all three lists pays, by the set's rule; points: the three effective points in the order
    chosen. The headings charged add (a cap's points are already those above the ordinary rate, so the others come
    on top of them), less the smaller of a 'one of the two' pair, of which one is charged: the larger, as for two
    lists. 'not settled': the largest of the three."""
    if triple["on_all_three"] == "not settled":
        return max(points)
    total = sum(points[r] for r in triple["charged"])
    if triple["one_of"]:
        total -= min(points[r] for r in triple["one_of"])
    return total


def triple_slices(triple, group, parts, old_percent):
    """[(share, rate, stacks)] of one group's seven parts (store.TRIPLE_PARTS: each list only, each pair only, all
    three), [] when the mart has no row for the group. A part on one list pays that list's points, a part on two
    the pair's rule (both_points), a part on all three all_three_points. parts: the three list parts in the order
    chosen (points, rate_kind, stacks)."""
    row = triple["groups"].get(group)
    if not row:
        return []
    points = [impact.effective_extra(p["points"], p["rate_kind"], old_percent) for p in parts]
    out = []
    for roles in TRIPLE_PARTS:
        if len(roles) == 1:
            paid = points[roles[0]]
        elif len(roles) == 2:
            paid = both_points({"on_both": triple["rules"][roles]}, points[roles[0]], points[roles[1]])
        else:
            paid = all_three_points(triple, points)
        out.append((row["parts"][roles]["share"], paid / 100, all(parts[r]["stacks"] for r in roles)))
    return out


def list_set(store, iso3, parts):
    """Four or more product-list parts at once (parts: list_part's, in the order chosen) and the exclusive parts their
    lists cut each group's trade into (store.list_set, from the dbt mart list_set_overlap): 15 for four lists, 31 for
    five. A good in a part pays the pair rules folded over the part's lists (list_sets.fold, as the mart folds them):
    a list another of the part leaves out is not charged, the others add, one of a mutually exclusive pair is
    charged, or a cap comes first. A list taken on a stated condition is not taken."""
    headings = [p["heading"] for p in parts]
    if len(set(headings)) < len(headings):
        raise ValueError("Choose %d different product lists." % len(headings))
    stated = next((p["heading"] for p in parts if p.get("stated")), None)
    if stated:
        raise ValueError("A list taken on a stated condition (heading %s) is offered as the scenario's only list."
                         % stated)
    found = store.list_set(iso3, headings)
    if found is None:
        raise ValueError("Headings %s name no good of %s in common in the stored data (or a pair of them is not one "
                         "the stored rules settle), so list %d adds nothing fewer lists would not show; choose fewer "
                         "of them." % (", ".join(headings), store.name(iso3), len(headings)))
    return dict(found, kind="set", parts=tuple(parts), stacks=all(p["stacks"] for p in parts))


def set_slices(found, group, parts, old_percent):
    """[(roles, share, rate, stacks)] of one group's exclusive parts (list_set), [] when the mart has no row for the
    group. A part's rate is list_sets.points of its rule with each list's effective points (impact.effective_extra:
    a rate of kind 'total' adds what it is above the group's ordinary rate)."""
    row = found["groups"].get(group)
    if not row:
        return []
    points = [impact.effective_extra(p["points"], p["rate_kind"], old_percent) for p in parts]
    out = []
    for roles in found["combos"]:
        if roles not in row["parts"]:
            continue
        rule = found["rules"][roles]
        paid = list_sets.points(rule, {r: points[r] for r in roles})
        out.append((roles, row["parts"][roles]["share"], paid / 100, all(parts[r]["stacks"] for r in roles)))
    return out


def takes_out(part):
    """Whether a list part is one of the passenger-vehicle and wood lists (VEHICLES_WOOD_HEADINGS) that the
    country-wide duty does not stack on: its listed slice is then the trade the vehicles and wood shares take out
    of the country-wide duty already (off_vehicles_wood)."""
    return part["heading"] in VEHICLES_WOOD_HEADINGS and not part["stacks"]


def list_fields(part, group, old_percent, second=None, pair=None):
    """The list fields of one group, {} when the part names none of its trade. With a second part and the pair,
    the group's trade on either list is cut into three slices (list_slices): first only, second only, both. With a
    set of three as pair (list_triple), into the seven parts of triple_slices."""
    if second is None:
        row = (part or {}).get("groups", {}).get(group)
        if not row or row["covered_share"] <= 0:
            return {}
        points = impact.effective_extra(part["points"], part["rate_kind"], old_percent)
        return {"list_share": row["covered_share"], "list_rate": points / 100, "list_points": points,
                "list_stacks": part["stacks"], "list_codes": row["codes_named"],
                "vehicles_wood_listed": row["covered_share"] if takes_out(part) else 0.0}
    if pair.get("kind") == "set":
        slices = set_slices(pair, group, pair["parts"], old_percent)
        if not slices:
            return {}
        parts, n = pair["parts"], len(pair["parts"])
        by_count = {k: sum(share for roles, share, _, _ in slices if len(roles) == k) for k in range(1, n + 1)}
        every = [(share, rate) for roles, share, rate, _ in slices if len(roles) == n]
        listed = sum(share for roles, share, _, stacks in slices
                     if any(takes_out(parts[r]) for r in roles) and not stacks)
        return {"list_share": sum(by_count.values()), "list_points": impact.effective_extra(
                    parts[0]["points"], parts[0]["rate_kind"], old_percent),
                "by_count": by_count, "all_lists_share": every[0][0] if every else 0.0,
                "all_points": every[0][1] * 100 if every else None,
                "set_slices": slices, "list_slices": [(share, rate, stacks) for _, share, rate, stacks in slices],
                "vehicles_wood_listed": listed}
    if pair.get("kind") == "triple":
        slices = triple_slices(pair, group, pair["parts"], old_percent)
        if not slices:
            return {}
        shares = [share for share, _, _ in slices]
        parts = pair["parts"]
        listed = sum(share for share, roles in zip(shares, TRIPLE_PARTS)
                     if any(takes_out(parts[r]) for r in roles) and not all(parts[r]["stacks"] for r in roles))
        return {"list_share": sum(shares), "list_points": slices[0][1] * 100, "second_points": slices[1][1] * 100,
                "third_points": slices[2][1] * 100, "all_points": slices[6][1] * 100,
                "one_list_share": sum(shares[:3]), "two_lists_share": sum(shares[3:6]), "all_three_share": shares[6],
                "list_slices": slices, "vehicles_wood_listed": listed}
    row = pair["groups"].get(group)
    if not row:
        return {}
    first = impact.effective_extra(part["points"], part["rate_kind"], old_percent)
    other = impact.effective_extra(second["points"], second["rate_kind"], old_percent)
    both = both_points(pair, first, other)
    shares = (row["first_only_share"], row["second_only_share"], row["both_share"])
    listed = ((shares[0] if takes_out(part) else 0.0) + (shares[1] if takes_out(second) else 0.0)
              + (shares[2] if (takes_out(part) or takes_out(second)) and not pair["stacks"] else 0.0))
    return {"list_share": sum(shares), "list_points": first, "second_points": other, "both_points": both,
            "first_only_share": shares[0], "second_only_share": shares[1], "both_share": shares[2],
            "vehicles_wood_listed": listed,
            "list_slices": [(shares[0], first / 100, part["stacks"]), (shares[1], other / 100, second["stacks"]),
                            (shares[2], both / 100, pair["stacks"])]}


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
            second_list=None, list_stated=False, third_list=None, more_lists=()):
    """Scenario for one country. points=None uses the live country-wide heading. list_heading adds a
    product-list part: that heading's duty (list_points, or the heading's own rate) on the listed share of
    each group only. second_list adds a second list at its heading's own rate: the trade on both lists pays the
    two duties as a proclamation or the headings' texts and notes combine them (list_pair). list_stated: the user
    states the condition of a list whose note gives one no code can show (store.list_parts' statement). third_list,
    with a second list, adds a third at its heading's rate: each group's trade is cut into the seven parts of the
    three lists (list_triple), each paying the rule of the lists it is on. more_lists, with a third list, adds a fourth
    and further lists at their headings' rates: the trade is then cut into the 2^n - 1 exclusive parts of the n lists
    (list_set). The USMCA claims of Canada and Mexico are then read off the first two lists, the nearest scope the
    claims mart holds."""
    heading, kind, points, basis = starting_duty(store, iso3, points)
    wide = default_heading(store, iso3)
    part = list_part(store, iso3, list_heading, list_points, wide, list_stated) if list_heading and iso3 != US else None
    second = list_part(store, iso3, second_list, None, wide) if part and second_list else None
    pair = list_pair(store, iso3, part, second) if second else None
    third = list_part(store, iso3, third_list, None, wide) if pair and third_list else None
    triple = list_triple(store, iso3, part, second, third) if third else None
    more = [list_part(store, iso3, h, None, wide) for h in more_lists] if triple else []
    found = list_set(store, iso3, [part, second, third, *more]) if more else None
    lists = found or triple or pair
    out = {"iso3": iso3, "kind": kind, "points": points, "basis": basis, "heading": heading,
           "list_part": part, "second_part": second, "list_pair": pair,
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
