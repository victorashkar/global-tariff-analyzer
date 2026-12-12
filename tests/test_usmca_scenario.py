"""The country scenarios of Canada and Mexico with the share of each group entered free under USMCA.

Before, the share of the trade on a conditional list that meets its condition (condition_met) was drawn from 0 to
1 with its centre at 0.5. For Canada and Mexico the conditional list is the goods entered free under USMCA, and the
mart usmca_claimed_share records that share per group, so each group carries its own figure and no range is drawn.

Worked by hand for Canada, Mach and Elec (heading 9903.05.29, +10 points):

    covered share by code, conditions not met   cover_high = 0.950575553   (covered_shares.csv)
    covered share if every condition is met     cover_low  = 0
    entered free under USMCA, Apr 2025 to Oct 2026   claimed_share = 0.753420955 (usmca_claimed_share.csv)
    share the duty reaches = 0.950575553 - 0.753420955 x (0.950575553 - 0)
                          = 0.950575553 x 0.246579045 = 0.234392 (to six places)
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
    assert (g["cover_high"], g["cover_low"], g["claimed_share"]) == (0.950575553, 0.0, 0.753420955)
    reach = 0.950575553 - 0.753420955 * (0.950575553 - 0.0)
    assert reach == pytest.approx(0.234392, abs=1e-6)
    assert impact.group_coverage(g, 0.75, 0.5) == pytest.approx(reach, abs=1e-12)
    # The figure is the mart's: claimed dollars over the group's imports.
    row = store.usmca_claimed("CAN")["Mach and Elec"]
    assert row["claimed_usd"] / row["imports_usd"] == pytest.approx(0.753420955, abs=5e-10)


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
def test_every_group_has_its_own_claimed_share_and_the_range_is_gone(store, iso3):
    result = analysis.analyse(store, iso3, draws=400)
    coded = [g for g in result["imports"]["groups"] if "cover_high" in g]
    assert coded and all(0 <= g["claimed_share"] <= 1 and g["claimed_scope"] == "all" for g in coded)
    names = [a["name"] for a in result["imports"]["assumptions"]]
    assert "condition_met" not in names
    assert "condition_met" not in [s["assumption"] for s in result["imports"]["sensitivity"]]
    assert result["usmca"]["period"] == "2025-04 to 2026-10"


def test_other_partners_keep_the_assumption(store):
    china = analysis.analyse(store, "CHN", draws=400)
    assert china["usmca"] is None
    assert "condition_met" in [a["name"] for a in china["imports"]["assumptions"]]
    assert not any("claimed_share" in g for g in china["imports"]["groups"])


def test_the_claimed_share_narrows_the_band(store, canada):
    band = canada["imports"]["band"]["lost_sales"]
    claims, store.usmca_claims = store.usmca_claims, {}
    try:
        midpoint = analysis.analyse(store, "CAN", draws=400)["imports"]["band"]["lost_sales"]
    finally:
        store.usmca_claims = claims
    assert band["p95"] - band["p5"] < (midpoint["p95"] - midpoint["p5"]) / 4


def test_with_one_list_the_share_is_read_on_the_trade_off_that_list(store):
    result = analysis.analyse(store, "CAN", list_heading="9903.94.01", draws=400)
    g = group(result, "Transportation")
    assert result["usmca_scope"] == g["claimed_scope"] == "9903.94.01"
    assert g["claimed_share"] == store.usmca_claimed("CAN", "9903.94.01")["Transportation"]["claimed_share"]
    assert g["claimed_share"] != store.usmca_claimed("CAN")["Transportation"]["claimed_share"]


def test_with_two_lists_the_whole_group_is_used(store):
    result = analysis.analyse(store, "CAN", list_heading="9903.82.02", second_list="9903.94.05", draws=400)
    assert result["usmca_scope"] == "all"


def test_the_page_shows_one_figure_per_group_with_its_source(browser):
    for iso3, heading in (("CAN", "9903.05.93"), ("MEX", "9903.05.94")):
        page = browser.text("/country/%s" % iso3)
        assert 'id="usmca"' in page and heading in page
        assert "by code and USMCA claims" in page and " to 100.0%, by code" not in page
        assert "https://www.census.gov/foreign-trade/reference/rpcodes.html" in page
        assert "data/history/usmca_claimed_share.csv" in page and "2025-04 to 2026-10" in page
        assert "condition met" not in page
    assert 'id="usmca"' not in browser.text("/country/CHN")


def test_the_analysis_export_carries_the_claimed_share(browser, store):
    rows = browser.rows("/export/analysis/CAN.csv")
    imports = {r["product_group"]: r for r in rows if r["side"] == "imports"}
    assert float(imports["Mach and Elec"]["usmca_claimed_share"]) == 0.753420955
    assert all(r["usmca_claimed_share"] == "" for r in rows if r["side"] == "exports")


def test_the_worked_group_of_how_it_works(store, canada):
    """docs/HOW_IT_WORKS.md, section 19: Canada, Mach and Elec."""
    row = store.usmca_claimed("CAN")["Mach and Elec"]
    assert (row["imports_usd"], row["claimed_usd"], row["claimed_dutiable_usd"], row["dutiable_usd"]) == (
        66816682889.0, 50341089022.0, 4049689163.0, 9828255691.0)
    assert row["imports_usd"] - row["claimed_usd"] - row["dutiable_usd"] == 6647338176.0
    g = group(canada, "Mach and Elec")
    assert (g["imports"], g["old_rate"], g["extra_points"]) == (41721691270.0, 0.0, 10.0)
    assert g["lost_sales"] / 1e9 == pytest.approx(2.306, abs=5e-4)
    reach = {c: impact.group_effect(g["imports"], 0.0, 0.1, 2.53, 0.95, g["cover_high"] * (1 - c))["lost_sales"]
             for c in (0.0, 0.5, 1.0)}
    assert (reach[0.0] / 1e9, reach[0.5] / 1e9, reach[1.0]) == (pytest.approx(8.342, abs=5e-4),
                                                                 pytest.approx(4.495, abs=5e-4), 0.0)
    assert canada["imports"]["central"]["lost_sales"] / 1e9 == pytest.approx(13.08, abs=0.005)
