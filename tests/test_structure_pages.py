import pytest


def test_every_country_has_a_page_or_a_reason(browser, store):
    for iso3 in store.countries:
        html = browser.text("/structure/%s" % iso3)
        assert "None" not in html and ("Escalation" in html or 'class="missing"' in html), iso3


def test_the_partner_changes_the_figures(browser):
    assert browser.text("/structure/IND") != browser.text("/structure/IND?partner=USA")
    assert "the United States" in browser.text("/structure/ind?partner=USA")


def test_the_calculator_shows_the_hand_worked_case(browser):
    html = browser.text("/structure/IND?output=20&inputs=5&share=60")
    assert "(20 - 0.6 x 5) / (1 - 0.6) = <strong>42.50%" in html and "protected more" in html


@pytest.mark.parametrize("query,words", [("output=2&inputs=10&share=50", "costs the maker more"),
                                         ("output=10&inputs=10&share=50", "agree"),
                                         ("output=10&inputs=12&share=20", "protected less")])
def test_the_explanation_follows_the_result(browser, query, words):
    assert words in browser.text("/structure/IND?" + query)


@pytest.mark.parametrize("query", ["share=100", "output=abc", "inputs=-1"])
def test_wrong_input_is_explained(browser, query):
    assert 'role="alert"' in browser.text("/structure/IND?" + query)


@pytest.mark.parametrize("url", ["/structure/XXX", "/structure/USA?partner=USA", "/structure/IND?partner=CHN"])
def test_unknown_places_and_partners_are_404(browser, url):
    browser.text(url, 404)


def test_export_obeys_the_identity(browser):
    rows = [r for r in browser.rows("/export/structure/IND.csv") if r["measure"] == "Applied rate"]
    value = {r["item"]: float(r["value"]) for r in rows if r["value"]}
    assert value["restrictiveness index"] ** 2 == pytest.approx(value["average"] ** 2 + value["spread"] ** 2)
    assert "no entry for Puerto Rico" in browser.text("/export/structure/PRI.csv", 404)
