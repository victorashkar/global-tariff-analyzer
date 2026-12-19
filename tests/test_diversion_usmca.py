"""The diversion and every-origin pages for Canada and Mexico with the USMCA claims off note 52's lists, read over
the latest 12 months as on the country page, beside every month pooled and the weighted window.

Before the claims, both pages took half of the trade on a conditional list as meeting its condition
(analysis.CONDITION_MET). For Canada and Mexico that condition is entry free under USMCA, and the dbt mart
usmca_claimed_share_recent records, per group and window of months, the share of the trade off the unconditional
lists of US note 52 (scope note52) that met it. The pages used to pool all 19 months; they now read the latest 12
(2025-11 to 2026-10), so the diversion pages and the country page agree on the same group.

1. Worked by hand from the stored monthly files: Canada, Transportation (HS 86 to 89), heading 9903.05.29 (+10
   points). Note 52's lists take none of it, but the passenger-vehicle list (heading 9903.94.01, US note 33(b))
   takes its cars and light trucks, which pay their own section 232 heading and no country-wide duty; a claim on
   them frees nothing, and nearly all are claimed but dutiable. So the share that meets the condition is read on the
   trade off the car list: chapters 86, 88 and 89 from data/census/usmca_monthly/ by 6-digit code, and chapter 87
   from data/census/usmca_monthly_hts10/ line by line, leaving out each line an entry of 9903.94.01 is a prefix of
   (claimed: program S or S+ on a rate provision that is not dutiable, the seed rate_provisions):

    month     imports ($)       claimed ($)      share
    2025-11   1,831,688,226     1,491,058,616    0.8140
    2025-12   3,141,218,854     2,739,021,682    0.8720
    ...
    2026-06   2,089,736,120     1,442,407,169    0.6902
    2026-10   1,988,409,561     1,314,153,134    0.6609

    latest 12 months   17,802,067,575 / 25,042,157,076 = 0.710883951   (2025-11 to 2026-10)
    all 19 months      29,330,500,719 / 39,564,999,046 = 0.741324439   (2025-04 to 2026-10)
    weighted           0.5 ^ (months before Oct 2026 / 6) on each month  = 0.705111947

   The whole group, cars included (every line of HS 86 to 89 in the 6-digit files), was 24,657,207,134 claimed of
   51,526,791,551 over the latest 12 months, 0.478531777: the share the pages read until the claims were read by
   10-digit line, when the claimed share and the share off the car list had to be taken as independent.

    covered share by code (Comtrade 2023): cover_high = 1, cover_low = 0 (all of it is on the USMCA condition)
    off the passenger-vehicle list (data/history/vehicles_wood_off_lists.csv): 0.401720224 of the group
    extra rate = 0.10 x 1 x (1 - claimed share off the car list) x 0.401720224
        latest 12 months   0.011614376   (0.020948433 with the whole group's share)
        all months         0.010391520
        weighted           0.011846249

   Two-level CES (sigma 2.53, eta 1.53), Canada's imports M = $65,234,383,980 (WITS 2023) at 0%, the other origins'
   R = $352,694,217,080 at r = 0.82% x $417,928,601,060 / R = 0.97167% (the rate that keeps the world average):

    k = 1 + extra;  s = M / (M + R (1 + r));  P = (s k^(1 - 2.53) + 1 - s)^(1 / (1 - 2.53))
    Canada's change = M (k^-2.53 P^(2.53 - 1.53) - 1);  the others' = R (P^(2.53 - 1.53) - 1)

    latest 12 months   Canada -$1,765,730,681   others +$626,406,245
    all months         Canada -$1,582,962,188   others +$561,179,405
    weighted           Canada -$1,800,304,483   others +$638,755,239

   The page differs from these by a few dollars at most: it reads the mart's share rounded to nine decimals.
   Claims fell through 2026, so the 12 months lose Canada $183 million more than pooling all 19. (With the whole
   group's share, before the 10-digit claims, the latest 12 months were -$3,137,135,625 and +$1,118,762,606; before
   cars left the country-wide duty, on 13 December 2026, -$7,433,971,719.)

2. Stone and Glass, the group the earlier version of this file worked by hand, keeps its all-months figures under
   window='all months' (0.949187052 off note 52's lists; the latest 12 months give 0.960920940; 0.949215940 and
   0.960963494 while the claims of the codes note 52 lists in part were spread over each code's dollars outside the
   13 claim chapters, 0.943630921 and 0.945910889 while those codes were taken off by an even split).
"""
import csv

import pytest

from tariffatlas import analysis, diversion, trade_shift
from tariffatlas.paths import DATA, ROOT

OFF_VEHICLES = 0.401720224
M, R, RATE_RATIO = 65234383980.0, 352694217080.0, 0.0082 * 417928601060.0 / 352694217080.0
STONE_M, STONE_R = 13220402130.0, 98266605830.0
STONE_RATIO = 0.0141 * 111487007960.0 / 98266605830.0
STONE_COVER, STONE_ALL_MONTHS, STONE_12 = 0.190370672, 0.949187052, 0.96092094


def ces_by_hand(extra, m=M, r=R, ratio=RATE_RATIO):
    k = 1 + extra
    share = m / (m + r * (1 + ratio))
    index = (share * k ** (1 - 2.53) + 1 - share) ** (1 / (1 - 2.53))
    return m * (k ** -2.53 * index ** (2.53 - 1.53) - 1), r * (index ** (2.53 - 1.53) - 1)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def transport_months():
    """[(month, imports, claimed)] of Canada's HS 86 to 89 off the passenger-vehicle list in every stored month:
    chapters 86, 88 and 89 by code, chapter 87 by 10-digit line, without the lines heading 9903.94.01 names."""
    kinds = {r["rate_provision"]: r["kind"] for r in read_csv(ROOT / "warehouse" / "seeds" / "rate_provisions.csv")}
    cars = [r["hts_prefix"] for r in read_csv(DATA / "hts" / "list_codes.csv") if r["heading"] == "9903.94.01"]
    out = []
    for path in sorted((DATA / "census" / "usmca_monthly").glob("*.csv")):
        imports = claimed = 0.0
        rows = [(r["hs6"], r) for r in read_csv(path) if r["partner"] == "CAN" and r["hs6"][:2] in ("86", "88", "89")]
        rows += [(r["hts10"], r) for r in read_csv(DATA / "census" / "usmca_monthly_hts10" / path.name)
                 if r["partner"] == "CAN" and r["hts10"][:2] == "87" and not any(r["hts10"].startswith(c) for c in cars)]
        for _, r in rows:
            imports += float(r["value_usd"])
            if r["program"] in ("S", "S+") and kinds[r["rate_provision"]] != "dutiable":
                claimed += float(r["value_usd"])
        out.append((path.stem, imports, claimed))
    return out


@pytest.fixture(scope="module")
def whole_transport_months():
    """[(month, imports, claimed)] of all of Canada's HS 86 to 89 in the 6-digit files, cars included."""
    kinds = {r["rate_provision"]: r["kind"] for r in read_csv(ROOT / "warehouse" / "seeds" / "rate_provisions.csv")}
    out = []
    for path in sorted((DATA / "census" / "usmca_monthly").glob("*.csv")):
        rows = [r for r in read_csv(path) if r["partner"] == "CAN" and "86" <= r["hs6"][:2] <= "89"]
        out.append((path.stem, sum(float(r["value_usd"]) for r in rows),
                    sum(float(r["value_usd"]) for r in rows
                        if r["program"] in ("S", "S+") and kinds[r["rate_provision"]] != "dutiable")))
    return out


def without_claims(store, call):
    claims, store.usmca_windows = store.usmca_windows, {}
    try:
        return call()
    finally:
        store.usmca_windows = claims


def group(result, name):
    return next(g for g in result["groups"] if g["group"] == name)


def test_canadas_transport_equipment_month_by_month_and_by_window(transport_months, whole_transport_months, store):
    assert len(transport_months) == 19 and transport_months[-12][0] == "2025-11"
    latest = transport_months[-12:]
    assert (sum(m[1] for m in latest), sum(m[2] for m in latest)) == (25042157076.0, 17802067575.0)
    assert (sum(m[1] for m in transport_months), sum(m[2] for m in transport_months)) == (39564999046.0,
                                                                                           29330500719.0)
    weights = [0.5 ** ((len(transport_months) - 1 - k) / 6) for k in range(len(transport_months))]
    weighted = sum(w * m[2] for w, m in zip(weights, transport_months)) / \
        sum(w * m[1] for w, m in zip(weights, transport_months))
    by_hand = {"latest 12 months": 17802067575 / 25042157076, "all months": 29330500719 / 39564999046,
               "weighted": weighted}
    for window, share in by_hand.items():
        row = store.usmca_recent("CAN", "note52", window)["Transportation"]
        assert row["claimed_share"] == pytest.approx(share, abs=5e-10)
        # Note 52's lists take none of it: off them and off the car list is off the car list alone.
        assert row["imports_usd"] == store.usmca_recent("CAN", "9903.94.01", window)["Transportation"]["imports_usd"]
    assert round(by_hand["weighted"], 9) == 0.705111947
    # The whole group, cars included, is the scope 'all', as the 6-digit files add it up.
    whole = whole_transport_months[-12:]
    row = store.usmca_recent("CAN", "all", "latest 12 months")["Transportation"]
    assert (row["imports_usd"], row["claimed_usd"]) == (sum(m[1] for m in whole), sum(m[2] for m in whole)) == (
        51526791551.0, 24657207134.0)


def test_canadas_diversion_page_for_transport_equipment_under_each_window(store):
    result = trade_shift.run(store, "CAN")
    assert store.covered_shares("CAN", "9903.05.29")["Transportation"]["covered_share"] == 1.0
    market = dict(trade_shift.markets_for(store, "CAN", "additive", 10.0, 0.75)[0])["Transportation"]
    assert (market.target, market.rest, market.target_rate) == (M, R, 0.0)
    assert market.rest_rate == pytest.approx(RATE_RATIO, rel=1e-12)
    windows = {w["window"]: w for w in result["usmca_windows"]}
    assert [w["window"] for w in result["usmca_windows"]] == ["all months", "latest 12 months", "weighted"]
    assert [w["used"] for w in result["usmca_windows"]] == [False, True, False]
    assert group(result, "Transportation") is windows["latest 12 months"]["groups"]["Transportation"]
    assert store.vehicles_wood("CAN")["Transportation"]["off_lists_share"] == OFF_VEHICLES
    for window, extra, country, others in (("latest 12 months", 0.011614376, -1765730681, 626406245),
                                           ("all months", 0.010391520, -1582962188, 561179405),
                                           ("weighted", 0.011846249, -1800304483, 638755239)):
        g = windows[window]["groups"]["Transportation"]
        assert g["extra"] == pytest.approx(extra, abs=5e-10)
        assert [round(x) for x in ces_by_hand(0.10 * (1 - g["claimed_share"]) * OFF_VEHICLES)] == [
            pytest.approx(country, abs=10), pytest.approx(others, abs=10)]
        assert g["ces"]["target"] == pytest.approx(country, abs=10)
        assert g["ces"]["rest"] == pytest.approx(others, abs=10)
    assert round(windows["latest 12 months"]["groups"]["Transportation"]["ces"]["target"]
                 - windows["all months"]["groups"]["Transportation"]["ces"]["target"], -6) == -183e6


def test_stone_and_glass_keeps_its_all_months_figures_under_that_window(store):
    """The amounts the earlier version of this file worked by hand, now under window='all months'."""
    before = without_claims(store, lambda: trade_shift.run(store, "CAN"))
    pooled = trade_shift.run(store, "CAN", window="all months")
    now = trade_shift.run(store, "CAN")
    assert group(before, "Stone and Glass")["extra"] == pytest.approx(0.1 * STONE_COVER * 0.5, abs=1e-12)
    assert group(pooled, "Stone and Glass")["claimed_share"] == STONE_ALL_MONTHS
    assert group(now, "Stone and Glass")["claimed_share"] == STONE_12
    for result, country, others in ((before, -298884407, 108222584), (pooled, -30809566, 11103271)):
        by_hand = ces_by_hand(group(result, "Stone and Glass")["extra"], STONE_M, STONE_R, STONE_RATIO)
        assert (round(by_hand[0]), round(by_hand[1])) == (country, others)
        assert group(result, "Stone and Glass")["ces"]["target"] == pytest.approx(by_hand[0], rel=1e-9)
    assert group(now, "Stone and Glass")["extra"] == pytest.approx(0.1 * STONE_COVER * (1 - STONE_12), abs=1e-12)


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
def test_every_group_with_trade_off_the_lists_uses_its_own_claimed_share_of_the_latest_12_months(store, iso3):
    result = trade_shift.run(store, iso3)
    claims = store.usmca_recent(iso3, analysis.CLAIMS_OFF_LISTS, "latest 12 months")
    assert result["usmca"]["months"] == "2025-11 to 2026-10" and result["usmca"]["scope"] == "note52"
    assert result["usmca"]["window"] == analysis.SCENARIO_WINDOW == "latest 12 months"
    assert result["usmca"]["citation"]["file"] == "data/history/usmca_claimed_share_recent.csv"
    for g in result["groups"]:
        if g["group"] in claims:
            assert g["claimed_share"] == claims[g["group"]]["claimed_share"]
    # Fuels lie wholly on 52(b) (crude oil, natural gas): nothing is left off the lists, so nothing is measured, and
    # the assumed half applies to a covered share of zero.
    assert result["usmca"]["assumed"] == ["Fuels"]
    assert group(result, "Fuels")["covered"] == 0
    # The share over the page's groups is dollars over dollars of the mart's rows (Metals, kept out by the
    # section 232 exception heading, is not among them).
    rows = [claims[g["group"]] for g in result["groups"] if g["group"] in claims]
    assert "Metals" not in {g["group"] for g in result["groups"]}
    assert result["usmca"]["share"] == pytest.approx(sum(r["claimed_usd"] for r in rows) /
                                                     sum(r["imports_usd"] for r in rows), rel=1e-12)


def test_the_whole_diversion_totals_under_each_window(store):
    """From scripts/results.py, section 8, CES change for the country in billions: with no claims, Canada -20.48 and
    Mexico -33.65; with the claims of all 19 months -6.05 and -14.11; of the latest 12 months -6.49 and -15.48;
    weighted -6.86 and -15.07, with the covered share of all 97 chapters measured by 10-digit line (with the 13 claim
    chapters alone by line: -20.75, -6.09, -6.53, -6.90 and -33.77, -14.13, -15.50, -15.08; with them split
    evenly over each code's subheadings: -20.69, -6.07, -6.51, -6.87 and -33.74, -14.11, -15.48, -15.06; read by line
    in chapters 44, 87 and 94 alone: -6.05, -6.50, -6.86 and -14.13, -15.50,
    -15.08). Canada's claims fell, so more trade pays the duty; Mexico's weighted window sits above
    its latest 12 months (October 2026 was claimed more than the months before it). Before the claims were read by
    10-digit line, off the car and wood lists: -8.04, -8.62, -9.09 and -16.61, -17.53, -17.68. (Before cars and wood
    products left the country-wide duty: -25.68, -12.62, -13.31, -14.04 and -40.88, -23.96, -25.42, -25.62.)"""
    expected = {"CAN": (-20.48, -6.05, -6.49, -6.86, 85.1), "MEX": (-33.65, -14.11, -15.48, -15.07, 77.4)}
    for iso3, (none, pooled, latest, weighted, share) in expected.items():
        result = trade_shift.run(store, iso3)
        windows = {w["window"]: w for w in result["usmca_windows"]}
        before = without_claims(store, lambda: trade_shift.run(store, iso3))
        assert before["usmca"] is None and before["usmca_windows"] is None
        assert round(before["totals"]["ces"]["target"] / 1e9, 2) == none
        assert round(result["totals"]["ces"]["target"] / 1e9, 2) == latest
        assert [round(windows[w]["totals"]["ces"]["target"] / 1e9, 2)
                for w in ("all months", "latest 12 months", "weighted")] == [pooled, latest, weighted]
        assert round(windows["latest 12 months"]["share"] * 100, 1) == share
    canada = {w["window"]: w for w in trade_shift.run(store, "CAN")["usmca_windows"]}
    assert canada["all months"]["share"] > canada["latest 12 months"]["share"] > canada["weighted"]["share"]


def test_the_every_origin_page_reads_the_latest_12_months_and_shows_the_other_windows(store):
    heading = analysis.default_heading(store, "CAN")
    groups, _, _ = analysis.inbound_groups(store, "CAN", heading["kind"], heading["points"],
                                           analysis.excepted_groups(heading))
    g = next(g for g in groups if g["group"] == "Stone and Glass")
    assert analysis.covered(g, 0.75)[0] * g["extra_rate"] == pytest.approx(0.1 * STONE_COVER * (1 - STONE_12),
                                                                           abs=1e-12)
    result = trade_shift.every_origin(store)
    before = without_claims(store, lambda: trade_shift.every_origin(store))
    assert set(result["usmca"]) == {"CAN", "MEX"} and before["usmca"] == {} and before["usmca_windows"] is None
    assert {u["months"] for u in result["usmca"].values()} == {"2025-11 to 2026-10"}
    change = {r["iso3"]: r["change"] for r in result["rows"]}
    was = {r["iso3"]: r["change"] for r in before["rows"]}
    assert (round(was["CAN"] / 1e9, 2), round(change["CAN"] / 1e9, 2)) == (-9.13, 4.64)
    assert (round(was["MEX"] / 1e9, 2), round(change["MEX"] / 1e9, 2)) == (-16.63, 1.40)
    assert (round(before["change"] / 1e9, 2), round(result["change"] / 1e9, 2)) == (-204.65, -182.33)
    # From scripts/results.py, section 8. Canada and Mexico gain under every window now that their cars pay no
    # country-wide duty and the claims are read off the car list (before the 10-digit claims: Canada +2.58 and
    # Mexico -0.49 over the latest 12 months, all imports -185.29).
    windows = {w["window"]: w for w in result["usmca_windows"]}
    assert [(w, round(windows[w]["origins"]["CAN"]["change"] / 1e9, 2), round(windows[w]["origins"]["MEX"]["change"] / 1e9, 2),
             round(windows[w]["change"] / 1e9, 2)) for w in ("all months", "latest 12 months", "weighted")] == [
        ("all months", 5.00, 2.74, -181.08), ("latest 12 months", 4.64, 1.40, -182.33),
        ("weighted", 4.21, 1.83, -182.29)]
    assert windows["latest 12 months"]["used"] and windows["latest 12 months"]["origins"]["CAN"]["change"] == change["CAN"]
    assert round(windows["latest 12 months"]["origins"]["CAN"]["share"] * 100, 1) == 85.1


def test_the_pages_and_exports_name_the_windows_shares_and_changes(browser):
    page = browser.text("/diversion/CAN")
    assert "Meets USMCA, latest 12 months" in page and "2025-11 to 2026-10" in page and "96.1%" in page
    assert "note 52&#39;s unconditional lists" in page or "note 52's unconditional lists" in page
    assert "Fuels had no such trade in those months" in page
    assert 'id="usmca-windows"' in page and "latest 12 months (2025-11 to 2026-10), used above" in page
    assert "all months (2025-04 to 2026-10)" in page and "half-life 6 months" in page
    assert "-$6.5 billion" in page and "-$6.1 billion" in page and "-$6.9 billion" in page
    assert "read line by line from Census&#39;s monthly files by 10-digit number" in page or \
        "read line by line from Census's monthly files by 10-digit number" in page
    china = browser.text("/diversion/CHN")
    assert "Meets USMCA" not in china and "with half the trade on lists that have a condition" in china
    assert 'id="usmca-windows"' not in china
    rows = browser.rows("/export/diversion/CAN.csv")
    transport = next(r for r in rows if r["product_group"] == "Transportation" and r["method"] == "ces")
    assert (transport["usmca_claimed_share_off_note52"], transport["usmca_claims_months"],
            transport["usmca_claims_window"]) == ("0.710883951", "2025-11 to 2026-10", "latest 12 months")
    assert (transport["usmca_claimed_share_latest_12_months"], transport["usmca_claimed_share_all_months"],
            transport["usmca_claimed_share_weighted"]) == ("0.710883951", "0.741324439", "0.705111947")
    assert transport["change_for_country_usd"] == transport["change_for_country_usd_latest_12_months"]
    for window, country, others in (("latest_12_months", -1765730681, 626406245),
                                    ("all_months", -1582962188, 561179405), ("weighted", -1800304483, 638755239)):
        assert int(transport["change_for_country_usd_%s" % window]) == pytest.approx(country, abs=10)
        assert int(transport["change_for_others_usd_%s" % window]) == pytest.approx(others, abs=10)
    china_rows = browser.rows("/export/diversion/CHN.csv")
    assert {r["usmca_claimed_share_all_months"] for r in china_rows} == {""}

    every = browser.text("/diversion/every-origin")
    assert "except for Canada and Mexico" in every and "Canada 2025-11 to 2026-10" in every
    assert 'id="usmca-windows"' in every and "latest 12 months (2025-11 to 2026-10), used here" in every
    rows = {r["iso3"]: r for r in browser.rows("/export/diversion/every-origin.csv")}
    assert rows["CAN"]["usmca_claims_months"] == rows["MEX"]["usmca_claims_months"] == "2025-11 to 2026-10"
    assert rows["CAN"]["usmca_claims_window"] == "latest 12 months"
    assert rows["CHN"]["usmca_claims_months"] == rows["CHN"]["change_usd_all_months"] == ""
    assert [round(int(rows["CAN"]["change_usd_%s" % w]) / 1e9, 2) for w in ("latest_12_months", "all_months",
                                                                            "weighted")] == [4.64, 5.00, 4.21]
    assert rows["CAN"]["change_usd"] == rows["CAN"]["change_usd_latest_12_months"]
    assert rows["MEX"]["usmca_claimed_share_latest_12_months"] == "0.774382195"


def test_another_window_is_the_same_scenario_with_only_the_claims_changed(store):
    """China has no USMCA claims: its page is the same whatever the window."""
    assert trade_shift.run(store, "CHN", window="weighted")["totals"] == trade_shift.run(store, "CHN")["totals"]
    assert trade_shift.run(store, "CHN")["usmca_windows"] is None
    assert diversion.SIGMA == 2.53 and diversion.ETA == 1.53


def test_the_worked_example_doc_gives_the_pages_figures(store, transport_months):
    """The doc works from the shares summed out of the monthly files; the page reads the mart's, rounded to nine
    decimals, and lands within $10."""
    doc = (ROOT / "docs" / "WORKED_EXAMPLE_DIVERSION.md").read_text(encoding="utf-8")
    section = doc.split("## With real data: Canada's transport equipment")[1]
    windows = {w["window"]: w for w in trade_shift.run(store, "CAN")["usmca_windows"]}
    weights = [0.5 ** ((len(transport_months) - 1 - k) / 6) for k in range(len(transport_months))]
    shares = {"latest 12 months": sum(m[2] for m in transport_months[-12:]) / sum(m[1] for m in transport_months[-12:]),
              "all months": sum(m[2] for m in transport_months) / sum(m[1] for m in transport_months),
              "weighted": sum(w * m[2] for w, m in zip(weights, transport_months)) /
              sum(w * m[1] for w, m in zip(weights, transport_months))}
    for label, window in (("Latest 12 months (used)", "latest 12 months"), ("All months", "all months"),
                          ("Weighted", "weighted")):
        extra = 0.10 * (1 - shares[window]) * OFF_VEHICLES
        by_hand = ces_by_hand(extra)
        line = "| %s | %.3f | -$%s | +$%s |" % (label, extra * 100, format(round(-by_hand[0]), ","),
                                                 format(round(by_hand[1]), ","))
        assert line in section
        g = windows[window]["groups"]["Transportation"]
        assert abs(g["ces"]["target"] - by_hand[0]) < 10 and abs(g["ces"]["rest"] - by_hand[1]) < 10
    assert "| Latest 12, November 2025 to October 2026 (used) | $17,802,067,575 | $25,042,157,076 | 71.09% |" in section
    assert "from $6.05 billion\nto $6.49 billion" in section
    assert [round(-windows[w]["totals"]["ces"]["target"] / 1e9, 2) for w in ("all months", "latest 12 months")] == \
        [6.05, 6.49]
