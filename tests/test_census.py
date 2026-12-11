"""The Census reader on a stored copy of real lines, and three codes of the stored CSV checked by hand.

tests/data/census/ holds every Canadian or Mexican line of three 6-digit codes in IMP_DETL.TXT of the monthly
files for March 2025 (IMDB2503) and December 2025 (IMDB2512), cut out unchanged (688 characters each). The values
on a line are the year's to date; the stored period, April to December, is December's less March's.

By hand, from those lines (program, rate provision: December to date - March to date = April to December):

    CAN 1804.00 cocoa butter (Food Products); three districts of entry, added up
        0  10   582,351 + 9,650,861 + 3,405 - (549,024 + 9,650,861 + 3,405)     = 33,327     free, no claim
        0  19   2,787 - 0                                = 2,787        free under chapter 99, no claim
        0  69   54,683,969 + 384,896 - 6,343,136         = 48,725,729   dutiable at a chapter 99 rate
        S  19   10,658 + 1,708,772 + 222,092 + 2,069     = 1,943,591    free under chapter 99, USMCA claimed
        imports 50,705,434; entered free under USMCA 1,943,591; free under rate provision 18 or 19
        2,787 + 1,943,591 = 1,946,378; dutiable 48,725,729

    CAN 8704.60 electric trucks (Transportation)
        0  19   13,583,459                               = 13,583,459   free under chapter 99, no claim
        0  61   3,078,244                                = 3,078,244    dutiable at the general rate
        S  18   603,972 + 605,828 + 142,601,132 - (603,972 + 138,723,513)      = 4,483,447
        S  19   476,465 + 23,841,666 - 1,115,240                                = 23,202,891
        S  69   32,057,254                               = 32,057,254   USMCA claimed, dutiable all the same
        imports 76,405,295; entered free under USMCA 4,483,447 + 23,202,891 = 27,686,338; free under 18 or 19
        41,269,797, of which 13,583,459 with no claim; dutiable 3,078,244 + 32,057,254 = 35,135,498

    MEX 7207.12 semi-finished steel (Metals)
        0  10   74,452,023 - 72,821,566                  = 1,630,457
        0  69   44,617,040                               = 44,617,040
        S  13   5,138,738                                = 5,138,738    free (processed under bond), claimed
        S  19   23,445,039 - 19,905,635                  = 3,539,404
        S  69   79,753,267                               = 79,753,267   claimed, dutiable (section 232 steel)
        imports 134,678,906; entered free under USMCA 5,138,738 + 3,539,404 = 8,678,142; free under 18 or 19
        3,539,404; dutiable 44,617,040 + 79,753,267 = 124,370,307
"""
import csv
import io
import zipfile

import pytest

from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census

SAMPLES = ROOT / "tests" / "data" / "census"
STORED = DATA / "census" / "usmca_imports_hs6.csv"

BY_HAND = {
    ("CAN", "180400"): {"imports": 50705434, "claimed": 1943591, "program_free": 1946378, "dutiable": 48725729,
                        "claimed_dutiable": 0},
    ("CAN", "870460"): {"imports": 76405295, "claimed": 27686338, "program_free": 41269797, "dutiable": 35135498,
                        "claimed_dutiable": 32057254},
    ("MEX", "720712"): {"imports": 134678906, "claimed": 8678142, "program_free": 3539404, "dutiable": 124370307,
                        "claimed_dutiable": 79753267},
}


def zipped(path, tmp_path):
    """A zip like Census's, holding the stored lines as IMP_DETL.txt (the name the real file uses)."""
    archive = tmp_path / (path.stem + ".zip")
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("IMP_DETL.txt", path.read_bytes())
    return archive


def sums(rows):
    """The five figures of the mart for a list of rows of one partner and code."""
    def total(keep):
        return sum(int(r["value_usd"]) for r in rows if keep(r))
    return {"imports": total(lambda r: True),
            "claimed": total(lambda r: r["program"] in census.USMCA and r["kind"] != "dutiable"),
            "program_free": total(lambda r: r["kind"] == "program"),
            "dutiable": total(lambda r: r["kind"] == "dutiable"),
            "claimed_dutiable": total(lambda r: r["program"] in census.USMCA and r["kind"] == "dutiable")}


@pytest.fixture(scope="module")
def sample_period(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("census")
    totals = {}
    for month in (3, 12):
        lines = census.detail_lines(zipped(SAMPLES / ("imp_detl_25%02d_sample.txt" % month), tmp))
        totals[month] = census.by_code(census.detail(lines))
    return census.period(totals[12], totals[3])


def test_the_stored_lines_are_whole_records_of_the_layout():
    for path in SAMPLES.glob("*.txt"):
        for line in path.read_text(encoding="latin-1").splitlines():
            assert len(line) == 688


def test_detail_reads_each_field_where_the_layout_puts_it(tmp_path):
    rows = census.detail(census.detail_lines(zipped(SAMPLES / "imp_detl_2512_sample.txt", tmp_path)))
    assert len(rows) == 23
    truck = next(r for r in rows if r["commodity"] == "8704600000" and r["rate_provision"] == "69")
    assert truck == {"partner": "CAN", "commodity": "8704600000", "program": "S", "rate_provision": "69",
                     "year": 2025, "month": 12, "value_usd": 32057254, "dutiable_usd": 32057254,
                     "duty_usd": 7602335}
    assert {r["program"] for r in rows} == {"0", "S"}


def test_the_three_codes_add_up_by_hand_from_the_stored_lines(sample_period):
    for (partner, hs6), expected in BY_HAND.items():
        rows = [r for r in sample_period if r["partner"] == partner and r["hs6"] == hs6]
        assert sums(rows) == expected, (partner, hs6)


def test_the_three_codes_of_the_stored_csv_are_those_of_the_lines_to_the_dollar(sample_period):
    with STORED.open(newline="") as handle:
        stored = [r for r in csv.DictReader(handle) if (r["partner"], r["hs6"]) in BY_HAND]
    written = [{k: str(v) for k, v in r.items()} for r in sample_period]
    assert stored == written
    for (partner, hs6), expected in BY_HAND.items():
        assert sums([r for r in stored if r["partner"] == partner and r["hs6"] == hs6]) == expected


def test_a_key_with_nothing_after_march_is_dropped_and_a_revision_is_kept():
    same = {"value_usd": 9650861, "dutiable_usd": 0, "duty_usd": 0}
    later = {("CAN", "180400", "0", "10"): same,
             ("CAN", "180400", "0", "61"): {"value_usd": 100, "dutiable_usd": 100, "duty_usd": 5}}
    earlier = {("CAN", "180400", "0", "10"): same,
               ("CAN", "180400", "0", "61"): {"value_usd": 120, "dutiable_usd": 120, "duty_usd": 6}}
    rows = census.period(later, earlier)
    assert [(r["rate_provision"], r["value_usd"], r["duty_usd"]) for r in rows] == [("61", -20, -1)]


def test_without_an_earlier_file_the_year_to_date_is_kept():
    later = {("CAN", "870460", "S", "18"): {"value_usd": 10, "dutiable_usd": 0, "duty_usd": 0}}
    assert census.period(later) == [{"partner": "CAN", "hs6": "870460", "program": "S", "rate_provision": "18",
                                     "kind": "program", "value_usd": 10, "dutiable_usd": 0, "duty_usd": 0}]


def test_the_program_is_written_as_censuss_list_prints_it():
    assert [census.program(c) for c in ("00", "01", "S ", "S+", "C ", "0 ")] == ["0", "1", "S", "S+", "C", "0"]


def test_an_undefined_rate_provision_or_program_or_a_short_line_stops_the_reader():
    line = (SAMPLES / "imp_detl_2512_sample.txt").read_text(encoding="latin-1").splitlines()[0]
    with pytest.raises(census.CensusError, match="rate provision '99'"):
        census.detail([line[:20] + "99" + line[22:]])
    with pytest.raises(census.CensusError, match="program 'Q'"):
        census.detail([line[:14] + "Q " + line[16:]])
    with pytest.raises(census.CensusError, match="fewer than the layout"):
        census.detail([line[:400]])
    assert census.detail([line.replace("1220", "5700", 1)]) == []       # another country is skipped


def test_rows_of_two_months_are_not_added_together(tmp_path):
    rows = census.detail(census.detail_lines(zipped(SAMPLES / "imp_detl_2512_sample.txt", tmp_path)))
    with pytest.raises(census.CensusError, match="more than one month"):
        census.by_code(rows + [dict(rows[0], month=3)])


def test_a_zip_without_the_detail_file_is_refused(tmp_path):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("IMP_COMM.txt", "")
    archive.seek(0)
    with pytest.raises(census.CensusError, match="no IMP_DETL.TXT"):
        list(census.detail_lines(archive))


def test_the_seed_of_rate_provisions_is_censuss_list_in_the_reader():
    with (ROOT / "warehouse" / "seeds" / "rate_provisions.csv").open(newline="") as handle:
        seed = {r["rate_provision"]: (r["kind"], r["definition"]) for r in csv.DictReader(handle)}
    assert seed == census.RATE_PROVISIONS
    assert [c for c, (kind, _) in census.RATE_PROVISIONS.items() if kind == "program"] == ["18", "19"]


def test_the_stored_csv_holds_only_defined_codes_and_both_partners():
    with STORED.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert {r["partner"] for r in rows} == {"CAN", "MEX"}
    assert {r["rate_provision"] for r in rows} <= set(census.RATE_PROVISIONS)
    assert {r["program"] for r in rows} <= set(census.PROGRAMS)
    assert all(r["kind"] == census.RATE_PROVISIONS[r["rate_provision"]][0] for r in rows)
    assert all(len(r["hs6"]) == 6 and r["hs6"].isdigit() for r in rows)


def test_the_monthly_file_address():
    assert census.monthly_url(2025, 3) == "https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2503.ZIP"


def test_fetch_keeps_the_zip_in_the_cache_and_asks_once(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(census.http, "get", lambda url, **kw: calls.append(url) or b"zip")
    first = census.fetch(2025, 12, tmp_path)
    again = census.fetch(2025, 12, tmp_path)
    assert first == again == tmp_path / "IMDB2512.ZIP"
    assert first.read_bytes() == b"zip" and len(calls) == 1
