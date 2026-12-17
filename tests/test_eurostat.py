"""Eurostat's Comext answer for each EU member's imports from the US by 8-digit CN line (tariffatlas/sources/eurostat.py)
read from a recorded answer, the refresh step that writes data/eurostat/imports_from_us_cn8.csv, and the stored file.

tests/data/eurostat/comext_deu_2025_excerpt.csv is a real answer of the API (asked on 16 December 2026 for Germany,
the US, imports, 2025, every product), cut to chapters 26 and 90, the confidential chapter 03 and the total, with its
header and rows unchanged."""
import csv

import pytest

from tariffatlas import wto_refresh
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import eurostat, http, wto

ANSWER = (ROOT / "tests" / "data" / "eurostat" / "comext_deu_2025_excerpt.csv").read_text(encoding="utf-8")
STORED = DATA / "eurostat" / "imports_from_us_cn8.csv"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_the_query_asks_one_member_for_imports_from_the_us_in_euros_for_one_year():
    assert eurostat.url("DEU", 2025) == (
        "https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/data/DS-045409/"
        "A.DE.US..1.VALUE_IN_EUROS?startPeriod=2025&endPeriod=2025&format=SDMX-CSV")
    # Comext names Greece GR, not Eurostat's usual EL (EL is refused as a reporter).
    assert eurostat.url("GRC", 2025).split("/")[-1].startswith("A.GR.US.")
    assert list(eurostat.REPORTERS) == list(wto.EU)


def test_the_recorded_answer_keeps_the_8_digit_lines_and_counts_the_confidential_ones_apart():
    """The excerpt holds every level of chapters 26 and 90 (the chapter, its headings, HS codes and CN lines) and the
    total; only the CN lines are kept. Chapter 90 has 215 of them. 03XXXXXX (EUR 2,227) and 90XXXXXX (EUR 3,068,346)
    are confidential lines given only by chapter: EUR 3,070,573 counted apart."""
    lines, confidential = eurostat.parse(ANSWER, "DEU", 2025)
    assert confidential == 2227 + 3068346
    assert {len(r["cn8"]) for r in lines} == {8} and all(r["cn8"].isdigit() for r in lines)
    assert sum(r["cn8"].startswith("90") for r in lines) == 215
    assert [r for r in lines if r["hs6"] in ("260300", "900110")] == [
        {"partner": "DEU", "year": 2025, "cn8": "26030000", "hs6": "260300", "value_eur": 125573487},
        {"partner": "DEU", "year": 2025, "cn8": "90011010", "hs6": "900110", "value_eur": 297170},
        {"partner": "DEU", "year": 2025, "cn8": "90011090", "hs6": "900110", "value_eur": 24095484}]
    # The lines of chapter 90 add up to the chapter's own row less its confidential trade:
    # 7,441,157,213 - 3,068,346 = 7,438,088,867.
    assert sum(r["value_eur"] for r in lines if r["cn8"].startswith("90")) == 7441157213 - 3068346


def test_the_recorded_lines_are_the_stored_ones():
    lines, _ = eurostat.parse(ANSWER, "DEU", 2025)
    stored = {(r["partner"], r["cn8"]): int(r["value_eur"]) for r in read(STORED) if r["partner"] == "DEU"}
    for r in lines:
        assert stored[("DEU", r["cn8"])] == r["value_eur"], r["cn8"]


def test_an_answer_for_another_series_or_not_sdmx_csv_is_refused():
    with pytest.raises(ValueError, match="row of another series"):
        eurostat.parse(ANSWER, "FRA", 2025)
    with pytest.raises(ValueError, match="row of another series"):
        eurostat.parse(ANSWER, "DEU", 2024)
    with pytest.raises(ValueError, match="not an SDMX-CSV answer"):
        eurostat.parse("<?xml version='1.0'?><S:Fault/>", "DEU", 2025)


def test_fetch_asks_the_members_address_and_refuses_an_answer_without_lines():
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        return ANSWER
    lines, confidential = eurostat.fetch("DEU", 2025, get=get)
    assert asked == [eurostat.url("DEU", 2025)] and len(lines) == 216 and confidential == 3070573
    header = ANSWER.splitlines()[0] + "\n"
    with pytest.raises(ValueError, match="no 8-digit CN line"):
        eurostat.fetch("DEU", 2025, get=lambda url, **kwargs: header)


def test_the_step_writes_every_member_or_nothing(tmp_path):
    def fetch(iso3, year):
        return [{"partner": iso3, "year": year, "cn8": "90011010", "hs6": "900110", "value_eur": 5}], 1.0
    rows, confidential = wto_refresh.cn_lines(tmp_path, members=("DEU", "FRA"), fetch=fetch, log=lambda *a: None)
    written = read(tmp_path / "eurostat" / "imports_from_us_cn8.csv")
    assert [r["partner"] for r in written] == ["DEU", "FRA"] and confidential == {"DEU": 1, "FRA": 1}
    assert list(written[0]) == eurostat.FIELDS

    def refused(iso3, year):
        if iso3 == "FRA":
            raise http.FetchError("refused")
        return fetch(iso3, year)
    with pytest.raises(http.FetchError):
        wto_refresh.cn_lines(tmp_path, members=("DEU", "FRA", "ITA"), fetch=refused, log=lambda *a: None)
    assert read(tmp_path / "eurostat" / "imports_from_us_cn8.csv") == written


def test_the_stored_file_holds_every_member_in_2025_with_its_link_and_date():
    rows = read(STORED)
    assert {r["partner"] for r in rows} == set(wto.EU) and {r["year"] for r in rows} == {"2025"}
    assert all(len(r["cn8"]) == 8 and r["cn8"].isdigit() and r["hs6"] == r["cn8"][:6] for r in rows)
    assert all(int(r["value_eur"]) > 0 for r in rows)
    assert len(rows) == 112285 and len({(r["partner"], r["cn8"]) for r in rows}) == len(rows)
    import json
    entry = json.loads((DATA / "manifest.json").read_text())["eurostat_cn8"]
    assert entry["year"] == wto_refresh.EXPORT_YEAR == 2025 and entry["records"] == len(rows)
    assert entry["url"].startswith(eurostat.API + "DS-045409/A.{reporter}.US..1.VALUE_IN_EUROS")
    assert entry["retrieved"] == "2026-12-16" and entry["files"] == ["data/eurostat/imports_from_us_cn8.csv"]
    assert entry["confidential_eur"]["DEU"] == 200491849
