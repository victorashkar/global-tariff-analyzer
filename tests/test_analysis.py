import pytest

from tariffatlas import analysis
from tariffatlas.sources.wits import PRODUCT_GROUPS
from tariffatlas.store import Table


def row(group, imports, ahs=None, simple=None):
    return {"group": group, "import_kusd": imports, "ahs_weighted": ahs, "ahs_simple": simple,
            "mfn_weighted": None, "mfn_simple": None}


class FakeStore:
    def __init__(self, heading=None, tables=None, gdp=None):
        self.headings = []
        self.wide = [heading] if heading else []
        self.tables = tables or {}
        self.gdp = gdp

    def country_wide(self, iso3):
        return self.wide

    def table(self, reporter, partner):
        return self.tables.get((reporter, partner))

    def gap(self, reporter, partner):
        return "test gap"

    def citation(self, table):
        return {"source": "test"}

    def economy_figure(self, iso3, field):
        return {"value": self.gdp} if self.gdp else None

    def covered_shares(self, iso3, heading):
        return {}                   # no row in covered_shares.csv: the flat coverage assumption applies

    def usmca_claimed(self, iso3, scope="all"):
        return {}

    def usmca_recent(self, iso3, scope, window):
        return {}

    def ordinary_rates(self, iso3):
        return {}                   # no row in ordinary_rates.csv

    def list_parts(self, iso3):
        return []                   # no row in the mart scenario_list_coverage


def table(reporter, partner, *rows):
    return Table(reporter, partner, 2023, {r["group"]: r for r in rows}, "url")


def test_every_product_group_is_mapped_to_industries():
    assert set(analysis.PRODUCERS) == set(analysis.BUYERS) == set(PRODUCT_GROUPS)


def test_groups_without_trade_or_rates_are_left_out_with_a_reason():
    t = table("USA", "XXX", row("Metals", 10.0, 2.0), row("Fuels", 0.0, 1.0), row("Wood", 5.0))
    groups, skipped = analysis.build_groups(t, "additive", 10)
    assert [g["group"] for g in groups] == ["Metals"]
    assert dict(skipped) == {"Fuels": "no trade reported", "Wood": "no tariff average reported"}
    assert groups[0]["imports"] == 10000


def test_simple_average_is_used_only_when_the_weighted_one_is_missing():
    assert analysis.usable_rate(row("Wood", 1, 3.0, 9.0)) == (3.0, "ahs_weighted")
    assert analysis.usable_rate(row("Wood", 1, None, 9.0)) == (9.0, "ahs_simple")


def test_total_heading_adds_only_the_difference():
    t = table("USA", "JPN", row("Footwear", 1.0, 9.0))
    groups, _ = analysis.build_groups(t, "total", 12.5)
    assert groups[0]["extra_points"] == 3.5


def test_scenario_uses_the_live_heading_and_reports_gdp_share():
    heading = {"htsno": "9903.05.31", "kind": "additive", "points": 12.5, "program": {"id": "x"}}
    store = FakeStore(heading, {("USA", "CHN"): table("USA", "CHN", row("Metals", 100.0, 0.0))}, gdp=1e6)
    result = analysis.analyse(store, "CHN", draws=50)
    assert result["points"] == 12.5 and "9903.05.31" in result["basis"]
    assert result["exposure_share_gdp"] == pytest.approx(0.1)
    assert result["exports"] is None and "test gap" in result["problems"][0]


def test_a_rate_you_enter_replaces_the_heading():
    heading = {"htsno": "x", "kind": "total", "points": 12.5, "program": {"id": "x"}}
    result = analysis.analyse(FakeStore(heading), "CHN", points=30, draws=10)
    assert (result["kind"], result["points"], result["heading"]) == ("additive", 30, None)


def test_no_heading_means_zero_and_says_so():
    result = analysis.analyse(FakeStore(), "AAA", draws=10)
    assert result["points"] == 0.0 and "no live country-wide heading" in result["basis"]


def test_the_larger_of_two_headings_is_used_and_the_other_is_listed():
    store = FakeStore()
    store.wide = [{"htsno": "a", "kind": "additive", "points": 12.5, "program": {"id": "x"}},
                      {"htsno": "b", "kind": "additive", "points": 25.0, "program": {"id": "x"}}]
    result = analysis.analyse(store, "BRA", draws=10)
    assert result["points"] == 25.0
    assert [h["htsno"] for h in result["other_headings"]] == ["a"]


def test_industry_exposure_splits_shared_groups_and_adds_up():
    imports = {"groups": [{"group": "Mach and Elec", "buyer_cost": 10.0, "lost_sales": 4.0}]}
    rows = {r["industry"]: r for r in analysis.exposure_by_industry(imports, None)}
    assert rows["BusEq"]["buyer_cost"] == 5.0 and rows["Shops"]["buyer_cost"] == 5.0
    assert rows["Manuf"]["protected_sales"] == 2.0
    assert sum(r["buyer_cost"] for r in rows.values()) == 10.0


def test_the_united_states_on_itself_is_refused():
    assert analysis.analyse(FakeStore(), "USA")["problems"]


def test_starting_duty_is_the_live_heading_unless_a_rate_is_entered(store):
    assert analysis.starting_duty(store, "JPN", None)[1:] == ("total", 12.5, "heading 9903.05.49")
    assert analysis.starting_duty(store, "JPN", 30.0) == (None, "additive", 30.0, "rate you entered")
    assert analysis.starting_duty(store, "ALB", None)[:3] == (None, "additive", 0.0)


def test_exceptions_written_for_the_country_are_reported_with_its_heading(store):
    canada = analysis.analyse(store, "CAN", draws=10)
    assert [h["htsno"] for h in canada["exceptions"]] == ["9903.05.93"]
    assert analysis.analyse(store, "CAN", points=5.0, draws=10)["exceptions"] == []


def test_metals_are_outside_the_country_wide_action_and_inside_a_rate_you_enter(store):
    live, typed = analysis.analyse(store, "CHN", draws=10), analysis.analyse(store, "CHN", points=12.5, draws=10)
    assert "9903.05.90" in dict(live["imports"]["skipped"])["Metals"]
    assert "Metals" in {g["group"] for g in typed["imports"]["groups"]}
    metals = next(g["lost_sales"] for g in typed["imports"]["groups"] if g["group"] == "Metals")
    assert typed["imports"]["central"]["lost_sales"] - live["imports"]["central"]["lost_sales"] == pytest.approx(metals)


def test_exposure_to_gdp_counts_all_sales_even_the_excepted_ones(store):
    china = analysis.analyse(store, "CHN", draws=10)
    sales = sum(r["import_kusd"] for r in store.table("USA", "CHN").products()) * 1000
    assert china["exposure_share_gdp"] == pytest.approx(sales / store.economy_figure("CHN", "gdp_usd")["value"])


def test_covered_shares_from_the_file_replace_the_assumption_and_a_partner_without_a_row_keeps_it():
    """A row of covered_shares.csv as the Spark job writes it: $1,000 of Vegetable trade, $700 on lists the code
    decides, $100 on a conditional list, so covered 1 - 700/1000 = 0.30, or 0.20 if every condition is met.
    At the central condition_met of one half: 0.30 - 0.5 x (0.30 - 0.20) = 0.25."""
    row = {"year": 2023, "imports_usd": 1000.0, "listed_usd": 700.0, "conditional_usd": 100.0,
           "covered_share": 0.30, "covered_share_if_conditions_met": 0.20}

    class Store(FakeStore):
        def covered_shares(self, iso3, heading):
            return {"Vegetable": row} if (iso3, heading) == ("CHN", "9903.05.31") else {}
    cover = analysis.code_coverage(Store(), "CHN", {"htsno": "9903.05.31"})
    # A row without a basis (a file written before the column) counts as the even split, nothing read by line.
    assert cover == {"Vegetable": {"cover_high": 0.30, "cover_low": 0.20, "code_trade": 1000.0, "code_year": 2023,
                                   "cover_basis": "even split", "lines_share": 0.0}}
    assert analysis.covered(cover["Vegetable"], 0.75) == (pytest.approx(0.25), "trade by code")
    assert analysis.code_coverage(Store(), "BRA", {"htsno": "9903.05.31"}) == {}
    assert analysis.covered({"group": "Vegetable"}, 0.75) == (0.75, "assumed")
