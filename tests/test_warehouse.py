"""The dbt project in warehouse/ on two refreshes made by hand, three chapter 99 headings each.

Between them one heading is added (9903.05.22), one ended (9903.05.21) and one re-rated from 10 to 15
points (9903.05.20); one ordinary line goes from 6.8% to 7%. The fourth heading, in an action marked ended,
does not change. dbt runs here, so these tests need warehouse/requirements.txt installed (CI installs it).
"""
import csv
import json

import pytest

pytest.importorskip("dbt.cli.main")
import warehouse                                               # noqa: E402  (scripts/warehouse.py)

from tariffatlas.history import History                         # noqa: E402

PROGRAMS = [
    {"id": "test-ended", "name": "An action that has ended", "ranges": [["9903.01.01", "9903.01.99"]],
     "status": "ended", "evidence": [{"document": "2026-00002", "quote": "shall no longer be in effect"}]},
    {"id": "test-live", "name": "An action in force", "ranges": [["9903.05.20", "9903.05.29"]],
     "status": "in force", "evidence": [{"document": "2026-00001", "quote": "shall impose a tariff"},
                                        {"document": "2026-00003", "quote": "on or after"}]}]


def heading(htsno, points, countries):
    general = "The duty provided in the applicable subheading + %g%%" % points
    return {"htsno": htsno, "description": "Articles the product of %s" % " ".join(countries), "general": general,
            "kind": "additive", "points": float(points), "countries": countries,
            "url": "https://hts.usitc.gov/search?query=" + htsno}


def line(htsno, general):
    return {"htsno": htsno, "indent": 1, "description": "Line " + htsno, "units": ["No."], "general": general,
            "special": "Free (AU,KR)", "other": "20%"}


def write_refresh(folder, dates, headings, lines):
    (folder / "hts").mkdir(parents=True)
    (folder / "wits").mkdir()
    manifest = {name: {"files": [], "retrieved": day} for name, day in dates.items()}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": headings}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines))
    (folder / "wits" / "tariffs.csv").write_text(
        "reporter,partner,year,group,import_kusd,ahs_simple,ahs_weighted,mfn_simple,mfn_weighted\n"
        "VNM,WLD,2023,All Products,1000,9.5,5.1,9.6,5.2\n")
    return folder


FIRST = {"hts": "2026-01-05", "fedreg": "2026-01-05", "chapters": "2026-01-05", "wits": "2026-01-05"}
SECOND = {"hts": "2026-02-10", "fedreg": "2026-01-20", "chapters": "2026-02-10", "wits": "2026-01-05"}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("refreshes")
    history = root / "history"
    first = write_refresh(root / "first", FIRST,
                          [heading("9903.01.10", 25, ["CHN"]), heading("9903.05.20", 10, ["VNM"]),
                           heading("9903.05.21", 12.5, ["THA"])],
                          [line("0101.30.00", "6.8%"), line("0201.10.05", "4%")])
    second = write_refresh(root / "second", SECOND,
                           [heading("9903.01.10", 25, ["CHN"]), heading("9903.05.20", 15, ["VNM"]),
                            heading("9903.05.22", 10, ["IDN"])],
                           [line("0101.30.00", "7%"), line("0201.10.05", "4%")])
    warehouse.record(first, history)
    changes = warehouse.record(second, history, start_date="2026-01-05", end_date="2026-02-10")
    return {"first": first, "second": second, "history": history, "changes": changes}


def summary(rows):
    return [(r["part"], r["htsno"], r["change"], r["field"], r["before_value"], r["after_value"],
             r["before_points"], r["after_points"]) for r in rows]


def test_the_mart_lists_exactly_one_added_one_ended_one_re_rated_heading_and_one_changed_line(built):
    plus = "The duty provided in the applicable subheading + %s%%"
    assert summary(built["changes"]) == [
        ("chapter 99", "9903.05.20", "re-rated", "rate", plus % 10, plus % 15, 10.0, 15.0),
        ("chapter 99", "9903.05.21", "ended", "rate", plus % 12.5, "", 12.5, None),
        ("chapter 99", "9903.05.22", "added", "rate", "", plus % 10, None, 10.0),
        ("ordinary", "0101.30.00", "rate text changed", "general", "6.8%", "7%", None, None)]
    # The dates come from the manifests: the headings' later date is the schedule's (Feb 10), not the
    # Federal Register's (Jan 20); every change took effect on the second refresh.
    assert {str(r["effective_on"]) for r in built["changes"]} == {"2026-02-10"}
    assert {r["start_date"].isoformat() for r in built["changes"]} == {"2026-01-05"}
    assert [r["documents"] for r in built["changes"][:3]] == ["2026-00001 2026-00003"] * 3


def test_the_history_files_hold_each_period_with_its_dates(built):
    with (built["history"] / "headings.csv").open() as handle:
        rows = [(r["htsno"], r["valid_from"], r["valid_to"], r["points"], r["status"]) for r in csv.DictReader(handle)]
    assert rows == [("9903.01.10", "2026-01-05", "", "25.0", "ended"),
                    ("9903.05.20", "2026-01-05", "2026-02-10", "10.0", "in force"),
                    ("9903.05.20", "2026-02-10", "", "15.0", "in force"),
                    ("9903.05.21", "2026-01-05", "2026-02-10", "12.5", "in force"),
                    ("9903.05.22", "2026-02-10", "", "10.0", "in force")]
    with (built["history"] / "wits_rates.csv").open() as handle:
        assert [(r["valid_from"], r["valid_to"]) for r in csv.DictReader(handle)] == [("2026-01-05", "")]


def test_the_app_reader_gives_the_same_list_as_the_dbt_model(built):
    import datetime
    history = History.load(built["history"])
    ours = [dict(zip(("part", "htsno", "change", "field", "before_value", "after_value", "before_points",
                      "after_points"), c.row()[:8])) for c in
            history.changes_between(datetime.date(2026, 1, 5), datetime.date(2026, 2, 10))]
    assert summary(ours) == summary(built["changes"])
    assert history.dates() == [datetime.date(2026, 1, 5), datetime.date(2026, 2, 10)]


def test_a_second_run_on_the_same_refresh_date_leaves_the_history_as_it_was(built):
    before = {p.name: p.read_text() for p in built["history"].iterdir()}
    again = warehouse.record(built["second"], built["history"], start_date="2026-01-05", end_date="2026-02-10")
    assert {p.name: p.read_text() for p in built["history"].iterdir()} == before
    assert summary(again) == summary(built["changes"])


def test_a_refresh_dated_before_the_history_is_refused(built):
    with pytest.raises(warehouse.WarehouseError, match="later than the refresh date 2026-01-05"):
        warehouse.record(built["first"], built["history"])


def test_dbt_gives_the_committed_headings_the_status_the_app_gives_them(store, tmp_path):
    """The SQL copy of programs.heading_status agrees with the Python one on all stored headings."""
    warehouse.record(history_dir=tmp_path)
    with (tmp_path / "headings.csv").open() as handle:
        dbt_status = {r["htsno"]: r["status"] for r in csv.DictReader(handle)}
    assert dbt_status == {h["htsno"]: h["program"]["status"] for h in store.headings}


def test_the_period_test_fails_a_history_where_one_heading_has_two_open_periods(built, tmp_path):
    history = tmp_path / "history"
    history.mkdir()
    rows = (built["history"] / "headings.csv").read_text().splitlines()
    overlapping = rows[1].replace("9903.01.10,2026-01-05,", "9903.01.10,2026-01-04,")
    (history / "headings.csv").write_text("\n".join(rows[:2] + [overlapping] + rows[2:]) + "\n")
    with pytest.raises(warehouse.WarehouseError, match="valid_periods"):
        warehouse.record(built["second"], history)
