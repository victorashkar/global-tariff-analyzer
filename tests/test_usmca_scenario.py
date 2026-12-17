"""The country scenarios of Canada and Mexico with the share of each group entered free under USMCA.

Before, the share of the trade on a conditional list that meets its condition (condition_met) was drawn from 0 to
1 with its centre at 0.5. For Canada and Mexico the conditional list is the goods entered free under USMCA, and the
mart usmca_claimed_share_recent records that share per group, so each group carries its own figure and no range is
drawn. The page reads it on the trade off note 52's unconditional lists (scope note52; off the list, or off both
lists, when the scenario has product lists) and over the latest 12 months held, November 2025 to October 2026.

Worked by hand for Canada, Mach and Elec (heading 9903.05.29, +10 points):

    covered share by code, conditions not met   cover_high = 0.950565846   (covered_shares.csv)
    covered share if every condition is met     cover_low  = 0
    entered free under USMCA off note 52's lists, Nov 2025 to Oct 2026
        30,350,829,337 / 41,751,935,382          claimed_share = 0.726932274 (usmca_claimed_share_recent.csv)
    share the duty reaches = 0.950565846 - 0.726932274 x (0.950565846 - 0)
                          = 0.950565846 x 0.273067726 = 0.259569 (to six places)

Over every month held (April 2025 to October 2026) the same share was 0.753451832; the months since have less
claimed, so more of the group pays.
"""
import pytest

from tariffatlas import analysis, impact


def group(result, name):
    return next(g for g in result["imports"]["groups"] if g["group"] == name)


@pytest.fixture(scope="module")
def canada(store):
    return analysis.analyse(store, "CAN", draws=400)


def test_canada_mach_and_elec_by_hand(store, canada):
    g = group(canada, "Mach and Elec")
    assert (g["cover_high"], g["cover_low"], g["claimed_share"]) == (0.950565846, 0.0, 0.726932274)
    assert (g["claimed_scope"], g["claimed_months"]) == ("note52", "2025-11 to 2026-10")
    reach = 0.950565846 - 0.726932274 * (0.950565846 - 0.0)
    assert reach == pytest.approx(0.259569, abs=1e-6)
    assert impact.group_coverage(g, 0.75, 0.5) == pytest.approx(reach, abs=1e-12)
    # The figure is the mart's: claimed dollars over the group's imports off the lists, in the latest 12 months.
    row = store.usmca_recent("CAN", "note52", "latest 12 months")["Mach and Elec"]
    assert (row["imports_usd"], row["claimed_usd"]) == (41751935382.0, 30350829337.0)
    assert 30350829337 / 41751935382 == pytest.approx(0.726932274, abs=5e-10)
    assert store.usmca_recent("CAN", "note52", "all months")["Mach and Elec"]["claimed_share"] == 0.753451832


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
def test_every_group_has_its_own_claimed_share_and_the_range_is_gone(store, iso3):
    result = analysis.analyse(store, iso3, draws=400)
    coded = [g for g in result["imports"]["groups"] if "cover_high" in g]
    measured = [g for g in coded if "claimed_share" in g]
    assert measured and all(0 <= g["claimed_share"] <= 1 and g["claimed_scope"] == "note52" for g in measured)
    # Fuels alone has no share: note 52's lists take the group whole, so the condition changes nothing there.
    assert [g["group"] for g in coded if "claimed_share" not in g] == ["Fuels"]
    assert next(g for g in coded if g["group"] == "Fuels")["cover_high"] == 0.0
    names = [a["name"] for a in result["imports"]["assumptions"]]
    assert "condition_met" not in names
    assert "condition_met" not in [s["assumption"] for s in result["imports"]["sensitivity"]]
    assert (result["usmca"]["period"], result["usmca"]["window"]) == ("2025-11 to 2026-10", "latest 12 months")
    assert result["usmca"]["all_months"] == "2025-04 to 2026-10"


def test_other_partners_keep_the_assumption(store):
    china = analysis.analyse(store, "CHN", draws=400)
    assert china["usmca"] is None
    assert "condition_met" in [a["name"] for a in china["imports"]["assumptions"]]
    assert not any("claimed_share" in g for g in china["imports"]["groups"])


def test_the_claimed_share_narrows_the_band(store, canada):
    band = canada["imports"]["band"]["lost_sales"]
    claims, store.usmca_windows = store.usmca_windows, {}
    try:
        midpoint = analysis.analyse(store, "CAN", draws=400)["imports"]["band"]["lost_sales"]
    finally:
        store.usmca_windows = claims
    assert band["p95"] - band["p5"] < (midpoint["p95"] - midpoint["p5"]) / 4


def test_with_one_list_the_share_is_read_on_the_trade_off_that_list(store):
    result = analysis.analyse(store, "CAN", list_heading="9903.94.01", draws=400)
    g = group(result, "Transportation")
    assert result["usmca_scope"] == g["claimed_scope"] == "9903.94.01"
    recent = store.usmca_recent("CAN", "9903.94.01", "latest 12 months")["Transportation"]
    assert g["claimed_share"] == recent["claimed_share"]
    # Every scope but 'all' leaves the car and wood lines out, and note 52's lists take no transport equipment, so off
    # the car list and off note 52's lists are the same trade here; the whole group, cars included, is claimed less.
    assert g["claimed_share"] == store.usmca_recent("CAN", "note52", "latest 12 months")["Transportation"]["claimed_share"]
    assert g["claimed_share"] > store.usmca_recent("CAN", "all", "latest 12 months")["Transportation"]["claimed_share"]


def test_with_two_lists_the_share_is_read_on_the_trade_off_both(store):
    """Steel (9903.82.02) and car parts (9903.94.05): the country-wide duty reaches only the goods on neither list,
    so the share is that of the scope '9903.82.02+9903.94.05', whichever list is chosen first."""
    result = analysis.analyse(store, "CAN", list_heading="9903.94.05", second_list="9903.82.02", draws=400)
    assert result["usmca_scope"] == "9903.82.02+9903.94.05"
    both = store.usmca_recent("CAN", "9903.82.02+9903.94.05", "latest 12 months")
    for g in result["imports"]["groups"]:
        if "claimed_share" in g:
            assert (g["claimed_scope"], g["claimed_share"]) == ("9903.82.02+9903.94.05", both[g["group"]]["claimed_share"])
    # Off both lists is never more trade than off either one.
    for heading in ("9903.82.02", "9903.94.05"):
        one = store.usmca_recent("CAN", heading, "latest 12 months")
        assert all(row["imports_usd"] <= one[name]["imports_usd"] + 0.01 for name, row in both.items())
    assert both["Metals"]["imports_usd"] < store.usmca_recent("CAN", "9903.94.05", "latest 12 months")[
        "Metals"]["imports_usd"]


def test_canadas_lost_sales_under_each_window_of_months(store, canada):
    """The page's figure uses the latest 12 months; every month pooled and the weighted window are shown beside it,
    each with the claimed share it used (claimed over imports in the groups with a share, off note 52's lists)."""
    windows = {w["window"]: w for w in canada["usmca_windows"]}
    assert [w["window"] for w in canada["usmca_windows"]] == ["all months", "latest 12 months", "weighted"]
    assert [w["used"] for w in canada["usmca_windows"]] == [False, True, False]
    assert windows["latest 12 months"]["lost_sales"] == canada["imports"]["central"]["lost_sales"]
    assert (round(windows["all months"]["share"], 4), round(windows["latest 12 months"]["share"], 4),
            round(windows["weighted"]["share"], 4)) == (0.8644, 0.8509, 0.8431)
    assert (round(windows["all months"]["lost_sales"] / 1e9, 2), round(windows["latest 12 months"]["lost_sales"] / 1e9, 2),
            round(windows["weighted"]["lost_sales"] / 1e9, 2)) == (6.11, 6.55, 6.93)
    assert windows["latest 12 months"]["months"] == "2025-11 to 2026-10"
    assert windows["weighted"]["weighting"].endswith("half-life 6 months")
    # Less claimed in recent months leaves more trade under the duty, so more sales lost.
    assert windows["all months"]["lost_sales"] < windows["latest 12 months"]["lost_sales"] < windows["weighted"]["lost_sales"]


def test_the_page_shows_one_figure_per_group_with_its_source(browser):
    for iso3, heading in (("CAN", "9903.05.93"), ("MEX", "9903.05.94")):
        page = browser.text("/country/%s" % iso3)
        assert 'id="usmca"' in page and heading in page
        assert "by 10-digit line and USMCA claims" in page and " to 100.0%, by code" not in page
        assert "https://www.census.gov/foreign-trade/reference/rpcodes.html" in page
        assert "data/history/usmca_claimed_share_recent.csv" in page and "2025-11 to 2026-10" in page
        assert "the trade off the unconditional lists of US note 52" in page
        assert 'id="usmca-windows"' in page and "latest 12 months (2025-11 to 2026-10), used above" in page
        assert "all months (2025-04 to 2026-10)" in page and "half-life 6 months" in page
        assert "condition met" not in page
    page = browser.text("/country/CAN")
    assert "$6.1 billion" in page and "$6.6 billion" in page and "$6.9 billion" in page
    assert "read line by line from Census's monthly files by 10-digit number" in page
    assert 'id="usmca"' not in browser.text("/country/CHN")


def test_the_analysis_export_carries_the_claimed_share(browser, store):
    rows = browser.rows("/export/analysis/CAN.csv")
    imports = {r["product_group"]: r for r in rows if r["side"] == "imports"}
    assert float(imports["Mach and Elec"]["usmca_claimed_share"]) == 0.726932274
    assert (imports["Mach and Elec"]["usmca_claims_scope"], imports["Mach and Elec"]["usmca_claims_months"]) == (
        "note52", "2025-11 to 2026-10")
    assert all(r["usmca_claimed_share"] == "" for r in rows if r["side"] == "exports")
    # Off note 52's lists and off the car list, read by 10-digit line: Canada's transport equipment 71.09% claimed
    # over the latest 12 months (47.85% while the cars, claimed but dutiable, were counted in).
    assert float(imports["Transportation"]["usmca_claimed_share"]) == 0.710883951


def test_the_worked_group_of_how_it_works(store, canada):
    """docs/HOW_IT_WORKS.md, section 19: Canada, Mach and Elec."""
    row = store.usmca_claimed("CAN")["Mach and Elec"]
    assert (row["imports_usd"], row["claimed_usd"], row["claimed_dutiable_usd"], row["dutiable_usd"]) == (
        66816682889.0, 50341089022.0, 4049689163.0, 9828255691.0)
    assert row["imports_usd"] - row["claimed_usd"] - row["dutiable_usd"] == 6647338176.0
    g = group(canada, "Mach and Elec")
    assert (g["imports"], g["old_rate"], g["extra_points"]) == (41721691270.0, 0.0, 10.0)
    assert g["lost_sales"] / 1e9 == pytest.approx(2.543, abs=5e-4)
    reach = {c: impact.group_effect(g["imports"], 0.0, 0.1, 2.53, 0.95, g["cover_high"] * (1 - c))["lost_sales"]
             for c in (0.0, 0.5, 1.0)}
    assert (reach[0.0] / 1e9, reach[0.5] / 1e9, reach[1.0]) == (pytest.approx(8.342, abs=5e-4),
                                                                 pytest.approx(4.495, abs=5e-4), 0.0)
    band = analysis.analyse(store, "CAN")["imports"]["band"]["lost_sales"]
    assert canada["imports"]["central"]["lost_sales"] / 1e9 == pytest.approx(6.55, abs=0.005)
    assert (round(band["p5"] / 1e9, 2), round(band["p95"] / 1e9, 2)) == (4.72, 8.04)
    mexico = analysis.analyse(store, "MEX")["imports"]
    assert mexico["central"]["lost_sales"] / 1e9 == pytest.approx(16.41, abs=0.005)
    assert (round(mexico["band"]["lost_sales"]["p5"] / 1e9, 2), round(mexico["band"]["lost_sales"]["p95"] / 1e9, 2)) == \
        (11.83, 20.11)
