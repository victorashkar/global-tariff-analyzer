"""The UK's car quota (US note 33(i), heading 9903.94.31) on one shipment and on a file, by date of entry: a batch of
four entries in one quarter around the 25,000 line worked by hand, the fill estimated from Census's months, and what
the quota asks for when it is missing."""
import datetime

import pytest

from tariffatlas.customs import batch, quota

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
