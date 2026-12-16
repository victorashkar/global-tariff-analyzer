"""The UK's car quota filled month by month (issue 139).

Heading 9903.94.31 charges the United Kingdom's passenger vehicles 7.5 points instead of 9903.94.01's 25 within a
tariff-rate quota (US note 33(i)): at most 100,000 cars a calendar year from 2026 (65,205 in 2025), at most 25,000 in
a quarter, what the first quarter leaves unused carried to the third and the second's to the fourth. Census's
monthly files give the cars by month (data/census/quota_monthly/YYYY-MM.csv: each month its file's year to date
less the file before it), and the dbt mart quota_fill_monthly fills the quota in the order the months came
(data/history/quota_fill_monthly.csv), on two bases: 'as entered' (from June 30, 2025, the day the heading's words
start it) and 'standing' (the 2026 rule over every month of a year from January, which the country page uses).

Under the note as it applied no quarter has filled through October 2026, the latest month published: 2025's third
and fourth quarters brought 22,570 and 17,891 cars, 2026's first three 22,115, 23,411 and 23,962. The quarter that
fills is 2025's first under the standing rule (46,747 cars against 25,000), so the entry before and after a fill is
worked there, with the store's quota read on that basis.
"""
import csv
import datetime
import io
import shutil
import zipfile
from pathlib import Path

import openpyxl
import pptx
import pytest

from formula_evaluator import Evaluator
from tariffatlas.customs import batch, deck, quota, sharepoint, workbook
from tariffatlas.news import NewsDesk
from tariffatlas.sources.http import FetchError
from tariffatlas.paths import DATA
from tariffatlas.sources import census
from tariffatlas.store import Store
from tariffatlas.web import create_app

SAMPLES = Path(__file__).parent / "data" / "census" / "quota"
MONTHS = DATA / "census" / "quota_monthly"
FILL = DATA / "history" / "quota_fill_monthly.csv"
CAR = {"origin": "GBR", "hts": "8703.23.01.40", "price": "60000", "terms": "FOB", "transport": "ocean",
       "product_lists": "9903.94.01"}


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def month_totals(year):
    """{month: (cars, dollars)} of the stored monthly files of one year."""
    out = {}
    for path in sorted(MONTHS.glob("%d-*.csv" % year)):
        rows = read(path)
        out[int(path.stem[5:])] = (sum(int(r["vehicles"]) for r in rows), sum(int(r["value_usd"]) for r in rows))
    return out


def offline(url):
    raise FetchError("no network in tests")


def fill_rows(basis, year):
    return {int(r["month"]): r for r in read(FILL) if r["basis"] == basis and r["year"] == str(year)}


@pytest.fixture(scope="module")
def standing():
    """A store whose quota months are those of the standing basis: the 2026 rule over 2025's months."""
    made = Store()
    made.quota = quota.QuotaMonths.load(made.data, {h["htsno"]: h for h in made.headings}, basis="standing")
    return made


# The monthly files and the year ------------------------------------------------------------------------------------

def test_the_months_add_up_to_the_years_111723_cars_line_by_line():
    """Twelve files for 2025 whose cars and dollars add up, line by line, to the December file's year to date
    (data/census/quota_lines_hts10.csv): 11,254 + 16,592 + 18,901 + 10,816 + 5,577 + 8,122 + 8,750 + 8,399 + 5,421
    + 2,950 + 4,880 + 10,061 = 111,723. Every line is in vehicles (unit NO)."""
    months = month_totals(2025)
    assert sorted(months) == list(range(1, 13))
    assert [v for v, _ in months.values()] == [11254, 16592, 18901, 10816, 5577, 8122, 8750, 8399, 5421, 2950,
                                               4880, 10061]
    assert sum(v for v, _ in months.values()) == 111723
    year = {r["hts10"]: (int(r["quantity1"]), int(r["value_usd"])) for r in read(DATA / "census" / census.QUOTA_FILE)}
    by_line = {}
    for path in sorted(MONTHS.glob("2025-*.csv")):
        for r in read(path):
            assert r["unit1"] == "NO" and r["heading"] == "9903.94.31" and r["partner"] == "GBR"
            cars, usd = by_line.get(r["hts10"], (0, 0))
            by_line[r["hts10"]] = (cars + int(r["vehicles"]), usd + int(r["value_usd"]))
    assert by_line == {code: value for code, value in year.items() if value != (0, 0)}
    assert sum(usd for _, usd in months.values()) == sum(usd for _, usd in year.values()) == 7211473115
    assert len(sorted(MONTHS.glob("2026-*.csv"))) == 10            # January to October 2026


def test_a_month_is_its_files_year_to_date_less_the_file_before():
    """quota_month takes November's year to date from December's, line by line, and drops a line with nothing."""
    to_date = [{"partner": "GBR", "hts10": "8703230140", "unit1": "NO", "quantity1": 900, "value_usd": 27000},
               {"partner": "GBR", "hts10": "8703240140", "unit1": "NO", "quantity1": 5, "value_usd": 400000}]
    before = [{"partner": "GBR", "hts10": "8703230140", "unit1": "NO", "quantity1": 850, "value_usd": 25500},
              {"partner": "GBR", "hts10": "8703240140", "unit1": "NO", "quantity1": 5, "value_usd": 400000}]
    assert census.quota_month("9903.94.31", 2025, 12, to_date, before) == [
        {"heading": "9903.94.31", "partner": "GBR", "year": 2025, "month": 12, "hts10": "8703230140", "unit1": "NO",
         "vehicles": 50, "value_usd": 1500}]
    assert census.quota_month("9903.94.31", 2026, 1, to_date)[1]["vehicles"] == 5     # January: the file alone


def test_december_is_read_from_the_census_files(tmp_path, monkeypatch):
    """tests/data/census/quota/ holds every UK line of the quota's subheadings in IMP_DETL.TXT of November and of
    December 2025, with their CONCORD.TXT and COUNTRY.TXT lines. With January to November stored, the refresh reads
    December as December's year to date less November's and writes the stored file, line for line."""
    import refresh                                  # scripts/refresh.py
    cache, data = tmp_path / "cache", tmp_path / "data"
    cache.mkdir()
    (data / "hts").mkdir(parents=True)
    shutil.copy(DATA / "hts" / "quotas.csv", data / "hts" / "quotas.csv")
    folder = data / "census" / census.QUOTA_MONTHLY_FOLDER
    folder.mkdir(parents=True)
    for month in range(1, 12):
        shutil.copy(MONTHS / ("2025-%02d.csv" % month), folder)
    for month, sample in ((11, "imp_detl_2511_quota_sample.txt"), (12, "imp_detl_2512_quota_sample.txt")):
        with zipfile.ZipFile(cache / ("IMDB25%02d.ZIP" % month), "w") as handle:
            handle.writestr("IMP_DETL.txt", (SAMPLES / sample).read_bytes())
            handle.writestr("CONCORD.txt", (SAMPLES / "concord_quota_sample.txt").read_bytes())
            handle.writestr("COUNTRY.txt", (SAMPLES / "country_sample.txt").read_bytes())
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    monkeypatch.setattr(refresh, "census_countries", lambda archive: {"4120": "GBR"})
    files = refresh.refresh_census_quota_monthly(cache=cache, data=data, last=(2025, 12))
    assert len(files) == 12 and recorded["census_quota_monthly"]["months"] == "2025-01 to 2025-12"
    assert (folder / "2025-12.csv").read_text() == (MONTHS / "2025-12.csv").read_text()


# One quarter filled by hand -----------------------------------------------------------------------------------------

def test_2025s_first_quarter_filled_by_hand_under_the_standing_rule():
    """The stored files give January 11,254 cars ($766,176,251), February 16,592 ($912,551,097) and March 18,901.
    The quarter's room is 25,000:

        January     11,254 within                                   room left 25,000 - 11,254 = 13,746
        February    13,746 within, 16,592 - 13,746 = 2,846 beyond   room left 0
                    the room ran out after 13,746 / 16,592 of February's 28 days: 1 + floor(23.197) = February 24
        March       0 within, 18,901 beyond

    25,000 cars within, 21,747 beyond. February's dollars within: 912,551,097 x 13,746 / 16,592 = $756,022,624.12.
    Nothing is left to carry into the third quarter."""
    months = month_totals(2025)
    assert [months[m][0] for m in (1, 2, 3)] == [11254, 16592, 18901]
    rows = fill_rows("standing", 2025)
    jan, feb, mar = rows[1], rows[2], rows[3]
    assert (jan["within_quota"], jan["beyond_quota"], jan["room_after"], jan["fill_date"]) == ("11254", "0", "13746", "")
    assert (feb["room_before"], feb["within_quota"], feb["beyond_quota"], feb["room_after"]) == (
        "13746", "13746", "2846", "0")
    assert 1 + int(28 * 13746 / 16592) == 24 and feb["fill_date"] == "2025-02-24"
    assert (mar["within_quota"], mar["beyond_quota"], mar["fill_date"]) == ("0", "18901", "")
    assert float(feb["within_quota_usd"]) == round(912551097 * 13746 / 16592, 2) == 756022624.12
    assert rows[7]["carried_in"] == "0"
    # The second quarter's 24,515 cars all fit and leave 485, carried into the fourth: 25,485 of room.
    assert sum(int(rows[m]["within_quota"]) for m in (4, 5, 6)) == 24515 and rows[10]["quarter_room"] == "25485"


def test_2026s_third_quarter_takes_what_the_first_left_unused():
    """As entered: 2026's first quarter brought 5,558 + 5,441 + 11,116 = 22,115 cars, leaving 2,885 of its 25,000,
    which note 33(i) carries into the third: 27,885 of room for July to September, which brought 10,527 + 7,571 +
    5,864 = 23,962 cars, all within, with 3,923 left. The second quarter (23,411 cars) carries 1,589 into the fourth."""
    rows = fill_rows("as entered", 2026)
    assert sum(int(rows[m]["vehicles"]) for m in (1, 2, 3)) == 22115
    assert (rows[7]["carried_in"], rows[7]["quarter_room"]) == ("2885", "27885")
    assert sum(int(rows[m]["within_quota"]) for m in (7, 8, 9)) == 23962 and rows[9]["room_after"] == "3923"
    assert (rows[10]["carried_in"], rows[10]["room_after"]) == ("1589", "16896")
    assert not any(r["fill_date"] for r in read(FILL) if r["basis"] == "as entered")


def test_2025s_cars_before_the_heading_took_effect_are_outside_it():
    """As entered, January to June 2025 come before June 30, 2025 (June's cars cannot be told apart by day): their
    111,723 - 40,461 = 71,262 cars are before the quota; July to December's 40,461 all fit (65,205 for the year)."""
    rows = fill_rows("as entered", 2025)
    assert sum(int(rows[m]["before_quota"]) for m in range(1, 7)) == 71262
    assert sum(int(rows[m]["within_quota"]) for m in range(7, 13)) == 40461
    assert {rows[m]["year_limit"] for m in rows} == {"65205"}


def test_the_country_page_charges_each_months_cars_at_its_own_rate():
    """The standing basis over 2025: January and April to December all within, February's 13,746 of 16,592, March
    none. Dollars within: 7,211,473,115 - 912,551,097 - 1,159,249,958 + 756,022,624.12 = $5,895,694,684.12, a share
    of 0.817544 of the year's dollars, where the yearly share 100,000 / 111,723 was 0.895071."""
    months = month_totals(2025)
    within = sum(usd for m, (_, usd) in months.items() if m not in (2, 3)) + 912551097 * 13746 / 16592
    assert round(within, 2) == 5895694684.12
    assert round(within / 7211473115, 6) == 0.817544 and round(100000 / 111723, 6) == 0.895071


# The entry date ----------------------------------------------------------------------------------------------------

def test_an_entry_date_finds_its_quarter_as_entered(store):
    q = store.quota
    assert q.latest("9903.94.31") == (2026, 10)
    before = q.status("9903.94.31", datetime.date(2025, 5, 10))
    assert (before.state, before.points, before.heading_charged) == ("before", 25.0, "9903.94.01")
    within = q.status("9903.94.31", datetime.date(2026, 8, 14))
    assert (within.state, within.points, within.room_at_month, within.quarter_room) == ("within", 7.5, 17358, 27885)
    assert "17,358 of its 27,885 cars (2,885 carried in) were left when August 2026 began" in within.sentence()
    later = q.status("9903.94.31", datetime.date(2026, 11, 20))
    assert (later.state, later.points, later.room_latest) == ("not known", 7.5, 16896)
    assert "its latest is October 2026" in later.sentence()


def test_before_and_after_the_quarters_fill(standing):
    q = standing.quota
    for day, state, points in (("2025-02-10", "within", 7.5), ("2025-02-23", "within", 7.5),
                               ("2025-02-24", "beyond", 25.0), ("2025-03-10", "beyond", 25.0),
                               ("2025-04-01", "within", 7.5)):
        found = q.status("9903.94.31", datetime.date.fromisoformat(day))
        assert (found.state, found.points) == (state, points), day
    assert "ran out on about 2025-02-24 (during February 2025" in q.status(
        "9903.94.31", datetime.date(2025, 3, 10)).sentence()


def worksheet_chapter_99(store, entered, **more):
    result = batch.assess_text(store, dict(CAR, entered=entered, **more))
    return result, {s.label.split(",")[0]: s.amount for s in result.steps if s.part == "chapter 99"}


def test_the_shipment_charges_7_5_or_25_by_the_entry_date(store, standing):
    """$60,000 of UK cars: 7.5% is $4,500.00 under 9903.94.31, 25% is $15,000.00 under 9903.94.01."""
    result, lines = worksheet_chapter_99(store, "2026-08-14")
    assert lines["9903.94.31"] == 4500.0 and "9903.94.01" not in lines and result.quota.state == "within"
    _, lines = worksheet_chapter_99(store, "2025-05-10")
    assert lines["9903.94.01"] == 15000.0 and "9903.94.31" not in lines
    _, lines = worksheet_chapter_99(standing, "2025-02-10")
    assert lines["9903.94.31"] == 4500.0
    _, lines = worksheet_chapter_99(standing, "2025-03-10")
    assert lines["9903.94.01"] == 15000.0
    # Without a date, the heading chosen is charged as chosen; another origin has no quota.
    plain = batch.assess_text(store, CAR)
    assert plain.quota is None and any(s.label.startswith("9903.94.01") and s.amount == 15000.0 for s in plain.steps)
    assert batch.assess_text(store, dict(CAR, origin="DEU", entered="2026-08-14")).quota is None


def test_the_shipment_page_says_whether_the_quarters_room_was_left(browser, standing):
    page = browser.text("/shipment?" + "&".join("%s=%s" % kv for kv in CAR.items()) + "&entered=2026-08-14")
    status = page[page.index('id="quota-status"'):]
    assert "within the room of 2026 Q3 (July to September)" in status[:400]
    assert "$4,500.00" in page and 'id="quota-months"' in page
    app = create_app(store=standing, news=NewsDesk(fetch=offline), environ={})
    app.testing = True
    after = app.test_client().get("/shipment?" + "&".join("%s=%s" % kv for kv in CAR.items()) + "&entered=2025-03-10")
    text = after.get_data(as_text=True)
    status = text[text.index('id="quota-status"'):]
    assert "after the room of 2025 Q1 (January to March) ran out on about 2025-02-24 (during February 2025" in status
    assert "$15,000.00" in text and "<td>2025-02-24</td>" in text
    assert "Entry date must be a date" in browser.text("/shipment?origin=GBR&price=1&rate=0&entered=next+week")


def test_the_workbook_picks_the_rate_from_the_entry_date(standing):
    """The Quota sheet: change the entry date and the heading's points and the chapter 99 line follow it."""
    result = batch.assess_text(standing, dict(CAR, entered="2025-02-10"))
    book = openpyxl.load_workbook(io.BytesIO(workbook.shipment_workbook(standing, result)))
    assert "Quota" in book.sheetnames
    sheet = Evaluator(book)
    line = "Heading_9903_94_31"
    assert sheet.name("Quota_rate") == 7.5 and sheet.name(line) == 7.5
    sheet.set_name("Entry_date", datetime.datetime(2025, 3, 10))
    assert sheet.name("Quota_fill_date") == datetime.datetime(2025, 2, 24) and sheet.name("Quota_rate") == 25
    sheet.set_name("Entry_date", datetime.datetime(2025, 2, 23))
    assert sheet.name("Quota_rate") == 7.5
    sheet.set_name("Entry_date", datetime.datetime(2025, 2, 24))
    assert sheet.name("Quota_rate") == 25
    as_entered = batch.assess_text(Store(), dict(CAR, entered="2026-08-14"))
    book = openpyxl.load_workbook(io.BytesIO(workbook.shipment_workbook(Store(), as_entered)))
    sheet = Evaluator(book)
    assert sheet.name("Quota_rate") == 7.5 and sheet.name("Quota_from") == datetime.datetime(2025, 6, 30)
    sheet.set_name("Entry_date", datetime.datetime(2025, 5, 10))         # before the heading took effect
    assert sheet.name("Quota_rate") == 25
    sheet.set_name("Entry_date", datetime.datetime(2027, 2, 1))          # a quarter Census has not published
    assert sheet.name("Quota_found") == 0 and sheet.name("Quota_rate") == 7.5


def test_the_brief_shows_the_quotas_fill(standing):
    result = batch.assess_text(standing, dict(CAR, entered="2025-03-10"))
    slides = pptx.Presentation(io.BytesIO(deck.shipment_deck(standing, result))).slides
    slide = next(s for s in slides if s.shapes.title.text.startswith("Quota of 9903.94.31"))
    assert slide.shapes.title.text == "Quota of 9903.94.31 on 2025-03-10: 25 points"
    chart = next(shape.chart for shape in slide.shapes if shape.has_chart)
    series = {s.name: list(s.values) for s in chart.plots[0].series}
    assert list(chart.plots[0].categories)[:3] == ["2025-01", "2025-02", "2025-03"]
    assert series["Within the quota"][:3] == [11254, 13746, 0]
    assert series["Beyond it: the quarter's room had run out"][:3] == [0, 2846, 18901]
    assert sum(series["Within the quota"]) == 25000 + 24515 + 22570 + 17891
    text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert "points on the entry date 25 (heading 9903.94.01)" in text
    within = batch.assess_text(standing, dict(CAR, entered="2025-02-10"))
    slides = pptx.Presentation(io.BytesIO(deck.shipment_deck(standing, within))).slides
    assert any(s.shapes.title.text == "Quota of 9903.94.31 on 2025-02-10: 7.5 points" for s in slides)
