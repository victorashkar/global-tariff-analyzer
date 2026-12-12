import pytest

from tests.conftest import without_trade_by_code


def test_ranking_opens_and_counts_every_country(browser, store):
    html = browser.text("/ranking")
    have = int(html.split(" countries ranked")[0].split("<p>")[-1])
    lack = int(html.split(" countries ranked, ")[1].split(" ")[0])
    assert have + lack == len(store.countries) - 1 and "None" not in html


@pytest.mark.parametrize("order", ["lost_sales", "lost_share", "exposure", "points", "name"])
def test_every_order_works(browser, order):
    assert "Which countries" in browser.text("/ranking?order=%s" % order)


def test_order_changes_who_comes_first(browser):
    first = [browser.rows("/export/ranking.csv?order=%s" % o)[0]["iso3"] for o in ("lost_sales", "name")]
    assert first[0] != first[1] == "AFG"


@pytest.mark.parametrize("query", ["order=luck", "points=-1", "points=abc"])
def test_wrong_ranking_input_is_explained(browser, query):
    assert 'role="alert"' in browser.text("/ranking?" + query)
    browser.text("/export/ranking.csv?" + query, 400)


def test_compare_shows_both_countries_and_their_headings(browser):
    html = browser.text("/compare?a=CHN&b=JPN")
    assert "9903.05.31" in html and "12.5 in total" in html and "Footwear" in html


def test_compare_every_country_with_one_that_has_everything(browser, store):
    for iso3 in store.countries:
        if iso3 != "USA":
            assert "None" not in browser.text("/compare?a=%s&b=CHN" % iso3), iso3


@pytest.mark.parametrize("query", ["a=XXX&b=CHN", "a=USA&b=CHN", "a=&b=CHN"])
def test_wrong_countries_are_explained(browser, query):
    assert "Choose two countries" in browser.text("/compare?" + query, 400)


def test_countries_with_their_own_exceptions_are_marked(browser):
    canada = browser.text("/country/CAN")
    assert "9903.05.93" in canada and "the share of each group entered free under USMCA, one figure per group" in canada
    assert "assume half of that trade meets it" not in canada
    # 9903.05.97 is Cyprus's own exception heading; with its trade by code removed, the lists cannot be matched.
    assert "can be much too large" not in browser.text("/country/CYP")
    assert "can be much too large" in without_trade_by_code("CYP")[0].text("/country/CYP")
    assert "can be much too large" not in browser.text("/country/CHN")
    marked = {r["iso3"]: r["own_exceptions"] for r in browser.rows("/export/ranking.csv")}
    assert marked["MEX"] == "9903.05.94" and marked["CHN"] == ""
