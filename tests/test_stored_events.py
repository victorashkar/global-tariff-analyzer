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
    assert set(results) == {"data_through", "window", "estimation_days", "gap_days", "directions", "events",
                            "pre_event"}
    assert results["pre_event"]["window"] == [-10, -1]
    for event in results["events"]:
        assert len(event["cars"]) in (0, 12) and len(event["pre"]["cars"]) in (0, 12)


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
    keys = {"seed", "runs", "start", "data_through", "window", "candidate_days", "first_day", "last_day", "level",
            "draw", "percentiles", "directions", "passed", "matched", "volatility_matched", "separate_windows"}
    assert set(placebo_results) == keys | {"pre_event"} and placebo_results["separate_windows"]
    pre = placebo_results["pre_event"]
    assert set(pre) == keys | {"shared_days", "shifted", "shifted_forward", "grouped_forward", "shifted_draws"} and \
        not pre["separate_windows"]
    assert pre["window"] == results["pre_event"]["window"]
    assert pre["draw"] == {d: len(b["used_days"]) for d, b in results["pre_event"]["directions"].items()}
    assert pre["shared_days"]["real"] == {d: b["overlap"]["shared_days"]
                                         for d, b in results["pre_event"]["directions"].items()}
    for direction, block in pre["directions"].items():
        for name, row in block.items():
            assert row["real"] == pytest.approx(results["pre_event"]["directions"][direction]["industries"][name]
                                                ["mean_car"], abs=1e-4)
            assert 0 <= row["p"] <= 1 and 0 <= row["p_t"] <= 1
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


def test_matched_design_is_stored_next_to_the_first(results, placebo_results):
    matched = placebo_results["matched"]
    assert set(matched) == {"design", "cutoffs", "candidates_by_decile", "events_by_decile", "directions", "passed"}
    assert matched["cutoffs"] == sorted(matched["cutoffs"]) and len(matched["cutoffs"]) == 9
    assert sum(matched["candidates_by_decile"]) == placebo_results["candidate_days"]
    # Each decile holds about a tenth of the candidate days, and the events are spread over them as drawn.
    assert all(abs(n - placebo_results["candidate_days"] / 10) < 30 for n in matched["candidates_by_decile"])
    assert {d: sum(n) for d, n in matched["events_by_decile"].items()} == placebo_results["draw"]
    assert sum(matched["passed"]["runs_by_count"].values()) == placebo_results["runs"]
    for direction, block in matched["directions"].items():
        assert set(block) == set(placebo_results["directions"][direction])
        for name, row in block.items():
            assert row["real"] == placebo_results["directions"][direction][name]["real"]
            assert row["percentiles"] == sorted(row["percentiles"]) and 0 <= row["p"] <= 1 and 0 <= row["p_t"] <= 1


def test_volatility_design_is_stored_per_industry(results, placebo_results):
    block = placebo_results["volatility_matched"]
    assert set(block) == {"design", "volatility_days", "gap_days", "industries", "directions", "passed"}
    assert block["volatility_days"] == 60 and block["gap_days"] == 10
    names = set(placebo_results["directions"]["raise"])
    assert set(block["industries"]) == names
    for name, found in block["industries"].items():
        assert found["cutoffs"] == sorted(found["cutoffs"]) and len(found["cutoffs"]) == 9
        assert sum(found["candidates_by_decile"]) == placebo_results["candidate_days"]
        assert {d: sum(n) for d, n in found["events_by_decile"].items()} == placebo_results["draw"]
    assert sum(block["passed"]["runs_by_count"].values()) == placebo_results["runs"]
    assert block["passed"]["real"] == placebo_results["passed"]["real"]
    for direction, rows in block["directions"].items():
        assert set(rows) == names
        for name, row in rows.items():
            assert row["real"] == placebo_results["directions"][direction][name]["real"]
            assert 0 <= row["p"] <= 1 and 0 <= row["p_t"] <= 1 and row["percentiles"] == sorted(row["percentiles"])


@pytest.mark.parametrize("name", ["placebo.json", "placebo_49.json"])
def test_shifted_design_of_the_pre_event_window_keeps_the_real_shared_days(name):
    """Every offset moves all 27 real windows to days between 2016 and the last candidate day, all of them back in
    time (the real actions fill 2025 and 2026), and each draw shares the 51 and 18 days the real windows share."""
    stored = json.loads((DATA / "markets" / name).read_text())
    study = json.loads((DATA / "markets" / name.replace("placebo", "event_study")).read_text())
    pre, block = stored["pre_event"], stored["pre_event"]["shifted"]
    assert set(block) == {"design", "side", "trading_days_after_last_window", "offsets_allowed", "offset_range",
                          "draws", "offsets_drawn", "shared_days_every_draw", "offsets_checked_sql_and_numpy",
                          "moved_days_checked_sql_and_numpy", "directions", "passed", "beyond"}
    assert block["side"] == "before" and block["draws"] == 2000
    assert block["moved_days_checked_sql_and_numpy"] == block["offsets_allowed"]
    real = {d: b["overlap"]["shared_days"] for d, b in study["pre_event"]["directions"].items()}
    assert real == {"raise": 51, "ease": 18}
    assert block["shared_days_every_draw"] == real and pre["shared_days"]["shifted"] == {d: float(n) for d, n in real.items()}
    assert block["offsets_checked_sql_and_numpy"] == block["offsets_allowed"] == 1892
    assert block["offset_range"] == [-2284, -393] and block["offsets_drawn"] <= block["offsets_allowed"]
    assert sum(block["passed"]["runs_by_count"].values()) == pre["runs"] == 2000
    assert block["passed"]["real"] == pre["passed"]["real"]
    for direction, rows in block["directions"].items():
        assert set(rows) == set(pre["directions"][direction])
        for name_, row in rows.items():
            assert row["real"] == pre["directions"][direction][name_]["real"]
            assert 0 <= row["p"] <= 1 and 0 <= row["p_t"] <= 1 and row["percentiles"] == sorted(row["percentiles"])
    # Keeping the shared days, more runs pass 5% by the t test than with windows drawn one by one.
    assert block["passed"]["mean"] > pre["passed"]["mean"]
    # The share of placebo averages beyond each real one: under 2.5% exactly where the empirical p is under 5%.
    shares = [row["share_beyond"] for rows in block["directions"].values() for row in rows.values()]
    assert block["beyond"]["averages"] == len(shares) == 2 * len(study["pre_event"]["directions"]["raise"]["industries"])
    assert block["beyond"]["mean_share"] == pytest.approx(sum(shares) / len(shares), abs=1e-4)
    assert block["beyond"]["under_2_5_percent"] == sum(
        row["p"] < 0.05 for rows in block["directions"].values() for row in rows.values())


@pytest.mark.parametrize("name", ["placebo.json", "placebo_49.json"])
def test_no_forward_offset_fits_the_stored_data_and_the_closest_is_recorded(name):
    """The last real pre-event window ends on 12 August 2026 (the day before the action of 13 August) and the returns
    on 30 October 2026: 56 trading days later. Moved on by 1 to 55 days the set stays in the data, but always lands
    windows on other real ones, so the forward side drew no runs; at its closest (38 days on) 19 of 27 windows are off
    the candidate days."""
    stored = json.loads((DATA / "markets" / name).read_text())
    study = json.loads((DATA / "markets" / name.replace("placebo", "event_study")).read_text())
    pre, forward = stored["pre_event"], stored["pre_event"]["shifted_forward"]
    assert max(d for b in study["pre_event"]["directions"].values() for d in b["used_days"]) == 20260813
    assert study["data_through"] == 20261030
    assert forward == {"design": forward["design"], "side": "after", "trading_days_after_last_window": 56,
                       "offsets_allowed": 0, "draws": 0,
                       "closest": {"offset": 38, "windows_off": 19, "windows": 27, "fit_in_data": 55}}
    assert pre["shifted_draws"] == {"before": 2000, "after": 0, "after_by_group": 0}
    assert pre["shared_days"]["shifted_forward"] is None


@pytest.mark.parametrize("name", ["placebo.json", "placebo_49.json"])
def test_no_grouped_draw_fits_the_stored_data_either_and_the_room_says_why(name):
    """The 27 real pre-event windows (18 raise, 9 ease) form 14 groups that share days. Moved apart, the groups cover
    the days the real windows cover, 196, since groups share no day; after the first real window, candidate windows
    can cover only 147 (12 + 24 + 13 + 17 + 28 days between real windows and 53 after the last one, its window
    ending the day before 30 October 2026). So no draw fits; the closest of the 10,000 tries is stored."""
    stored = json.loads((DATA / "markets" / name).read_text())
    study = json.loads((DATA / "markets" / name.replace("placebo", "event_study")).read_text())
    pre, grouped = stored["pre_event"], stored["pre_event"]["grouped_forward"]
    windows = [days for b in study["pre_event"]["directions"].values() for days in b["windows"].values()]
    assert len(windows) == 27
    # Groups by hand from the stored windows: join every two that share a day, whatever their direction.
    groups = []
    for days in windows:
        touching = [g for g in groups if g & set(days)]
        merged = set(days).union(*touching)
        groups = [g for g in groups if g not in touching] + [merged]
    assert grouped["groups"] == len(groups) == 14 and sum(grouped["windows_by_group"]) == 27
    assert grouped["room"] == {"days_needed": sum(len(g) for g in groups), "days_free": 147}
    assert grouped["room"]["days_needed"] == len({d for days in windows for d in days}) == 196
    assert grouped["offsets_by_group"] == [66, 93, 51, 51, 93, 45, 90, 51, 70, 75, 63, 40, 44, 39]
    assert grouped["moved_days_checked_sql_and_numpy"] == sum(grouped["offsets_by_group"]) == 871
    assert grouped["draws"] == 0 and "directions" not in grouped and grouped["groups_without_offset"] == 0
    assert grouped["closest"] == {"offsets": grouped["closest"]["offsets"], "groups_clashing": 8, "groups": 14,
                                  "tries": 10000}
    assert len(grouped["closest"]["offsets"]) == 14 and min(grouped["closest"]["offsets"]) > 0
    assert grouped["trading_days_after_last_window"] == 56 and pre["shared_days"]["grouped_forward"] is None


def test_a_refresh_on_the_cached_returns_gives_the_stored_file(placebo_results):
    """Runs only where `python scripts/refresh.py events placebo` has left the French returns in the
    ignored cache (not in CI, which stores no returns)."""
    import refresh
    from tariffatlas.sources import french
    returns = french.cached(refresh.FRENCH_CACHE)
    if not returns:
        pytest.skip("no French returns in .cache/french")
    assert json.loads(json.dumps(refresh.compute_placebo(returns[12]))) == placebo_results


def test_a_refresh_on_the_cached_returns_gives_the_stored_event_study(results):
    """Runs only where the French returns are in the ignored cache (not in CI)."""
    import refresh
    from tariffatlas.sources import french
    returns = french.cached(refresh.FRENCH_CACHE)
    if not returns:
        pytest.skip("no French returns in .cache/french")
    assert json.loads(json.dumps(refresh.compute_events(returns[12]))) == results
