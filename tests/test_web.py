import csv
import io

import pytest

from tariffatlas.news import NewsDesk
from tariffatlas.sources.http import FetchError
from tariffatlas.web import create_app
from tariffatlas.web.csvfile import safe_cell
from tariffatlas.web.formatting import money


def offline(url):
    raise FetchError("no network in tests")


@pytest.fixture(scope="module")
def client():
    app = create_app(news=NewsDesk(fetch=offline))
    app.testing = True
    return app.test_client()


def page(client, url):
    response = client.get(url)
    assert response.status_code == 200, url
    return response.get_data(as_text=True)


def rows(client, url):
    response = client.get(url)
    assert response.status_code == 200 and response.mimetype == "text/csv"
    assert "attachment" in response.headers["Content-Disposition"]
    return list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))


@pytest.mark.parametrize("url", ["/", "/markets", "/ask", "/news", "/sources", "/method"])
def test_pages_open_and_carry_the_disclaimer(client, url):
    assert "not investment advice" in page(client, url)


def test_every_country_page_opens(client, store):
    for iso3 in store.countries:
        html = page(client, "/country/%s" % iso3)
        assert "None" not in html, iso3


def test_country_code_may_be_lower_case_and_unknown_is_404(client):
    assert "China" in page(client, "/country/chn")
    assert client.get("/country/XXX").status_code == 404


def test_country_page_shows_figure_source_year_and_date(client, store):
    html = page(client, "/country/IND")
    assert "wits.worldbank.org/CountryProfile/en/Country/IND/Year/2023" in html
    assert "retrieved %s" % store.manifest["wits"]["retrieved"] in html
    assert "9903.05.44" in html and "hts.usitc.gov" in html


def test_missing_figures_are_stated(client):
    assert "WITS publishes trade values but no tariff averages" in page(client, "/country/TWN")
    assert "WITS has no entry for Puerto Rico" in page(client, "/country/PRI")


def test_scenario_form_changes_the_result(client):
    html = page(client, "/country/CHN?points=50&retaliation=20")
    assert "Scenario: 50 points" in html and "rate you entered" in html
    assert html.count("5% to 95% range") == 2             # both sides now have an effect


@pytest.mark.parametrize("bad", ["abc", "-1", "301", "nan", "inf"])
def test_bad_rates_give_a_message_not_a_crash(client, bad):
    assert 'role="alert"' in page(client, "/country/CHN?points=%s" % bad)
    assert client.get("/export/analysis/CHN.csv?points=%s" % bad).status_code == 400


def test_two_country_wide_headings_are_both_disclosed(client):
    html = page(client, "/country/BRA")
    assert "Heading 9903.05.27" in html and "does not settle whether the two add up" in html


def test_map_data_has_a_value_or_a_reason_for_every_country(client, store):
    for metric in ("mfn", "applied", "on_us", "us_on", "us_extra"):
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


def test_tariff_export_matches_the_store(client, store):
    out = [r for r in rows(client, "/export/tariffs/CHN.csv") if "on US goods" in r["table"]]
    table = store.table("CHN", "USA")
    assert len(out) == 16
    for r in out:
        assert float(r["applied_weighted_pct"]) == table.rows[r["product_group"]]["ahs_weighted"]
        assert r["source_url"] == table.url and r["retrieved"]


def test_analysis_export_adds_up_to_the_page_total(client, store):
    from tariffatlas.analysis import analyse
    total = sum(float(r["lost_sales_usd"]) for r in rows(client, "/export/analysis/CHN.csv")
                if r["side"] == "imports")
    assert total == pytest.approx(analyse(store, "CHN", draws=10)["imports"]["central"]["lost_sales"], abs=20)


def test_other_exports(client):
    assert any(r["status"] == "ended" for r in rows(client, "/export/headings/CHN.csv"))
    assert len(rows(client, "/export/events.csv")) == 27 * 12
    assert len(rows(client, "/export/map.csv?metric=us_extra")) > 200
    assert client.get("/export/map.csv?metric=x").status_code == 400


def test_cells_that_a_spreadsheet_would_run_are_defused():
    assert safe_cell("=1+1") == "'=1+1" and safe_cell(-5) == -5 and safe_cell(None) == ""


def test_ask_page_answers_with_links_and_refuses(client):
    html = page(client, "/ask?q=What+is+the+US+tariff+on+China")
    assert "12.5 points" in html and "hts.usitc.gov" in html
    assert "do not answer that" in page(client, "/ask?q=who+won+the+world+cup")
    assert "investment advice" in page(client, "/ask?q=should+i+buy+ford")


def test_question_text_is_escaped(client):
    assert "<script>alert" not in page(client, "/ask?q=<script>alert(1)</script>")


def test_news_api_reports_offline_without_inventing_items(client):
    data = client.get("/api/news").get_json()
    assert data["overall"] == "offline"
    assert all(f["items"] == [] and f["error"] for f in data["feeds"]) and data["stubs"]


def test_stubs_are_labelled_on_the_sources_page(client):
    assert "Stub:" in page(client, "/sources")


def test_markets_page_warns_about_chance(client):
    html = page(client, "/markets")
    assert "by chance alone" in html and "-0.00" not in html


def test_responses_restrict_scripts_to_this_site(client):
    assert "default-src 'self'" in client.get("/").headers["Content-Security-Policy"]


@pytest.mark.parametrize("value,text", [(None, "no data"), (1.25e12, "$1.2 trillion"), (3.0e9, "$3.0 billion"),
                                        (-4.0e6, "-$4.0 million"), (1500, "$1.5 thousand"), (-1e-6, "$0")])
def test_money(value, text):
    assert money(value) == text
