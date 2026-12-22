import json
import re
from urllib.parse import quote

import pytest

from tariffatlas.paths import DATA
from tariffatlas.web.csvfile import safe_cell
from tariffatlas.web.formatting import money


@pytest.mark.parametrize("url", ["/", "/markets", "/ask", "/news", "/sources", "/method"])
def test_pages_open_and_carry_the_disclaimer(browser, url):
    assert "not investment advice" in browser.text(url)


def test_every_country_page_opens(browser, store):
    for iso3 in store.countries:
        html = browser.text("/country/%s" % iso3)
        assert "None" not in html, iso3


def test_country_code_may_be_lower_case_and_unknown_is_404(client, browser):
    assert "China" in browser.text("/country/chn")
    assert client.get("/country/XXX").status_code == 404


def test_country_page_shows_figure_source_year_and_date(browser, store):
    html = browser.text("/country/IND")
    assert "wits.worldbank.org/CountryProfile/en/Country/IND/Year/2023" in html
    assert "retrieved %s" % store.manifest["wits"]["retrieved"] in html
    assert "9903.05.44" in html and "hts.usitc.gov" in html


def test_missing_figures_are_stated(browser):
    assert "WITS publishes trade values but no tariff averages" in browser.text("/country/TWN")
    assert "WITS has no entry for Puerto Rico" in browser.text("/country/PRI")


def test_scenario_form_changes_the_result(browser):
    html = browser.text("/country/CHN?points=50&retaliation=20")
    assert "Scenario: 50 points" in html and "rate you entered" in html
    assert html.count("5% to 95% range") == 2             # both sides now have an effect


@pytest.mark.parametrize("bad", ["abc", "-1", "301", "nan", "inf"])
def test_bad_rates_give_a_message_not_a_crash(client, browser, bad):
    assert 'role="alert"' in browser.text("/country/CHN?points=%s" % bad)
    assert client.get("/export/analysis/CHN.csv?points=%s" % bad).status_code == 400


def test_two_country_wide_headings_are_both_disclosed(browser):
    html = browser.text("/country/BRA")
    assert "Heading 9903.05.27" in html and "does not settle whether the two add up" in html


def test_map_data_has_a_value_or_a_reason_for_every_country(client, store):
    for metric in ("mfn", "applied", "on_us", "on_us_notified", "us_on", "us_extra", "overhang", "overhang_us"):
        data = client.get("/api/map?metric=%s" % metric).get_json()
        assert len(data["countries"]) == len(store.countries)
        for c in data["countries"].values():
            assert c["value"] is not None or c["why"]
    assert client.get("/api/map?metric=nope").status_code == 400


def test_map_shapes_join_to_the_data(client):
    import json
    from tariffatlas.paths import ROOT
    shapes = json.loads((ROOT / "tariffatlas/web/static/vendor/countries-50m.json").read_text())
    ids = {g.get("id") for g in shapes["objects"]["countries"]["geometries"]} - {None}
    assert ids == set(client.get("/api/map?metric=mfn").get_json()["countries"])


def test_tariff_export_matches_the_store(browser, store):
    out = [r for r in browser.rows("/export/tariffs/CHN.csv") if "on US goods" in r["table"]]
    table = store.table("CHN", "USA")
    assert len(out) == 16
    for r in out:
        assert float(r["applied_weighted_pct"]) == table.rows[r["product_group"]]["ahs_weighted"]
        assert r["source_url"] == table.url and r["retrieved"]


def test_analysis_export_adds_up_to_the_page_total(browser, store):
    from tariffatlas.analysis import analyse
    total = sum(float(r["lost_sales_usd"]) for r in browser.rows("/export/analysis/CHN.csv")
                if r["side"] == "imports")
    assert total == pytest.approx(analyse(store, "CHN", draws=10)["imports"]["central"]["lost_sales"], abs=20)


def test_other_exports(client, browser):
    assert any(r["status"] == "ended" for r in browser.rows("/export/headings/CHN.csv"))
    assert len(browser.rows("/export/events.csv")) == 27 * 12
    assert len(browser.rows("/export/map.csv?metric=us_extra")) > 200
    assert client.get("/export/map.csv?metric=x").status_code == 400


def test_cells_that_a_spreadsheet_would_run_are_defused():
    assert safe_cell("=1+1") == "'=1+1" and safe_cell(-5) == -5 and safe_cell(None) == ""


def test_ask_page_answers_with_links_and_refuses(browser):
    html = browser.text("/ask?q=What+is+the+US+tariff+on+China")
    assert "12.5 points" in html and "hts.usitc.gov" in html
    assert "do not answer that" in browser.text("/ask?q=who+won+the+world+cup")
    assert "investment advice" in browser.text("/ask?q=should+i+buy+ford")


def test_question_text_is_escaped(browser):
    assert "<script>alert" not in browser.text("/ask?q=<script>alert(1)</script>")


def test_news_api_reports_offline_without_inventing_items(client):
    data = client.get("/api/news").get_json()
    assert data["overall"] == "offline"
    assert all(f["items"] == [] and f["error"] for f in data["feeds"]) and data["stubs"]


def test_stubs_are_labelled_on_the_sources_page(browser):
    assert "Stub:" in browser.text("/sources")


def test_markets_page_warns_about_chance(browser):
    html = browser.text("/markets")
    # No negative zero: "-0.00" is fine only when more digits follow (-0.009).
    assert "by chance alone" in html and not re.search(r"-0\.0+(?![0-9])", html)


def test_responses_restrict_scripts_to_this_site(client):
    assert "default-src 'self'" in client.get("/").headers["Content-Security-Policy"]


@pytest.mark.parametrize("value,text", [(None, "no data"), (1.25e12, "$1.2 trillion"), (3.0e9, "$3.0 billion"),
                                        (-4.0e6, "-$4.0 million"), (1500, "$1.5 thousand"), (-1e-6, "$0")])
def test_money(value, text):
    assert money(value) == text


def test_markets_page_reports_corrected_tests(browser):
    html = browser.text("/markets")
    assert "0 by Benjamini-Hochberg, 0 by Holm (t test); 0 and 0 (calendar-time test)" in html and "None" not in html
    rows = browser.rows("/export/event-tests.csv")
    assert len(rows) == 48 and all(float(r["holm"]) >= float(r["p"]) for r in rows)
    assert all(float(r["calendar_holm"]) >= float(r["calendar_p"]) for r in rows)
    assert {r["window"] for r in rows} == {"signing", "pre"}


def test_markets_page_shows_the_pre_event_window_and_how_many_events_share_days(browser):
    html = browser.text("/markets")
    market = json.loads((DATA / "markets" / "event_study.json").read_text())
    assert "Before signing: the 10 trading days before each action" in html
    assert "Why shared days matter:" in html and "shared_event_days.sql" in html
    for direction in ("raise", "ease"):
        o = market["pre_event"]["directions"][direction]["overlap"]
        cells = '<td class="num">%d</td><td class="num">%d</td><td class="num">%d</td><td class="num">%d</td>' % (
            o["events"], o["events_sharing"], o["pairs_sharing"], o["shared_days"])
        assert cells in html
    # The announcement that moves a pre-event window is quoted, with its document.
    assert "On July 22, 2025, I announced a framework agreement" in html and "2026-11158" in html
    rows = browser.rows("/export/events.csv")
    japan = [r for r in rows if r["signed"] == "2025-09-04"]
    assert japan and all(r["pre_window_ends_before"] == "2025-07-22" for r in japan)
    spread = browser.rows("/export/event-placebo.csv")
    # Three designs over both windows and the shifted design over the pre-event window: 3 x 48 + 24.
    assert {r["window"] for r in spread} == {"signing", "pre"} and len(spread) == 168


def test_method_page_covers_every_calculation(browser):
    html = browser.text("/method")
    for words in ("customs value", "P^(sigma - eta)", "restrictiveness index", "effective protection", "signed-rank"):
        assert words in html


def test_sources_page_names_the_synthetic_data_and_the_fee_year(browser):
    html = browser.text("/sources")
    assert "make_synthetic_shipments.py" in html and "fiscal 2027" in html and "$670.86" in html


def test_markets_page_shows_the_placebo_reading(browser):
    html = browser.text("/markets")
    assert "Placebo dates: what luck looks like here" in html and "p, placebo dates (average)" in html
    assert "p, matched placebo dates (average)" in html and "placebo days matched to the market move" in html
    # Which design each column uses is said on the page.
    assert 'Columns headed "placebo" use any ordinary day; columns headed "matched" use days matched' in html


def test_markets_page_shows_the_third_design_and_the_question_each_answers(browser):
    html = browser.text("/markets")
    assert "Three designs, three questions." in html
    assert "whether tariff days were unusual for that industry" in html
    assert "Third design: placebo days matched to each industry" in html
    assert "p, volatility-matched placebo dates (average)" in html
    # The p-values of the three designs for Durable goods after raises, as stored.
    stored = json.loads((DATA / "markets" / "placebo.json").read_text())
    for block in (stored, stored["matched"], stored["volatility_matched"]):
        assert "%.3f" % block["directions"]["raise"]["Durbl"]["p"] in html
    rows = {(r["direction"], r["industry"]): r for r in browser.rows("/export/event-tests.csv")
            if r["window"] == "signing"}
    durables = rows[("raise", "Durbl")]
    assert float(durables["volatility"]) == stored["volatility_matched"]["directions"]["raise"]["Durbl"]["p"]
    assert float(durables["volatility_t"]) == stored["volatility_matched"]["directions"]["raise"]["Durbl"]["p_t"]
    rows = browser.rows("/export/event-tests.csv")
    assert all(0 <= float(r["placebo"]) <= 1 and float(r["placebo_holm"]) >= float(r["placebo"]) for r in rows)
    assert all(0 <= float(r["matched"]) <= 1 and float(r["matched_holm"]) >= float(r["matched"]) for r in rows)
    assert all(0 <= float(r["volatility"]) <= 1 and float(r["volatility_holm"]) >= float(r["volatility"]) for r in rows)
    spread = browser.rows("/export/event-placebo.csv")
    assert len(spread) == 168
    assert {r["design"] for r in spread} == {"any ordinary day", "matched to the market move",
                                             "matched to each industry's own volatility",
                                             "the real windows shifted together by one offset"}
    for r in spread:
        assert float(r["placebo_p2_5"]) <= float(r["placebo_p50"]) <= float(r["placebo_p97_5"])


def test_markets_page_offers_12_or_49_industries_and_corrects_over_the_set_chosen(browser):
    html = browser.text("/markets?industries=49")
    assert "how far did each of 49 US industry portfolios" in html and "None" not in html
    assert "196 averages of the 49 industries are tested (98 per window), and the corrections count all 196" in html
    assert "1 by Benjamini-Hochberg, 1 by Holm (t test)" in html
    assert "Steel works" in html and "Healthcare" in html and '<option value="49" selected>' in html
    assert 'href="/export/event-tests.csv?industries=49"' in html and 'href="/export/events.csv?industries=49"' in html
    assert not re.search(r"-0\.0+(?![0-9])", html)
    # The 12 stay the default, with their own corrections over 48.
    assert "48 averages of the 12 industries are tested" in browser.text("/markets")
    assert "48 averages of the 12 industries" in browser.text("/markets?industries=12")


def test_both_csvs_follow_the_set_chosen(browser):
    rows = browser.rows("/export/event-tests.csv?industries=49")
    assert len(rows) == 196 and len({r["industry"] for r in rows}) == 49
    # Holm over 196: the smallest p (healthcare after duties were raised) times 196.
    first = min(rows, key=lambda r: float(r["p"]))
    assert first["industry"] == "Hlth" and float(first["holm"]) == pytest.approx(196 * float(first["p"]))
    assert all(float(r["holm"]) >= float(r["p"]) and float(r["bh"]) >= float(r["p"]) for r in rows)
    events = browser.rows("/export/events.csv?industries=49")
    assert len(events) == 27 * 49
    steel = next(r for r in events if r["industry"] == "Steel works" and r["trading_day"] == "20250210")
    assert steel["abnormal_return_pct"] == "3.958"
    spread = browser.rows("/export/event-placebo.csv?industries=49")
    assert len(spread) == 2 * 3 * 98 + 98


def test_an_unreadable_set_of_industries_names_the_field_and_shows_the_12(browser):
    html = browser.text("/markets?industries=50")
    assert "Industries: choose 12 or 49" in html and "how far did each of 12 US industry portfolios" in html
    assert len(browser.rows("/export/event-tests.csv?industries=abc")) == 48


def test_markets_page_and_both_csvs_show_the_shifted_design_of_the_pre_event_window(browser):
    stored = json.loads((DATA / "markets" / "placebo.json").read_text())
    shifted = stored["pre_event"]["shifted"]
    html = browser.text("/markets")
    assert "Fourth design, pre-event window only: the real windows shifted together" in html
    assert "the %d offsets" % shifted["offsets_allowed"] in html
    assert "(%d days among the &#34;raise&#34; windows, %d among the &#34;ease&#34; windows)" % (
        shifted["shared_days_every_draw"]["raise"], shifted["shared_days_every_draw"]["ease"]) in html or \
        '(%d days among the "raise" windows, %d among the "ease" windows)' % (
        shifted["shared_days_every_draw"]["raise"], shifted["shared_days_every_draw"]["ease"]) in html
    assert "p, shifted (average)" in html
    assert "%.3f" % shifted["directions"]["ease"]["Hlth"]["p"] in html
    # Every draw shares what the real windows share.
    assert shifted["shared_days_every_draw"] == stored["pre_event"]["shared_days"]["real"]
    assert stored["pre_event"]["shared_days"]["shifted"] == {d: float(n) for d, n in
                                                             stored["pre_event"]["shared_days"]["real"].items()}

    rows = browser.rows("/export/event-tests.csv")
    pre = [r for r in rows if r["window"] == "pre"]
    assert len(pre) == 24 and all(r["shifted"] == "" for r in rows if r["window"] == "signing")
    health = next(r for r in pre if r["industry"] == "Hlth" and r["direction"] == "ease")
    assert float(health["shifted"]) == shifted["directions"]["ease"]["Hlth"]["p"]
    assert float(health["shifted_t"]) == shifted["directions"]["ease"]["Hlth"]["p_t"]
    # Holm and Benjamini-Hochberg over the 24 pre-event averages: the smallest p times 24 for both.
    smallest = min(pre, key=lambda r: float(r["shifted"]))
    assert float(smallest["shifted_holm"]) == pytest.approx(min(1, 24 * float(smallest["shifted"])))
    assert float(smallest["shifted_bh"]) <= float(smallest["shifted_holm"])
    assert all(float(r["shifted_holm"]) >= float(r["shifted_bh"]) >= float(r["shifted"]) for r in pre)
    spread = [r for r in browser.rows("/export/event-placebo.csv")
              if r["design"] == "the real windows shifted together by one offset"]
    assert len(spread) == 24 and {r["window"] for r in spread} == {"pre"}

    rows = browser.rows("/export/event-tests.csv?industries=49")
    pre = [r for r in rows if r["window"] == "pre"]
    assert len(pre) == 98 and all(r["shifted"] for r in pre)
    smallest = min(pre, key=lambda r: float(r["shifted"]))
    assert float(smallest["shifted_holm"]) == pytest.approx(min(1, 98 * float(smallest["shifted"])))


def test_markets_page_shows_both_sides_of_the_shifted_design(browser):
    """The stored study's forward side drew no runs (no offset fits after the last action); the page says so beside
    the backward side's runs and share of placebo averages beyond the real ones, and the CSVs carry the columns."""
    for size, query in ((12, ""), (49, "?industries=49")):
        stored = json.loads((DATA / "markets" / ("placebo.json" if size == 12 else "placebo_49.json")).read_text())
        pre = stored["pre_event"]
        back, forward = pre["shifted"], pre["shifted_forward"]
        assert pre["shifted_draws"] == {"before": back["draws"], "after": forward["draws"],
                                        "after_by_group": pre["grouped_forward"]["draws"]}
        assert back["side"] == "before" and forward["side"] == "after" and back["offset_range"][1] < 0
        html = browser.text("/markets" + query)
        assert "Both sides: moved back and moved on" in html and "moved_window_days.sql" in html
        assert "Moved back, before the actions" in html and "Moved on, after the actions" in html
        mean = sum(r["share_beyond"] for block in back["directions"].values() for r in block.values()) / \
            back["beyond"]["averages"]
        assert back["beyond"]["mean_share"] == pytest.approx(mean, abs=1e-4)
        assert ("%.1f%%" % (100 * back["beyond"]["mean_share"])) in html
        tests = browser.rows("/export/event-tests.csv" + query)
        if forward["draws"]:
            assert all(r["shifted_forward"] for r in tests if r["window"] == "pre")
        else:
            assert "no runs: no offset fits" in html
            assert "%d trading days follow the last one" % forward["trading_days_after_last_window"] in html
            assert "puts %d of the %d windows" % (forward["closest"]["windows_off"], forward["closest"]["windows"]) \
                in html
            assert all(r["shifted_forward"] == "" for r in tests)
        spread = [r for r in browser.rows("/export/event-placebo.csv" + query)
                  if r["design"] == "the real windows shifted together by one offset"]
        # Rows in the stored order, direction by direction, industry by industry.
        assert [float(r["share_of_placebo_averages_beyond_real"]) for r in spread] == [
            r["share_beyond"] for block in back["directions"].values() for r in block.values()]


def test_markets_page_and_both_csvs_show_the_groups_moved_on_apart(browser):
    """The design that moves each group of pre-event windows on by its own offset sits in the table beside the two
    sides of the shifted design, with how many offsets each group allows; on the stored data no draw fits, and the
    page gives the room the groups need against the room free and the closest draw. The CSV columns are there and
    empty."""
    for size, query in ((12, ""), (49, "?industries=49")):
        stored = json.loads((DATA / "markets" / ("placebo.json" if size == 12 else "placebo_49.json")).read_text())
        grouped = stored["pre_event"]["grouped_forward"]
        html = browser.text("/markets" + query)
        assert "Moved on group by group" in html and "Moved on group by group, after the actions" in html
        assert "%d groups, %d to %d each" % (grouped["groups"], min(grouped["offsets_by_group"]),
                                             max(grouped["offsets_by_group"])) in html
        assert "The 27 real windows split into 14 groups" in html
        assert "The moved groups cover 196 trading days between them" in html and "can cover 147" in html
        assert "no runs: no draw fits: the groups need more days than are free" in html
        assert "the groups need 49 days more than are free" in html
        assert "still had %d of the 14 groups sharing a day" % grouped["closest"]["groups_clashing"] in html
        assert "p, grouped on (average)" not in html
        tests = browser.rows("/export/event-tests.csv" + query)
        assert {"grouped_forward", "grouped_forward_t", "grouped_forward_holm", "grouped_forward_bh"} <= set(tests[0])
        assert all(r["grouped_forward"] == "" for r in tests)
        spread = browser.rows("/export/event-placebo.csv" + query)
        assert not [r for r in spread if "its own offset" in r["design"]]


def test_ask_page_sets_two_countries_in_two_columns(browser):
    html = browser.text("/ask?q=" + quote("Is China's duty on machinery higher than Vietnam's?"))
    pair = html.split('<div class="answer-pair">')[1].split("</div>")[0]
    china, vietnam = pair.split("<section")[1:]
    assert 'href="/country/CHN"' in china and "9903.05.31" in china and "1.05%" in china
    assert 'href="/country/VNM"' in vietnam and "9903.05.84" in vietnam and "0.45%" in vietnam
    assert "China&#39;s is 0.60 points higher" in html and 'href="/compare?a=CHN&amp;b=VNM"' in html
    assert "at most two countries" in browser.text("/ask?q=" + quote("China, Vietnam and Mexico on toys"))
    assert "answer-pair" not in browser.text("/ask?q=What+is+the+US+tariff+on+China")
