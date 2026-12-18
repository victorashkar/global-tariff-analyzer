"""The UK's car quota (note 33(i), heading 9903.94.31) filled month by month in order of entry: three made-up
quarters worked by hand in Python and in the dbt mart quota_fill_monthly, the Census reader of the monthly lines on
real sample lines (appending only the months not stored), the stored 2025 months filled, and 2026, the quota's own
year, filled from Census's months with the months not yet published projected from 2025's, with the share the
country page charges at 7.5 points."""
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
# The Airflow task census_quota_monthly builds the same selection.
SELECTOR = "+quota_fill_monthly +int_list_quotas quota_months_add_up_to_the_year"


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
    found = refresh.refresh_census_quota_monthly(cache=cache, data=data, last=(2025, 2))
    stored = [r for r in rows(MONTHLY)
              if r["year"] == "2025" and r["month"] in ("1", "2") and r["hts10"] in ("8703400030", "8703400080")]
    assert rows(data / "census" / census.QUOTA_MONTHLY_FILE) == stored
    assert [(r["month"], r["hts10"], r["quantity1"], r["value_usd"]) for r in found] == [
        (1, "8703400030", 2715, 221547017), (1, "8703400080", 1652, 197759056),
        (2, "8703400030", 2522, 190278991), (2, "8703400080", 2159, 251227166)]
    assert recorded["census_quota_monthly"]["months"] == "2025-01 to 2025-02"
    assert recorded["census_quota_monthly"]["monthly_files"] == [census.monthly_url(2025, 1),
                                                                 census.monthly_url(2025, 2)]


def test_a_refresh_appends_the_new_months_and_leaves_the_stored_ones_as_they_are(tmp_path, monkeypatch):
    """With January 2025 already stored (here one made-up line, so that a re-read would show), a refresh up to
    February reads February alone, from its file's year to date less January's, and appends it after the stored
    row; a second refresh up to February reads nothing and writes the same file back."""
    import refresh                                  # scripts/refresh.py
    cache, data = tmp_path / "cache", tmp_path / "data"
    cache.mkdir()
    (data / "hts").mkdir(parents=True)
    (data / "census").mkdir()
    shutil.copy(DATA / "hts" / "quotas.csv", data / "hts" / "quotas.csv")
    for month in (1, 2):
        monthly_zip(cache, month)
    kept = {"heading": "9903.94.31", "partner": "GBR", "year": "2025", "month": "1", "hts10": "8703400030",
            "unit1": "NO", "quantity1": "1", "value_usd": "1"}
    path = data / "census" / census.QUOTA_MONTHLY_FILE
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
        writer.writeheader()
        writer.writerow(kept)
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    found = refresh.refresh_census_quota_monthly(cache=cache, data=data, last=(2025, 2))
    assert [(r["month"], r["hts10"], r["quantity1"]) for r in found] == [(2, "8703400030", 2522),
                                                                         (2, "8703400080", 2159)]
    assert rows(path)[0] == kept and len(rows(path)) == 3
    assert recorded["census_quota_monthly"]["months"] == "2025-01 to 2025-02"
    assert recorded["census_quota_monthly"]["records"] == 3
    assert refresh.refresh_census_quota_monthly(cache=cache, data=data, last=(2025, 2)) == []
    assert len(rows(path)) == 3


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

def quarters(stored, year=2025):
    out = {}
    for r in stored:
        if int(r["year"]) != year:
            continue
        q = quota_fill.quarter(int(r["month"]))
        out[q] = out.get(q, 0) + int(r["quantity1"])
    return out


def test_the_stored_months_add_up_to_the_december_year_line_by_line():
    """data/census/quota_monthly_hts10.csv: 381 rows, all in number (unit NO): 213 of every month of 2025 and 168 of
    January to October 2026, the latest month Census had published on 17 December 2026. Line by line 2025's add up
    to the December file's year to date (quota_lines_hts10.csv: 32 lines, 111,723 cars, $7,211,473,115); its
    quarters hold 46,747, 24,515, 22,570 and 17,891 cars. 2026's quarters so far hold 22,115, 23,411, 23,962 and
    October's 9,693."""
    every = rows(MONTHLY)
    assert len(every) == 381 and {r["unit1"] for r in every} == {"NO"}
    assert sorted({(int(r["year"]), int(r["month"])) for r in every if r["year"] == "2026"}) == [
        (2026, m) for m in range(1, 11)]
    assert quarters(every, 2026) == {1: 22115, 2: 23411, 3: 23962, 4: 9693}
    stored = [r for r in every if r["year"] == "2025"]
    assert len(stored) == 213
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
    assert entry["records"] == 381 and entry["months"] == "2025-01 to 2026-10" and entry["years"] == [2025, 2026]
    assert entry["files"] == ["data/census/" + census.QUOTA_MONTHLY_FILE]


def by_year():
    """{year: {month: (cars, dollars)}} of the stored months."""
    out = {}
    for r in rows(MONTHLY):
        months = out.setdefault(int(r["year"]), {})
        cars, usd = months.get(int(r["month"]), (0, 0))
        months[int(r["month"])] = (cars + int(r["quantity1"]), usd + int(r["value_usd"]))
    return out


def stored_months(year=2025):
    return [(m, cars, usd) for m, (cars, usd) in sorted(by_year()[year].items())]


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


def test_2026s_first_quarter_and_year_by_hand_from_the_stored_months():
    """2026 is the quota's own year. Its first quarter, from the stored months:

        month  cars    dollars          room 25,000
        Jan     5,558    387,928,483    all within
        Feb     5,441    414,667,495    all within
        Mar    11,116    839,069,931    all within
        Q1     22,115  1,641,665,909    25,000 - 22,115 = 2,885 unused, carried to the third quarter

    so July to September may take 25,000 + 2,885 = 27,885 and takes its 23,962. The second quarter's 23,411 leave
    1,589 for the fourth: room 26,589. October's 9,693 are Census's; November and December are not published yet and
    are projected from 2025's (4,880 and 10,061 cars), so the fourth quarter holds 24,634 and the year 94,122, under
    100,000: every car is within, share 1, where 2025's months standing in gave 0.817544. Carry-over is what would
    decide the last cars: after October the fourth quarter has 26,589 - 9,693 = 16,896 places left, 15,307 without
    the second quarter's 1,589, and the year 100,000 - 79,181 = 20,819."""
    months = quota_fill.year_months(by_year(), 2026)
    assert [m[:3] for m in months[:3]] == [(1, 5558, 387928483), (2, 5441, 414667495), (3, 11116, 839069931)]
    assert [m[3] for m in months] == ["Census"] * 10 + ["projected from 2025-11", "projected from 2025-12"]
    assert months[10][1:3] == (4880, 424563629) and months[11][1:3] == (10061, 763263794)
    filled = quota_fill.fill(months)
    first = [r for r in filled if r["quarter"] == 1]
    assert sum(r["vehicles"] for r in first) == 22115 and sum(r["value_usd"] for r in first) == 1641665909
    assert all(r["beyond"] == 0 for r in first) and first[0]["room"] - first[0]["quarter_within"] == 2885
    rooms = {r["quarter"]: (r["room"], r["quarter_within"]) for r in filled}
    assert rooms == {1: (25000, 22115), 2: (25000, 23411), 3: (27885, 23962), 4: (26589, 24634)}
    total = quota_fill.totals(filled)
    assert (total["vehicles"], total["within"], total["beyond"]) == (94122, 94122, 0)
    assert total["within_usd"] / total["value_usd"] == 1.0 and total["value_usd"] == 6895152709
    real = sum(r["vehicles"] for r in filled if r["basis"] == "Census")
    assert real == 79181 and 26589 - 9693 == 16896 and 25000 - 9693 == 15307 and 100000 - real == 20819
    # 2025 is complete, so nothing of it is projected.
    assert {m[3] for m in quota_fill.year_months(by_year(), 2025)} == {"Census"}


# -- The dbt mart ---------------------------------------------------------------------------------------------------

INPUTS = ("manifest.json", "programs.json", "hts/chapter99.json", "hts/lists.csv", "hts/quotas.csv",
          "census/quota_lines_hts10.csv", "census/quota_monthly_hts10.csv")


def build(data):
    """dbt build of quota_fill_monthly and int_list_quotas with everything upstream and their tests (the limits and
    the months adding up to the year among them) on the files under `data`: (the mart's rows by month,
    int_list_quotas' one row). The months are keyed by (year, month)."""
    import duckdb

    import warehouse
    database = data.parent / "build.duckdb"
    warehouse.dbt("build", "--select", *SELECTOR.split(), "quota_fill_within_the_limits",
                  "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=data.parent / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.quota_fill_monthly order by year, month")
        names = [d[0] for d in cursor.description]
        months = {(r["year"], r["month"]): r for r in (dict(zip(names, row)) for row in cursor.fetchall())}
        cursor = connection.execute("select * from main.int_list_quotas")
        names = [d[0] for d in cursor.description]
        quota = dict(zip(names, cursor.fetchone()))
    return months, quota


def copy_inputs(data):
    for name in INPUTS:
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)


def test_the_mart_fills_the_made_up_quarters_as_by_hand(tmp_path):
    """The made-up year as Census lines (one line a month, 8703.40.0030), with a December file of the same year:
    the mart gives every month the cars and dollars within and beyond of the hand-worked table, and int_list_quotas
    the share 3,315,000,000 / 4,515,000,000 within, where the yearly share is 1."""
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    copy_inputs(data)
    with (data / "census" / census.QUOTA_MONTHLY_FILE).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
        writer.writeheader()
        for month, cars, usd in MADE_UP:
            writer.writerow({"heading": "9903.94.31", "partner": "GBR", "year": 2025, "month": month,
                             "hts10": "8703400030", "unit1": "NO", "quantity1": cars, "value_usd": usd})
    with (data / "census" / census.QUOTA_FILE).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_FIELDNAMES)
        writer.writeheader()
        writer.writerow({"heading": "9903.94.31", "partner": "GBR", "year": 2025, "hts10": "8703400030",
                         "unit1": "NO", "quantity1": 90000, "unit2": "", "quantity2": 0, "value_usd": 4515000000})
    months, quota = build(data)
    expected = by_month(quota_fill.fill(MADE_UP))
    assert {m: (r["within_vehicles"], r["beyond_vehicles"], r["within_usd"], r["beyond_usd"])
            for (_, m), r in months.items()} == expected
    months = {m: r for (_, m), r in months.items()}
    assert (months[7]["room"], months[7]["carried_in"], months[3]["vehicles_before"]) == (25000, 0, 22000)
    assert (months[1]["quota_points"], months[1]["list_points"]) == (7.5, 25.0)
    # The year before (2024) has no months, so nothing is projected after September.
    assert {r["basis"] for r in months.values()} == {"Census"} and quota["projected_months"] == 0
    assert (quota["within_vehicles"], quota["beyond_vehicles"], quota["yearly_share"]) == (70000, 20000, 1.0)
    assert quota["quota_fill"] == pytest.approx(3315000000 / 4515000000, abs=1e-12)


def test_the_mart_fills_the_stored_months_as_python_does(tmp_path):
    """On the stored files the mart and tariffatlas/quota_fill.py agree month by month to the cent in both years,
    2026's November and December projected from 2025's with their basis, and int_list_quotas gives the country page
    2026's share, 1 (every car within), with 2025's 0.817544 kept beside it as the stand-in it replaces."""
    pytest.importorskip("dbt.cli.main")
    data = tmp_path / "data"
    copy_inputs(data)
    months, quota = build(data)
    for year in (2025, 2026):
        for r in quota_fill.fill(quota_fill.year_months(by_year(), year)):
            row = months[year, r["month"]]
            assert (row["within_vehicles"], row["beyond_vehicles"], row["room"]) == (r["within"], r["beyond"],
                                                                                    r["room"])
            assert row["within_usd"] == round(r["within_usd"], 2) and row["beyond_usd"] == round(r["beyond_usd"], 2)
            assert row["basis"] == r["basis"] and row["projected"] == (r["basis"] != "Census")
    assert (months[2026, 11]["basis_year"], months[2026, 11]["basis_month"]) == (2025, 11)
    assert (quota["census_year"], quota["real_months"], quota["projected_months"]) == (2026, 10, 2)
    assert quota["months_basis"] == ("2026-01 to 2026-10 from Census; 2026-11 to 2026-12 projected from the same "
                                     "months of 2025")
    assert (quota["vehicles"], quota["within_vehicles"], quota["beyond_vehicles"]) == (94122, 94122, 0)
    assert quota["quota_fill"] == 1.0 and quota["yearly_share"] == 1.0
    assert quota["stand_in_year"] == 2025 and round(quota["stand_in_fill"], 6) == 0.817544


def test_a_month_missing_from_the_file_fails_the_build(tmp_path):
    """Drop March 2025 from the monthly file: its lines no longer add up to the December year to date, and the test
    quota_months_add_up_to_the_year stops the build."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    data = tmp_path / "data"
    copy_inputs(data)
    path = data / "census" / census.QUOTA_MONTHLY_FILE
    kept = [r for r in rows(path) if (r["year"], r["month"]) != ("2025", "3")]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, census.QUOTA_MONTHLY_FIELDNAMES)
        writer.writeheader()
        writer.writerows(kept)
    with pytest.raises(warehouse.WarehouseError, match="quota_months_add_up_to_the_year"):
        build(data)
