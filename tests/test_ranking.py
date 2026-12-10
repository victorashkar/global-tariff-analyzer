import pytest

from tariffatlas import analysis, ranking


def test_a_line_equals_the_country_page(store):
    for iso3 in ("CHN", "CAN", "JPN", "BRA"):
        row, page = ranking.row_for(store, iso3), analysis.analyse(store, iso3, draws=10)
        assert row["lost_sales"] == pytest.approx(page["imports"]["central"]["lost_sales"])
        assert row["lost_share"] == pytest.approx(page["lost_share_gdp"])
        assert row["exposure"] == pytest.approx(page["exposure_share_gdp"])


@pytest.mark.parametrize("order", ranking.ORDERS)
def test_every_country_appears_once_in_order(store, order):
    have, lack = ranking.rank(store, order)
    assert len(have) + len(lack) == len(store.countries) - 1
    assert all(r["missing"] for r in lack)
    values = [r[order] for r in have]
    assert values == sorted(values, reverse=order != "name")


def test_the_same_duty_on_everybody_leaves_no_one_at_another_rate(store):
    have, _ = ranking.rank(store, "lost_sales", points=10.0)
    assert {(r["kind"], r["points"]) for r in have} == {("additive", 10.0)}


def test_no_duty_costs_nobody_anything(store):
    have, _ = ranking.rank(store, "lost_sales", points=0.0)
    assert all(r["lost_sales"] == pytest.approx(0, abs=1e-3) for r in have)
