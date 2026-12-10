import json
from pathlib import Path

import pytest

from tariffatlas.sources import wits

STORED = Path(__file__).parent / "data" / "wits_usa_wld_2022.html"

HEADINGS = list(wits.COLUMNS)


def page(columns, groups=("All Products", "Fuels"), headings=HEADINGS):
    parts = ["var col0 =  [%s];" % ",".join('"%s"' % g for g in groups)]
    for i, (heading, cells) in enumerate(zip(headings, columns), start=1):
        parts.append("var col%d =  [%s];" % (i, ",".join('"%s"' % c for c in cells)))
        parts.append("{ text:'%s', datafield:'col%d', minwidth: 40}," % (heading, i))
    return "\n".join(parts)


def test_reads_values_by_heading_and_group():
    rows = wits.parse_profile(page([["1,000.50", "20"], ["5.41", "3.75"], ["2.18", "0.45"],
                                    ["7.50", "5.10"], ["2.83", "0.00"], ["40.10", "100.00"], ["61.00", "100.00"]]))
    assert rows[0] == {"group": "All Products", "import_kusd": 1000.5, "ahs_simple": 5.41,
                       "ahs_weighted": 2.18, "mfn_simple": 7.5, "mfn_weighted": 2.83,
                       "mfn_duty_free_share": 40.1, "ahs_duty_free_share": 61.0}
    assert rows[1]["mfn_weighted"] == 0.0


def test_column_order_on_the_page_does_not_matter():
    columns = [["1", "2"], ["3", "4"], ["5", "6"], ["7", "8"], ["9", "10"], ["11", "12"], ["13", "14"]]
    rows = wits.parse_profile(page(columns[::-1], headings=HEADINGS[::-1]))
    assert rows[1]["import_kusd"] == 2 and rows[1]["mfn_weighted"] == 10
    assert rows[1]["mfn_duty_free_share"] == 12 and rows[1]["ahs_duty_free_share"] == 14


def test_blank_is_unknown_not_zero():
    rows = wits.parse_profile(page([["1", "2"]] + [["", "0.00"]] * 6))
    assert rows[0]["ahs_simple"] is None
    assert rows[1]["ahs_simple"] == 0.0


def test_a_page_without_rows_gives_an_empty_list():
    assert wits.parse_profile("var col0 =  [];") == []


def test_a_missing_column_is_an_error_not_a_silent_gap():
    with pytest.raises(ValueError, match="MFN Weighted"):
        wits.parse_profile(page([["1", "2"]] * 4, headings=HEADINGS[:4]))
    with pytest.raises(ValueError, match="AHS Duty Free"):
        wits.parse_profile(page([["1", "2"]] * 6, headings=HEADINGS[:6]))


def test_latest_year_per_reporter():
    xml = ('<d xmlns="http://wits.worldbank.org">'
           '<reporter iso3Code="CHN"><year>2021</year></reporter>'
           '<reporter iso3Code="CHN"><year>2023</year></reporter>'
           '<reporter iso3Code="RUS"><year>2021</year></reporter></d>')
    assert wits.parse_latest_years(xml) == {"CHN": 2023, "RUS": 2021}


def test_country_groups_are_left_out():
    xml = ('<d xmlns="http://wits.worldbank.org">'
           '<country countrycode="156" isgroup="No"><iso3Code>CHN</iso3Code><name>China</name></country>'
           '<country countrycode="001" isgroup="Yes"><iso3Code>WLD</iso3Code><name>World</name></country></d>')
    assert wits.parse_countries(xml) == {"156": ("CHN", "China")}


def test_stored_page_of_us_imports_from_the_world_in_2022():
    """The page WITS served for the US, partner World, 2022, read cell by cell against the page's own arrays:
    col19 is "MFN Duty Free Tariff Lines Share (%)" and col7 "AHS Duty Free Tariff Lines Share (%)"."""
    rows = {r["group"]: r for r in wits.parse_profile(STORED.read_text(encoding="utf-8"))}
    assert len(rows) == 21 and set(wits.PRODUCT_GROUPS) | set(wits.STAGE_GROUPS) | {wits.TOTAL_GROUP} == set(rows)
    total = rows["All Products"]
    assert total["mfn_simple"] == 3.56 and total["mfn_weighted"] == 2.63
    assert total["mfn_duty_free_share"] == 37.8 and total["ahs_duty_free_share"] == 55.16
    # Preferences make more lines free: the applied share is never below the MFN share in any group.
    assert all(r["ahs_duty_free_share"] >= r["mfn_duty_free_share"] for r in rows.values())
    assert rows["Wood"]["mfn_duty_free_share"] == 82.51 and rows["Capital goods"]["ahs_duty_free_share"] == 76.23


def answer(values):
    """A World Bank indicator answer as the API sends it: [paging, observations]."""
    return json.dumps([{"page": 1, "pages": 1},
                       [{"countryiso3code": iso, "date": str(year), "value": value} for iso, year, value in values]])


def test_bound_answer_keeps_years_with_values_only():
    series = wits.parse_bound(answer([("IND", 2022, None), ("IND", 2021, 51.96), ("", 2021, 9.0)]))
    assert series == {("IND", 2021): 51.96}


def test_bound_answer_on_two_pages_is_refused():
    with pytest.raises(ValueError):
        wits.parse_bound(json.dumps([{"page": 1, "pages": 2}, []]))


def test_bound_row_takes_the_latest_bound_year_and_that_year_only():
    empty = {key: {} for key in [(g, f) for g in wits.BOUND_GROUPS for f in wits.BOUND_SERIES]}
    series = dict(empty)
    series["All Products", "bound_simple"] = {("IND", 2019): 48.0, ("IND", 2021): 51.96, ("BRA", 2020): 31.4}
    series["All Products", "bound_lines_share"] = {("IND", 2021): 74.4, ("BRA", 2020): 100.0}
    # India's MFN average exists for 2023 only: it is a different year, so it is not paired with 2021.
    series["All Products", "mfn_simple"] = {("IND", 2023): 17.0, ("BRA", 2020): 13.3}
    rows = wits.bound_rows(series, ["IND", "BRA", "TWN"])
    assert rows == [
        {"reporter": "IND", "product_group": "All Products", "year": 2021, "bound_simple": 51.96,
         "bound_lines_share": 74.4, "mfn_simple": None},
        {"reporter": "BRA", "product_group": "All Products", "year": 2020, "bound_simple": 31.4,
         "bound_lines_share": 100.0, "mfn_simple": 13.3}]


def test_every_bound_series_is_named_once():
    codes = [code for _, _, code in wits.bound_indicators()]
    assert len(codes) == len(set(codes)) == 9
    assert ("Manufactured products", "bound_lines_share", "TM.TAX.MANF.BC.ZS") in wits.bound_indicators()
