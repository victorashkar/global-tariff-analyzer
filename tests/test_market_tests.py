import json
from statistics import mean

import pytest

from tariffatlas import market_tests
from tariffatlas.paths import DATA

MARKET = json.loads((DATA / "markets" / "event_study.json").read_text())


def test_values_are_the_ones_behind_the_stored_average():
    """The stored per-event returns are rounded to three digits, so their mean can differ by 0.0005."""
    for direction, block in MARKET["directions"].items():
        for industry, stored in block["industries"].items():
            values = market_tests.event_values(MARKET, direction, industry)
            assert len(values) == stored["events"]
            assert mean(values) == pytest.approx(stored["mean_car"], abs=6e-4)


def test_pre_event_values_are_the_ones_behind_the_stored_average():
    for direction, block in MARKET["pre_event"]["directions"].items():
        for industry, stored in block["industries"].items():
            values = market_tests.event_values(MARKET, direction, industry, "pre")
            assert len(values) == stored["events"] == len(block["used_days"])
            assert mean(values) == pytest.approx(stored["mean_car"], abs=6e-4)


def test_every_average_is_tested_once_and_corrections_span_both_windows():
    rows = market_tests.tabulate(MARKET)
    assert len(rows) == 48 == len({(r["window"], r["direction"], r["industry"]) for r in rows})
    assert rows[0]["holm"] == pytest.approx(min(1, 48 * rows[0]["p"]))
    smallest = min(rows, key=lambda r: r["calendar_p"])
    assert smallest["calendar_holm"] == pytest.approx(min(1, 48 * smallest["calendar_p"]))
    for row in rows:
        assert row["p"] <= row["bh"] <= row["holm"]
        # Benjamini-Hochberg multiplies by m / rank, which can land a rounding step below the p itself.
        assert row["calendar_p"] <= row["calendar_bh"] + 1e-12 and row["calendar_bh"] <= row["calendar_holm"]
        # No shared days in the signing window, so the adjusted t is the t test there.
        if row["window"] == "signing":
            assert row["adjusted_t"] == pytest.approx(row["t"]) and row["shared"] == 0


def test_two_events_on_one_day_count_once():
    market = {"events": [{"direction": "raise", "trading_day": 1, "cars": {"A": {"car": 1.0}}},
                         {"direction": "raise", "trading_day": 1, "cars": {"A": {"car": 1.0}}},
                         {"direction": "raise", "trading_day": 2, "cars": {"A": None}},
                         {"direction": "ease", "trading_day": 1, "cars": {"A": {"car": 9.0}}}],
              "directions": {"raise": {"used_days": [1, 2]}}}
    assert market_tests.event_values(market, "raise", "A") == [1.0]


def test_count_below_by_hand():
    rows = [{"p": 0.01, "sign": 0.2, "rank": 0.04, "bh": 0.05, "holm": 0.06}]
    assert market_tests.count_below(rows) == {"p": 1, "sign": 0, "rank": 1, "bh": 0, "holm": 0}
