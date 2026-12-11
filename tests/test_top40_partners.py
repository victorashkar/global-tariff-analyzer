"""The run of the trade DAG for the 40 largest partners by 2025 US imports (TRADE_TOP_N=40, docker compose).

The 31 partners it added leave the coverage assumption: each one's country page, diversion page and every-origin
row read its own covered shares, and its country page its own ordinary rates. Every partner that did not come in
is in gaps.csv with a reason.
"""
import csv

import pytest

from tariffatlas import trade_shift
from tariffatlas.paths import DATA

EARLIER = {"CAN", "MEX", "CHN", "TWN", "VNM", "DEU", "JPN", "KOR", "IND"}


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def top_forty():
    figures = [r for r in rows(DATA / "imf" / "us_imports.csv") if r["year"] == "2025" and r["partner"] != "WLD"]
    return [r["partner"] for r in sorted(figures, key=lambda r: -int(r["imports_usd"]))][:40]


NEW = [p for p in top_forty() if p not in EARLIER]


def test_the_40_largest_partners_have_trade_by_code_and_the_others_are_gaps_with_a_reason():
    fetched = {r["partner"] for r in rows(DATA / "comtrade" / "us_imports_hs6.csv")}
    assert fetched == set(top_forty()) and len(NEW) == 31
    gaps = rows(DATA / "comtrade" / "gaps.csv")
    asked = {r["iso3"] for r in rows(DATA / "comtrade" / "partner_codes.csv")}
    assert {g["partner"] for g in gaps} == asked - fetched and len(gaps) == 234 - 40
    assert all(g["reason"] for g in gaps)
    reasons = {g["partner"]: g["reason"] for g in gaps}
    assert reasons["VIR"] == "Comtrade's reference list has no current partner code for VIR"
    assert reasons["ARG"] == "not fetched yet"                         # the 41st, outside TRADE_TOP_N=40


def test_the_report_covers_the_40_in_import_order():
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    assert [r["partner"] for r in report] == top_forty()
    assert [r["rank"] for r in report] == [str(n) for n in range(1, 41)]
    # Singapore, worked by hand: 1,616 codes, $34,008,174,624 of the $40,339,687,760 the IMF records, 0.8430;
    # the rest is in Comtrade's chapter 99 ("commodities not specified"), which no HTS chapter 1 to 97 code asks for.
    singapore = next(r for r in report if r["partner"] == "SGP")
    assert (singapore["codes"], singapore["comtrade_usd"], singapore["imf_usd"]) == ("1616", "34008174624", "40339687760")
    assert singapore["share"] == "%.4f" % (34008174624 / 40339687760) == "0.8430" and singapore["flagged"] == "yes"
    assert [r["partner"] for r in report if r["flagged"] == "yes"] == ["IRL", "CHE", "GBR", "SGP", "NLD", "AUS", "CRI"]


@pytest.mark.parametrize("iso3", NEW)
def test_each_new_partner_reads_its_own_covered_shares_and_ordinary_rates(browser, store, iso3):
    assert iso3 in store.covered_partners() and store.ordinary_rates(iso3)
    country = browser.text("/country/%s" % iso3)
    assert "No covered share is stored" not in country
    assert "from US imports by 6-digit HS code (2023, UN Comtrade) matched to the lists" in country
    assert "from its own trade by code</h2>" in country
    diversion = browser.text("/diversion/%s" % iso3)
    assert "the covered share of each product group" in diversion and "No covered share is stored" not in diversion
    assert trade_shift.run(store, iso3)["code_year"] == 2023


def test_every_new_partner_has_an_every_origin_row_on_its_covered_shares(store):
    model = trade_shift.every_origin(store)
    rows_by = {r["iso3"]: r for r in model["rows"]}
    for iso3 in NEW:
        assert rows_by[iso3]["covered_from"] == "trade by code", iso3
    assert set(model["covered_by_code"]) == set(top_forty())
