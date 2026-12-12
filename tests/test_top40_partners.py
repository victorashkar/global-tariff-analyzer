"""The runs of the trade DAG: first the 40 largest partners by 2025 US imports (TRADE_TOP_N=40, docker compose),
then the run over every partner, which brought in 60 more before Comtrade refused the rest, 20 more when the
refused ones were asked again, 25 more on the next retries, and 24 more on the retries after them.

The 31 partners the first run added leave the coverage assumption: each one's country page, diversion page and
every-origin row read its own covered shares, and its country page its own ordinary rates. Every partner that did
not come in is in gaps.csv with a reason.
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
    assert set(top_forty()) <= fetched and len(NEW) == 31
    assert len(fetched) == 154 and "ARG" in fetched                 # the 41st came in with the run over every partner
    # Aland and 13 more came in too, but Comtrade has no US imports from them: their files are the header alone, so
    # no row is merged.
    empty = {"ALA", "ASM", "ATA", "BLM", "ESH", "GGY", "GUM", "IMN", "JEY", "LIE", "MAF", "MCO", "MNP", "PRK"}
    assert all(rows(DATA / "comtrade" / "partners" / ("%s.csv" % p)) == [] for p in empty) and not empty & fetched
    gaps = rows(DATA / "comtrade" / "gaps.csv")
    asked = {r["iso3"] for r in rows(DATA / "comtrade" / "partner_codes.csv")}
    assert {g["partner"] for g in gaps} == asked - fetched - empty and len(gaps) == 234 - 168
    assert all(g["reason"] for g in gaps)
    reasons = {g["partner"]: g["reason"] for g in gaps}
    assert reasons["VIR"] == "Comtrade's reference list has no current partner code for VIR"
    assert reasons["CYP"].endswith("could not be read (HTTP 403)")    # refused to the last retry


def test_the_report_covers_every_partner_in_import_order():
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    assert [r["partner"] for r in report][:40] == top_forty() and len(report) == 154
    assert [r["rank"] for r in report][:41] == [str(n) for n in range(1, 42)]
    # Singapore, worked by hand: 1,616 codes, $34,008,174,624 of the $40,339,687,760 the IMF records, 0.8430;
    # the rest is in Comtrade's chapter 99 ("commodities not specified"), which no HTS chapter 1 to 97 code asks for.
    singapore = next(r for r in report if r["partner"] == "SGP")
    assert (singapore["codes"], singapore["comtrade_usd"], singapore["imf_usd"]) == ("1616", "34008174624", "40339687760")
    assert singapore["share"] == "%.4f" % (34008174624 / 40339687760) == "0.8430" and singapore["flagged"] == "yes"
    flagged = [r["partner"] for r in report if r["flagged"] == "yes"]
    assert flagged[:7] == ["IRL", "CHE", "GBR", "SGP", "NLD", "AUS", "CRI"] and len(flagged) == 40
    # Hong Kong, by hand: 1,947 codes, $2,319,020,708 of the $4,183,699,878 the IMF records, 0.5543. No
    # chapter 99 figure is stored (the chapter_99 task has not written data/comtrade/chapter99.csv), so every partner
    # is flagged on its codes alone and the note says so.
    hong_kong = next(r for r in report if r["partner"] == "HKG")
    assert (hong_kong["codes"], hong_kong["comtrade_usd"], hong_kong["imf_usd"]) == ("1947", "2319020708", "4183699878")
    assert hong_kong["share"] == "%.4f" % (2319020708 / 4183699878) == "0.5543" and hong_kong["flagged"] == "yes"
    assert hong_kong["chapter99_usd"] == "" and hong_kong["note"] == "no chapter 99 figure; flagged on the codes alone"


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
    assert set(top_forty()) <= set(model["covered_by_code"]) == set(store.covered_partners())
    assert len(model["covered_by_code"]) == 84
