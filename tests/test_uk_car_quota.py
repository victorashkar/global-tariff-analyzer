"""The UK's car quota (US note 33(i), heading 9903.94.31) on one shipment and on a file, by date of entry: a batch of
four entries in one quarter around the 25,000 line worked by hand, the Excel workbook's formulas worked out by
tests/formula_evaluator.py against the page, the PowerPoint slide's text, the fill estimated from Census's months,
and the SharePoint columns and review flag against the fake Graph of test_sharepoint.py."""
import datetime
import io

import openpyxl
import pptx
import pytest

from formula_evaluator import Evaluator
from tariffatlas.customs import batch, deck, quota, sharepoint, workbook
from test_sharepoint import FakeGraph, library

CAR = "8703.23.01.40"        # spark-ignition cars of 1,500 to 3,000 cc; 2.5%, one of note 33(i)'s subheadings
# Four entries of the same quarter, in the file out of date order. CBP's fill typed on each: 24,100 used of the first
# quarter of 2026 before the file's cars.
FOUR = """reference,origin,price,terms,hts,quantity,transport,product_lists,entry_date,quota_quarter_used,quota_year_used
UK-3,GBR,21000000,FOB,%(car)s,500,ocean,9903.94.31,2026-02-17,24100,24100
UK-1,GBR,13500000,FOB,%(car)s,300,ocean,9903.94.31,2026-02-03,24100,24100
UK-4,GBR,12500000,FOB,%(car)s,250,ocean,9903.94.31,2026-03-02,24100,24100
UK-2,GBR,16000000,FOB,%(car)s,400,ocean,9903.94.31,2026-02-10,24100,24100
""" % {"car": CAR}


def four(store):
    assessed, rejected = batch.assess_file(store, FOUR)
    assert not rejected
    return {a.reference: a for a in assessed}, assessed


def chapter_99(result):
    return {s.layer.heading["htsno"]: s.amount for s in result.steps if s.part == "chapter 99"}


def test_four_entries_around_the_line_fill_the_quarter_in_date_order_by_hand(store):
    """In date order, with 24,100 used before the file and room for 900 more:

        entry  date        cars  used before          room left  within  beyond
        UK-1   2026-02-03   300  24,100               900        300     0
        UK-2   2026-02-10   400  24,100 + 300 = 24,400 600        400     0
        UK-3   2026-02-17   500  24,400 + 400 = 24,800 200        200     300   the split entry
        UK-4   2026-03-02   250  24,800 + 200 = 25,000   0          0     250

    UK-3's $21,000,000 is split at its own $42,000 a car: 9903.94.31 = 21,000,000 x 7.5% x 200/500 = 630,000.00 and
    9903.94.01 = 21,000,000 x 25% x 300/500 = 3,150,000.00. With the 2.5% ordinary duty (525,000.00), the processing
    fee at its fiscal 2027 cap (670.86) and the harbor fee (0.125%: 26,250.00), UK-3 owes 4,331,920.86.

        UK-1  13,500,000: 337,500 + 1,012,500 (7.5%)             + 670.86 + 16,875 = 1,367,545.86
        UK-2  16,000,000: 400,000 + 1,200,000 (7.5%)             + 670.86 + 20,000 = 1,620,670.86
        UK-3  21,000,000: 525,000 +   630,000 + 3,150,000        + 670.86 + 26,250 = 4,331,920.86
        UK-4  12,500,000: 312,500 +             3,125,000 (25%)  + 670.86 + 15,625 = 3,453,795.86
        file                                         chapter 99 9,117,500.00, owed 10,773,933.44"""
    by, assessed = four(store)
    splits = {ref: (a.result.quota.fill.quarter_total, a.result.quota.room, a.result.quota.within,
                    a.result.quota.beyond) for ref, a in by.items()}
    assert splits == {"UK-1": (24100, 900, 300, 0), "UK-2": (24400, 600, 400, 0), "UK-3": (24800, 200, 200, 300),
                      "UK-4": (25000, 0, 0, 250)}
    assert chapter_99(by["UK-3"].result) == {"9903.94.31": 630000.0, "9903.94.01": 3150000.0, "9903.05.81": 0.0}
    assert chapter_99(by["UK-1"].result)["9903.94.31"] == 1012500.0
    assert chapter_99(by["UK-4"].result)["9903.94.01"] == 3125000.0
    assert {ref: round(a.result.owed, 2) for ref, a in by.items()} == {
        "UK-1": 1367545.86, "UK-2": 1620670.86, "UK-3": 4331920.86, "UK-4": 3453795.86}
    assert round(sum(a.result.part("chapter 99") for a in assessed), 2) == 9117500.00
    assert round(sum(a.result.owed for a in assessed), 2) == 10773933.44
    assert [a.reference for a in assessed] == ["UK-3", "UK-1", "UK-4", "UK-2"]      # the file's own order is kept
    rule = next(s.rule for s in by["UK-3"].result.steps if s.label.startswith("9903.94.01"))
    assert rule.startswith("beyond note 33(i)'s quota: 300 of the 500 vehicles pay the list's 25 points, 25 x 300 / "
                           "500 = 15 points of the value; entered 2026-02-17, 2026 Q1; room left MIN(25,000 + 0 - "
                           "24,800, 100,000 - 24,800) = 200; fill typed as CBP reports it")


def test_a_shipment_alone_does_not_count_the_files_cars(store):
    """UK-3 entered alone: 24,100 used, room 900, all 500 within at 7.5: 21,000,000 x 7.5% = 1,575,000.00."""
    result = batch.assess_text(store, {"origin": "GBR", "price": "21000000", "hts": CAR, "quantity": "500",
                                       "product_lists": "9903.94.31", "entry_date": "2026-02-17",
                                       "quota_quarter_used": "24100", "quota_year_used": "24100"})
    assert (result.quota.within, result.quota.beyond) == (500, 0)
    assert chapter_99(result)["9903.94.31"] == 1575000.0 and chapter_99(result)["9903.94.01"] == 0.0


def batch_book(store):
    _, assessed = four(store)
    return assessed, openpyxl.load_workbook(io.BytesIO(workbook.batch_workbook(store, assessed, [])))


def test_the_batch_workbooks_quota_sheet_is_live_and_agrees_with_the_page(store, browser):
    """The Quota sheet fills the quarter row by row in date order with formulas; its within and beyond, the chapter 99
    lines that use them and the file's total agree with the app, and the page prints the same total. Typing CBP's fill
    as 24,000 for 24,100 on every row moves the line by 100: UK-3 then takes 300 within and 200 beyond, and its
    9903.94.31 line 21,000,000 x 7.5% x 300 / 500 = 945,000.00."""
    assessed, book = batch_book(store)
    assert book.sheetnames == ["Fees", "Shipments", "Quota", "Chapter 99", "Not read", "Sources"]
    sheet = book["Quota"]
    c = workbook.QUOTA_COLUMNS
    first = workbook.QUOTA_FIRST
    assert [sheet["%s%d" % (c["reference"], r)].value for r in range(first, first + 4)] == ["UK-1", "UK-2", "UK-3",
                                                                                         "UK-4"]
    assert sheet["%s%d" % (c["room"], first + 2)].value == (
        "=MAX(0,MIN(Quota_quarter_limit+I9-M9,Quota_annual_limit-N9))")
    assert sheet["%s%d" % (c["within"], first + 2)].value == "=MIN(F9,O9)"
    assert sheet["%s%d" % (c["file quarter"], first + 2)].value == "=IF(AND(D9=D8,E9=E8),K8+P8,0)"
    values = Evaluator(book)
    got = [(values.value("Quota", "%s%d" % (c["quarter used"], r)), values.value("Quota", "%s%d" % (c["within"], r)),
            values.value("Quota", "%s%d" % (c["beyond"], r))) for r in range(first, first + 4)]
    assert got == [(24100, 300, 0), (24400, 400, 0), (24800, 200, 300), (25000, 0, 250)]
    layers = {(row[0].value, row[2].value): row[8].value for row in book["Chapter 99"].iter_rows(min_row=2)}
    assert "Quota!R9" in layers[(2, "9903.94.31")] and "Quota!S9" in layers[(2, "9903.94.01")]
    amounts = {key: values.value("Chapter 99", "I%d" % row) for row, key in enumerate(layers, 2)}
    assert amounts[(2, "9903.94.31")] == 630000.0 and amounts[(2, "9903.94.01")] == 3150000.0
    for item in assessed:
        for heading, amount in chapter_99(item.result).items():
            assert amounts[(item.line, heading)] == pytest.approx(amount, abs=1e-6)
    owed = values.name("Total_Duty_and_fees_owed")
    assert owed == pytest.approx(10773933.44, abs=1e-6)
    page = browser.text("/shipments", data={"table": FOUR})
    assert "Owed: <strong>$10,773,933.44</strong>" in page and 'id="quota"' in page
    assert "<td>UK-3</td><td>2026-02-17</td><td class=\"num\">500</td><td class=\"num\">24,800</td>" in page
    for r in range(first, first + 4):
        values.set("Quota", "%s%d" % (c["national quarter"], r), 24000)
        values.set("Quota", "%s%d" % (c["national year"], r), 24000)
    assert [values.value("Quota", "%s%d" % (c["within"], r)) for r in range(first, first + 4)] == [300, 400, 300, 0]
    assert values.value("Chapter 99", "I%d" % (list(layers).index((2, "9903.94.31")) + 2)) == 945000.0


def test_the_one_shipment_workbook_splits_the_crossing_entry_with_formulas(store):
    """UK-3 alone with CBP's fill typed as 24,800: Quota_room = MIN(25,000 + 0 - 24,800, 100,000 - 24,800) = 200, so
    9903.94.31 = 630,000.00 and 9903.94.01 = 3,150,000.00, owed 4,331,920.86 as on the page."""
    result = batch.assess_text(store, {"origin": "GBR", "price": "21000000", "hts": CAR, "quantity": "500",
                                       "product_lists": "9903.94.31", "entry_date": "2026-02-17",
                                       "quota_quarter_used": "24800", "quota_year_used": "24800"})
    book = openpyxl.load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    values = Evaluator(book)
    assert (values.name("Quota_room"), values.name("Quota_within"), values.name("Quota_beyond")) == (200, 200, 300)
    lines = {row[0].value: row[1].value for row in book["Worksheet"].iter_rows() if row[0].value and
             str(row[0].value).startswith("Heading 9903.94") and str(row[1].value).startswith("=IF(Heading")}
    assert lines["Heading 9903.94.01"] == ("=IF(Heading_9903_94_01_counted=1,ROUND(Quota_beyond_share*Customs_value*"
                                           "Heading_9903_94_01/100+(1-Quota_beyond_share)*0/100*Customs_value,2),0)")
    assert values.name("Owed") == pytest.approx(result.owed, abs=1e-6) == 4331920.86
    values.set_name("Quota_quarter_used", 25000)
    values.set_name("Quota_year_used", 25000)
    assert values.name("Owed") == pytest.approx(525000 + 21000000 * 0.25 + 670.86 + 26250, abs=1e-6)


def slide_text(content, title):
    found = [s for s in pptx.Presentation(io.BytesIO(content)).slides if s.shapes.title.text == title]
    assert len(found) == 1, title
    texts = [sh.text_frame.text for sh in found[0].shapes if sh.has_text_frame and sh != found[0].shapes.title]
    tables = [[[cell.text for cell in row.cells] for row in sh.table.rows] for sh in found[0].shapes if sh.has_table]
    return texts, tables, found[0].notes_slide.notes_text_frame.text


def test_the_batch_brief_has_a_quota_slide_naming_the_split_entry(store):
    _, assessed = four(store)
    texts, tables, notes = slide_text(deck.batch_deck(store, assessed, []), "The UK's car quota, in order of entry")
    assert texts[0].splitlines() == [
        "Heading 9903.94.31 charges the UK's cars 7.5 points on at most 25,000 vehicles a quarter (plus unused "
        "vehicles carried in) and 100,000 a year (US note 33(i)); the cars beyond pay the passenger-vehicle list's 25 "
        "points (9903.94.01). The quota is filled in order of entry.",
        "UK-3 crosses the line: 24,800 used before it leaves 200, so 200 of its 500 vehicles pay 7.5 points and 300 "
        "pay 25, the value split at its own value per car.",
        "Fill used: CBP's fill, typed."]
    assert tables[0][0] == list(deck.QUOTA_TABLE)
    assert tables[0][3] == ["UK-3", "2026-02-17", "500", "24,800", "24,800", "200", "200", "300", "$630,000.00",
                            "$3,150,000.00"]
    assert "UK-1: typed as CBP reports it" in notes


def test_the_one_shipment_brief_says_the_fill_was_estimated(store):
    """An entry of 2 March 2026 with no fill typed: Census's 2025 January (11,254 cars) and February (16,592, of
    which 13,746 fit) used the quarter's 25,000, so its 40 cars all pay 25."""
    result = batch.assess_text(store, {"origin": "GBR", "price": "1800000", "hts": CAR, "quantity": "40",
                                       "product_lists": "9903.94.31", "entry_date": "2026-03-02"})
    texts, tables, notes = slide_text(deck.shipment_deck(store, result), "The UK's car quota on this entry")
    assert texts[0].splitlines()[-1] == "Fill used: estimated from Census months."
    assert tables[0][1] == ["this shipment", "2026-03-02", "40", "25,000", "25,000", "0", "0", "40", "$0.00",
                            "$450,000.00"]
    assert "estimated, not CBP's count: Census's 2025 months January to February filled in order, standing in for " \
           "2026, whose months are not stored" in notes


@pytest.mark.parametrize("date,used", [
    # Census's 2025 months: Jan 11,254, Feb 16,592, Mar 18,901 (quarter 1: 46,747, 25,000 within); quarter 2 24,515
    # all within (485 unused, carried to quarter 4); July 8,750; quarter 3 22,570; quarter 4 17,891.
    ("2026-01-20", (0, 0, 0, 25000)),
    ("2026-02-10", (11254, 11254, 0, 13746)),
    ("2026-03-10", (25000, 25000, 0, 0)),
    ("2026-08-10", (8750, 58265, 0, 16250)),            # carried from quarter 1: 25,000 - 25,000 = 0
    ("2026-10-05", (0, 72085, 485, 25485)),             # MIN(25,000 + 485 - 0, 100,000 - 72,085 = 27,915)
])
def test_the_fill_estimated_from_census_months_up_to_the_month_before_entry(date, used):
    fill = quota.estimate(datetime.date.fromisoformat(date))
    split = quota.Split(datetime.date.fromisoformat(date), 30000, fill, 25000, 100000, "9903.94.31", "33(i)")
    assert (fill.quarter_used, fill.year_used, fill.carried_in, split.room) == used
    assert fill.source == quota.ESTIMATED and "standing in for 2026" in fill.basis


@pytest.mark.parametrize("changes,message", [
    ({"entry_date": ""}, "give the date of entry"),
    ({"entry_date": "2025-09-01"}, "applied from 2026-01-01"),
    ({"entry_date": "17/02/2026"}, "YYYY-MM-DD"),
    ({"quantity": ""}, "give the number of vehicles"),
    ({"quota_carried_in": "500"}, "nothing is carried into quarter 1"),
    ({"entry_date": "2026-08-10"}, "needs the unused quantity CBP carried in from quarter 1"),
    ({"quota_year_used": "100"}, "cannot be less than used this quarter"),
    ({"quota_year_used": ""}, "Type both"),
    ({"hts": "8703.21.01.50"}, "covers only the United Kingdom's cars"),      # up to 1,000 cc: not in note 33(i)
])
def test_what_the_quota_needs_is_asked_for_by_name(store, changes, message):
    fields = dict({"origin": "GBR", "price": "1800000", "hts": CAR, "quantity": "40", "product_lists": "9903.94.31",
                   "entry_date": "2026-02-17", "quota_quarter_used": "24100", "quota_year_used": "24100"}, **changes)
    with pytest.raises(batch.ReadingError, match=message):
        batch.assess_text(store, fields)


def test_the_list_alone_reaches_the_quota_and_another_origin_is_untouched(store):
    """Choosing the passenger-vehicle list 9903.94.01 for a UK car applies the quota too; a German car on the list
    pays 25 points on all of it, with no date."""
    uk = batch.assess_text(store, {"origin": "GBR", "price": "1800000", "hts": CAR, "quantity": "40",
                                   "product_lists": "9903.94.01", "entry_date": "2026-01-20"})
    assert chapter_99(uk)["9903.94.31"] == 135000.0 and chapter_99(uk)["9903.94.01"] == 0.0
    german = batch.assess_text(store, {"origin": "DEU", "price": "1800000", "hts": CAR, "quantity": "40",
                                       "product_lists": "9903.94.01"})
    assert german.quota is None and chapter_99(german)["9903.94.01"] == 450000.0


def test_the_shipment_page_says_which_rate_the_cars_pay(browser):
    page = browser.text("/shipment?origin=GBR&price=21000000&hts=%s&quantity=500&product_lists=9903.94.31"
                        "&entry_date=2026-02-17&quota_quarter_used=24800&quota_year_used=24800" % CAR)
    assert ("UK car quota, 2026 Q1: 24,800 used of the quarter's 25,000, 24,800 of the year's 100,000, so 200 are "
            "left: 200 of the 500 vehicles pay 7.5 points and 300 pay 25.") in page
    assert "9903.94.01, Passenger vehicles, light trucks and parts, beyond the quota" in page


# SharePoint ---------------------------------------------------------------------------------------------------------

KEPT = ("origin=GBR&price=1800000&terms=FOB&hts=%s&quantity=40&transport=ocean&product_lists=9903.94.31"
        "&entry_date=2026-03-10" % CAR)
DEC9 = datetime.date(2026, 12, 9)
JANUARY_ONLY = {2025: [(1, 11254, 0)]}


def as_listed(published):
    """The library's list items as Graph would return them after publish: each file's id with the columns written."""
    return [{"id": request.url.split("/items/")[1].split("/")[0], "webUrl": "", "fields": dict(
        request.json(), FileLeafRef="file-%d" % i, ScheduleDate=request.json()["ScheduleDate"] + "T00:00:00Z")}
        for i, request in enumerate(published.sent("PATCH"))]


def test_the_library_keeps_the_quarter_the_fill_and_its_source_and_flags_a_changed_fill(store, monkeypatch):
    """A UK car of 10 March 2026, its fill estimated, published when only Census's January 2025 was stored: 11,254
    used, room 13,746, all 40 cars within at 7.5 (1,800,000 x 7.5% = 135,000.00). On today's months (February
    fills the quarter to 25,000) all 40 pay 25 (450,000.00): the review flags both files Changed and writes today's
    fill in front of the kept one in 'Quota fill', once."""
    monkeypatch.setattr(quota, "stored_months", lambda: JANUARY_ONLY)
    version = sharepoint.KeptVersion(KEPT, DEC9)
    published = FakeGraph()
    library(published).publish(store, version, datetime.date(2026, 12, 14))
    kept_fill = ("2026 Q1: 11,254 used of the quarter's 25,000, 11,254 of the year's 100,000; 40 of 40 vehicles "
                 "within, 0 beyond")
    written = [r.json() for r in published.sent("PATCH")]
    assert [(w["EntryDate"], w["QuotaQuarter"], w["QuotaFill"], w["QuotaFillSource"]) for w in written] == [
        ("2026-03-10", "2026 Q1", kept_fill, "estimated from Census months")] * 2
    kept_total = written[0]["TotalDuty"]
    monkeypatch.undo()

    today = version.assess(store)
    assert round(today.owed - kept_total, 2) == 450000.00 - 135000.00
    flagged = ("2026 Q1: 25,000 used of the quarter's 25,000, 25,000 of the year's 100,000; 0 of 40 vehicles within, "
               "40 beyond; the fill changed since kept, which used " + kept_fill)
    graph = FakeGraph([{"value": as_listed(published)}])
    (review,) = library(graph).review(store)
    assert review.changed and review.quota == flagged
    assert review.note == ("Total %.2f when kept, %.2f on today's stored data (+315000.00). The UK car quota's fill "
                           "differs from the one kept (see Quota fill)." % (kept_total, round(today.owed, 2)))
    assert [(r.url.split("/items/")[1].split("/")[0], r.json()) for r in graph.sent("PATCH")] == [
        (item, {"ChangedSinceKept": "Changed", "ChangeNote": review.note, "QuotaFill": flagged})
        for item in ("item-1", "item-2")]
    again = [dict(item, fields=dict(item["fields"], ChangedSinceKept="Changed", ChangeNote=review.note,
                                    QuotaFill=flagged)) for item in as_listed(published)]
    graph = FakeGraph([{"value": again}])
    (review,) = library(graph).review(store)
    assert review.quota == flagged and graph.sent("PATCH") == []          # already flagged: nothing written


def test_a_typed_fill_is_kept_as_typed_and_not_flagged(store):
    version = sharepoint.KeptVersion(KEPT + "&quota_quarter_used=24980&quota_year_used=24980", DEC9)
    published = FakeGraph()
    library(published).publish(store, version, DEC9)
    columns = published.sent("PATCH")[0].json()
    assert (columns["QuotaFill"], columns["QuotaFillSource"]) == (
        "2026 Q1: 24,980 used of the quarter's 25,000, 24,980 of the year's 100,000; 20 of 40 vehicles within, "
        "20 beyond", "CBP's fill, typed")
    graph = FakeGraph([{"value": as_listed(published)}])
    (review,) = library(graph).review(store)
    assert not review.changed and review.quota is None and graph.sent("PATCH") == []
