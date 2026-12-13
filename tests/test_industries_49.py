"""The event study of the 49 industries: the stored files, one abnormal return worked by hand, and corrections run
over all 196 averages of the set (docs/HOW_IT_WORKS.md, "Twelve industries or 49")."""
import json

import numpy as np
import pytest

from tariffatlas import events, market_refresh, market_tests, significance
from tariffatlas.paths import DATA
from tariffatlas.sources import french


@pytest.fixture(scope="module")
def studies():
    return {size: json.loads(market_refresh.study_file(DATA, size).read_text()) for size in (12, 49)}


@pytest.fixture(scope="module")
def placebos():
    return {size: json.loads(market_refresh.placebo_file(DATA, size).read_text()) for size in (12, 49)}


@pytest.fixture(scope="module")
def tests49(studies, placebos):
    return market_tests.tabulate(studies[49], placebos[49])


def test_the_49_file_holds_49_industries_on_the_same_days_as_the_12(studies):
    s12, s49 = studies[12], studies[49]
    assert set(s49) == set(s12) and s49["data_through"] == s12["data_through"]
    assert [e["document"] for e in s49["events"]] == [e["document"] for e in s12["events"]]
    for direction in ("raise", "ease"):
        assert set(s49["directions"][direction]["industries"]) == set(french.NAMES_49)
        # One market and one trading calendar: the same windows, so the same shared days.
        for block12, block49 in ((s12["directions"][direction], s49["directions"][direction]),
                                 (s12["pre_event"]["directions"][direction], s49["pre_event"]["directions"][direction])):
            assert block49["used_days"] == block12["used_days"] and block49["overlap"] == block12["overlap"]
    for event in s49["events"]:
        assert len(event["cars"]) in (0, 49) and len(event["pre"]["cars"]) in (0, 49)


# Steel works over the signing day of the steel and aluminum duties restored and raised (signed Monday 10 February
# 2025) and the next trading day. The market model was fitted on the 120 trading days from 2 August 2024 to
# 24 January 2025, ending 11 trading days before.
A, B = -0.180379, 1.260441                       # intercept and beta, in points and points per point
STEEL = (4.22, 0.07)                             # steel works' return, 10 and 11 February 2025, in percent
MARKET = (0.68, -0.13)                           # the market's (Mkt-RF + RF), the same days


def test_one_abnormal_return_of_the_49_worked_by_hand(studies):
    """Day 1: 4.22 - (-0.1804 + 1.2604 x 0.68) = 4.22 + 0.1804 - 0.8571 = 3.5433.
    Day 2: 0.07 - (-0.1804 + 1.2604 x -0.13) = 0.07 + 0.1804 + 0.1639 = 0.4142. Sum 3.9575, stored as 3.958."""
    day1 = STEEL[0] - (A + B * MARKET[0])
    day2 = STEEL[1] - (A + B * MARKET[1])
    assert day1 == pytest.approx(3.5433, abs=1e-4) and day2 == pytest.approx(0.4142, abs=1e-4)
    event = next(e for e in studies[49]["events"] if e["trading_day"] == 20250210)
    assert event["label"] == "Steel and aluminum duties restored and raised"
    assert round(day1 + day2, 3) == event["cars"]["Steel"]["car"] == 3.958
    # The 12 industries put steel in Manufacturing, which moved 0.398 points, t 0.5.
    old = next(e for e in studies[12]["events"] if e["trading_day"] == 20250210)
    assert old["cars"]["Manuf"] == {"car": 0.398, "t": 0.5}


def test_the_hand_worked_figures_are_those_of_the_cached_returns():
    """Runs only where a refresh has left the French returns in the ignored cache (not in CI)."""
    from tariffatlas.paths import CACHE
    found = french.cached(CACHE / "french")
    if not found:
        pytest.skip("no French returns in .cache/french")
    dates, industries, market = found[49]
    i = events.event_index(dates, "2025-02-10")
    assert (int(dates[i - 130]), int(dates[i - 11])) == (20240802, 20250124)
    a, b, _, _, _ = events.market_model(industries["Steel"][i - 130:i - 10], market[i - 130:i - 10])
    assert (a, b) == (pytest.approx(A, abs=1e-6), pytest.approx(B, abs=1e-6))
    assert np.allclose(industries["Steel"][i:i + 2], STEEL) and np.allclose(market[i:i + 2], MARKET)


def test_a_refresh_on_the_cached_returns_gives_the_stored_49_files(studies, placebos):
    """Runs only where the French returns are in the ignored cache (not in CI)."""
    from tariffatlas.paths import CACHE
    found = french.cached(CACHE / "french")
    if not found:
        pytest.skip("no French returns in .cache/french")
    assert json.loads(json.dumps(market_refresh.compute_events(found[49], DATA))) == studies[49]
    assert json.loads(json.dumps(market_refresh.compute_placebo(found[49], DATA))) == placebos[49]


def test_the_corrections_run_over_all_196_averages_of_the_49(tests49, studies, placebos):
    """49 industries x 2 directions x 2 windows = 196 averages, against 48 for the 12."""
    assert len(tests49) == 196 and len(market_tests.tabulate(studies[12], placebos[12])) == 48
    raw = [r["p"] for r in tests49]
    assert [r["holm"] for r in tests49] == significance.holm(raw)
    assert [r["bh"] for r in tests49] == significance.bh(raw)
    # Healthcare after actions that raised duties: average 0.982 over 17 signing windows, t 5.14, p 0.0000991.
    # Holm multiplies the smallest p by the number of tests: 196 x 0.0000991 = 0.0194. Among 48 it would be 0.0048.
    first = tests49[0]
    assert (first["window"], first["direction"], first["industry"], first["events"]) == ("signing", "raise", "Hlth", 17)
    assert first["mean"] == pytest.approx(0.982, abs=5e-4) and first["t"] == pytest.approx(5.138, abs=5e-4)
    assert first["p"] == pytest.approx(9.913e-5, rel=1e-3)
    assert first["holm"] == pytest.approx(196 * first["p"]) == pytest.approx(0.0194, abs=1e-4)
    assert significance.holm([first["p"]] + [1.0] * 47)[0] == pytest.approx(0.0048, abs=1e-4)
    # Steel works in the ten days before actions that eased duties: p 0.0087, the fourth smallest. Benjamini-Hochberg
    # gives 0.0087 x 196 / 4 = 0.427 (0.105 among 48); Holm (196 - 3) x 0.0087 = 1.68, capped at 1.
    steel = tests49[3]
    assert (steel["window"], steel["direction"], steel["industry"]) == ("pre", "ease", "Steel")
    assert steel["p"] == pytest.approx(0.008714, abs=1e-6)
    assert steel["bh"] == pytest.approx(steel["p"] * 196 / 4) == pytest.approx(0.427, abs=1e-3)
    assert steel["holm"] == 1.0
    below = market_tests.count_below(tests49)
    assert (below["p"], below["holm"], below["bh"]) == (9, 1, 1)


def test_the_placebo_reading_of_the_49(placebos, tests49):
    """6 of the 98 signing-window averages passed 5% by the t test; placebo runs averaged 4.31, and 27.5% had 6 or
    more. Healthcare's average is beyond all but 0.4% of placebo averages, but that does not survive Holm over 196."""
    passed = placebos[49]["passed"]
    assert (passed["real"], passed["tested"], passed["mean"], passed["share_at_least_real"]) == (6, 98, 4.31, 0.275)
    first = tests49[0]
    assert (first["placebo"], first["placebo_holm"]) == (0.004, 0.772)
