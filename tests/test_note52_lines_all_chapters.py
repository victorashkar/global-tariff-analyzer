"""Note 52's covered shares by 10-digit line in every chapter: the Census files of data/census/usmca_monthly_hts10_all/
(scripts/refresh.py census_hts10_all), the Spark step covered_shares_hts10 and the dbt models int_note52_line_shares
and int_note52_code_shares.

Worked by hand from the stored files (November 2025 to October 2026, the latest 12 months held):

Mexico's unwrought silver, 6-digit code 7106.91, chapter 71 (outside the 13 chapters the claims are read by line in).
The schedule splits it into 7106.91.10 "Bullion and dore" and 7106.91.50 "Other"; note 52(b) lists 7106.91.10 (entry
71069110, lifting every country-wide heading of 9903.05.20 to 9903.05.84, 9903.05.55 among them) and not 7106.91.50.

    by line   7106.91.10.10 bullion   $3,946,224,220   listed
              7106.91.10.20 dore      $1,576,089,106   listed
              7106.91.50.00 other            none
              listed share = 5,522,313,326 / 5,522,313,326 = 1
    even      1 listed subheading of 2 = 0.5

Set on Comtrade's 2023 dollars of the code, $2,397,533,665, the even split leaves $1,198,766,832.50 under the
country-wide duty, the lines leave nothing: all of Mexico's silver of this code is bullion or dore.

Canada's 7106.91 the same way: $1,613,181,731 + $877,347 listed of $1,618,066,997 = 0.997523020 (the $4,007,919 of
7106.91.50.00 is the rest).

A single-line entry: note 52(b) lists 1205.10.0010, low erucic acid rapeseed "For sowing", one of the three lines of
the subheading 1205.10.00 (the others are for oil stock, .0020, and other, .0090). By code the entry could not be
seen: 1205.10 has one subheading, not listed, so the even split gives 0. By line, Canada's:

    1205.10.00.10   $30,356,455   listed (by the 10-digit entry alone)
    1205.10.00.20  $122,973,316
    1205.10.00.90    $9,315,020
    listed share = 30,356,455 / 162,644,791 = 0.186642651

The seven entries of note 52(b) that name one line (0712.90.8550, 1204.00.0010, 1205.10.0010, 1205.90.0010,
1206.00.0031, 4407.99.0295, 8505.11.0070) held $33,808,143 of Canada's imports and $3,821,015 of Mexico's over the 12
months, $37,629,158 in all; the eighth, 8419.20.0010 of (j)(1), lifts only the United Kingdom's heading 9903.05.81.

On a refresh made by hand (the one of test_usmca_claimed_share, with its two months also written by 10-digit number
in every chapter), the dbt models take the single line out of both the covered share and the claims:

    CAN 8704.60   .0010 (listed by 52(b)'s 10-digit entry)   April S 18 300            May 0 19 200
                  .0090                                      April S 69 200            May S 69 300
                  listed share = 500 / 1,000 = 0.5 (the even split, which leaves 10-digit entries out: 0)
    CAN 7306.30   .1000 (9903.82.02's list)   April S 19 50, 0 69 400   May S 19 100
                  .5000 (note 52(b))          April S 19 200            May S 19 250
                  listed share = 450 / 1,000 = 0.45 (the even split: 0.5)

so off note 52's lists (scope 'note52') Canada's Transportation keeps 1,000 x 0.5 = 500 of imports and 300 x 0.5 =
150 claimed (share 0.3), and its Metals keeps 1,000 x 0.55 = 550 of 7306.30 (720712 is listed whole) and 600 x 0.55
= 330 claimed (share 0.6). Outside the 13 chapters read by line the claims are taken off by the code's listed
share; inside them a line on the 10-digit entry is off the scope line by line (int_usmca_hts10_lines.on_note52).
"""
import csv
import io
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import census


def stored_lines():
    """{(partner, hts10): dollars} over the stored months of every chapter."""
    out = Counter()
    for path in sorted((DATA / "census" / census.HTS10_ALL_FOLDER).glob("*.csv")):
        with path.open(newline="") as handle:
            for r in csv.DictReader(handle):
                out[r["partner"], r["hts10"]] += int(r["value_usd"])
    return out


@pytest.fixture(scope="module")
def lines():
    return stored_lines()


def codes():
    with (DATA / "comtrade" / "covered_share_codes.csv").open(newline="") as handle:
        return {(r["partner"], r["hs6"]): r for r in csv.DictReader(handle)}


def note52():
    with (DATA / "hts" / "note52_lists.csv").open(newline="") as handle:
        return [r for r in csv.DictReader(handle) if not (r["condition_text"] or "").strip() and r["hts_prefix"]]


def test_the_stored_months_are_the_latest_12_and_every_chapter_adds_up_to_the_6_digit_files(lines):
    names = sorted(p.name for p in (DATA / "census" / census.HTS10_ALL_FOLDER).glob("*.csv"))
    assert names == [census.monthly_name(y, m) for y, m in census.latest_months((2026, 10))]
    assert names[0] == "2025-11.csv" and len(names) == 12
    by_code, from_lines = Counter(), Counter()
    for name in names:
        with (DATA / "census" / census.MONTHLY_FOLDER / name).open(newline="") as handle:
            for r in csv.DictReader(handle):
                if "01" <= r["hs6"][:2] <= "97":
                    by_code[r["partner"], r["hs6"]] += int(r["value_usd"])
    for (partner, hts10), value in lines.items():
        from_lines[partner, hts10[:6]] += value
    assert {k: v for k, v in by_code.items() if v} == {k: v for k, v in from_lines.items() if v}
    chapters = {hts10[:2] for _, hts10 in lines}
    assert len(chapters) == 96 and "77" not in chapters and chapters <= set(census.ALL_CHAPTERS)


def test_mexicos_unwrought_silver_worked_by_hand_outside_the_13_chapters(lines):
    entries = {r["hts_prefix"] for r in note52() if "9903.05.55" in r["lifts"].split()}
    assert "71069110" in entries and not any(e.startswith("710691") and e != "71069110" for e in entries)
    silver = {h: v for (p, h), v in lines.items() if p == "MEX" and h.startswith("710691")}
    assert silver == {"7106911010": 3946224220, "7106911020": 1576089106}
    row = codes()["MEX", "710691"]
    assert (row["basis"], row["subheadings"], row["listed_subheadings"]) == ("10-digit lines", "2", "1")
    assert float(row["even_listed_share"]) == 0.5 and float(row["listed_share"]) == 1.0
    assert (int(row["line_usd"]), int(row["line_listed_usd"])) == (5522313326, 5522313326)
    assert float(row["imports_usd"]) == 2397533665.00
    assert float(row["imports_usd"]) * float(row["even_listed_share"]) == 1198766832.50
    canada = codes()["CAN", "710691"]
    assert (int(canada["line_listed_usd"]), int(canada["line_usd"])) == (1613181731 + 877347, 1618066997)
    assert round((1613181731 + 877347) / 1618066997, 9) == float(canada["listed_share"]) == 0.997523020


def test_a_single_line_entry_worked_by_hand_canadas_rapeseed_for_sowing(lines):
    assert any(r["hts_prefix"] == "1205100010" and "9903.05.29" in r["lifts"].split() for r in note52())
    rapeseed = {h: v for (p, h), v in lines.items() if p == "CAN" and h.startswith("120510")}
    assert rapeseed == {"1205100010": 30356455, "1205100020": 122973316, "1205100090": 9315020}
    row = codes()["CAN", "120510"]
    assert (row["subheadings"], row["listed_subheadings"], float(row["even_listed_share"])) == ("1", "0", 0.0)
    assert (int(row["line_listed_usd"]), int(row["line_usd"])) == (30356455, 162644791)
    assert float(row["listed_share"]) == round(30356455 / 162644791, 9) == 0.186642651


def test_the_single_line_entries_held_37_6_million_dollars_of_canada_and_mexico(lines):
    singles = {r["hts_prefix"]: r["lifts"].split() for r in note52() if len(r["hts_prefix"]) == 10}
    assert len(singles) == 8 and singles["8419200010"] == ["9903.05.81"]
    held = Counter()
    for (partner, hts10), value in lines.items():
        heading = {"CAN": "9903.05.29", "MEX": "9903.05.55"}[partner]
        if heading in singles.get(hts10, []):
            held[partner] += value
    assert held == {"CAN": 33808143, "MEX": 3821015} and sum(held.values()) == 37629158


# -- The refresh, on zips made by hand -------------------------------------------------------------------------------

def detail_line(commodity, country, subcode, provision, year, month, value):
    """One fixed-width line of IMP_DETL.TXT with the fields census.FIELDS reads."""
    line = [" "] * census.FIELDS["cal_dut_yr"][1]

    def put(name, text):
        first, last = census.FIELDS[name]
        width = last - first + 1
        line[first - 1:last] = list(str(text).rjust(width) if name.endswith("_yr") else str(text).ljust(width))
    put("commodity", commodity)
    put("cty_code", country)
    put("cty_subco", subcode)
    put("rate_prov", provision)
    put("year", year)
    put("month", "%02d" % month)
    for name in ("con_qy1_yr", "con_qy2_yr", "dut_val_yr", "cal_dut_yr"):
        put(name, 0)
    put("con_val_yr", value)
    return "".join(line)


def write_zip(cache, year, month, lines):
    cache.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cache / ("IMDB%02d%02d.ZIP" % (year % 100, month)), "w") as handle:
        handle.writestr(census.DETAIL, "\n".join(lines) + "\n")


def test_the_refresh_reads_every_chapter_of_the_latest_months_and_deletes_a_month_that_left(tmp_path, monkeypatch):
    """Two months kept (census.ALL_MONTHS set to 2): September and October 2026, each its year to date less the one
    before. Canada's 0712.90.8550 (chapter 7) and Mexico's 9031.80.0000 (chapter 90) are kept; chapter 98, and
    Germany (Census code 4280), are not. A stored August file has left the window and is deleted."""
    import refresh
    monkeypatch.setattr(census, "ALL_MONTHS", 2)
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    cache, data = tmp_path / "cache", tmp_path / "data"
    for month, (can, mex) in {8: (100, 40), 9: (250, 40), 10: (300, 90)}.items():
        write_zip(cache, 2026, month, [
            detail_line("0712908550", "1220", "S", "18", 2026, month, can),
            detail_line("9031800000", "2010", "00", "61", 2026, month, mex),
            detail_line("9801001000", "1220", "00", "10", 2026, month, 999),
            detail_line("0712908550", "4280", "00", "61", 2026, month, 777)])
    folder = data / "census" / census.HTS10_ALL_FOLDER
    folder.mkdir(parents=True)
    (folder / "2026-08.csv").write_text(",".join(census.HTS10_MONTHLY_FIELDNAMES) + "\n")
    files = refresh.refresh_census_hts10_all(cache=cache, data=data, last=(2026, 10))
    assert [Path(f).name for f in files] == ["2026-09.csv", "2026-10.csv"]
    assert sorted(p.name for p in folder.glob("*.csv")) == ["2026-09.csv", "2026-10.csv"]

    def read(name):
        return [(r["partner"], r["hts10"], r["program"], r["value_usd"])
                for r in csv.DictReader(io.StringIO((folder / name).read_text()))]
    # September: 250 - 100 for Canada, 40 - 40 = 0 for Mexico (dropped); October: 50 and 50.
    assert read("2026-09.csv") == [("CAN", "0712908550", "S", "150")]
    assert read("2026-10.csv") == [("CAN", "0712908550", "S", "50"), ("MEX", "9031800000", "0", "50")]
    entry = recorded["census_hts10_all"]
    assert entry["months"] == "2026-09 to 2026-10" and entry["chapters"] == list(census.ALL_CHAPTERS)
    assert entry["records"] == 3 and entry["monthly_files"][0].endswith("IMDB2608.ZIP")


def test_chapter_lists_and_windows():
    assert census.chapter_list("01-97") == census.ALL_CHAPTERS and len(census.ALL_CHAPTERS) == 97
    assert census.chapter_list(" 7, 12,44-45 ") == ("07", "12", "44", "45")
    for bad in ("", "0", "98", "90-98"):
        with pytest.raises(ValueError):
            census.chapter_list(bad)
    assert census.latest_months((2026, 2), 3) == [(2025, 12), (2026, 1), (2026, 2)]


# -- dbt, on a refresh made by hand ------------------------------------------------------------------------------------

pytest.importorskip("dbt.cli.main")
import test_usmca_claimed_share as base                         # noqa: E402

APRIL = [("CAN", "7306301000", "S", "19", "program", 50), ("CAN", "7306301000", "0", "69", "dutiable", 400),
         ("CAN", "7306305000", "S", "19", "program", 200), ("CAN", "7207120000", "0", "10", "free", 500),
         ("CAN", "8704600010", "S", "18", "program", 300), ("CAN", "8704600090", "S", "69", "dutiable", 200),
         ("CAN", "2711210000", "S", "18", "program", 100), ("MEX", "0101210010", "S", "10", "free", 50)]
MAY = [("CAN", "7306301000", "S", "19", "program", 100), ("CAN", "7306305000", "S", "19", "program", 250),
       ("CAN", "8704600090", "S", "69", "dutiable", 300), ("CAN", "8704600010", "0", "19", "program", 200),
       ("CAN", "2711210000", "0", "10", "free", 300), ("MEX", "0101210010", "0", "61", "dutiable", 50)]
ALL_LINES = {(2025, 4): APRIL, (2025, 5): MAY}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    import duckdb
    import warehouse
    root = tmp_path_factory.mktemp("note52_lines")
    data = base.write_refresh(root / "data")
    folder = data / "census" / census.HTS10_ALL_FOLDER
    for path in folder.glob("*.csv"):
        path.unlink()
    for (year, month), rows in ALL_LINES.items():
        body = "".join("%d,%d,%s,%s,%s,%s,%s,%d,%d,0\n" % ((year, month) + row + ((row[5] if row[4] == "dutiable"
                                                                                  else 0),)) for row in rows)
        (folder / census.monthly_name(year, month)).write_text(",".join(census.HTS10_MONTHLY_FIELDNAMES) + "\n" + body)
    warehouse.record(data, root / "history", database=root / "full.duckdb")
    with duckdb.connect(str(root / "full.duckdb")) as connection:
        shares = {(r[0], r[1]): r[2:] for r in connection.execute(
            "select partner, hs6, basis, listed_share, even_listed_share, single_line_usd "
            "from main.int_note52_code_shares"
        ).fetchall()}
    return shares, base.read_mart(root / "history")


def test_dbt_reads_the_single_line_and_the_partly_listed_code_by_line(built):
    shares, _ = built
    assert shares["CAN", "870460"] == ("10-digit lines", 0.5, 0.0, 500.0)
    assert shares["CAN", "730630"] == ("10-digit lines", 0.45, 0.5, 0.0)
    assert shares["CAN", "720712"][:2] == shares["CAN", "271121"][:2] == ("10-digit lines", 1.0)
    assert shares["MEX", "010121"][:2] == ("10-digit lines", 0.0)


def test_the_claims_off_note_52_leave_out_the_same_line(built):
    _, mart = built
    figures = base.figures
    assert figures(mart["CAN", "note52", "Transportation"])[:3] == (500, 150, 0.3)
    assert figures(mart["CAN", "note52", "Metals"])[:3] == (550, 330, 0.6)
    # The whole groups are unchanged: scope 'all' takes no list off.
    assert figures(mart["CAN", "all", "Transportation"])[:3] == (1000, 300, 0.3)
