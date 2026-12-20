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


EQUAL = "/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667"
TWO = ("&imports=100&exports=100&partner_name=A&partner_imports=60&partner_exports=60&partner_supply=4"
       "&partner_name=B&partner_imports=40&partner_exports=40&partner_supply=2")


def game(client, query, status=200):
    response = client.get("/api/terms-of-trade/game?" + query.split("?", 1)[-1])
    assert response.status_code == status
    return response.get_json()


@pytest.mark.parametrize("extra,d,rate", [("", "0.549", "82.0%"),                       # the textbook case, unchanged
                                          ("&punish_multiple=2", "0.347", "187.9%"),     # 0.034129 / 0.098248
                                          ("&punish_years=3", "0.613", "63.1%"),         # d + d^2 + d^3 = 1.21942
                                          ("&punish_multiple=0.5", "0.957", "4.5%")])    # milder: more patience
def test_the_punishment_controls_move_the_threshold(browser, client, extra, d, rate):
    view = game(client, EQUAL + extra)
    assert (view["you"], view["you_rate"]) == (d, rate)
    assert view["table"][0][-2:] == [d, rate] and view["table"][1][-2:] == [d, rate]
    html = browser.text(EQUAL + extra)
    assert '<strong id="game-you">%s</strong>' % d in html


def test_two_partners_are_read_from_the_partners_table(client, browser):
    """The two-partner case of tests/test_terms_of_trade.py on $100 each way: T = 5.5942, W = -0.6174, d = 0.9006.
    Alone, B cannot hold you to free trade, so cheating on one at a time would pay at any discount factor."""
    view = game(client, EQUAL + TWO)
    assert view["table"][0] == ["You, against every partner", "25.00% to 50.00%", "25.00%", "$6", "-$1", "0.901",
                                "11.0%"]
    assert [row[0] for row in view["table"]] == ["You, against every partner", "A", "B"]
    assert view["table"][2][1:3] == ["25.00%", "50.00%"]           # B's tariff on you, your punishment on B
    assert "no discount factor below 1 would then keep you from cheating on at least one" in view["verdict"]
    assert "against 0.901 when they answer together" in view["verdict"]
    html = browser.text(EQUAL + TWO)
    assert html.count('name="partner_name"') == 3                    # A, B and one blank row to add another
    assert 'value="A"' in html and 'value="B"' in html


def test_shares_that_do_not_add_up_are_scaled(client):
    """60 and 40 typed as 3 and 2 give the same game, and the page says the shares were scaled."""
    scaled = game(client, EQUAL + TWO.replace("=60", "=3").replace("=40", "=2"))
    assert scaled["you"] == "0.901" and scaled["scaled"]
    assert not game(client, EQUAL + TWO)["scaled"]


def test_the_chart_marks_the_chosen_length(client):
    """The chart runs from 20 (d = 1) to 216 (d = 0) on its 196-unit-high box: 0.549 sits at 20 + 196 x 0.451."""
    view = game(client, EQUAL)
    assert len(view["points"]["you"].split()) == 11
    assert view["marker"]["you"] == [616.0, pytest.approx(20 + 196 * (1 - 0.549433), abs=0.1)]
    assert game(client, EQUAL + "&punish_years=3")["marker"]["you"][0] == 168.0
    assert view["points"]["you"].split()[0].endswith(",20")        # one year of punishment holds nothing here


def test_a_harsher_punishment_says_what_it_costs_the_punisher(client):
    """At 50% the partner gains $100 million x 0.017524 = $17.5 million a year, not $34.1 million at 25%."""
    assert "the partners gain $17.5 million a year while punishing you, against $34.1 million" in game(
        client, EQUAL + "&punish_multiple=2")["verdict"]
    assert "more patience is needed" in game(client, EQUAL + "&punish_multiple=0.5")["verdict"]


def test_a_limited_punishment_that_is_too_short_is_explained(client):
    """Equal sides, one year: d >= T / -W = 1.21942 has no solution below 1."""
    view = game(client, EQUAL + "&punish_years=1")
    assert view["you"] == "none below 1"
    assert "1 year of punishment cost it less than its own tariff gains it" in view["verdict"]


@pytest.mark.parametrize("query,message", [("punish_years=2.5", "whole number of years"),
                                           ("punish_years=12", "between 1 and 11"),
                                           ("punish_multiple=9", "between 0.25 and 4"),
                                           ("partner_name=A&partner_imports=0&partner_exports=0", "above zero"),
                                           ("partner_name=A&partner_imports=50&partner_supply=0", "supply elasticity of A")])
def test_wrong_game_input_is_explained(client, browser, query, message):
    assert message in game(client, query, 400)["problem"]
    assert message in browser.text("/terms-of-trade?" + query)
