"""The runs of the trade DAG: first the 40 largest partners by 2025 US imports (TRADE_TOP_N=40, docker compose),
then the run over every partner, which brought in 60 more before Comtrade refused the rest, 20 more when the
refused ones were asked again, 25 more on the next retries, 24 more on the retries after them, and the last 65
Comtrade had refused, merged by the run of 12 December 2026 (TRADE_PARTNERS set to the 66 partners of gaps.csv).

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
    assert len(fetched) == 217 and "ARG" in fetched                 # the 41st came in with the run over every partner
    # Aland and 15 more came in too, but Comtrade has no US imports from them: their files are the header alone, so
    # no row is merged. Puerto Rico is one: it is inside the US customs territory, so the US records no imports from it.
    empty = {"ALA", "ASM", "ATA", "BLM", "ESH", "GGY", "GUM", "IMN", "JEY", "LIE", "MAF", "MCO", "MNP", "PRI", "PRK",
             "SGS"}
    assert all(rows(DATA / "comtrade" / "partners" / ("%s.csv" % p)) == [] for p in empty) and not empty & fetched
    gaps = rows(DATA / "comtrade" / "gaps.csv")
    asked = {r["iso3"] for r in rows(DATA / "comtrade" / "partner_codes.csv")}
    assert {g["partner"] for g in gaps} == asked - fetched - empty and len(gaps) == 234 - 233
    assert all(g["reason"] for g in gaps)
    reasons = {g["partner"]: g["reason"] for g in gaps}
    assert reasons["VIR"] == "Comtrade's reference list has no current partner code for VIR"
    assert list(reasons) == ["VIR"]                                   # no partner is refused any more


def test_the_report_covers_every_partner_in_import_order():
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    assert [r["partner"] for r in report][:40] == top_forty() and len(report) == 217
    assert [r["rank"] for r in report][:41] == [str(n) for n in range(1, 42)]
    # Every partner with trade has a chapter 99 figure (data/comtrade/chapter99.csv, the DAG's chapter_99 task).
    assert all(r["chapter99_usd"] != "" for r in report)
    # Singapore, worked by hand: 1,616 codes, $34,008,174,624 of the $40,339,687,760 the IMF records, 0.8430, which
    # alone would be flagged; Comtrade's chapter 99 ("commodities not specified"), which no HTS chapter 1 to 97 code
    # asks for, holds $6,702,042,016, more than the gap, and (34,008,174,624 + 6,702,042,016) / 40,339,687,760 = 1.0092.
    singapore = next(r for r in report if r["partner"] == "SGP")
    assert (singapore["codes"], singapore["comtrade_usd"], singapore["imf_usd"]) == ("1616", "34008174624", "40339687760")
    assert singapore["share_cif"] == "%.4f" % (34008174624 / 40339687760) == "0.8430"
    assert (singapore["chapter99_usd"], singapore["chapter99_share_of_gap"], singapore["share_with_chapter99_cif"],
            singapore["flagged_cif"]) == ("6702042016", "1.0000", "1.0092", "no")
    # Hong Kong, by hand: 1,947 codes, $2,319,020,708 of $4,183,699,878, 0.5543: a gap of $1,864,679,170. Chapter 99
    # holds $1,938,919,354, so it explains all of it, and $4,257,940,062 / $4,183,699,878 = 1.0177: not flagged.
    hong_kong = next(r for r in report if r["partner"] == "HKG")
    assert (hong_kong["codes"], hong_kong["comtrade_usd"], hong_kong["imf_usd"]) == ("1947", "2319020708", "4183699878")
    assert hong_kong["share_cif"] == "%.4f" % (2319020708 / 4183699878) == "0.5543"
    assert (hong_kong["chapter99_usd"], hong_kong["chapter99_share_of_gap"], hong_kong["share_with_chapter99_cif"],
            hong_kong["flagged_cif"], hong_kong["note"]) == ("1938919354", "1.0000", "1.0177", "no",
                                                         "chapter 99 closes the gap the codes leave")
    # Chapter 99 clears 24 of the 40 partners flagged on their codes alone (the seven of the 40 largest among them).
    # Every partner still flagged is above the IMF total, none below: no partner's download is short.
    flagged = [r for r in report if r["flagged_cif"] == "yes"]
    assert len(flagged) == 57 and all(float(r["share_with_chapter99_cif"]) > 1.05 for r in flagged)
    assert not {"IRL", "CHE", "GBR", "SGP", "NLD", "AUS", "CRI"} & {r["partner"] for r in flagged}
    # Each says why, from the dbt mart comtrade_imf_reconciliation (tests/test_comtrade_reconciliation.py). At FOB,
    # like for like with the IMF's customs value (each code at its own FOB / CIF), five partners are flagged, four of
    # them below the IMF total.
    assert all(r["reason_cif"] for r in flagged)
    assert sorted(r["partner"] for r in report if r["flagged"] == "yes") == ["AUS", "PLW", "SLB", "SRB", "WSM"]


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
    assert len(model["covered_by_code"]) == 86                      # Estonia and Cyprus joined with the run of 12 December
