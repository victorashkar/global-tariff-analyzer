import pytest

from tariffatlas.sources import wits

HEADINGS = list(wits.COLUMNS)


def page(columns, groups=("All Products", "Fuels"), headings=HEADINGS):
    parts = ["var col0 =  [%s];" % ",".join('"%s"' % g for g in groups)]
    for i, (heading, cells) in enumerate(zip(headings, columns), start=1):
        parts.append("var col%d =  [%s];" % (i, ",".join('"%s"' % c for c in cells)))
        parts.append("{ text:'%s', datafield:'col%d', minwidth: 40}," % (heading, i))
    return "\n".join(parts)


def test_reads_values_by_heading_and_group():
    rows = wits.parse_profile(page([["1,000.50", "20"], ["5.41", "3.75"], ["2.18", "0.45"],
                                    ["7.50", "5.10"], ["2.83", "0.00"]]))
    assert rows[0] == {"group": "All Products", "import_kusd": 1000.5, "ahs_simple": 5.41,
                       "ahs_weighted": 2.18, "mfn_simple": 7.5, "mfn_weighted": 2.83}
    assert rows[1]["mfn_weighted"] == 0.0


def test_column_order_on_the_page_does_not_matter():
    columns = [["1", "2"], ["3", "4"], ["5", "6"], ["7", "8"], ["9", "10"]]
    rows = wits.parse_profile(page(columns[::-1], headings=HEADINGS[::-1]))
    assert rows[1]["import_kusd"] == 2 and rows[1]["mfn_weighted"] == 10


def test_blank_is_unknown_not_zero():
    rows = wits.parse_profile(page([["1", "2"]] + [["", "0.00"]] * 4))
    assert rows[0]["ahs_simple"] is None
    assert rows[1]["ahs_simple"] == 0.0


def test_a_page_without_rows_gives_an_empty_list():
    assert wits.parse_profile("var col0 =  [];") == []


def test_a_missing_column_is_an_error_not_a_silent_gap():
    with pytest.raises(ValueError, match="MFN Weighted"):
        wits.parse_profile(page([["1", "2"]] * 4, headings=HEADINGS[:4]))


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
