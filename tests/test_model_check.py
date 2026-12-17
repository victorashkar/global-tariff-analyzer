import subprocess
import sys
from pathlib import Path

import pytest

from tariffatlas import model_check, recorded

ROOT = Path(__file__).resolve().parent.parent


class Tiny:
    """Recorded imports typed in by hand: the world grows 10%."""
    us_imports = {"WLD": {2024: 1000.0, 2025: 1100.0},
                  "AAA": {2024: 200.0, 2025: 180.0},     # -10%
                  "BBB": {2024: 100.0, 2025: 120.0},     # +20%
                  "CCC": {2024: 100.0, 2025: 105.0},     # +5%
                  "EEE": {2024: 10.0, 2025: 30.0}}       # too small to count

    def name(self, iso3):
        return iso3


# The model: all imports 300 -> 285, which is -5%. DDD has no imports in the model and is left out.
MODEL = {"before": 300.0, "change": -15.0,
         "rows": [{"iso3": "AAA", "before": 100.0, "change": -20.0},
                  {"iso3": "BBB", "before": 100.0, "change": -5.0},
                  {"iso3": "CCC", "before": 100.0, "change": 10.0},
                  {"iso3": "DDD", "before": 0.0, "change": 0.0}]}


def test_ranks_share_ties():
    assert model_check.order_ranks([10, 20, 20, 5]) == [2.0, 3.5, 3.5, 1.0]


def test_spearman_worked_by_hand():
    # Ranks 1,2,3,4 against 1,3,2,4: squared differences add to 2, so rho = 1 - 6 * 2 / (4 * 15) = 0.8.
    # t = 0.8 * sqrt(2 / 0.36) = 1.886 on 2 degrees of freedom, where p = 1 - t / sqrt(2 + t^2) = 0.2.
    r, p = model_check.spearman([1, 2, 3, 4], [1, 3, 2, 4])
    assert r == pytest.approx(0.8)
    assert p == pytest.approx(0.2)


def test_spearman_of_a_list_that_does_not_vary_is_none():
    assert model_check.spearman([1, 1, 1], [1, 2, 3]) == (None, None)


def test_compare_worked_by_hand():
    check = model_check.compare(MODEL, recorded.shift(Tiny(), 2024, 2025), smallest=50)
    assert [p["iso3"] for p in check["pairs"]] == ["AAA", "BBB", "CCC"]      # EEE too small, DDD not in the model
    assert (check["model_pct"], check["record_pct"]) == (-5.0, 10.0)
    # Predicted -20, -5, +10 rank 1, 2, 3; recorded -10, +20, +5 rank 1, 3, 2.
    # rho = 1 - 6 * 2 / (3 * 8) = 0.5; t = 0.5 * sqrt(1 / 0.75) = 0.577 on 1 degree of freedom,
    # where p = 1 - 2 / pi * atan(t) = 1 - 2 / pi * pi / 6 = 2 / 3.
    assert check["spearman"] == pytest.approx(0.5)
    assert check["p"] == pytest.approx(2 / 3)
    # AAA: model below -5 and record below +10, a hit. BBB: -5 is not below -5 and +20 is not below +10, a hit.
    # CCC: the model says it gains ground (+10 > -5) but it grew 5%, less than the world's 10%: a miss.
    assert check["hits"] == 2
    ccc = check["pairs"][2]
    assert (ccc["model_says_loses"], ccc["record_says_lost"]) == (False, True)


def test_too_few_origins_are_refused():
    with pytest.raises(ValueError):
        model_check.compare(MODEL, recorded.shift(Tiny(), 2024, 2025), smallest=150)


def test_the_stored_data_gives_the_readme_figures(store):
    check = model_check.run(store)
    # Taiwan joined the every-origin model through its trade by code. The 63 partners merged on 12 December 2026 each
    # sold the US less than $5 bn in 2024, so they are in the model but not among the origins compared.
    assert check["n"] == 58
    assert check["hits"] == 28                      # 86 partners on covered shares (84 with 154, 81 with 99, 36 with 40)
    assert sum(p["record_says_lost"] for p in check["pairs"]) == 36
    # -0.148 (p 0.27), 30 hits and -6.71% before cars and wood left the country-wide duty; -0.143 (p 0.28) and -7.31% with half the USMCA condition met; -6.66% with the claims of all 19 months pooled
    # -0.269, 29 hits and -5.85% before the USMCA claims were read off the car and wood lists by 10-digit line
    assert round(check["spearman"], 3) == -0.264
    assert round(check["p"], 2) == 0.04
    # -5.76% while the covered shares outside the 13 claim chapters were split evenly over each code's subheadings
    assert round(check["model_pct"], 2) == -5.75 and round(check["record_pct"], 2) == 4.54


def test_the_results_script_prints_them():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "results.py")], capture_output=True, text=True,
                         check=True).stdout
    assert "Gained or lost ground as the model said: 28 of 58" in out
    assert "Spearman rank correlation, predicted vs recorded % change: -0.264 (p = 0.04)" in out
    assert "Partners with trade by code: 217 (9 before); every-origin rows on covered shares: 86" in out
    assert ("Codes alone more than 5% short of the IMF total, 2023: 42; chapter 99 closes the gap of 34: "
            "IRL, CHE, GBR, SGP, NLD, AUS, CRI,") in out
    assert "Codes and chapter 99 at CIF flagged beyond 5%: 57, 0 of them below the IMF total: CHL 107.0%, TUR 106.6%" in out
    assert ("Codes and chapter 99 at FOB flagged beyond 5%: 5, 4 of them below the IMF total: AUS 93.2%, SRB 112.9%, "
            "WSM 92.1%, SLB 94.6%, PLW 94.8%") in out
    assert "after Holm 0, after Benjamini-Hochberg 0" in out
    assert "simple 3.99%, trade-weighted 0.98%; US MFN over all origins, weighted: 2.59% (WITS 2023)" in out
