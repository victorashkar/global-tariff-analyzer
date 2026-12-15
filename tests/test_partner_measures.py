"""Partner measures against US goods (issue 135): the dbt mart partner_measures_on_us worked by hand from the stored
files, the reason given where nothing is added, and the map's and the country page's rate on US goods with the
notified duty."""
import csv

import pytest

from tariffatlas import measures
from tariffatlas.paths import DATA
from tariffatlas.sources import wits
from tariffatlas.web import mapdata

WTO = DATA / "wto"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def mart():
    return read(DATA / "history" / "partner_measures_on_us.csv")


def mart_row(mart, partner, symbol, group):
    newest = max(r["as_of"] for r in mart)
    (row,) = [r for r in mart if (r["as_of"], r["partner"], r["symbol"], r["product_group"])
              == (newest, partner, symbol, group)]
    return row


def test_germanys_minerals_worked_by_hand_from_the_stored_files(mart):
    """Minerals is HS chapters 25 and 26. From data/wto/us_exports_hs6.csv, US exports to Germany in 2025 under the
    51 codes of those chapters with trade add up to $375,055,496. G/L/1237/Suppl.1 lists one of them, 2603.00 (copper
    ores and concentrates, CN 2603 00 00 at 25%): $111,876,214, so 29.83% of the group is listed and the duty spread
    over the whole group is 25 x 0.2983 = 7.46 points. G/L/1237/Suppl.2 lists 2505.10 (silica sands, 25%):
    $38,555,519, 10.28% and 2.57 points. Together 10.03 points on top of WITS's 0.07%."""
    exports = [r for r in read(WTO / "us_exports_hs6.csv") if r["partner"] == "DEU" and r["hs6"][:2] in ("25", "26")]
    assert len(exports) == 51
    total = sum(float(r["value_usd"]) for r in exports)
    assert total == 375055496
    value = {r["hs6"]: float(r["value_usd"]) for r in exports}
    lines = read(WTO / "notice_lines.csv")
    listed = {s: {r["hs6"] for r in lines if r["symbol"] == s and r["hs6"][:2] in ("25", "26")}
              for s in ("G/L/1237/Suppl.1", "G/L/1237/Suppl.2")}
    assert listed == {"G/L/1237/Suppl.1": {"260300"}, "G/L/1237/Suppl.2": {"250510"}}
    assert {float(r["extra_rate"]) for r in lines if r["hs6"] in ("260300", "250510")} == {25.0}
    assert value["260300"] == 111876214 and value["250510"] == 38555519

    one = mart_row(mart, "DEU", "G/L/1237/Suppl.1", "Minerals")
    assert float(one["exports_usd"]) == total and float(one["listed_usd"]) == 111876214
    assert float(one["covered_share"]) == pytest.approx(111876214 / 375055496 * 100, abs=0.01)
    assert float(one["covered_share"]) == pytest.approx(29.83, abs=0.01)
    assert float(one["extra_points"]) == pytest.approx(25 * 111876214 / 375055496, abs=0.01)
    assert float(one["extra_points"]) == pytest.approx(7.46, abs=0.01)
    assert float(one["listed_rate"]) == 25 and int(one["codes_listed"]) == 1
    two = mart_row(mart, "DEU", "G/L/1237/Suppl.2", "Minerals")
    assert float(two["covered_share"]) == pytest.approx(10.28, abs=0.01)
    assert float(two["extra_points"]) == pytest.approx(2.57, abs=0.01)
    # EU/3 (G/L/1574) lists products "from among" which it may choose and names no rate: a share, no points.
    three = mart_row(mart, "DEU", "G/L/1574", "Minerals")
    assert three["extra_points"] == "" and three["extra_duty_usd"] == "" and float(three["covered_share"]) > 0


def test_the_country_page_adds_both_rated_notices_to_the_wits_rate(store):
    page = measures.view(store, "DEU")
    (row,) = [r for r in page["rows"] if r["group"] == "Minerals"]
    assert row["exports_usd"] == 375055496 and row["year"] == 2025
    assert row["added"] == pytest.approx(25 * (111876214 + 38555519) / 375055496, abs=1e-6)
    assert row["total"] == pytest.approx(row["applied"] + row["added"], abs=1e-9)
    assert page["reason"] is None and page["member"] == "the European Union"
    assert [n["symbol"] for n in page["notices"]] == ["G/L/1237/Suppl.1", "G/L/1237/Suppl.2", "G/L/1574"]


def test_every_eu_member_gets_the_eus_notices_weighted_by_its_own_us_exports(store, mart):
    newest = max(r["as_of"] for r in mart)
    partners = {r["partner"] for r in mart if r["as_of"] == newest}
    assert partners == set(measures.wto.EU)
    for iso3 in partners:
        assert {r["symbol"] for r in mart if r["partner"] == iso3 and r["as_of"] == newest} == {
            "G/L/1237/Suppl.1", "G/L/1237/Suppl.2", "G/L/1574"}
        points, symbols = store.partner_measures.added(iso3)
        assert symbols == ["G/L/1237/Suppl.1", "G/L/1237/Suppl.2"] and points > 0


def test_the_groups_add_up_to_all_products(mart):
    newest = max(r["as_of"] for r in mart)
    rows = [r for r in mart if r["as_of"] == newest]
    for partner, symbol in {(r["partner"], r["symbol"]) for r in rows}:
        mine = [r for r in rows if (r["partner"], r["symbol"]) == (partner, symbol)]
        (whole,) = [r for r in mine if r["product_group"] == "All Products"]
        parts = [r for r in mine if r["product_group"] != "All Products"]
        assert {r["product_group"] for r in parts} <= set(wits.PRODUCT_GROUPS)
        for column in ("exports_usd", "listed_usd"):
            assert sum(float(r[column]) for r in parts) == pytest.approx(float(whole[column]), abs=0.05)
        assert 0 <= float(whole["covered_share"]) <= 100


@pytest.mark.parametrize("iso3, says", [
    ("CAN", "no notice of proposed suspension of concessions against US goods"),
    ("CHN", "no notice of proposed suspension of concessions against US goods"),
    ("GBR", "has notified 10 proposed suspensions against US goods"),
    ("IND", "has notified 4 proposed suspensions against US goods"),
    ("JPN", "has notified 1 proposed suspensions against US goods"),
])
def test_a_partner_with_nothing_to_add_says_why(store, iso3, says):
    reason = store.partner_measures.reason(iso3, store.name(iso3))
    assert says in reason
    assert store.partner_measures.added(iso3) == (0.0, [])
    got = mapdata.value(store, "on_us_notified", iso3)
    assert got["value"] == mapdata.value(store, "on_us", iso3)["value"]
    assert "nothing added: " + reason in got["note"]


def test_the_reason_quotes_the_notice_that_reserves_a_right_without_a_list(store):
    reason = store.partner_measures.reason("GBR")
    notices = store.partner_measures.notices_for("GBR")
    assert notices[-1]["symbol"] == "G/L/1629" and notices[-1]["form_quote"] in reason


def test_the_map_adds_the_points_to_the_wits_rate_and_cites_the_notices(store):
    for iso3 in ("DEU", "FRA", "IRL"):
        base = mapdata.value(store, "on_us", iso3)
        got = mapdata.value(store, "on_us_notified", iso3)
        points, _ = store.partner_measures.added(iso3)
        assert got["value"] == round(base["value"] + points, 2)
        assert "G/L/1237/Suppl.1, G/L/1237/Suppl.2" in got["note"] and "(proposed, on US exports of 2025)" in got["note"]
    assert mapdata.value(store, "on_us_notified", "USA")["value"] is None


def test_the_country_page_shows_the_notices_with_their_status_quotes(client, store):
    page = client.get("/country/DEU").get_data(as_text=True)
    assert 'id="notified"' in page
    for notice in store.partner_measures.notices_for("DEU"):
        assert notice["symbol"] in page
    page = client.get("/country/GBR").get_data(as_text=True)
    assert "G/L/1629" in page and "Nothing is added to the rate on US goods: the United Kingdom has notified" in page
    page = client.get("/country/CAN").get_data(as_text=True)
    assert "Nothing notified: no notice of proposed suspension of concessions against US goods" in page
    data = client.get("/api/country/DEU").get_json()["notified"]
    assert data["symbols"] == ["G/L/1237/Suppl.1", "G/L/1237/Suppl.2"] and data["reason"] is None
    assert {n["status"] for n in data["notices"]} == {"proposed"}
