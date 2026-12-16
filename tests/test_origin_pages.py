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


SHIFT = ("/origin?agreement=USMCA&hts=8402.90&value=10000&total_cost=9000&excluded_costs=1000"
         "&materials=7308.90%2C+3000%2C+steel+structure%0A8402.90%2C+900%2C+boiler+part")


def test_the_worked_shift_example_quotes_each_way_of_the_rule(browser):
    html = browser.text(SHIFT)
    assert "invented example" in html
    assert "The good meets the product-specific rule</strong> of 8402.90" in html
    assert "<q>A change to subheading 8402.90 from any other heading</q>" in html
    assert "<q>No required change in tariff classification to subheading 8402.90, provided there is a regional" in html
    # VNM is the sum of the materials, 3,900: the boiler part ($900, 9%) is saved by de minimis
    assert "worth $900, 9.00% of the transaction value $10,000, no more than 10%" in html
    assert "(TV - VNM) / TV = (10,000 - 3,900) / 10,000 = 61.00%, the rule asks 60%: met." in html


def test_a_good_that_passes_on_value_but_fails_the_shift(browser):
    html = browser.text("/origin?agreement=USMCA&hts=0405.10&value=10000&materials=0401.40%2C+500%2C+cream")
    assert "The good does not meet the product-specific rule</strong> of 0405.10, so it does not originate" in html
    assert "<q>A change to heading 04.05 from any other chapter, except from tariff item 1901.90.aa or 2106.90.dd.</q>" in html
    assert "Annex 4-A (a) excludes it" in html
    # the value table still shows 95% by transaction value, against the usual 60%
    assert "95.00%" in html


def test_the_export_adds_one_row_per_way_of_the_rule(browser):
    rows = browser.rows("/export/origin.csv?" + SHIFT.split("?")[1])
    shift = [r for r in rows if r["method"].startswith("rule 8402.90")]
    assert [(r["method"], r["passes"]) for r in shift] == [
        ("rule 8402.90, way 1 of 2", "meets"), ("rule 8402.90, way 2 of 2", "meets")]
    assert shift[0]["formula"] == "A change to subheading 8402.90 from any other heading"
    assert "De minimis" in shift[0]["findings"]


def test_more_listed_materials_than_vnm_is_refused(browser):
    html = browser.text("/origin?agreement=USMCA&hts=8402.90&value=10000&non_originating=100"
                        "&materials=7308.90%2C+3000")
    assert 'role="alert"' in html and "add up to 3,000, more than the non-originating materials (VNM) of 100" in html


def test_a_code_under_another_agreement_takes_that_agreements_rule(browser):
    # KORUS Annex 6-A prints its own rule for 8402.90: a change of heading, or no change with 35% by build-up or 45% by
    # build-down. Steel of 73.08 makes the change.
    html = browser.text("/origin?agreement=KORUS&hts=8402.90&value=100&materials=7308.90%2C+10")
    assert "Rule of origin of 8402.90 (KORUS Annex 6-A)" in html
    assert "<q>A change to subheading 8402.90 from any other heading</q>" in html
    assert "The good meets the product-specific rule</strong> of 8402.90, so it originates under KORUS" in html
