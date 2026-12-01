import csv
import io

import pytest

from tariffatlas import trade_shift
from tariffatlas.news import NewsDesk
from tariffatlas.web import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app(news=NewsDesk(fetch=lambda url: ""))
    app.testing = True
    return app.test_client()


def text(client, url, status=200):
    response = client.get(url)
    assert response.status_code == status
    return response.get_data(as_text=True)


def test_every_country_has_a_page_or_a_reason(client, store):
    for iso3 in store.countries:
        if iso3 != "USA":
            html = text(client, "/diversion/%s" % iso3)
            assert "None" not in html and ("<h2>Which one to use" in html or 'class="missing"' in html), iso3


def test_inputs_change_the_result(client):
    assert "Scenario: 40 points" in text(client, "/diversion/chn?points=40&coverage=100")
    assert text(client, "/diversion/CHN?sigma=1") != text(client, "/diversion/CHN?sigma=5")


def test_a_country_without_a_duty_is_told_so(client):
    assert "no trade moves" in text(client, "/diversion/ALB")


def test_a_huge_duty_shows_that_smart_was_stopped(client):
    assert "stopped at zero" in text(client, "/diversion/CHN?points=300&coverage=100")


@pytest.mark.parametrize("query", ["points=abc", "coverage=101", "sigma=-1", "eta=nan", "points=inf"])
def test_wrong_input_is_explained(client, query):
    assert 'role="alert"' in text(client, "/diversion/CHN?" + query)
    assert "Enter the" in text(client, "/export/diversion/CHN.csv?" + query, 400)


def test_unknown_places_and_places_without_a_table(client):
    for iso3 in ("XXX", "USA"):
        text(client, "/diversion/" + iso3, 404)
    assert "no tariff averages" in text(client, "/export/diversion/TWN.csv", 404)


def test_export_adds_up_to_the_page_total(client, store):
    rows = list(csv.DictReader(io.StringIO(text(client, "/export/diversion/CHN.csv?points=25"))))
    total = sum(float(r["change_for_country_usd"]) for r in rows if r["method"] == "ces")
    assert total == pytest.approx(trade_shift.run(store, "CHN", points=25)["totals"]["ces"]["target"], abs=20)
