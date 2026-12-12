import pytest

from tests.conftest import without_trade_by_code
from tariffatlas import trade_shift


def test_every_country_has_a_page_or_a_reason(browser, store):
    for iso3 in store.countries:
        if iso3 != "USA":
            html = browser.text("/diversion/%s" % iso3)
            assert "None" not in html and ("<h2>Which one to use" in html or 'class="missing"' in html), iso3


def test_inputs_change_the_result(browser):
    assert "Scenario: 40 points" in browser.text("/diversion/chn?points=40&coverage=100")
    assert browser.text("/diversion/CHN?sigma=1") != browser.text("/diversion/CHN?sigma=5")


def test_a_country_without_a_duty_is_told_so(browser):
    assert "no trade moves" in browser.text("/diversion/ALB")


def test_a_huge_duty_shows_that_smart_was_stopped(browser):
    assert "stopped at zero" in browser.text("/diversion/CHN?points=300&coverage=100")


@pytest.mark.parametrize("query", ["points=abc", "coverage=101", "sigma=-1", "eta=nan", "points=inf"])
def test_wrong_input_is_explained(browser, query):
    assert 'role="alert"' in browser.text("/diversion/CHN?" + query)
    assert "Enter the" in browser.text("/export/diversion/CHN.csv?" + query, 400)


def test_unknown_places_and_places_without_a_table(browser):
    for iso3 in ("XXX", "USA"):
        browser.text("/diversion/" + iso3, 404)
    assert "publishes no table" in browser.text("/export/diversion/GUM.csv", 404)


def test_export_adds_up_to_the_page_total(browser, store):
    rows = browser.rows("/export/diversion/CHN.csv?points=25")
    total = sum(float(r["change_for_country_usd"]) for r in rows if r["method"] == "ces")
    assert total == pytest.approx(trade_shift.run(store, "CHN", points=25)["totals"]["ces"]["target"], abs=20)


@pytest.mark.parametrize("query,words", [("", "softens its own loss"), ("?sigma=1&eta=2", "costs the other origins sales"),
                                         ("?sigma=2&eta=2", "gives the one-elasticity result")])
def test_the_explanation_follows_the_elasticities(browser, query, words):
    assert words in browser.text("/diversion/CHN" + query)


def test_losses_elsewhere_are_not_drawn_as_gains(browser):
    html = browser.text("/diversion/CHN?sigma=1&eta=2")
    assert "Two-level CES: others lose" in html and "Two-level CES: others gain" not in html


def test_a_duty_on_every_other_origin_shrinks_what_they_gain(browser, store):
    alone = trade_shift.run(store, "CHN", points=25, coverage=1)["totals"]["ces"]
    both = trade_shift.run(store, "CHN", points=25, coverage=1, rest_points=25)["totals"]["ces"]
    assert alone["rest"] > 0 > both["rest"] and both["target"] > alone["target"]
    html = browser.text("/diversion/CHN?points=25&coverage=100&rest=25")
    assert "25 extra points on every other origin" in html and "only by the difference" in html
    rows = browser.rows("/export/diversion/CHN.csv?points=25&rest=25")
    assert {r["extra_points_on_others"] for r in rows} == {"25.0"}


def test_a_duty_on_the_others_alone_moves_trade_to_the_country(browser):
    html = browser.text("/diversion/CHN?points=0&rest=20")
    assert "no trade moves" not in html and "Two-level CES: China gain" in html


def test_the_every_origin_page_lists_losers_gainers_and_its_limits(browser):
    html = browser.text("/diversion/every-origin")
    assert "Largest losses" in html and "Largest gains" in html and "China</a>" in html
    assert "Canada" in html and "can be much too large" in html and "pooled" in html
    assert "Taiwan has no tariff table in WITS" in html and "Other Asia, nes" in html


def test_a_partner_without_covered_shares_keeps_the_assumption_and_says_so(browser, store):
    # Estonia (9903.05.39, the EU's heading) has covered shares since the run of 12 December 2026; removed, its pages
    # fall back to the coverage assumption and say so.
    assert "EST" in store.covered_partners()
    assert "No covered share is stored for Estonia" not in browser.text("/diversion/EST")
    browser, store = without_trade_by_code("EST")
    assert "EST" not in store.covered_partners()
    html = browser.text("/diversion/EST")
    assert "No covered share is stored for Estonia" in html and "75% of goods in every group, an assumption" in html
    assert "(assumed)" in html
    assert "No covered share is stored for Estonia" in browser.text("/country/EST")
    china = browser.text("/diversion/CHN")
    assert "the covered share of each product group" in china and "No covered share" not in china


def test_every_origin_inputs_change_the_result_and_bad_ones_are_explained(browser):
    assert browser.text("/diversion/every-origin?coverage=50") != browser.text("/diversion/every-origin")
    assert "even origins without a duty lose" in browser.text("/diversion/every-origin?sigma=1&eta=2")
    assert 'role="alert"' in browser.text("/diversion/every-origin?coverage=abc")
    assert "Enter the" in browser.text("/export/diversion/every-origin.csv?coverage=abc", 400)


def test_the_every_origin_export_adds_up(browser, store):
    rows = browser.rows("/export/diversion/every-origin.csv")
    assert sum(float(r["change_usd"]) for r in rows) == pytest.approx(trade_shift.every_origin(store)["change"],
                                                                      abs=len(rows))
    assert next(r for r in rows if r["iso3"] == "CHN")["heading"].startswith("9903.")
    taiwan = next(r for r in rows if r["iso3"] == "TWN")
    assert (taiwan["imports_from"], taiwan["covered_share_from"]) == ("trade by code", "trade by code")
    # Estonia joined with its trade by code on 12 December 2026. Every origin still "assumed" has no live
    # country-wide heading (Iran, for one), so no duty reaches it and the assumed share changes nothing.
    assert next(r for r in rows if r["iso3"] == "EST")["covered_share_from"] == "trade by code"
    assert all(not r["heading"] for r in rows if r["covered_share_from"] == "assumed")
    assert next(r for r in rows if r["iso3"] == "IRN")["covered_share_from"] == "assumed"
    assert next(r for r in rows if r["iso3"] == "BRA")["covered_share_from"] == "trade by code"
