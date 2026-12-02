import pytest

USMCA = "/origin?agreement=USMCA&value=10000&non_originating=4500&total_cost=9000&excluded_costs=1000"


def test_the_page_opens_with_a_labelled_example_scored_by_hand(browser):
    html = browser.text("/origin")
    assert "invented example" in html and "meets the value rule</strong> of KORUS by the build-down method" in html
    assert "(AV - VNM) / AV = (10,000 - 4,000) / 10,000" in html and "$1,500.00 more imported material allowed" in html
    assert "$500.00 more regional material needed" in html


def test_a_good_that_fails_every_method_is_told_so(browser):
    html = browser.text(USMCA)
    # transaction value: 5,500 / 10,000 = 55%; net cost: 3,500 / 8,000 = 43.75%
    assert "55.00%" in html and "43.75%" in html and "does not meet the value rule" in html


def test_a_threshold_from_the_product_rule_replaces_the_usual_one(browser):
    html = browser.text(USMCA + "&threshold_transaction_value=55")
    assert "by the transaction value method." in html


def test_net_cost_without_a_total_cost_is_listed_with_its_reason(browser):
    html = browser.text("/origin?agreement=USMCA&value=100&non_originating=30")
    assert "not scored: The net cost method needs the producer&#39;s total cost." in html


@pytest.mark.parametrize("query,message", [
    ("agreement=EU&value=1&non_originating=0", "Choose one of the agreements"),
    ("agreement=KORUS&value=&non_originating=", "Enter the value of the good"),
    ("agreement=KORUS&value=abc&non_originating=1", "as a number"),
    ("agreement=KORUS&value=100&non_originating=90&originating=20", "more than the good is worth"),
    ("agreement=KORUS&value=100&non_originating=10&threshold_build_down=120", "between 0 and 100")])
def test_wrong_input_gives_a_message_and_no_result(browser, query, message):
    html = browser.text("/origin?" + query)
    assert 'role="alert"' in html and message in html and "<h2>Result" not in html
    assert message in browser.text("/export/origin.csv?" + query, 400)


def test_the_export_matches_the_page(browser):
    rows = browser.rows("/export/origin.csv?" + USMCA.split("?")[1])
    assert [(r["method"], r["content_percent"], r["passes"]) for r in rows] == [
        ("transaction value", "55.0", "no"), ("net cost", "43.75", "no")]
    assert (rows[0]["material_counted"], float(rows[0]["margin_usd"])) == ("non-originating", -500.0)
