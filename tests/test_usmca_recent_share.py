"""The dbt mart usmca_claimed_share_recent kept in data/history/, worked by hand from the stored Census files.

Canada, product group Wood (HS chapters 44 to 49), the whole group (scope 'all'). Each month of
data/census/usmca_monthly/, added up in plain Python (a dollar is claimed when its program is S or S+ and its rate
provision is not dutiable, the seed rate_provisions):

    month     imports ($)      claimed ($)    share   months before Oct 2026   weight 0.5^(k/6)
    2025-04   1,546,719,942    1,525,423,548  0.9862          18                   0.1250
    ...
    2025-10   1,429,957,982    1,281,483,667  0.8962          12                   0.2500
    2025-11   1,319,820,280    1,310,737,862  0.9931          11                   0.2806
    2025-12   1,242,552,668    1,036,719,881  0.8343          10                   0.3150
    ...
    2026-09   1,428,578,219    1,007,875,678  0.7055           1                   0.8909
    2026-10   1,435,819,092    1,029,782,089  0.7172           0                   1

    every month          24,033,698,780 / 28,049,195,431 = 0.856841
    latest 12 months     13,705,106,301 / 17,471,607,745 = 0.784422   (2025-11 to 2026-10)
    weighted             sum(w x claimed) / sum(w x imports) = 0.797850

Wood's share fell from about 99% to about 76%. From October 2025 most of the USMCA claims on heading 4407 (sawn
wood, which the softwood lumber list of US note 37, heading 9903.76.01, names) entered dutiable: a claim does not
lift that duty, so those dollars count as claimed but dutiable ($135 million in October 2025, $189 million in
December, against $27 thousand in September). Pooling all 19 months puts the group at 85.7%; the latest 12
months give 78.4%.
"""
import csv

import pytest

from tariffatlas.paths import DATA, ROOT

RECENT = DATA / "history" / "usmca_claimed_share_recent.csv"
POOLED = DATA / "history" / "usmca_claimed_share.csv"
MONTHS = DATA / "census" / "usmca_monthly"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def by_hand(partner, first_chapter, last_chapter):
    """[(month 'YYYY-MM', imports, claimed)] of every stored month, for the codes of the chapters given."""
    kinds = {r["rate_provision"]: r["kind"] for r in read_csv(ROOT / "warehouse" / "seeds" / "rate_provisions.csv")}
    out = []
    for path in sorted(MONTHS.glob("*.csv")):
        imports = claimed = 0.0
        for r in read_csv(path):
            if r["partner"] == partner and first_chapter <= r["hs6"][:2] <= last_chapter:
                imports += float(r["value_usd"])
                if r["program"] in ("S", "S+") and kinds[r["rate_provision"]] != "dutiable":
                    claimed += float(r["value_usd"])
        out.append((path.stem, imports, claimed))
    return out


def row(partner, scope, group, window):
    return next(r for r in read_csv(RECENT) if (r["partner"], r["scope"], r["product_group"], r["window_name"])
                == (partner, scope, group, window))


@pytest.fixture(scope="module")
def wood():
    return by_hand("CAN", "44", "49")


def test_canadas_wood_month_by_month(wood):
    assert len(wood) == 19 and (wood[0][0], wood[-1][0]) == ("2025-04", "2026-10")
    shares = {month: round(claimed / imports, 4) for month, imports, claimed in wood}
    assert (shares["2025-04"], shares["2025-11"], shares["2025-12"], shares["2026-10"]) == \
        (0.9862, 0.9931, 0.8343, 0.7172)
    assert wood[-1][1:] == (1435819092.0, 1029782089.0)


def test_canadas_wood_every_month_and_the_latest_12_by_hand(wood):
    every = row("CAN", "all", "Wood", "all months")
    assert (sum(m[1] for m in wood), sum(m[2] for m in wood)) == (28049195431.0, 24033698780.0)
    assert (float(every["imports_usd"]), float(every["claimed_usd"])) == (28049195431.0, 24033698780.0)
    assert float(every["claimed_share"]) == pytest.approx(24033698780 / 28049195431, abs=5e-10)
    assert round(float(every["claimed_share"]), 6) == 0.856841
    # The pooled mart gives the same group the same sums.
    pooled = next(r for r in read_csv(POOLED) if (r["partner"], r["scope"], r["product_group"]) == ("CAN", "all", "Wood"))
    assert (float(pooled["imports_usd"]), float(pooled["claimed_usd"])) == (28049195431.0, 24033698780.0)

    latest = row("CAN", "all", "Wood", "latest 12 months")
    assert (latest["months"], latest["months_taken"]) == ("2025-11 to 2026-10", "12")
    last12 = wood[-12:]
    assert (sum(m[1] for m in last12), sum(m[2] for m in last12)) == (17471607745.0, 13705106301.0)
    assert (float(latest["imports_usd"]), float(latest["claimed_usd"])) == (17471607745.0, 13705106301.0)
    assert round(float(latest["claimed_share"]), 6) == 0.784422


def test_canadas_wood_weighted_by_hand(wood):
    weighted = row("CAN", "all", "Wood", "weighted")
    assert weighted["weighting"] == \
        "every month held, weighted 0.5 ^ (months before the latest / 6): half-life 6 months"
    weights = [0.5 ** ((len(wood) - 1 - i) / 6) for i in range(len(wood))]
    assert (weights[-1], weights[-7], weights[-13]) == (1.0, 0.5, 0.25)
    imports = sum(w * m[1] for w, m in zip(weights, wood))
    claimed = sum(w * m[2] for w, m in zip(weights, wood))
    assert float(weighted["imports_usd"]) == pytest.approx(imports, abs=0.01)
    assert float(weighted["claimed_usd"]) == pytest.approx(claimed, abs=0.01)
    assert round(claimed / imports, 6) == round(float(weighted["claimed_share"]), 6) == 0.79785


def test_each_window_lies_between_its_lowest_and_highest_month(wood):
    shares = [claimed / imports for _, imports, claimed in wood]
    for window, months in (("all months", shares), ("weighted", shares), ("latest 12 months", shares[-12:])):
        r = row("CAN", "all", "Wood", window)
        assert float(r["min_month_share"]) == pytest.approx(min(months), abs=5e-10)
        assert float(r["max_month_share"]) == pytest.approx(max(months), abs=5e-10)
        assert float(r["min_month_share"]) <= float(r["claimed_share"]) <= float(r["max_month_share"])
        assert float(r["latest_month_share"]) == pytest.approx(shares[-1], abs=5e-10)
    for r in read_csv(RECENT):
        assert 0 <= float(r["claimed_share"]) <= 1
        if r["min_month_share"]:
            assert float(r["min_month_share"]) - 2e-9 <= float(r["claimed_share"]) <= float(r["max_month_share"]) + 2e-9


def test_the_mart_has_every_window_for_every_scope_the_pages_read():
    rows = read_csv(RECENT)
    assert {r["as_of"] for r in rows} == {"2026-12-11"}
    windows = {r["window_name"]: (r["weighting"], r["months"], r["months_taken"]) for r in rows}
    assert windows == {
        "all months": ("every month held, each with weight 1", "2025-04 to 2026-10", "19"),
        "latest 12 months": ("the latest 12 months held, each with weight 1", "2025-11 to 2026-10", "12"),
        "weighted": ("every month held, weighted 0.5 ^ (months before the latest / 6): half-life 6 months",
                     "2025-04 to 2026-10", "19")}
    scopes = {(r["partner"], r["scope"]) for r in rows}
    assert {("CAN", "note52"), ("MEX", "note52"), ("CAN", "all"), ("CAN", "9903.94.01")} <= scopes
    # The trade off both lists of a pair: 78 pairs of live lists reach each partner, as in list_pair_overlap.
    pairs = {p: {s for q, s in scopes if q == p and "+" in s} for p in ("CAN", "MEX")}
    assert len(pairs["CAN"]) == len(pairs["MEX"]) == 78
    assert "9903.82.02+9903.94.05" in pairs["CAN"]


def test_the_trade_off_both_lists_is_never_more_than_off_either():
    rows = {(r["partner"], r["scope"], r["product_group"], r["window_name"]): r for r in read_csv(RECENT)}
    checked = 0
    for (partner, scope, group, window), r in rows.items():
        if "+" not in scope:
            continue
        for one in scope.split("+"):
            single = rows.get((partner, one, group, window))
            assert single is not None and float(r["imports_usd"]) <= float(single["imports_usd"]) + 0.01
            checked += 1
    assert checked > 0

