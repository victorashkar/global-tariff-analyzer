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


SYMMETRIC = "/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667"


def test_the_punishment_section_starts_at_the_optimal_tariff_and_repeats_todays_patience(browser):
    """At 100% each side faces the other's 25% optimal tariff and needs d >= 0.549, as in the table above it."""
    html = browser.text(SYMMETRIC)
    assert 'type="range" id="punishment" name="punishment" min="0" max="300" step="5" value="100"' in html
    assert '<output id="punishment-value" for="punishment">100%</output>' in html
    assert html.count('<td class="num" data-cell="1">25.00%</td><td class="num" data-cell="2">0.549</td>') == 2
    assert "its best answer whatever the other does, so the threat is credible" in html


def test_twice_the_optimal_tariff_lowers_the_patience_and_is_not_credible(browser):
    """Equal sides, punishment 50%: p = 1.5^(-1/3) = 0.873580, F = (1 - p^5) / 5 = 0.098250, d = 0.034129 / 0.098250
    = 0.347, so yearly rates up to 1 / 0.347 - 1 = 187.9%."""
    html = browser.text(SYMMETRIC + "&punishment=200")
    assert html.count('<td class="num" data-cell="1">50.00%</td><td class="num" data-cell="2">0.347</td>'
                      '<td class="num" data-cell="3">187.9%</td><td data-cell="4">no</td>') == 2
    assert "not a best response, so the threat is not subgame perfect" in html
    assert '<tr data-share="200" class="is-current">' in html


def test_no_punishment_holds_nothing(browser):
    html = browser.text(SYMMETRIC + "&punishment=0")
    assert "neither side can be held to free trade, however patient" in html
    assert html.count('<td class="num" data-cell="2">none below 1</td>') == 2


def test_the_punishment_chart_has_its_table_and_its_credible_part(browser):
    """Free trade needs F(s) above T = 0.034129. At 45% (s = 11.25%) p = 1.1125^(-1/3) = 0.96506 and
    F = (1 - p^5) / 5 = 0.03256, too little; at 50% (s = 12.5%) p = 0.96150, F = 0.035648, so d = 0.957."""
    html = browser.text(SYMMETRIC)
    chart = html[html.index('<div id="punishment-chart">'):html.index('<table id="punishment-table">')]
    assert 'role="img"' in chart and 'data-plot="56 696 34 254 0 300 0 1"' in chart and "not credible" in chart
    assert html.count('<tr data-share=') == 61                     # 0%, 5%, ..., 300%
    assert "Which part of the curve is credible: from 0% to 100%" in html
    assert "You can be held to free trade from a punishment of 50% of the partner's optimal tariff" in html
    assert '<tr data-share="45"><td class="num">45%</td><td class="num">none below 1</td>' in html
    assert '<tr data-share="50"><td class="num">50%</td><td class="num">0.957</td>' in html
    assert '<script type="application/json" id="punishment-data">' in html
    assert "punishment.js" in html


@pytest.mark.parametrize("value,message", [("abc", "as a number"), ("301", "between 0 and 300"), ("-5", "between 0")])
def test_a_wrong_punishment_is_explained(browser, value, message):
    html = browser.text("/terms-of-trade?punishment=" + value)
    assert 'role="alert"' in html and message in html


def test_the_page_states_the_models_limits(browser):
    html = browser.text("/terms-of-trade")
    assert "one partner and one product in partial equilibrium" in html and "general-equilibrium" in html


# Straight lines, worked on paper (docs/HOW_IT_WORKS.md, section 6): both elasticities 1 on both sides (the partner's
# supply elasticity 1 comes from 50% pass-through with demand 1: 0.5 x 1 / 0.5), $1 billion each way. Trade stops at
# a duty of 2 (200%), the optimal duty is 2/3, so the slider ends at 2 / (2/3) = 300%. At the optimal duty the importer
# gains T = 1/6 of its imports. A punishment of 200% is a duty of 4/3: sellers' price falls by 2/3, a third of the
# trade is left, and the exporters lose 2/3 x (1 + 1/3) / 2 = 4/9, so d = (1/6) / (4/9) = 3/8 = 0.375 and the
# yearly rate may be up to 8/3 - 1 = 166.7%. At 300% trade stops, the exporters lose 1/2 and d = 1/3.
LINES = "/terms-of-trade?demand=1&supply=1&partner_demand=1&partner_pass_through=50&shape=lines"


def test_straight_lines_end_the_slider_at_the_prohibitive_tariff(browser):
    html = browser.text(LINES)
    assert 'type="range" id="punishment" name="punishment" min="0" max="300" step="5" value="100"' in html
    assert ('trade stops at the prohibitive tariff: 200.00% on your imports (your optimal tariff is 66.67%)' in html)
    assert '<input type="radio" name="shape" value="lines" checked>' in html
    assert html.count('<td class="num" data-cell="1">66.67%</td><td class="num" data-cell="2">0.600</td>') == 2


def test_the_hand_worked_straight_line_case_matches_the_page(browser):
    html = browser.text(LINES + "&punishment=200")
    assert html.count('<td class="num" data-cell="1">133.33%</td><td class="num" data-cell="2">0.375</td>'
                      '<td class="num" data-cell="3">166.7%</td><td data-cell="4">no</td>') == 2
    assert '<tr data-share="300"><td class="num">300%</td><td class="num">0.333</td>' in html


def test_a_punishment_past_the_prohibitive_tariff_changes_nothing(browser):
    at_end, beyond = browser.text(LINES + "&punishment=300"), browser.text(LINES + "&punishment=450")
    words = ("From 300% of the optimal tariff on, each punishment is the prohibitive tariff, 200.00%, at which the "
             "cheater&#39;s exports stop altogether: a harsher threat cannot stop trade that has already stopped")
    assert words in at_end and "0.333 for you, 0.333 for the partner" in at_end
    assert 'value="300" aria-valuetext="300% of the optimal tariff"' in beyond     # brought down to the end
    assert words in beyond
    assert words not in browser.text(LINES + "&punishment=295")


def test_the_chart_marks_the_optimal_and_the_prohibitive_tariffs(browser):
    html = browser.text(LINES)
    chart = html[html.index('<div id="punishment-chart">'):html.index('<table id="punishment-table">')]
    assert 'data-plot="56 696 34 254 0 300 0 1"' in chart and "straight lines" in chart
    assert chart.count('class="guide s-muted"') == 2 and ">optimal tariff<" in chart and ">prohibitive<" in chart
    # unequal sides: the default partner's 128.21% stops US exports at 500% of 25.64%; the US 41.61% at 2100% of 1.98%
    html = browser.text("/terms-of-trade?shape=lines")
    assert 'max="2100" step="10"' in html
    assert ">prohibitive, against you<" in html and ">prohibitive, against the partner<" in html
    assert '<tr data-share="500"><td class="num">500%</td>' in html
    for at, reached in (("500", True), ("490", False)):
        page = browser.text("/terms-of-trade?shape=lines&punishment=" + at)
        credible = page[page.index('id="punishment-credible"'):]
        assert ("your exports to it stop altogether" in credible[:credible.index("</span>")]) is reached


def test_constant_elasticity_stays_the_default_and_has_no_prohibitive_tariff(browser):
    for html in (browser.text(SYMMETRIC), browser.text(SYMMETRIC + "&shape=constant")):
        assert '<input type="radio" name="shape" value="constant" checked>' in html
        assert "there is no prohibitive tariff: the slider ends at 300%" in html
        assert html.count('class="guide s-muted"') == 1


def test_the_switch_works_without_javascript(browser):
    """The switch is a form with a Redraw button; it carries the other inputs and a punishment of at most 300%."""
    html = browser.text("/terms-of-trade?shape=lines&punishment=2000&demand=3")
    form = html[html.index('<form method="get" class="shape-switch"'):]
    form = form[:form.index("</form>")]
    assert '<input type="hidden" name="demand" value="3">' in form
    assert '<input type="hidden" name="punishment" value="300">' in form and "<button>Redraw</button>" in form
    assert 'id="shape-kept" name="shape" value="lines"' in html


@pytest.mark.parametrize("query,message", [("shape=round", "constant or lines"),
                                           ("shape=lines&supply=0.5", "at least 1 and finite"),
                                           ("shape=constant&punishment=400", "between 0 and 300")])
def test_a_wrong_shape_is_explained(browser, query, message):
    html = browser.text("/terms-of-trade?" + query)
    assert 'role="alert"' in html and message in html
    assert message in browser.text("/export/punishment.xlsx?" + query, 400)


def test_straight_lines_that_cannot_be_drawn_leave_the_rest_of_the_page(browser):
    html = browser.text("/terms-of-trade?shape=lines&supply=0.5")
    assert 'id="punishment-problem"' in html and "Terms-of-trade gain and deadweight loss" in html
