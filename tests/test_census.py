"""The Census reader on a stored copy of real lines, and three codes of the stored months checked by hand.

tests/data/census/ holds every Canadian or Mexican line of three 6-digit codes in IMP_DETL.TXT of the monthly
files for March 2025 (IMDB2503) and December 2025 (IMDB2512), cut out unchanged (688 characters each). The values
on a line are the year's to date; April to December, the months of 2025 stored one file each, add up to December's
less March's.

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
MONTHLY = DATA / "census" / census.MONTHLY_FOLDER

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


def stored_months():
    """{(year, month): rows} of data/census/usmca_monthly/."""
    out = {}
    for path in sorted(MONTHLY.glob("*.csv")):
        with path.open(newline="") as handle:
            out[tuple(int(x) for x in path.stem.split("-"))] = list(csv.DictReader(handle))
    return out


def test_the_months_of_2025_stored_add_up_for_the_three_codes_to_the_lines_to_the_dollar(sample_period):
    """April to December 2025, one file per month (each its file's year to date less the file before it), add up
    to December's year to date less March's: the sums worked out by hand above."""
    months = stored_months()
    assert [m for m in months if m[0] == 2025] == [(2025, m) for m in range(4, 13)]
    stored = [r for (year, _), rows in months.items() if year == 2025 for r in rows
              if (r["partner"], r["hs6"]) in BY_HAND]
    for (partner, hs6), expected in BY_HAND.items():
        assert sums([r for r in stored if r["partner"] == partner and r["hs6"] == hs6]) == expected
        added = {}
        for r in stored:
            if (r["partner"], r["hs6"]) == (partner, hs6):
                key = (r["program"], r["rate_provision"])
                added[key] = added.get(key, 0) + int(r["value_usd"])
        by_lines = {(r["program"], r["rate_provision"]): r["value_usd"] for r in sample_period
                    if (r["partner"], r["hs6"]) == (partner, hs6)}
        assert {k: v for k, v in added.items() if v} == by_lines


def test_every_month_from_april_2025_is_stored_once_with_no_gap():
    months = list(stored_months())
    assert months[0] == census.FIRST
    assert months == census.months_after(census.FIRST, months[-1])


def test_a_month_is_its_files_year_to_date_less_the_one_before_and_january_stands_alone():
    april = {("CAN", "870460", "S", "18"): {"value_usd": 700, "dutiable_usd": 0, "duty_usd": 0}}
    march = {("CAN", "870460", "S", "18"): {"value_usd": 450, "dutiable_usd": 0, "duty_usd": 0}}
    assert census.one_month(2025, 4, april, march) == [
        {"year": 2025, "month": 4, "partner": "CAN", "hs6": "870460", "program": "S", "rate_provision": "18",
         "kind": "program", "value_usd": 250, "dutiable_usd": 0, "duty_usd": 0}]
    assert census.previous(2026, 1) is None and census.previous(2026, 2) == (2026, 1)
    assert census.one_month(2026, 1, march)[0]["value_usd"] == 450
    assert census.months_after((2025, 11), (2026, 2)) == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]
    assert census.monthly_name(2026, 3) == "2026-03.csv"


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


def test_the_stored_months_hold_only_defined_codes_and_both_partners():
    for (year, month), rows in stored_months().items():
        assert {(r["year"], r["month"]) for r in rows} == {(str(year), str(month))}
        assert {r["partner"] for r in rows} == {"CAN", "MEX"}
    rows = [r for rows in stored_months().values() for r in rows]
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


def test_the_refresh_finds_the_latest_published_month_and_reads_only_the_months_not_stored(tmp_path, monkeypatch):
    """Today 2026-12-11: November's file is not out (a month's file comes about five weeks after it ends), October's
    is. With April to September 2026 stored, only October is read, from its file and September's."""
    import datetime

    import refresh                                  # scripts/refresh.py
    asked = []
    monkeypatch.setattr(refresh.http, "exists", lambda url: asked.append(url) or "IMDB2611" not in url)
    cache = tmp_path / "cache"
    assert refresh.latest_census_month(cache, datetime.date(2026, 12, 11)) == (2026, 10)
    assert [u.rsplit("/", 1)[1] for u in asked] == ["IMDB2611.ZIP", "IMDB2610.ZIP"]

    data = tmp_path / "data"
    folder = data / "census" / census.MONTHLY_FOLDER
    folder.mkdir(parents=True)
    for year, month in census.months_after(census.FIRST, (2026, 9)):
        (folder / census.monthly_name(year, month)).write_text(",".join(census.MONTHLY_FIELDNAMES) + "\n")
    to_date = {9: 100, 10: 160}
    read = []

    def by_code_of(path):
        month = int(path.name[6:8])
        read.append(month)
        return {(p, "870460", "S", "18"): {"value_usd": to_date[month], "dutiable_usd": 0, "duty_usd": 0}
                for p in ("CAN", "MEX")}
    monkeypatch.setattr(refresh, "DATA", data)
    monkeypatch.setattr(refresh, "ROOT", tmp_path)
    monkeypatch.setattr(refresh, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(refresh, "latest_census_month", lambda cache: (2026, 10))
    monkeypatch.setattr(refresh, "record", lambda name, **entry: asked.append(entry))
    monkeypatch.setattr(census, "fetch", lambda year, month, cache: tmp_path / ("IMDB%02d%02d.ZIP" % (year % 100, month)))
    monkeypatch.setattr(census, "detail_lines", lambda path: path)
    monkeypatch.setattr(census, "detail", lambda path: path)
    monkeypatch.setattr(census, "by_code", by_code_of)
    refresh.refresh_census()
    assert read == [10, 9]
    with (folder / "2026-10.csv").open(newline="") as handle:
        october = list(csv.DictReader(handle))
    assert [(r["year"], r["month"], r["partner"], r["value_usd"]) for r in october] == [
        ("2026", "10", "CAN", "60"), ("2026", "10", "MEX", "60")]
    entry = asked[-1]
    assert entry["months"] == "2025-04 to 2026-10" and len(entry["files"]) == 19
    assert entry["monthly_files"][0].endswith("IMDB2503.ZIP") and entry["monthly_files"][-1].endswith("IMDB2610.ZIP")


def test_by_line_keeps_each_10_digit_number_and_adds_up_to_by_code(tmp_path):
    """by_line sums the sample's lines over districts only: in chapter 87 the stored truck lines are all of
    8704.60.0000, so the 10-digit sums equal the 6-digit ones of by_code key for key; chapters 18 and 72 are left
    out when chapters names 87 alone, and one_month(code="hts10") names its column hts10."""
    rows = census.detail(census.detail_lines(zipped(SAMPLES / "imp_detl_2512_sample.txt", tmp_path)))
    lines = census.by_line(rows, census.LIST_CHAPTERS)
    assert {key[1] for key in lines} == {"8704600000"}
    codes = {key: sums for key, sums in census.by_code(rows).items() if key[1] == "870460"}
    assert {(p, n[:6], g, rp): sums for (p, n, g, rp), sums in lines.items()} == codes
    assert lines[("CAN", "8704600000", "S", "69")] == {"value_usd": 32057254, "dutiable_usd": 32057254,
                                                       "duty_usd": 7602335}
    assert set(census.by_line(rows)) >= set(lines)
    month = census.one_month(2025, 12, lines, code="hts10")
    assert all(set(r) == set(census.HTS10_MONTHLY_FIELDNAMES) for r in month)
    assert sum(r["value_usd"] for r in month) == sum(s["value_usd"] for s in codes.values()) == 216848020
