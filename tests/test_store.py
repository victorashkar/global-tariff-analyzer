"""Checks on the committed data, including figures compared by hand with the source pages."""
import pytest

from tariffatlas import programs
from tariffatlas.sources import wits
from tariffatlas.store import US, WORLD


def test_every_status_is_backed_by_a_word_for_word_quote(store):
    assert programs.missing_evidence(store.programs, list(store.documents.values())) == []


def test_china_rates_on_us_goods_match_the_wits_page(store):
    """Read off WITS: China, imports from United States, 2023: applied 4.92% weighted, 7.05% simple."""
    total = store.table("CHN", US).total
    assert store.table("CHN", US).year == 2023
    assert (total["ahs_weighted"], total["ahs_simple"]) == (4.92, 7.05)


def test_us_rates_on_chinese_goods_match_the_wits_page(store):
    total = store.table(US, "CHN").total
    assert (total["ahs_weighted"], total["mfn_weighted"], total["import_kusd"]) == (2.77, 2.77, 448017376.38)


@pytest.mark.parametrize("iso3,heading,kind,points", [
    ("CHN", "9903.05.31", "additive", 12.5), ("IND", "9903.05.44", "additive", 10.0),
    ("JPN", "9903.05.49", "total", 12.5), ("DEU", "9903.05.39", "total", 10.0)])
def test_country_wide_heading_matches_the_memorandum(store, iso3, heading, kind, points):
    """Rates as ordered in Federal Register 2026-15274, section 1(a)."""
    found = {(h["htsno"], h["kind"], h["points"]) for h in store.country_wide(iso3)}
    assert (heading, kind, points) in found


def test_the_memorandum_lists_60_economies_and_the_schedule_has_them_all(store):
    """60 economies, the EU counted once: 59 countries named one by one plus the Union."""
    named = set()
    for h in store.headings:
        if "9903.05.20" <= h["htsno"] <= "9903.05.84" and h["kind"] != "none":
            named.update(h["countries"])
    assert len(named) == 60 and "EU" in named


def test_ended_duties_are_never_counted(store):
    for iso3 in store.countries:
        for h in store.country_wide(iso3):
            assert h["program"]["status"] == "in force"
            assert not h["htsno"].startswith(("9903.01", "9903.02"))


def test_product_groups_add_up_to_the_total(store):
    """The sixteen product groups should cover nearly all of the trade in the total row."""
    for pair in (("CHN", WORLD), (US, WORLD), ("IND", US)):
        table = store.table(*pair)
        assert sum(r["import_kusd"] for r in table.products()) == pytest.approx(
            table.total["import_kusd"], rel=0.06)


def test_every_missing_table_has_a_reason(store):
    for iso3 in store.countries:
        for pair in ((iso3, WORLD), (iso3, US), (US, iso3)):
            table = store.table(*pair)
            if pair[0] != pair[1] and (table is None or not table.has_rates):
                assert store.gap(*pair)


def test_taiwan_shows_trade_but_no_rate(store):
    assert store.table(US, "TWN").total["import_kusd"] > 0
    assert "no tariff averages" in store.gap(US, "TWN")


def test_every_citation_has_a_link_a_period_and_a_retrieval_date(store):
    for table in store.tables.values():
        c = store.citation(table)
        assert c["url"].startswith("https://wits.worldbank.org/") and c["period"] and c["retrieved"]
    for h in store.headings:
        assert store.heading_citation(h)["url"].endswith(h["htsno"])


def test_rates_are_plausible_percentages(store):
    for table in store.tables.values():
        for row in table.rows.values():
            assert row["group"] in wits.PRODUCT_GROUPS + wits.STAGE_GROUPS + (wits.TOTAL_GROUP,)
            for field in ("ahs_simple", "ahs_weighted", "mfn_simple", "mfn_weighted"):
                assert row[field] is None or 0 <= row[field] < 1000


def test_eu_headings_reach_members_only(store):
    assert store.country_wide("FRA") and not any("EU" in h["countries"] for h in store.country_wide("CHE"))


def test_suspended_and_future_headings_are_not_live(store):
    status = {h["htsno"]: h["program"]["status"] for h in store.headings}
    assert status["9903.88.16"] == "suspended"
    assert status["9903.91.04"] == "ended" and status["9903.88.09"] == "ended"
    assert status["9903.91.14"] == "not started"
    assert status["9903.88.01"] == status["9903.91.05"] == "in force"
