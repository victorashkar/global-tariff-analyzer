import pytest


def test_the_default_starts_from_the_scenario_assumptions(browser):
    html = browser.text("/terms-of-trade")
    assert "0.95 x 2.53 / (1 - 0.95)" in html and "<strong>2.08%</strong>" in html
    assert "worse off than with no tariff" in html


def test_full_pass_through_means_no_tariff_helps(browser):
    html = browser.text("/terms-of-trade?pass_through=100")
    assert "sellers' price does not move" in html and "any tariff makes the country worse off" in html


@pytest.mark.parametrize("tariff,words", [("21", "a slightly higher tariff would add"), ("100", "This is the optimal"),
                                          ("150", "but less than at 100.00%")])
def test_the_explanation_follows_the_tariff(browser, tariff, words):
    assert words in browser.text("/terms-of-trade?supply=1&demand=1&tariff=" + tariff)


@pytest.mark.parametrize("query,message", [("tariff=abc", "as a number"), ("pass_through=0", "between 0.1 and 100"),
                                           ("demand=0", "between 0.01 and 20"), ("tariff=2000", "between 0 and 1000")])
def test_wrong_input_is_explained(browser, query, message):
    html = browser.text("/terms-of-trade?" + query)
    assert 'role="alert"' in html and message in html
    assert message in browser.text("/export/terms-of-trade.csv?" + query, 400)


def test_the_export_holds_the_hand_case_and_its_identity(browser):
    """eta = eps = 1, t = 21%, imports 1,000,000: terms of trade 82,644.63,
    deadweight (0.0953102 - 0.0909091) x 1,000,000 = 4,401.1."""
    rows = browser.rows("/export/terms-of-trade.csv?supply=1&demand=1&tariff=21&imports=1000000")
    row = next(r for r in rows if r["tariff_percent"] == "21.0")
    assert float(row["terms_of_trade_usd"]) == pytest.approx(82644.63, abs=0.01)
    assert float(row["deadweight_usd"]) == pytest.approx(4401.1, abs=0.1)
    for r in rows:
        assert float(r["national_gain_usd"]) == pytest.approx(
            float(r["terms_of_trade_usd"]) - float(r["deadweight_usd"]), abs=0.02)


def test_a_symmetric_trade_war_is_explained_as_a_loss_for_both(browser):
    html = browser.text("/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667")
    assert "its optimal tariff is <strong>25.00%</strong>" in html
    assert "you -$28.0 million, partner -$28.0 million" in html and "both end worse off" in html


def test_the_default_partner_reads_the_export_assumptions(browser):
    """Partner pass-through 75% and elasticity 1.04: 0.75 x 1.04 / 0.25 = 3.12, so 1 / 3.12 = 32.05%."""
    html = browser.text("/terms-of-trade")
    assert "elasticity for your goods is 3.12" in html and "<strong>32.05%</strong>" in html
    assert "you end worse off than with no tariffs, and the partner better off" in html


def test_a_wrong_partner_input_is_explained(browser):
    assert "partner&#39;s pass-through" in browser.text("/terms-of-trade?partner_pass_through=0")


def test_the_yearly_game_gives_the_patience_free_trade_needs(browser):
    """Equal sides at eta = 2, eps = 4: d = 0.034129 / 0.062116 = 0.549, so rates up to 1 / 0.549 - 1 = 82.0%."""
    html = browser.text("/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667")
    assert html.count('<td class="num">0.549</td><td class="num">82.0%</td>') == 2
    assert "at most 82.0%" in html


def test_the_default_explains_why_free_trade_cannot_be_held_by_threat(browser):
    """US optimal tariff 2.08% hurts the partner less than its 32.05% tariff gains it, so the war is no punishment."""
    html = browser.text("/terms-of-trade")
    assert "none below 1" in html and "costs it less than its own tariff gains it" in html


def test_with_full_pass_through_on_both_sides_no_threat_is_needed(browser):
    assert "free trade needs no threat" in browser.text("/terms-of-trade?pass_through=100&partner_pass_through=100")
