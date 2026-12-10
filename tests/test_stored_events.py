"""Checks on the committed event list and the results computed from it."""
import json

import pytest

from tariffatlas.paths import DATA


@pytest.fixture(scope="module")
def listed():
    return json.loads((DATA / "events.json").read_text())


@pytest.fixture(scope="module")
def results():
    return json.loads((DATA / "markets" / "event_study.json").read_text())


def test_every_event_is_a_stored_document_with_a_signing_date(listed):
    lines = (DATA / "federal_register" / "documents.jsonl").read_text().splitlines()
    documents = {d["document_number"]: d for d in map(json.loads, lines)}
    for item in listed["events"] + listed["left_out"]:
        assert documents[item["document"]]["signing_date"], item


def test_mixed_documents_are_left_out_with_a_reason(listed):
    used = {e["document"] for e in listed["events"]}
    for item in listed["left_out"]:
        assert item["document"] not in used and item["why"]


def test_results_cover_every_listed_event(listed, results):
    assert [e["document"] for e in results["events"]] == [e["document"] for e in listed["events"]]


def test_stored_file_holds_results_and_no_return_series(results):
    assert set(results) == {"data_through", "window", "estimation_days", "gap_days", "directions", "events"}
    for event in results["events"]:
        assert len(event["cars"]) in (0, 12)


def test_each_mean_is_the_mean_of_its_spaced_events(results):
    """Recompute one industry's mean from the per-event figures."""
    for direction, block in results["directions"].items():
        by_day = {}
        for e in results["events"]:
            if e["direction"] == direction:
                by_day.setdefault(e["trading_day"], e["cars"]["Durbl"]["car"])
        cars = [by_day[d] for d in block["used_days"]]
        assert sum(cars) / len(cars) == pytest.approx(block["industries"]["Durbl"]["mean_car"], abs=2e-3)


@pytest.fixture(scope="module")
def placebo_results():
    return json.loads((DATA / "markets" / "placebo.json").read_text())


def test_placebo_file_holds_a_distribution_and_no_return_series(results, placebo_results):
    assert set(placebo_results) == {"seed", "runs", "start", "data_through", "window", "candidate_days", "first_day",
                                    "last_day", "level", "draw", "percentiles", "directions", "passed"}
    assert placebo_results["data_through"] == results["data_through"] and placebo_results["window"] == results["window"]
    assert placebo_results["last_day"] <= results["data_through"]
    assert placebo_results["draw"] == {d: len(b["used_days"]) for d, b in results["directions"].items()}
    assert sum(placebo_results["passed"]["runs_by_count"].values()) == placebo_results["runs"]
    for direction, block in placebo_results["directions"].items():
        assert set(block) == set(results["directions"][direction]["industries"])
        for name, row in block.items():
            stored = results["directions"][direction]["industries"][name]
            assert row["real"] == pytest.approx(stored["mean_car"], abs=1e-4)
            assert row["percentiles"] == sorted(row["percentiles"]) and len(row["percentiles"]) == 7
            assert 0 <= row["p"] <= 1 and 0 <= row["p_t"] <= 1
            # The share below and the p agree: p is twice the smaller tail (ties aside).
            assert row["p"] >= min(1, 2 * min(row["share_below"], 1 - row["share_below"])) - 1e-9

