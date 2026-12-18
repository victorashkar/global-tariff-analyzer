"""The UK's car quota (note 33(i), heading 9903.94.31) filled month by month in order of entry: made-up quarters
worked by hand in Python and in the dbt mart quota_fill_monthly, the Census reader of the monthly lines on real sample
lines of 2025 and 2026, and the stored months filled for 2026, the quota's own year (2026's months where Census has
published them, 2025's standing in for the rest), with the share the country page charges at 7.5 points."""
import csv
import json
import shutil
import zipfile

import pytest

from tariffatlas import quota_fill
from tariffatlas.paths import DATA
from tariffatlas.sources import census

SAMPLES = DATA.parent / "tests" / "data" / "census"
MONTHLY = DATA / "census" / census.QUOTA_MONTHLY_FILE
YEAR = DATA / "census" / census.QUOTA_YEAR_FILE
YEAR_HS6 = DATA / "census" / census.QUOTA_YEAR_HS6_FILE
# The Airflow task census_quota_monthly builds the same selection.
SELECTOR = "+quota_fill_monthly +int_list_quotas quota_months_add_up_to_the_year"
# The Airflow task census_quota_year builds this one.
YEAR_SELECTOR = "+quota_fill_monthly +int_list_quotas quota_year_lines_add_up_to_census_hs6"


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# Three made-up quarters of 30,000, 20,000 and 40,000 cars and no fourth, each month with its own value per car.
MADE_UP = [(1, 10000, 500000000), (2, 12000, 480000000), (3, 8000, 480000000),      # $50,000, $40,000, $60,000
           (4, 5000, 250000000), (5, 7000, 315000000), (6, 8000, 440000000),        # $50,000, $45,000, $55,000
           (7, 15000, 750000000), (8, 15000, 600000000), (9, 10000, 700000000)]     # $50,000, $40,000, $70,000


def by_month(filled):
    return {r["month"]: (r["within"], r["beyond"], round(r["within_usd"], 2), round(r["beyond_usd"], 2))
            for r in filled}


def test_three_made_up_quarters_by_hand():
    """Quarter 1, 30,000 cars, room 25,000: January's 10,000 and February's 12,000 all fit (22,000); March has
    3,000 left and its other 5,000 pay 25. Quarter 2, 20,000 cars, all within; 5,000 unused go to quarter 4, not 3.
    Quarter 3, 40,000 cars, room 25,000 plus quarter 1's unused (none): July's 15,000 fit, August's first 10,000,
    and August's other 5,000 and all September's 10,000 are beyond. Line by line, at each month's own value per car:

        month  cars    within  beyond   within $                       beyond $
        Jan    10,000  10,000       0   10,000 x 50,000 = 500,000,000             0
        Feb    12,000  12,000       0   12,000 x 40,000 = 480,000,000             0
        Mar     8,000   3,000   5,000    3,000 x 60,000 = 180,000,000   5,000 x 60,000 = 300,000,000
        Apr     5,000   5,000       0    5,000 x 50,000 = 250,000,000             0
        May     7,000   7,000       0    7,000 x 45,000 = 315,000,000             0
        Jun     8,000   8,000       0    8,000 x 55,000 = 440,000,000             0
        Jul    15,000  15,000       0   15,000 x 50,000 = 750,000,000             0
        Aug    15,000  10,000   5,000   10,000 x 40,000 = 400,000,000   5,000 x 40,000 = 200,000,000
        Sep    10,000       0  10,000                 0                10,000 x 70,000 = 700,000,000
        year   90,000  70,000  20,000                  3,315,000,000                    1,200,000,000

    duty   3,315,000,000 x 7.5% + 1,200,000,000 x 25%  = 248,625,000 + 300,000,000 = $548,625,000

    The year's 90,000 cars are under 100,000, so the yearly share would put them all within, at 7.5 points:
    4,515,000,000 x 7.5% = $338,625,000, $210,000,000 less than the duty the quarters give."""
    filled = quota_fill.fill(MADE_UP)
    assert by_month(filled) == {
        1: (10000, 0, 500000000.0, 0.0), 2: (12000, 0, 480000000.0, 0.0), 3: (3000, 5000, 180000000.0, 300000000.0),
        4: (5000, 0, 250000000.0, 0.0), 5: (7000, 0, 315000000.0, 0.0), 6: (8000, 0, 440000000.0, 0.0),
        7: (15000, 0, 750000000.0, 0.0), 8: (10000, 5000, 400000000.0, 200000000.0), 9: (0, 10000, 0.0, 700000000.0)}
    assert [r["room"] for r in filled if r["month"] in (1, 4, 7)] == [25000, 25000, 25000]
    total = quota_fill.totals(filled)
    assert (total["vehicles"], total["within"], total["beyond"]) == (90000, 70000, 20000)
    assert (total["value_usd"], total["within_usd"], total["beyond_usd"]) == (4515000000, 3315000000.0, 1200000000.0)
    duty = total["within_usd"] * 0.075 + total["beyond_usd"] * 0.25
    assert duty == 248625000 + 300000000 == 548625000
    assert quota_fill.yearly_share(90000) == 1.0
    assert total["value_usd"] * 0.075 == 338625000 and duty - 338625000 == 210000000


def test_a_first_quarters_unused_cars_go_to_the_third():
    """The same year with 20,000 cars in quarter 1 (January and February 10,000 each, no March): 5,000 unused are carried to quarter 3, whose room is 30,000, so July's 15,000 and August's
    15,000 all fit and only September's 10,000 pay 25. Quarter 2's 5,000 unused go to quarter 4, which has no cars."""
    months = [(1, 10000, 500000000), (2, 10000, 400000000)] + MADE_UP[3:]
    filled = quota_fill.fill(months)
    rooms = {r["quarter"]: r["room"] for r in filled}
    assert rooms == {1: 25000, 2: 25000, 3: 30000}
    assert by_month(filled)[8] == (15000, 0, 600000000.0, 0.0)
    assert by_month(filled)[9] == (0, 10000, 0.0, 700000000.0)
    assert quota_fill.totals(filled)["within"] == 20000 + 20000 + 30000


def test_the_year_limit_stops_a_fourth_quarter_that_has_room_left():
    """With a yearly limit of 80,000 in place of 100,000 the made-up year's three quarters (70,000 within) leave 10,000:
    a fourth quarter of 20,000 cars, whose own room is 25,000 plus quarter 2's 5,000 unused, takes only 10,000."""
    filled = quota_fill.fill(MADE_UP + [(10, 20000, 1000000000)], annual_limit=80000)
    october = next(r for r in filled if r["month"] == 10)
    assert (october["room"], october["within"], october["beyond"]) == (10000, 10000, 10000)
    assert quota_fill.totals(filled)["within"] == 80000


# A small first quarter of 2026 that crosses 25,000 in March, published through March; April to December are
# 2025's stored months standing in.
CROSSING = [(1, 8000, 400000000), (2, 11000, 462000000), (3, 9000, 585000000)]     # $50,000, $42,000, $65,000


def test_a_quarter_crossing_25000_mid_march_is_split_at_marchs_average_value():
    """January 8,000 cars and February 11,000 fit (19,000 of the quarter's 25,000); March brings 9,000, of which the
    first 6,000 fit and 3,000 pay the list's 25 points. Census does not say which of March's cars came first, so both
    parts take March's average value, $585,000,000 / 9,000 = $65,000 a car:

        March within   6,000 x 65,000 = 390,000,000
        March beyond   3,000 x 65,000 = 195,000,000
        quarter within 400,000,000 + 462,000,000 + 390,000,000 = 1,252,000,000 of 1,447,000,000
        quarter duty   1,252,000,000 x 7.5% + 195,000,000 x 25% = 93,900,000 + 48,750,000 = $142,650,000

    The months not published take 2025's: April to December 2025, 64,976 cars and $4,373,495,809, all within (the
    second quarter's 24,515 leaves 485 for the fourth, whose room is 25,485). So the year's share within is

        (1,252,000,000 + 4,373,495,809) / (1,447,000,000 + 4,373,495,809) = 5,625,495,809 / 5,820,495,809 = 0.966498

    and the first quarter is marked actual with its limit reached in month 3, the other three stand-in."""
    stand_in = stored_months()
    filled = quota_fill.fill_marked(quota_fill.year_months(CROSSING, {1, 2, 3}, stand_in))
    march = next(r for r in filled if r["month"] == 3)
    assert (march["before"], march["within"], march["beyond"]) == (19000, 6000, 3000)
    assert (march["within_usd"], march["beyond_usd"]) == (6000 * 65000, 3000 * 65000) == (390000000, 195000000)
    first = [r for r in filled if r["quarter"] == 1]
    within_q1 = sum(r["within_usd"] for r in first)
    assert within_q1 == 400000000 + 462000000 + 390000000 == 1252000000
    assert within_q1 * 0.075 + 195000000 * 0.25 == 93900000 + 48750000 == 142650000
    assert [r["basis"] for r in filled] == ["actual"] * 3 + ["stand-in"] * 9
    later = [(m, v, usd) for m, v, usd in stand_in if m >= 4]
    assert (sum(v for _, v, _ in later), sum(usd for _, _, usd in later)) == (64976, 4373495809)
    total = quota_fill.totals(filled)
    assert (total["within"], total["beyond"]) == (25000 + 64976, 3000)
    assert round(total["within_usd"] / total["value_usd"], 6) == round(5625495809 / 5820495809, 6) == 0.966498
    quarters = quota_fill.quarters(filled)
    assert [(q["quarter"], q["basis"], q["room"], q["within"], q["reached"]) for q in quarters] == [
        (1, "actual", 25000, 25000, 3), (2, "stand-in", 25000, 24515, None), (3, "stand-in", 25000, 22570, None),
        (4, "stand-in", 25485, 17891, None)]
    assert quarters[0]["used"] == 100.0


def test_a_published_month_with_no_cars_is_actual_and_takes_no_stand_in():
    """A month Census has published with no line for the quota (0 cars) stays 2026's: 2025's same month does not
    stand in for it; an unpublished month does."""
    months = quota_fill.year_months([(1, 100, 5000000)], {1, 2}, [(1, 7, 1), (2, 9, 1), (3, 11, 1)])
    assert months == [(1, 100, 5000000, "actual"), (2, 0, 0, "actual"), (3, 11, 1, "stand-in")]
    import datetime
    assert quota_fill.actual_through(2026, {1, 2}) == datetime.date(2026, 2, 28)
    assert quota_fill.actual_through(2026, set(range(1, 11))) == datetime.date(2026, 10, 31)


# -- The reader ---------------------------------------------------------------------------------------------------

def monthly_zip(cache, month):
    with zipfile.ZipFile(cache / ("IMDB25%02d.ZIP" % month), "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "quota_monthly" / ("imp_detl_25%02d_quota_sample.txt" % month))
                        .read_bytes())
        handle.writestr("CONCORD.txt", (SAMPLES / "quota" / "concord_quota_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "quota" / "country_sample.txt").read_bytes())


def test_the_reader_takes_each_month_from_the_year_to_date_of_two_files(tmp_path, monkeypatch):
    """tests/data/census/quota_monthly/ holds every UK line (Census country 4120) of 8703.40.0030 and 8703.40.0080
    in IMP_DETL.TXT of January (7 lines, one per district, program and rate provision) and February 2025 (8). January
    is its file's year to date; February is February's year to date less January's. The rows are those stored for
    the two numbers, line for line:

        8703.40.0030  January 2,715 cars $221,547,017; February 5,237 - 2,715 = 2,522 cars, $190,278,991
        8703.40.0080  January 1,652 cars $197,759,056; February 3,811 - 1,652 = 2,159 cars, $251,227,166"""
    import refresh                                  # scripts/refresh.py
    cache, data = tmp_path / "cache", tmp_path / "data"
    cache.mkdir()
    (data / "hts").mkdir(parents=True)
    shutil.copy(DATA / "hts" / "quotas.csv", data / "hts" / "quotas.csv")
    for month in (1, 2):
        monthly_zip(cache, month)
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    found = refresh.refresh_census_quota_monthly(cache=cache, data=data, last_month=2)
    stored = [r for r in rows(MONTHLY) if r["month"] in ("1", "2") and r["hts10"] in ("8703400030", "8703400080")]
    assert rows(data / "census" / census.QUOTA_MONTHLY_FILE) == stored
    assert [(r["month"], r["hts10"], r["quantity1"], r["value_usd"]) for r in found] == [
        (1, "8703400030", 2715, 221547017), (1, "8703400080", 1652, 197759056),
        (2, "8703400030", 2522, 190278991), (2, "8703400080", 2159, 251227166)]
    assert recorded["census_quota_monthly"]["months"] == "2025-01 to 2025-02"
    assert recorded["census_quota_monthly"]["monthly_files"] == [census.monthly_url(2025, 1),
                                                                 census.monthly_url(2025, 2)]


def year_zip(cache, month):
    with zipfile.ZipFile(cache / ("IMDB26%02d.ZIP" % month), "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "quota_year" / ("imp_detl_26%02d_quota_sample.txt" % month))
                        .read_bytes())
        handle.writestr("CONCORD.txt", (SAMPLES / "quota" / "concord_quota_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "quota" / "country_sample.txt").read_bytes())


def test_the_reader_takes_2026_by_month_with_the_6_digit_totals_beside_it(tmp_path, monkeypatch):
    """tests/data/census/quota_year/ holds every UK line of 8703.40.0030 and 8703.40.0080 in IMP_DETL.TXT of January
    (7 lines) and February 2026 (8), cut from Census's files. The 10-digit rows are those stored for the two numbers,
    and the 6-digit totals of 870340, summed straight from the same lines, equal them month by month:

        8703.40.0030  January 2,129 cars $140,623,837; February 4,175 - 2,129 = 2,046 cars, $273,922,752 - $140,623,837
                      = $133,298,915
        8703.40.0080  January   757 cars  $78,715,908; February 1,742 - 757 = 985 cars, $178,280,419 - $78,715,908
                      = $99,564,511
        870340        January $219,339,745 = 140,623,837 + 78,715,908; February $452,203,171 - $219,339,745
                      = $232,863,426 = 133,298,915 + 99,564,511

    The other eleven 6-digit codes of the quota are written with 0 for each month read."""
    import refresh                                  # scripts/refresh.py
    cache, data = tmp_path / "cache", tmp_path / "data"
    cache.mkdir()
    (data / "hts").mkdir(parents=True)
    shutil.copy(DATA / "hts" / "quotas.csv", data / "hts" / "quotas.csv")
    for month in (1, 2):
        year_zip(cache, month)
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    found = refresh.refresh_census_quota_year(cache=cache, data=data, last=(2026, 2))
    stored = [r for r in rows(YEAR) if r["month"] in ("1", "2") and r["hts10"] in ("8703400030", "8703400080")]
    assert rows(data / "census" / census.QUOTA_YEAR_FILE) == stored
    assert [(r["month"], r["hts10"], r["quantity1"], r["value_usd"]) for r in found] == [
        (1, "8703400030", 2129, 140623837), (1, "8703400080", 757, 78715908),
        (2, "8703400030", 2046, 133298915), (2, "8703400080", 985, 99564511)]
    totals = rows(data / "census" / census.QUOTA_YEAR_HS6_FILE)
    assert len(totals) == 2 * 12
    assert {(r["month"], r["hs6"]): int(r["value_usd"]) for r in totals if r["value_usd"] != "0"} == {
        ("1", "870340"): 219339745, ("2", "870340"): 232863426}
    assert 140623837 + 78715908 == 219339745 and 133298915 + 99564511 == 232863426
    assert recorded["census_quota_year"]["months"] == "2026-01 to 2026-02"
    assert recorded["census_quota_year"]["monthly_files"] == [census.monthly_url(2026, 1), census.monthly_url(2026, 2)]


def test_the_quota_year_refuses_a_year_census_has_not_begun():
    import refresh
    from tariffatlas.sources import http
    with pytest.raises(http.FetchError, match="no month of 2026"):
        refresh.refresh_census_quota_year(cache=DATA, data=DATA, last=(2025, 12))


def test_a_month_is_the_difference_of_two_years_to_date_and_a_change_of_unit_stops_it():
    january = [{"partner": "GBR", "hts10": "8703400030", "unit1": "NO", "quantity1": 10, "value_usd": 500}]
    february = [{"partner": "GBR", "hts10": "8703400030", "unit1": "NO", "quantity1": 10, "value_usd": 500},
                {"partner": "GBR", "hts10": "8703400080", "unit1": "NO", "quantity1": 3, "value_usd": 90}]
    assert census.quota_month("9903.94.31", 2025, 2, february, january) == [
        {"heading": "9903.94.31", "partner": "GBR", "year": 2025, "month": 2, "hts10": "8703400080", "unit1": "NO",
         "quantity1": 3, "value_usd": 90}]
    with pytest.raises(census.CensusError, match="in KG, and in NO"):
        census.quota_month("9903.94.31", 2025, 2, [dict(january[0], unit1="KG")], january)


# -- The stored months --------------------------------------------------------------------------------------------

def quarters(stored):
    out = {}
    for r in stored:
        q = quota_fill.quarter(int(r["month"]))
        out[q] = out.get(q, 0) + int(r["quantity1"])
    return out


def test_the_stored_months_add_up_to_the_december_year_line_by_line():
    """data/census/quota_monthly_hts10.csv: 213 rows, every month of 2025, all in number (unit NO). Line by line they
    add up to the December file's year to date (quota_lines_hts10.csv: 32 lines, 111,723 cars, $7,211,473,115);
    the quarters hold 46,747, 24,515, 22,570 and 17,891 cars."""
    stored = rows(MONTHLY)
    assert len(stored) == 213 and {r["unit1"] for r in stored} == {"NO"}
    assert sorted({int(r["month"]) for r in stored}) == list(range(1, 13))
    added = {}
    for r in stored:
        sums = added.setdefault(r["hts10"], [0, 0])
        sums[0] += int(r["quantity1"])
        sums[1] += int(r["value_usd"])
    year = {r["hts10"]: [int(r["quantity1"]), int(r["value_usd"])] for r in rows(DATA / "census" / census.QUOTA_FILE)}
    assert added == year and len(year) == 32
    assert sum(v for v, _ in year.values()) == 111723 and sum(u for _, u in year.values()) == 7211473115
    assert quarters(stored) == {1: 46747, 2: 24515, 3: 22570, 4: 17891}
    entry = json.loads((DATA / "manifest.json").read_text())["census_quota_monthly"]
    assert entry["records"] == 213 and entry["months"] == "2025-01 to 2025-12"
    assert entry["files"] == ["data/census/" + census.QUOTA_MONTHLY_FILE]


def stored_months():
    months = {}
    for r in rows(MONTHLY):
        m = int(r["month"])
        cars, usd = months.get(m, (0, 0))
        months[m] = (cars + int(r["quantity1"]), usd + int(r["value_usd"]))
    return [(m, cars, usd) for m, (cars, usd) in sorted(months.items())]


def test_the_uks_2025_cars_filled_by_quarter_by_hand():
    """Quarter 1 has 46,747 cars against 25,000: January's 11,254 fit, February's first 13,746 (of 16,592), and
    February's other 2,846 and all March's 18,901 pay 25. Quarters 2 to 4 (24,515, 22,570 and 17,891) fit; quarter
    2 leaves 485 unused, carried to quarter 4. So 89,976 cars are within and 21,747 beyond, where the yearly share
    put 100,000 within. In dollars, February's beyond is 2,846 x $912,551,097 / 16,592 = $156,528,472.88 and March's
    $1,159,249,958, so $1,315,778,430.88 of the year's $7,211,473,115 are beyond and

        within share = 5,895,694,684.12 / 7,211,473,115 = 0.817544   (the yearly share: 100,000 / 111,723 = 0.895071)

    lower than the cars' share (89,976 / 111,723 = 0.805349) is: March's cars were dearer than the year's average."""
    filled = quota_fill.fill(stored_months())
    total = quota_fill.totals(filled)
    assert (total["vehicles"], total["within"], total["beyond"]) == (111723, 89976, 21747)
    feb = next(r for r in filled if r["month"] == 2)
    assert (feb["within"], feb["beyond"], round(feb["beyond_usd"], 2)) == (13746, 2846, 156528472.88)
    assert round(2846 * 912551097 / 16592, 2) == 156528472.88
    assert next(r for r in filled if r["month"] == 10)["room"] == 25485
    assert round(total["beyond_usd"], 2) == 1315778430.88 and round(total["within_usd"], 2) == 5895694684.12
    assert round(total["within_usd"] / total["value_usd"], 6) == 0.817544
    assert round(quota_fill.yearly_share(111723), 6) == 0.895071 and round(89976 / 111723, 6) == 0.805349


def year_months_stored(path=YEAR):
    months = {}
    for r in rows(path):
        m = int(r["month"])
        cars, usd = months.get(m, (0, 0))
        months[m] = (cars + int(r["quantity1"]), usd + int(r["value_usd"]))
    return [(m, cars, usd) for m, (cars, usd) in sorted(months.items())]


def test_the_stored_2026_months_run_to_october_and_add_up_to_their_6_digit_totals():
    """data/census/quota_monthly_hts10_2026.csv: 168 rows, January to October 2026 (Census had published no later
    month on 18 December 2026), all in number; 79,181 cars and $5,707,325,286. The 6-digit file has the quota's twelve
    codes for each of the ten months (120 rows) and the lines add up to it code by code and month by month. The
    quarters: 22,115, 23,411 and 23,962 cars, and October's 9,693."""
    stored = rows(YEAR)
    assert len(stored) == 168 and {r["unit1"] for r in stored} == {"NO"}
    assert sorted({int(r["month"]) for r in stored}) == list(range(1, 11))
    totals = rows(YEAR_HS6)
    assert len(totals) == 120 and sorted({int(r["month"]) for r in totals}) == list(range(1, 11))
    lines = {}
    for r in stored:
        key = (r["month"], r["hts10"][:6])
        lines[key] = lines.get(key, 0) + int(r["value_usd"])
    assert {(r["month"], r["hs6"]): int(r["value_usd"]) for r in totals} == {
        (r["month"], r["hs6"]): lines.get((r["month"], r["hs6"]), 0) for r in totals}
    assert sum(int(r["quantity1"]) for r in stored) == 79181
    assert sum(int(r["value_usd"]) for r in stored) == sum(int(r["value_usd"]) for r in totals) == 5707325286
    assert quarters(stored) == {1: 22115, 2: 23411, 3: 23962, 4: 9693}
    entry = json.loads((DATA / "manifest.json").read_text())["census_quota_year"]
    assert entry["records"] == 168 and entry["months"] == "2026-01 to 2026-10"
    assert entry["files"] == ["data/census/" + census.QUOTA_YEAR_FILE, "data/census/" + census.QUOTA_YEAR_HS6_FILE]


def published():
    return {int(r["month"]) for r in rows(YEAR_HS6)}


def test_2026_filled_by_quarter_by_hand_with_2025_standing_in_for_november_and_december():
    """Quarter 1 of 2026 has 22,115 cars against 25,000 (2,885 unused, carried to quarter 3, whose room is 27,885);
    quarter 2 has 23,411 (1,589 unused, carried to quarter 4: room 26,589). Quarter 3 has 23,962. Quarter 4 has
    October's 9,693 and, standing in for November and December, 2025's 4,880 and 10,061: 24,634. No quarter passes its
    room and the year's 94,122 stay under 100,000, so every car is within: the share within is 1, against 2025's
    0.817544 when 2025's own months filled the 2026 limits. Of the year's limit, 79,181 cars (79.18%) are used by the
    months Census has published, 94,122 (94.12%) with the two months standing in."""
    filled = quota_fill.fill_marked(quota_fill.year_months(year_months_stored(), published(), stored_months()))
    assert [r["basis"] for r in filled] == ["actual"] * 10 + ["stand-in"] * 2
    quarters_ = quota_fill.quarters(filled)
    assert [(q["vehicles"], q["room"], q["within"], q["beyond"]) for q in quarters_] == [
        (22115, 25000, 22115, 0), (23411, 25000, 23411, 0), (23962, 27885, 23962, 0), (24634, 26589, 24634, 0)]
    assert [q["basis"] for q in quarters_] == ["actual", "actual", "actual", "part actual"]
    assert 9693 + 4880 + 10061 == 24634 and 25000 + 25000 - 22115 == 27885 and 25000 + 25000 - 23411 == 26589
    assert [round(q["used"], 2) for q in quarters_] == [88.46, 93.64, 85.93, 92.65]
    total = quota_fill.totals(filled)
    assert (total["vehicles"], total["within"], total["beyond"]) == (94122, 94122, 0)
    assert total["within_usd"] == total["value_usd"] == 6895152709
    assert quota_fill.actual_through(2026, published()).isoformat() == "2026-10-31"


# -- The dbt mart ---------------------------------------------------------------------------------------------------

INPUTS = ("manifest.json", "programs.json", "hts/chapter99.json", "hts/lists.csv", "hts/quotas.csv",
          "census/quota_lines_hts10.csv", "census/quota_monthly_hts10.csv", "census/" + census.QUOTA_YEAR_FILE,
          "census/" + census.QUOTA_YEAR_HS6_FILE)


def build(data, selector=SELECTOR, tests=("quota_fill_within_the_limits",)):
    """dbt build of quota_fill_monthly and int_list_quotas with everything upstream and their tests (the limits and
    the months adding up to the year among them) on the files under `data`: (the mart's rows by month,
    int_list_quotas' one row)."""
    import duckdb

    import warehouse
    database = data.parent / "build.duckdb"
    warehouse.dbt("build", "--select", *selector.split(), *tests,
                  "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=data.parent / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.quota_fill_monthly order by month")
        names = [d[0] for d in cursor.description]
        months = {r["month"]: r for r in (dict(zip(names, row)) for row in cursor.fetchall())}
        cursor = connection.execute("select * from main.int_list_quotas")
        names = [d[0] for d in cursor.description]
        quota = dict(zip(names, cursor.fetchone()))
    return months, quota


def copy_inputs(data):
    for name in INPUTS:
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)


def write_year(data, months, published_months):
    """The 2026 files under `data`: one line of 8703.40.0030 per month of `months`, and the 6-digit totals of the
    twelve codes for each month of `published_months` (870340 the month's dollars, the others 0)."""
    with (data / "census" / census.QUOTA_YEAR_FILE).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
        writer.writeheader()
        for month, cars, usd in months:
            writer.writerow({"heading": "9903.94.31", "partner": "GBR", "year": 2026, "month": month,
                             "hts10": "8703400030", "unit1": "NO", "quantity1": cars, "value_usd": usd})
    usd_of = {m: usd for m, _, usd in months}
    codes = sorted({s[:6] for s in rows(DATA / "hts" / "quotas.csv")[0]["subheadings"].split()})
    with (data / "census" / census.QUOTA_YEAR_HS6_FILE).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_HS6_FIELDNAMES)
        writer.writeheader()
        for month in sorted(published_months):
            for code in codes:
                writer.writerow({"heading": "9903.94.31", "partner": "GBR", "year": 2026, "month": month, "hs6": code,
                                 "value_usd": usd_of.get(month, 0) if code == "870340" else 0})


def test_the_mart_fills_the_made_up_quarters_as_by_hand(tmp_path):
    """The made-up year as 2026's Census lines (one line a month, 8703.40.0030), every month published (October to
    December with no cars): the mart gives every month the cars and dollars within and beyond of the hand-worked
    table, all marked actual, and int_list_quotas the share 3,315,000,000 / 4,515,000,000 within, where the yearly
    share is 1."""
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    copy_inputs(data)
    write_year(data, MADE_UP, range(1, 13))
    months, quota = build(data, YEAR_SELECTOR)
    expected = by_month(quota_fill.fill(MADE_UP))
    assert {m: (r["within_vehicles"], r["beyond_vehicles"], r["within_usd"], r["beyond_usd"])
            for m, r in months.items() if m <= 9} == expected
    assert all(months[m]["vehicles"] == 0 for m in (10, 11, 12))
    assert {r["basis"] for r in months.values()} == {"actual"} and months[1]["actual_through"].isoformat() == "2026-12-31"
    assert (months[7]["room"], months[7]["carried_in"], months[3]["vehicles_before"]) == (25000, 0, 22000)
    assert (months[1]["quota_points"], months[1]["list_points"]) == (7.5, 25.0)
    assert (quota["within_vehicles"], quota["beyond_vehicles"], quota["yearly_share"]) == (70000, 20000, 1.0)
    assert quota["quota_fill"] == pytest.approx(3315000000 / 4515000000, abs=1e-12)
    assert (quota["census_year"], quota["months_actual"]) == (2026, 12)


def test_the_mart_splits_march_at_its_average_value_with_2025_standing_in(tmp_path):
    """The quarter of test_a_quarter_crossing_25000_mid_march_is_split_at_marchs_average_value in dbt: 2026 published
    through March, 2025's stored April to December standing in. March 6,000 within ($390,000,000) and 3,000 beyond
    ($195,000,000); int_list_quotas 0.966498 within, 3 months actual, figures to 31 March 2026."""
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    copy_inputs(data)
    write_year(data, CROSSING, {1, 2, 3})
    months, quota = build(data, YEAR_SELECTOR)
    march = months[3]
    assert (march["within_vehicles"], march["beyond_vehicles"]) == (6000, 3000)
    assert (march["within_usd"], march["beyond_usd"]) == (390000000.0, 195000000.0)
    assert [months[m]["basis"] for m in range(1, 13)] == ["actual"] * 3 + ["stand-in"] * 9
    assert [months[m]["source_year"] for m in (3, 4)] == [2026, 2025]
    assert months[10]["room"] == 25485 and march["actual_through"].isoformat() == "2026-03-31"
    assert (quota["within_vehicles"], quota["beyond_vehicles"]) == (89976, 3000)
    assert (quota["months_actual"], quota["actual_vehicles"]) == (3, 28000)
    assert round(quota["quota_fill"], 6) == 0.966498
    python = quota_fill.fill_marked(quota_fill.year_months(CROSSING, {1, 2, 3}, stored_months()))
    for r in python:
        row = months[r["month"]]
        assert (row["within_vehicles"], row["beyond_vehicles"], row["basis"]) == (r["within"], r["beyond"], r["basis"])
        assert row["within_usd"] == round(r["within_usd"], 2) and row["beyond_usd"] == round(r["beyond_usd"], 2)


def test_the_mart_fills_the_stored_months_as_python_does(tmp_path):
    """On the stored files the mart and tariffatlas/quota_fill.py agree month by month to the cent: 2026's ten months
    actual, November and December 2025's standing in, and int_list_quotas gives the country page 1.0 within (94,122
    cars, none beyond), with 79,181 cars of the ten actual months and the figures running to 31 October 2026."""
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    copy_inputs(data)
    months, quota = build(data, YEAR_SELECTOR + " quota_months_add_up_to_the_year")
    filled = quota_fill.fill_marked(quota_fill.year_months(year_months_stored(), published(), stored_months()))
    for r in filled:
        row = months[r["month"]]
        assert (row["within_vehicles"], row["beyond_vehicles"], row["room"]) == (r["within"], r["beyond"], r["room"])
        assert row["within_usd"] == round(r["within_usd"], 2) and row["beyond_usd"] == round(r["beyond_usd"], 2)
        assert row["basis"] == r["basis"] and row["actual_through"].isoformat() == "2026-10-31"
    assert (quota["vehicles"], quota["within_vehicles"], quota["beyond_vehicles"]) == (94122, 94122, 0)
    assert (quota["months_actual"], quota["actual_vehicles"]) == (10, 79181)
    assert quota["quota_fill"] == 1.0 and quota["yearly_share"] == 1.0


def test_a_month_missing_from_the_file_fails_the_build(tmp_path):
    """Drop March from the 2025 monthly file: its lines no longer add up to the December year to date, and the test
    quota_months_add_up_to_the_year stops the build."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    data = tmp_path / "data"
    copy_inputs(data)
    path = data / "census" / census.QUOTA_MONTHLY_FILE
    kept = [r for r in rows(path) if r["month"] != "3"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
        writer.writeheader()
        writer.writerows(kept)
    with pytest.raises(warehouse.WarehouseError, match="quota_months_add_up_to_the_year"):
        build(data)


def test_a_2026_line_dropped_or_off_by_a_dollar_fails_the_6_digit_test(tmp_path):
    """Drop one line of May 2026 from the 10-digit file, or add a dollar to one: the lines no longer add up to the
    6-digit totals of their month, and quota_year_lines_add_up_to_census_hs6 stops the build."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    for change in ("drop", "dollar"):
        data = tmp_path / change / "data"
        copy_inputs(data)
        path = data / "census" / census.QUOTA_YEAR_FILE
        stored = rows(path)
        at = next(n for n, r in enumerate(stored) if r["month"] == "5")
        if change == "drop":
            del stored[at]
        else:
            stored[at]["value_usd"] = str(int(stored[at]["value_usd"]) + 1)
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
            writer.writeheader()
            writer.writerows(stored)
        with pytest.raises(warehouse.WarehouseError, match="quota_year_lines_add_up_to_census_hs6"):
            build(data, YEAR_SELECTOR, ())
