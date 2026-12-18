"""Census's export file read by 8-digit Schedule B line (tariffatlas/sources/census_exports.py), the refresh step that
writes data/census/exports_sb8.csv and exports_hs6.csv, and the stored files.

tests/data/census/exports/exp_detl_sample.txt holds real lines of EXP_DETL.TXT from Census's December 2025 export file
(EXDB2512.ZIP, downloaded on 17 December 2026), unchanged: every line of Schedule B 9001.10.0000 (optical fibres) to
any country, and every line of heading 2208 (spirits) to Germany. tests/data/census/exports/exp_concord_sample.txt holds the
CONCORD.TXT lines of the same numbers."""
import csv
import json
import zipfile

import pytest

from tariffatlas import wto_refresh
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census_exports, wto

SAMPLE = ROOT / "tests" / "data" / "census" / "exports" / "exp_detl_sample.txt"
CONCORD = ROOT / "tests" / "data" / "census" / "exports" / "exp_concord_sample.txt"
STORED = DATA / "census"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sample_lines():
    return SAMPLE.read_text(encoding="latin-1").splitlines()


def test_the_file_address_and_the_destinations():
    assert census_exports.monthly_url(2025, 12) == "https://www.census.gov/trade/downloads/2025/Merch/ex_m/EXDB2512.ZIP"
    assert list(census_exports.DESTINATIONS) == list(wto.EU)
    # Schedule C codes as COUNTRY.TXT in the zip prints them: 4280 GERMANY, 4279 FRANCE, 4210 NETHERLANDS.
    assert census_exports.DESTINATIONS["DEU"] == "4280" and census_exports.DESTINATIONS["FRA"] == "4279"
    assert len(set(census_exports.DESTINATIONS.values())) == 27


def test_the_sample_keeps_the_eu_lines_and_sums_germanys_optical_fibres_by_hand():
    """Schedule B has one 10-digit number for all of 9001.10, 9001.10.0000. Germany's 18 lines of it (by district and
    domestic or foreign goods) add up to $27,091,385 for 2025: $24,779,784 of goods made in the US and $2,311,601 of
    re-exports. UN Comtrade's US exports to Germany under 9001.10 are $27,097,360, $5,975 more."""
    rows = census_exports.detail(sample_lines())
    germany = [r for r in rows if r["partner"] == "DEU" and r["commodity"] == "9001100000"]
    assert len(germany) == 18
    assert sum(r["value_usd"] for r in germany if r["kind"] == "domestic") == 24779784
    assert sum(r["value_usd"] for r in germany if r["kind"] == "foreign") == 2311601
    assert sum(r["value_usd"] for r in germany) == 27091385
    # 674 lines in the sample, 450 of them to countries outside the EU, which are left out.
    assert len(sample_lines()) == 674 and len(rows) == 224
    assert {r["partner"] for r in rows} <= set(census_exports.DESTINATIONS)


def test_lines_are_summed_by_8_digit_line_and_by_code_and_agree():
    rows = census_exports.detail(sample_lines())
    lines, codes = census_exports.by_line(rows), census_exports.by_code(rows)
    assert [r for r in lines if r["partner"] == "DEU" and r["hs6"] in ("220830", "900110")] == [
        {"partner": "DEU", "year": 2025, "sb8": "22083060", "hs6": "220830", "value_usd": 14532184},
        {"partner": "DEU", "year": 2025, "sb8": "22083090", "hs6": "220830", "value_usd": 32734963},
        {"partner": "DEU", "year": 2025, "sb8": "90011000", "hs6": "900110", "value_usd": 27091385}]
    assert [r for r in codes if r["partner"] == "DEU" and r["hs6"] == "220830"] == [
        {"partner": "DEU", "year": 2025, "hs6": "220830", "value_usd": 14532184 + 32734963}]
    assert list(lines[0]) == census_exports.LINE_FIELDS and list(codes[0]) == census_exports.CODE_FIELDS
    assert sum(r["value_usd"] for r in lines) == sum(r["value_usd"] for r in codes)


def test_the_sample_lines_are_the_stored_ones():
    lines = census_exports.by_line(census_exports.detail(sample_lines()))
    stored = {(r["partner"], r["sb8"]): int(r["value_usd"]) for r in read(STORED / "exports_sb8.csv")}
    germany_2208 = [r for r in lines if r["partner"] == "DEU" and r["hs6"].startswith("2208")]
    fibres = [r for r in lines if r["hs6"] == "900110"]
    assert len(germany_2208) == 7 and len(fibres) == 24
    for r in germany_2208 + fibres:
        assert stored[(r["partner"], r["sb8"])] == r["value_usd"], (r["partner"], r["sb8"])


def test_a_line_of_another_month_or_layout_is_refused():
    line = next(x for x in sample_lines() if x[11:15] == "4280")
    with pytest.raises(census_exports.CensusExportError, match="not 2025-11"):
        census_exports.detail([line], month=11)
    with pytest.raises(census_exports.CensusExportError, match="fewer than the layout"):
        census_exports.detail([line[:200]])
    with pytest.raises(census_exports.CensusExportError, match="domestic-or-foreign code"):
        census_exports.detail(["3" + line[1:]])


def test_the_concordance_describes_each_number():
    described = census_exports.concordance(CONCORD.read_text(encoding="latin-1").splitlines())
    assert described["9001100000"] == "OPTICAL FIBERS, OPTICAL FIBER BUNDLES AND CABLES EXCEPT HEADING 8544"
    assert described["2208309030"] == "WHISKIES EXCEPT BOURBON, IN CONTAINERS EACH HOLDING NOT OVER 4 LITERS, NESOI"


def test_the_step_writes_both_files_from_a_zip_or_nothing(tmp_path):
    archive = tmp_path / "EXDB2512.ZIP"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("EXP_DETL.txt", SAMPLE.read_bytes())
    two = {"DEU": "4280", "FRA": "4279"}
    lines, codes, kinds = wto_refresh.sb_lines(tmp_path, archive, destinations=two, log=lambda *a: None)
    assert {r["partner"] for r in read(tmp_path / "census" / "exports_sb8.csv")} == {"DEU", "FRA"}
    assert len(read(tmp_path / "census" / "exports_hs6.csv")) == len(codes)
    assert set(kinds) == {"domestic", "foreign"} and sum(kinds.values()) == sum(r["value_usd"] for r in lines)
    written = (tmp_path / "census" / "exports_sb8.csv").read_text()
    # A destination with no line in the file (9999 is no Census country code) stops the step before anything is
    # written over.
    with pytest.raises(ValueError, match="no Schedule B line of US exports to CAN"):
        wto_refresh.sb_lines(tmp_path, archive, destinations=dict(two, CAN="9999"), log=lambda *a: None)
    assert (tmp_path / "census" / "exports_sb8.csv").read_text() == written


def test_the_stored_files_hold_every_member_in_2025_with_their_link_and_date():
    lines, codes = read(STORED / "exports_sb8.csv"), read(STORED / "exports_hs6.csv")
    assert {r["partner"] for r in lines} == {r["partner"] for r in codes} == set(wto.EU)
    assert {r["year"] for r in lines} == {"2025"}
    assert all(len(r["sb8"]) == 8 and r["sb8"].isdigit() and r["hs6"] == r["sb8"][:6] for r in lines)
    assert len(lines) == 60974 and len(codes) == 50346
    entry = json.loads((DATA / "manifest.json").read_text())["census_exports_sb8"]
    assert entry["url"] == census_exports.monthly_url(2025, 12) and entry["retrieved"] == "2026-12-17"
    assert entry["records"] == len(lines) and entry["codes"] == len(codes) and entry["year"] == 2025
    assert entry["files"] == ["data/census/exports_sb8.csv", "data/census/exports_hs6.csv",
                              "warehouse/seeds/schedule_b_cn_lines.csv"]
    # Census's total exports to the 27 are domestic plus foreign goods: $412,548,330,729 in 2025.
    total = sum(int(r["value_usd"]) for r in codes)
    assert entry["domestic_usd"] + entry["foreign_usd"] == total == 412548330729


def test_the_lines_add_up_to_the_six_digit_totals_to_the_dollar():
    """What the dbt test census_exports_sb8_add_up_to_hs6 checks, worked in Python on the stored files."""
    sums = {}
    for r in read(STORED / "exports_sb8.csv"):
        key = (r["partner"], r["hs6"])
        sums[key] = sums.get(key, 0) + int(r["value_usd"])
    assert sums == {(r["partner"], r["hs6"]): int(r["value_usd"]) for r in read(STORED / "exports_hs6.csv")}


def test_census_and_comtrade_agree_on_most_of_germanys_codes_but_not_its_total():
    """UN Comtrade's US exports are Census's figures, but not the same release: of the 3,865 codes of US exports to
    Germany in Census's December 2025 file, 3,314 carry the same dollars in Comtrade's (data/wto/us_exports_hs6.csv).
    The mart applies each side's share to Comtrade's dollars, so the two shares are weighted alike."""
    census = {r["hs6"]: int(r["value_usd"]) for r in read(STORED / "exports_hs6.csv") if r["partner"] == "DEU"}
    comtrade = {r["hs6"]: float(r["value_usd"]) for r in read(DATA / "wto" / "us_exports_hs6.csv")
                if r["partner"] == "DEU"}
    assert len(census) == 3865
    assert sum(1 for code, value in census.items() if comtrade.get(code) == value) == 3314
    assert census["900110"] == 27091385 and comtrade["900110"] == 27097360
