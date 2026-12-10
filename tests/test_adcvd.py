"""Antidumping and countervailing orders: reading a notice, reading the stored list, and the lookup by code."""
import gzip
import json
from pathlib import Path

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import adcvd

NOTICE = Path(__file__).resolve().parent / "data" / "fr_2026-23253_diamond_sawblades.txt"
TIRES = Path(__file__).resolve().parent / "data" / "fr_2024-19390_truck_bus_tires.txt"


# -- one notice, as the Federal Register prints it ----------------------------
def test_the_sawblades_continuation_notice_read_by_hand():
    """Federal Register document 2026-23253 (16 November 2026) continues AD order A-570-900. Its header brackets the
    case, its background says the order was published on 4 November 2009, and its scope names seven HTS numbers:
    8202.39.00.00 and 8206.00.00.00 in the scope itself, 6804.21.00.00 added in 2011, and four 10-digit lines added
    in 2015."""
    found = adcvd.excerpt(NOTICE.read_text(encoding="utf-8"))
    assert found["cases"] == ["A-570-900"]
    assert adcvd.published_on(found["background"]) == "2009-11-04"
    assert adcvd.hts_numbers(found["scope"]) == [
        ("8202.39.00.00", "8202390000"), ("8206.00.00.00", "8206000000"), ("6804.21.00.00", "6804210000"),
        ("8202.39.0040", "8202390040"), ("8202.39.0070", "8202390070"), ("6804.21.0010", "6804210010"),
        ("6804.21.0080", "6804210080")]
    assert found["scope"].startswith("The products covered by this Order are all finished circular sawblades")
    assert found["scope"].endswith("the written description of the scope of this Order is dispositive.")


def test_the_tires_notice_reads_its_scope_from_the_appendix():
    """Document 2024-19390 continues AD order A-570-040 and CVD order C-570-041 on truck and bus tires from China.
    Its own scope section only points to the appendix; the appendix lists the tire suffixes on short unindented lines
    ("TR--Identifies tires ...") that must not end the scope, and then 14 HTS numbers, counted by hand."""
    found = adcvd.excerpt(TIRES.read_text(encoding="utf-8"))
    assert found["cases"] == ["A-570-040", "C-570-041"]
    assert adcvd.published_on(found["background"]) == "2019-02-15"
    assert [p for p, _ in adcvd.hts_numbers(found["scope"])] == [
        "4011.20.1015", "4011.20.5020", "4011.69.0020", "4011.69.0090", "4011.70.00", "4011.90.80", "4011.99.4520",
        "4011.99.4590", "4011.99.8520", "4011.99.8590", "8708.70.4530", "8708.70.6030", "8708.70.6060",
        "8716.90.5059"]
    assert "TR--Identifies tires" in found["scope"] and "America Koryo" in found["scope"]


def test_a_gzipped_case_list_is_read_like_a_plain_one():
    text = json.dumps([{"caseNumber": "A-570-900", "status": "Open", "country": "Canada", "product": "Saws"}])
    assert adcvd.case_list(gzip.compress(text.encode())) == adcvd.case_list(text.encode()) == text
    with pytest.raises(adcvd.http.FetchError):
        adcvd.case_list(b"<html>busy</html>")


def test_footnotes_are_left_out_of_the_scope():
    found = adcvd.excerpt(NOTICE.read_text(encoding="utf-8"))
    assert "\\6\\" in found["scope"] and "See Diamond Sawblades" not in found["scope"]


def test_four_digit_headings_are_not_read_as_codes():
    """'headings 8202 to 8205' is too wide to point at one good; dotted numbers of six digits or more count."""
    assert adcvd.hts_numbers("under headings 8202 to 8205 and 7306.30.1000, 7306.30.50 and 7306.19") == [
        ("7306.30.1000", "7306301000"), ("7306.30.50", "73063050"), ("7306.19", "730619")]


@pytest.mark.parametrize("title, scope, order", [
    ("Diamond Sawblades and Parts Thereof From the People's Republic of China: Continuation of Antidumping Duty "
     "Order", True, False),
    ("Certain Walk-Behind Lawn Mowers and Parts Thereof From the People's Republic of China: Antidumping Duty Order",
     True, True),
    ("Antidumping or Countervailing Duty Order, Finding, or Suspended Investigation; Opportunity To Request "
     "Administrative Review", False, False),
    ("Hand Trucks From China: Final Results of the Expedited Sunset Review of the Antidumping Duty Order", False, False),
    ("Circular Welded Carbon Quality Steel Pipe From the People's Republic of China: Preliminary Affirmative "
     "Determination of Circumvention of the Antidumping and Countervailing Duty Orders", False, False),
])
def test_which_titles_print_a_scope_and_which_put_an_order_in_place(title, scope, order):
    assert adcvd.prints_scope(title) is scope
    assert adcvd.is_order_notice(title) is order


def test_open_cases_keep_only_open_antidumping_and_countervailing_numbers():
    text = json.dumps([
        {"caseNumber": "A-570-900", "status": "Open", "country": "People's Republic of China", "product": "Saws"},
        {"caseNumber": "A-122-047", "status": "Closed", "country": "Canada", "product": "Sulphur"},
        {"caseNumber": "C-570-911", "status": "Open", "country": "People's Republic of China", "product": "Pipe"},
        {"caseNumber": "S-000-000", "status": "Open", "country": "Mexico", "product": "Not a case"}])
    assert [(c["case_number"], c["kind"]) for c in adcvd.open_cases(text)] == [
        ("A-570-900", "antidumping"), ("C-570-911", "countervailing")]


def test_parse_takes_the_newest_notice_with_codes_and_reports_the_rest():
    cases = json.dumps([
        {"caseNumber": "A-570-900", "status": "Open", "country": "People's Republic of China", "product": "Saws"},
        {"caseNumber": "A-999-001", "status": "Open", "country": "Atlantis", "product": "Shells"},
        {"caseNumber": "C-570-001", "status": "Open", "country": "People's Republic of China", "product": "Bolts"}])
    old = {"document_number": "1", "title": "Saws From China: Antidumping Duty Order", "publication_date": "2009-11-04",
           "html_url": "u1", "cases": ["A-570-900"], "scope": "under 8202.39.00", "background": ""}
    new = {"document_number": "2", "title": "Saws From China: Continuation of Antidumping Duty Order",
           "publication_date": "2026-11-16", "html_url": "u2", "cases": ["A-570-900"],
           "scope": "under 8202.39.00.00 and 6804.21.00.00", "background": ""}
    orders, gaps = adcvd.parse(cases, [old, new], {})
    assert [(o["case_number"], o["iso3"], o["document_number"], o["order_date"]) for o in orders] == [
        ("A-570-900", "CHN", "2", "2009-11-04")]
    assert [c for _, c in orders[0]["codes"]] == ["8202390000", "6804210000"]
    assert [(g["case_number"], g["reason"]) for g in gaps] == [
        ("A-999-001", "the country is not on the map"),
        ("C-570-001", "no stored Federal Register notice prints HTS numbers in this order's scope")]


# -- the stored copy -----------------------------------------------------------
@pytest.fixture(scope="module")
def stored():
    """Orders and gaps parsed from data/adcvd, keyed by case number."""
    names = {}
    import csv
    with (DATA / "countries.csv").open(encoding="utf-8") as handle:
        names = {r["name"]: r["iso3"] for r in csv.DictReader(handle)}
    documents = [json.loads(line) for line in (DATA / "adcvd" / "notices.jsonl").read_text(encoding="utf-8").splitlines()]
    orders, gaps = adcvd.parse((DATA / "adcvd" / "cases.json").read_text(encoding="utf-8"), documents, names)
    return {o["case_number"]: o for o in orders}, gaps


def test_a_chinese_antidumping_order_checked_by_hand(stored):
    """A-570-900, diamond sawblades from China: published 4 November 2009, continued on 16 November 2026."""
    order = stored[0]["A-570-900"]
    assert (order["kind"], order["iso3"], order["product"]) == ("antidumping", "CHN", "Diamond Sawblades")
    assert order["order_date"] == "2009-11-04" and order["document_number"] == "2026-23253"
    assert [p for p, _ in order["codes"]] == ["8202.39.00.00", "8206.00.00.00", "6804.21.00.00", "8202.39.0040",
                                              "8202.39.0070", "6804.21.0010", "6804.21.0080"]


def test_a_chinese_countervailing_order_checked_by_hand(stored):
    """C-570-041, truck and bus tires from China: published 15 February 2019, continued on 29 August 2024."""
    order = stored[0]["C-570-041"]
    assert (order["kind"], order["iso3"]) == ("countervailing", "CHN")
    assert order["order_date"] == "2019-02-15" and order["document_number"] == "2024-19390"
    assert len(order["codes"]) == 14 and order["codes"][0] == ("4011.20.1015", "4011201015")


def test_every_gap_has_a_reason_and_no_order_is_also_a_gap(stored):
    orders, gaps = stored
    assert all(g["reason"] for g in gaps) and not {g["case_number"] for g in gaps} & set(orders)
    manifest = json.loads((DATA / "manifest.json").read_text())["adcvd"]
    assert (manifest["records"], manifest["gaps"]) == (len(orders), len(gaps))
    assert manifest["open_cases"] == len(orders) + len(gaps)


# -- the lookup ----------------------------------------------------------------
def test_a_code_under_no_order(store):
    """Temple oranges from China: no stored scope names 0805.10."""
    assert store.orders_for("0805.10.00.20", "CHN") == []


def test_a_code_listed_under_two_orders(store):
    """4011.69.0020 is named by both orders on Chinese truck and bus tires, and by no other scope."""
    found = store.orders_for("4011.69.0020", "CHN")
    assert [(o.case_number, o.kind) for o in found] == [("A-570-040", "antidumping"), ("C-570-041", "countervailing")]
    assert all(o.listed == "4011.69.0020" for o in found)


def test_a_tire_code_is_also_named_by_the_steel_wheels_orders(store):
    """4011.20.1015 (new radial truck tires) is named by the tires orders and, read by hand in document 2024-26768,
    by the steel wheels orders A-570-082 and C-570-083 ("may also enter under ... 4011.20.1015"), whose scope covers a
    wheel imported with a tire mounted on it: four orders, of which only the scopes' words say which apply."""
    found = store.orders_for("4011.20.1015", "CHN")
    assert [o.case_number for o in found] == ["A-570-040", "A-570-082", "C-570-041", "C-570-083"]
    assert {o.product for o in found} == {"Truck and Bus Tires", "Steel Wheels"}


def test_a_listed_number_covers_the_lines_under_it_and_a_short_code_finds_lines_below(store):
    """The sawblades scope lists 8202.39.00.00 and 8202.39.0040; 8202.39 (six digits) finds the order too."""
    assert "A-570-900" in [o.case_number for o in store.orders_for("8202.39.00.40", "CHN")]
    assert "A-570-900" in [o.case_number for o in store.orders_for("8202.39", "CHN")]
    assert store.orders_for("82", "CHN") == [] and store.orders_for("abc", "CHN") == []


def test_an_order_on_one_origin_is_not_found_for_another(store):
    """The same codes from Japan or Thailand: the Chinese orders do not apply. (Thailand has its own truck and bus
    tires order, A-549-848, which the lookup finds instead.)"""
    assert store.orders_for("4011.20.1015", "JPN") == []
    assert [o.case_number for o in store.orders_for("4011.20.1015", "THA")] == ["A-549-848"]
    assert store.orders_for("8202.39.00.40", "THA") == []
