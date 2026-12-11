"""Events whose windows share days: the shared-day count (numpy and SQL), the calendar-time portfolio and the
t statistic with the covariance of shared days. See tariffatlas/events.py."""
import json
import math
import re

import numpy as np
import pytest

from make_synthetic_returns import make
from tariffatlas import events, placebo
from tariffatlas.paths import DATA

# Three events with three-day windows on days 1 to 7: A on 1-3, B on 3-5, C on 5-7.
# A and B share day 3, B and C share day 5: two shared days, A and C share none.
WINDOWS = [[1, 2, 3], [3, 4, 5], [5, 6, 7]]
DAILY = [[1.0, 2.0, 3.0], [1.0, 0.0, 2.0], [0.0, -1.0, 4.0]]       # abnormal returns on those days
CARS = [6.0, 3.0, 3.0]


def test_three_events_with_two_shared_days_by_hand():
    """Shared days: (A, B) 1, (B, C) 1, (A, C) 0, so two pairs share 2 days and all three events share one.
    9 event-days fall on 7 distinct days.

    Calendar time: day 3 is the mean of A's 3 and B's 1 = 2, day 5 of B's 2 and C's 0 = 1, so the daily series is
    1, 2, 2, 0, 1, -1, 4: sum 9, mean 9/7 per day. Deviations -2/7, 5/7, 5/7, -9/7, -2/7, -16/7, 19/7; their
    squares sum to 756/49, so the variance is 756/49 / 6 = 18/7, the standard error sqrt(18/7 / 7) = 3 sqrt(2) / 7
    and t = (9/7) / (3 sqrt(2) / 7) = 3 / sqrt(2) = 2.1213.

    Adjusted t: the CARs 6, 3, 3 have mean 4 and variance (4 + 1 + 1) / 2 = 3. The t test that takes them as
    independent: standard error sqrt(3 / 3) = 1, t = 4. Shared days over both orders of each pair: 2 x 2 = 4,
    divided by the window length 3: 4/3. Variance of the mean 3 / 9 x (3 + 4/3) = 13/9, standard error
    sqrt(13) / 3, t = 12 / sqrt(13) = 3.3282. Implied average correlation (4/3) / (3 x 2) = 2/9."""
    shared = events.shared_matrix(WINDOWS)
    assert shared.tolist() == [[0, 1, 0], [1, 0, 1], [0, 1, 0]]
    expected = {"events": 3, "event_days": 9, "calendar_days": 7, "pairs_sharing": 2, "shared_days": 2,
                "events_sharing": 3}
    assert events.overlap(WINDOWS) == expected
    rows = [("pre", "raise", k, d) for k, w in enumerate(WINDOWS) for d in w]
    assert events.overlap_sql(rows) == {("pre", "raise"): expected}

    calendar = events.calendar_time(WINDOWS, DAILY)
    assert calendar["days"] == 7
    assert calendar["mean"] == pytest.approx(9 / 7, abs=1e-9)
    assert calendar["se"] == pytest.approx(3 * math.sqrt(2) / 7, abs=1e-9)
    assert calendar["t"] == pytest.approx(3 / math.sqrt(2), abs=1e-9)

    adjusted = events.adjusted_t(CARS, shared, 3)
    assert adjusted["se"] == pytest.approx(math.sqrt(13) / 3, abs=1e-9)
    assert adjusted["t"] == pytest.approx(12 / math.sqrt(13), abs=1e-9)
    assert adjusted["correlation"] == pytest.approx(2 / 9, abs=1e-9)
    # Without shared days the adjusted t is the ordinary one: 4.
    assert events.adjusted_t(CARS, np.zeros((3, 3)), 3)["t"] == pytest.approx(4, abs=1e-9)


def test_p_values_use_their_own_degrees_of_freedom():
    """t = 3 / sqrt(2) on 6 degrees of freedom (7 calendar days), t = 4 and 12 / sqrt(13) on 2 (three events)."""
    found = events.p_values({"t": 4.0, "events": 3, "calendar_t": 3 / math.sqrt(2), "calendar_days": 7,
                             "adjusted_t": 12 / math.sqrt(13)})
    # With 2 degrees of freedom the two-sided p of t is 1 - t / sqrt(2 + t^2).
    assert found["p"] == pytest.approx(1 - 4 / math.sqrt(18), abs=1e-12)
    assert found["adjusted_p"] == pytest.approx(1 - (12 / math.sqrt(13)) / math.sqrt(2 + 144 / 13), abs=1e-12)
    assert 0.05 < found["calendar_p"] < 0.1 and found["p"] < found["adjusted_p"]


def test_the_sql_query_counts_several_groups_and_three_events_on_one_day():
    """Three windows on the same days 1-2: three pairs share 2 days each (6), 6 event-days on 2 calendar days.
    A second direction with no sharing gets zeros, not a missing row."""
    rows = [("pre", "ease", k, d) for k in range(3) for d in (1, 2)]
    rows += [("signing", "raise", 10, 10), ("signing", "raise", 10, 11), ("signing", "raise", 20, 20)]
    by_sql = events.overlap_sql(rows)
    assert by_sql[("pre", "ease")] == {"events": 3, "event_days": 6, "calendar_days": 2, "pairs_sharing": 3,
                                       "shared_days": 6, "events_sharing": 3}
    assert by_sql[("pre", "ease")] == events.overlap([[1, 2]] * 3)
    assert by_sql[("signing", "raise")] == events.overlap([[10, 11], [20]]) == {
        "events": 2, "event_days": 3, "calendar_days": 3, "pairs_sharing": 0, "shared_days": 0, "events_sharing": 0}


@pytest.fixture(scope="module")
def stored():
    return json.loads((DATA / "markets" / "event_study.json").read_text())


def test_numpy_and_sql_agree_exactly_on_the_stored_events(stored):
    blocks = {"signing": stored["directions"], "pre": stored["pre_event"]["directions"]}
    by_sql = events.check_overlap_sql(blocks)
    for name, by_direction in blocks.items():
        for direction, block in by_direction.items():
            assert by_sql[(name, direction)] == events.overlap(list(block["windows"].values())) == block["overlap"]
            length = 2 if name == "signing" else 10
            assert all(len(days) == length for days in block["windows"].values())
            assert sorted(int(k) for k in block["windows"]) == block["used_days"]
    # The signing window keeps only separate events; the pre-event window keeps every one, and some share days.
    assert all(b["overlap"]["shared_days"] == 0 for b in stored["directions"].values())
    assert all(b["overlap"]["shared_days"] > 0 for b in stored["pre_event"]["directions"].values())


def test_a_disagreement_between_sql_and_numpy_stops_the_refresh(stored, monkeypatch):
    monkeypatch.setattr(events, "overlap_sql", lambda rows: {})
    with pytest.raises(ValueError, match="disagree on shared days"):
        events.check_overlap_sql({"pre": stored["pre_event"]["directions"]})


def test_stored_adjusted_t_follows_from_the_stored_cars_and_shared_days(stored):
    """The adjusted t of each industry from its stored per-event returns (rounded to 0.001) and the stored windows."""
    for direction, block in stored["pre_event"]["directions"].items():
        by_day = {e["pre"]["trading_day"]: e for e in stored["events"] if e["direction"] == direction}
        windows = [block["windows"][str(day)] for day in block["used_days"]]
        for name, row in block["industries"].items():
            cars = [by_day[day]["pre"]["cars"][name]["car"] for day in block["used_days"]]
            again = events.adjusted_t(cars, events.shared_matrix(windows), 10)
            assert again["t"] == pytest.approx(row["adjusted_t"], abs=2e-3)
            assert abs(row["adjusted_t"]) <= abs(row["t"]) + 1e-12   # sharing only widens the error


def test_every_announcement_is_quoted_from_a_stored_document_and_comes_before_signing():
    lines = (DATA / "federal_register" / "documents.jsonl").read_text().splitlines()
    documents = {d["document_number"]: d for d in map(json.loads, lines)}
    listed = json.loads((DATA / "events.json").read_text())["events"]
    announced = [e for e in listed if e.get("announced")]
    assert len(announced) == 5
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
    for item in announced:
        a = item["announced"]
        source = documents[a["document"]]
        words = " ".join(" ".join((source["text"] or "", source["abstract"] or "")).split())
        assert a["quote"] in words, item["document"]
        assert a["date"] < documents[item["document"]]["signing_date"]
        if a["dated_by"] == "text":
            year, month, day = (int(x) for x in a["date"].split("-"))
            assert re.search(r"%s %d, %d" % (months[month - 1], day, year), a["quote"])
        else:
            assert a["dated_by"] == "publication_date" and source["publication_date"] == a["date"]


def test_stored_pre_event_windows_end_before_the_announcement_or_signing(stored):
    listed = {e["document"]: e for e in json.loads((DATA / "events.json").read_text())["events"]}
    for event in stored["events"]:
        item = listed[event["document"]]
        expected = item["announced"]["date"] if item.get("announced") else event["signed"]
        assert event["pre"]["anchor"] == expected
        day = event["pre"]["trading_day"]
        window = stored["pre_event"]["directions"][event["direction"]]["windows"][str(day)]
        assert max(window) < day and max(window) < int(expected.replace("-", ""))


def iso(day):
    s = str(day)
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:])


def test_study_keeps_overlapping_events_and_its_tests_follow_the_daily_returns():
    """Synthetic returns, events 3 trading days apart with ten-day windows, so neighbours share 7 days."""
    dates, series, market, _ = make(seed=5, days=600, events=1)
    indices = [300, 303, 306, 400]
    result = events.study(dates, series, market, [iso(dates[i]) for i in indices], events.PRE_WINDOW,
                          keep_overlaps=True)
    assert result["used_days"] == [int(dates[i]) for i in indices]
    assert result["overlap"] == {"events": 4, "event_days": 40, "calendar_days": 26, "pairs_sharing": 3,
                                 "shared_days": 7 + 7 + 4, "events_sharing": 3}
    found = [events.abnormal(dates, series["Hit"], market, i, events.PRE_WINDOW) for i in indices]
    windows = [[int(d) for d in dates[i - 10:i]] for i in indices]
    row = result["industries"]["Hit"]
    assert row["calendar_t"] == pytest.approx(events.calendar_time(windows, [r["daily"] for r in found])["t"])
    assert row["calendar_days"] == 26
    assert row["adjusted_t"] == pytest.approx(
        events.adjusted_t([r["car"] for r in found], events.shared_matrix(windows), 10)["t"])
    assert sum(r["daily"].sum() for r in found) == pytest.approx(sum(r["car"] for r in found))
    # The same days without keep_overlaps drop the events whose windows overlap an earlier kept one.
    assert events.study(dates, series, market, [iso(dates[i]) for i in indices], events.PRE_WINDOW)["used_days"] \
        == [int(dates[i]) for i in (300, 400)]


def test_pre_event_placebo_candidates_touch_no_blocked_day_and_draws_may_overlap():
    dates, _, _, _ = make(seed=1, days=400, events=1)
    blocked_days = list(range(250, 262))
    pool = placebo.candidates(dates, [], start="2019-01-01", window=events.PRE_WINDOW, blocked_days=blocked_days)
    assert len(pool) and pool[-1] == len(dates) - 1
    for i in pool:
        assert not set(range(i - 10, i)) & set(blocked_days)
    assert 250 in pool and 251 not in pool and 262 not in pool and 271 not in pool and 272 in pool
    rng = np.random.default_rng(0)
    seen_overlap = False
    for _ in range(200):
        days = np.sort(pool[placebo.draw(rng, pool, 18, events.PRE_WINDOW, separate=False)])
        assert len(set(days)) == 18
        seen_overlap |= bool(np.any(np.diff(days) < 10))
    assert seen_overlap


def test_shared_days_in_placebo_runs_by_hand():
    """Pool days 0, 3 and 20 with ten-day windows: 0 and 3 share 7 days, 20 shares none. One run draws (0, 3),
    another (3, 20): a mean of 3.5 shared days."""
    pool = np.array([0, 3, 20])
    assert placebo.shared_in_runs([np.array([0, 1]), np.array([1, 2])], pool, {"raise": 2}, events.PRE_WINDOW) \
        == {"raise": 3.5}


def test_how_it_works_example_health_before_eased_duties(stored):
    """docs/HOW_IT_WORKS.md, section 9: nine 10-day returns, average 1.875, variance 18.62; 18 shared days (36 both
    ways, / 10 = 3.6); variance of the average 18.62 / 81 x 12.6 = 2.896, standard error 1.702, adjusted t 1.10
    (p 0.303) against t 1.30 (p 0.229); calendar time 73 days, 0.174 a day, t 1.54 (p 0.128)."""
    block = stored["pre_event"]["directions"]["ease"]
    by_day = {e["pre"]["trading_day"]: e for e in stored["events"] if e["direction"] == "ease"}
    cars = [by_day[day]["pre"]["cars"]["Hlth"]["car"] for day in block["used_days"]]
    assert sorted(cars) == sorted([5.057, 5.840, -5.222, -1.720, -1.360, -0.646, 6.612, 6.408, 1.906])
    assert np.mean(cars) == pytest.approx(1.875, abs=5e-4) and np.var(cars, ddof=1) == pytest.approx(18.62, abs=5e-3)
    windows = [block["windows"][str(day)] for day in block["used_days"]]
    assert events.shared_matrix(windows).sum() == 36 and block["overlap"]["shared_days"] == 18
    assert block["overlap"]["calendar_days"] == 73 and block["overlap"]["event_days"] == 90
    assert sum(20250428 in w for w in windows) == 3                 # 28 April 2025 lies in three windows
    assert 18.62 / 81 * 12.6 == pytest.approx(2.896, abs=5e-4) and math.sqrt(12.6 / 9) == pytest.approx(1.18, abs=5e-3)
    row = block["industries"]["Hlth"]
    found = events.p_values(row)
    assert row["adjusted_se"] == pytest.approx(1.702, abs=5e-4) and row["adjusted_t"] == pytest.approx(1.10, abs=5e-3)
    assert row["t"] == pytest.approx(1.30, abs=5e-3) and found["p"] == pytest.approx(0.229, abs=5e-4)
    assert found["adjusted_p"] == pytest.approx(0.303, abs=5e-4)
    assert row["calendar_days"] == 73 and row["calendar_mean"] == pytest.approx(0.174, abs=5e-4)
    assert row["calendar_t"] == pytest.approx(1.54, abs=5e-3) and found["calendar_p"] == pytest.approx(0.128, abs=5e-4)
