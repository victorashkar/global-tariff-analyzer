"""The app's reader of data/history/ and the What changed page, on a history written by hand.

Headings, recorded from 2026-01-05: 9903.05.20 goes from 10 to 15 points on 2026-02-10, 9903.05.30
(China) goes from in force to ended under the IEEPA document 2026-03832, and 9903.05.40 adds India to
Brazil. Ordinary lines are recorded only from 2026-02-10; on 2026-03-01 the special rates of 0201.10.05
gain KR.
"""
import datetime
import re

import pytest

from tariffatlas import history

HEADINGS = """htsno,valid_from,valid_to,rate_text,rate_kind,points,countries,status,status_basis,program_id,program_name,documents,description
9903.05.20,2026-01-05,2026-02-10,+10%,additive,10.0,VNM,in force,tariff action,p,P,2026-15274,Vietnam
9903.05.20,2026-02-10,,+15%,additive,15.0,VNM,in force,tariff action,p,P,2026-15274,Vietnam
9903.05.30,2026-01-05,2026-02-10,+20%,additive,20.0,CHN,in force,tariff action,p,P,2026-15274,China
9903.05.30,2026-02-10,,+20%,additive,20.0,CHN,ended,tariff action,q,Q,2026-03832,China
9903.05.40,2026-01-05,2026-02-10,+25%,additive,25.0,BRA,in force,tariff action,p,P,2026-15274,Brazil
9903.05.40,2026-02-10,,+25%,additive,25.0,BRA IND,in force,tariff action,p,P,2026-15274,Brazil and India
"""
LINES = """htsno,valid_from,valid_to,general,special,column_2,description
0101.30.00,2026-02-10,,6.8%,Free (AU),15%,Asses
0201.10.05,2026-02-10,2026-03-01,4%,Free (AU),26.4%,Beef
0201.10.05,2026-03-01,,4%,"Free (AU,KR)",26.4%,Beef
"""
JAN, FEB, MAR = datetime.date(2026, 1, 5), datetime.date(2026, 2, 10), datetime.date(2026, 3, 1)


@pytest.fixture()
def made(tmp_path):
    (tmp_path / "headings.csv").write_text(HEADINGS)
    (tmp_path / "ordinary_lines.csv").write_text(LINES)
    return history.History.load(tmp_path)


def brief(changes):
    return [(c.part, c.htsno, c.change, c.field, c.before_value, c.after_value, c.effective_on) for c in changes]


def test_january_to_february_lists_the_three_heading_changes_and_leaves_out_lines_recorded_later(made):
    assert brief(made.changes_between(JAN, FEB)) == [
        ("chapter 99", "9903.05.20", "re-rated", "rate", "+10%", "+15%", FEB),
        ("chapter 99", "9903.05.30", "new status", "status", "in force", "ended", FEB),
        ("chapter 99", "9903.05.40", "new countries", "countries", "BRA", "BRA IND", FEB)]
    assert not made.compared("ordinary", JAN) and made.compared("ordinary", FEB)
    status = made.changes_between(JAN, FEB)[1]
    assert status.document_numbers == ["2026-03832"] and status.status_basis == "tariff action"


def test_february_to_march_lists_the_line_whose_special_rates_changed(made):
    assert brief(made.changes_between(FEB, MAR)) == [
        ("ordinary", "0201.10.05", "rate text changed", "special", "Free (AU)", "Free (AU,KR)", MAR)]


def test_the_state_on_a_day_inside_a_period_is_that_period(made):
    assert made.state("chapter 99", datetime.date(2026, 2, 9))["9903.05.20"]["points"] == 10.0
    assert made.state("chapter 99", FEB)["9903.05.20"]["points"] == 15.0
    assert made.dates() == [JAN, FEB, MAR] and made.dates("ordinary") == [FEB, MAR]


def test_the_same_date_twice_has_no_change_and_dates_in_the_wrong_order_are_refused(made):
    assert made.changes_between(FEB, FEB) == []
    with pytest.raises(history.DateError, match="before the first"):
        made.changes_between(FEB, JAN)
    with pytest.raises(history.DateError, match="as a date"):
        history.read_date("5 Jan", "first date")


def test_a_shipment_is_touched_by_its_own_codes_and_the_headings_naming_its_origin(made):
    changes = made.changes_between(JAN, MAR)          # lines are recorded from February, so none is compared
    assert [c.htsno for c in history.touching(changes, {"0201.10.05"}, "CHN")] == ["9903.05.30"]
    assert [c.htsno for c in history.touching(made.changes_between(FEB, MAR), {"0201.10.05"}, "CHN")] == [
        "0201.10.05"]
    assert [c.htsno for c in history.touching(changes, set(), "IND")] == ["9903.05.40"]
    assert history.touching(changes, set(), "DEU") == []


def test_a_missing_history_is_empty_not_an_error(tmp_path):
    empty = history.History.load(tmp_path)
    assert empty.dates() == [] and empty.first("chapter 99") is None and empty.changes_between(JAN, FEB) == []


@pytest.fixture()
def made_store(store, made, monkeypatch):
    monkeypatch.setattr(store, "history", made)
    return store


def test_the_page_lists_the_changes_with_the_document_behind_the_new_status(browser, made_store):
    html = browser.text("/changes?start=2026-01-05&end=2026-02-10")
    assert "3 changes: 1 re-rated, 1 new status, 1 new countries." in html
    document = made_store.documents["2026-03832"]
    assert '<a href="%s" rel="noopener">2026-03832</a> %s' % (document["html_url"], document["title"]) in html
    assert "no: the record starts on 2026-02-10" in html


def test_the_export_has_every_change_with_its_document_links(browser, made_store):
    rows = browser.rows("/export/changes.csv?start=2026-01-05&end=2026-03-01")
    assert [(r["htsno"], r["change"]) for r in rows] == [
        ("9903.05.20", "re-rated"), ("9903.05.30", "new status"), ("9903.05.40", "new countries")]
    assert [r["htsno"] for r in browser.rows("/export/changes.csv?start=2026-02-10&end=2026-03-01")] == [
        "0201.10.05"]
    assert rows[1]["document_urls"] == made_store.documents["2026-03832"]["html_url"]
    assert rows[0]["before_value"] == "'+10%" and rows[0]["after_points"] == "15.0"
    assert {r["start_date"] for r in rows} == {"2026-01-05"}


def test_a_date_that_does_not_read_is_reported(browser, made_store):
    assert "Enter the first date as a date" in browser.text("/changes?start=soon")
    assert "before the first" in browser.text("/changes?start=2026-03-01&end=2026-01-05")
    browser.text("/export/changes.csv?start=soon", status=400)


def test_a_version_kept_in_january_shows_the_heading_naming_its_origin_that_ended(browser, made_store):
    html = browser.text("/shipment?origin=CHN&price=1000&rate=3%25&kept=origin%3DCHN&kept_on=2026-01-05")
    section = html.split("Changes in the stored schedule since 2026-01-05", 1)[1].split("</table>", 1)[0]
    assert re.findall(r"<td>(9903\.\d\d\.\d\d)</td>", section) == ["9903.05.30"]
    assert "<td>in force</td><td>ended</td>" in section


def test_the_committed_history_starts_with_the_stored_refresh_dates(browser, store):
    assert store.history.dates("chapter 99") == [datetime.date.fromisoformat(max(
        store.manifest["hts"]["retrieved"], store.manifest["fedreg"]["retrieved"]))]
    assert store.history.dates("ordinary") == [datetime.date.fromisoformat(store.manifest["chapters"]["retrieved"])]
    html = browser.text("/changes")
    assert "No recorded change between 2026-12-01 and 2026-12-09." in html
    assert len(store.history.state("chapter 99", datetime.date(2026, 12, 9))) == len(store.headings)


def test_a_kept_version_carries_the_date_of_the_data_it_was_worked_out_on(browser):
    html = browser.text("/shipment")
    assert re.search(r'href="/shipment\?[^"]*kept=[^"]*&amp;kept_on=2026-12-09"', html)
    html = browser.text("/shipment?origin=CHN&price=1000&rate=3%25&kept=origin%3DCHN&kept_on=2026-12-09")
    assert "Changes in the stored schedule since 2026-12-09" in html and "None recorded up to 2026-12-09." in html
    assert "Enter the date the version was kept as a date" in browser.text("/shipment?origin=CHN&price=1000&rate=3%25&kept_on=x")
