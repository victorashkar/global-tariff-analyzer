import sys

import numpy as np
import pytest

from tariffatlas import events
from tariffatlas.paths import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from make_synthetic_returns import make, trading_days      # noqa: E402


def iso(day):
    s = str(day)
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:])


def test_market_model_by_hand():
    """x = 1,2,3  y = 2,4,7: slope 5/2, intercept 13/3 - 5 = -2/3, residuals 1/6,-1/3,1/6."""
    a, b, variance, _, _ = events.market_model(np.array([2.0, 4, 7]), np.array([1.0, 2, 3]))
    assert b == pytest.approx(2.5) and a == pytest.approx(-2 / 3)
    assert variance == pytest.approx(1 / 36 + 1 / 9 + 1 / 36)


def test_a_weekend_signing_moves_to_monday():
    dates = np.array([20250131, 20250203, 20250204])
    assert events.event_index(dates, "2025-02-01") == 1
    assert events.event_index(dates, "2025-02-04") == 2
    assert events.event_index(dates, "2025-03-20") is None
    assert events.event_index(dates, "2025-01-10") is None      # 21 days before the data starts


def test_exact_abnormal_return_when_the_fit_is_almost_perfect():
    dates = trading_days(200)
    rng = np.random.default_rng(3)
    market = rng.normal(0, 1, 200)
    industry = 1.5 * market + rng.normal(0, 1e-6, 200)
    industry[150] += 2.0
    industry[151] -= 0.5
    result = events.abnormal(dates, industry, market, 150)
    assert result["car"] == pytest.approx(1.5, abs=1e-4)
    assert result["beta"] == pytest.approx(1.5, abs=1e-4)


def test_too_little_history_or_missing_days_give_no_result():
    dates, series, market, _ = make(seed=1, days=300, events=1)
    assert events.abnormal(dates, series["Hit"], market, 50) is None
    broken = series["Hit"].copy()
    broken[150] = np.nan
    assert events.abnormal(dates, broken, market, 200) is None


def test_overlapping_windows_are_counted_once():
    assert events.spaced([10, 11, 12, 12, 30]) == [10, 12, 30]


def test_planted_effect_is_found_and_the_quiet_industry_is_not():
    dates, series, market, indices = make(seed=7, effect=-1.5)
    result = events.study(dates, series, market, [iso(dates[i]) for i in indices])
    hit, quiet = result["industries"]["Hit"], result["industries"]["Quiet"]
    assert hit["events"] == 12
    assert hit["mean_car"] == pytest.approx(-1.5, abs=0.6) and hit["t"] < -3
    assert abs(quiet["t"]) < 3


def test_the_error_bar_has_the_right_size():
    """On days without an effect, t should have a standard deviation close to 1."""
    dates, series, market, _ = make(seed=11, days=4000, events=1, effect=0)
    ts = [events.abnormal(dates, series["Quiet"], market, i)["t"] for i in range(200, 3900, 5)]
    assert np.std(ts) == pytest.approx(1.0, abs=0.08)


def test_events_outside_the_data_are_reported():
    dates, series, market, _ = make(seed=1)
    assert events.study(dates, series, market, ["2035-01-01"])["outside_data"] == 1
