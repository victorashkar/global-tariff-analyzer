"""The diversion and every-origin pages for Canada and Mexico with the USMCA claims off note 52's lists.

Before, both pages took half of the trade on a conditional list as meeting its condition (analysis.CONDITION_MET).
For Canada and Mexico that condition is entry free under USMCA, and the dbt mart usmca_claimed_share records, per
group, the share of the trade off the unconditional lists of US note 52 (scope note52) that met it.

Worked by hand for Canada, Stone and Glass, heading 9903.05.29 (+10 points), from the stored files:

    covered share by code (Comtrade 2023)         cover_high = 0.345378645, cover_low = 0   (covered_shares.csv)
    Census, Apr 2025 to Oct 2026, whole group     $13,659,479,081 claimed of $15,544,401,566 = 0.878739463
    Census, the same, off note 52's lists         $6,010,529,366.50 claimed of $6,369,576,528.50 = 0.943630921
                                                  (gold and other goods of 52(b) owe no country-wide duty, claimed
                                                  or not, so they are not in the share)

    extra rate, half met (before)    0.10 x 0.345378645 x (1 - 0.5)         = 0.017268932
    extra rate, claims (now)         0.10 x 0.345378645 x (1 - 0.943630921) = 0.001946868

Two-level CES (sigma 2.53, eta 1.53), Canada's imports M = $13,220,402,130 (WITS 2023) at 0%, the other origins'
R = $98,266,605,830 at r = 1.41% x $111,487,007,960 / R = 1.5997% (the rate that keeps the world average):

    k = 1 + extra;  s = M / (M + R (1 + r));  P = (s k^(1 - 2.53) + 1 - s)^(1 / (1 - 2.53))
    Canada's change = M (k^-2.53 P^(2.53 - 1.53) - 1);  the others' = R (P^(2.53 - 1.53) - 1)

    half met:  Canada -$535,367,929   others +$194,670,028
    claims:    Canada  -$61,906,570   others  +$22,322,269

The page's change for Canada in this group moves by $473,461,359 and the others' by -$172,347,759.
"""
import pytest

from tariffatlas import analysis, diversion, trade_shift

M, R, RATE_RATIO = 13220402130.0, 98266605830.0, 0.0141 * 111487007960.0 / 98266605830.0
COVER_HIGH, CLAIMED_OFF, CLAIMED_ALL = 0.345378645, 0.943630921, 0.878739463


def ces_by_hand(extra):
    k = 1 + extra
    share = M / (M + R * (1 + RATE_RATIO))
    index = (share * k ** (1 - 2.53) + 1 - share) ** (1 / (1 - 2.53))
    return M * (k ** -2.53 * index ** (2.53 - 1.53) - 1), R * (index ** (2.53 - 1.53) - 1)


def without_claims(store, call):
    claims, store.usmca_claims = store.usmca_claims, {}
    try:
        return call()
    finally:
        store.usmca_claims = claims


def stone(result):
    return next(g for g in result["groups"] if g["group"] == "Stone and Glass")


def test_the_mart_gives_the_share_off_note_52s_lists_and_it_is_not_the_whole_groups(store):
    off, whole = store.usmca_claimed("CAN", "note52")["Stone and Glass"], store.usmca_claimed("CAN")["Stone and Glass"]
    assert (off["claimed_usd"], off["imports_usd"], off["claimed_share"]) == (6010529366.5, 6369576528.5, CLAIMED_OFF)
    assert (whole["claimed_usd"], whole["imports_usd"], whole["claimed_share"]) == (13659479081.0, 15544401566.0,
                                                                                    CLAIMED_ALL)
    assert off["claimed_usd"] / off["imports_usd"] == pytest.approx(CLAIMED_OFF, abs=5e-10)
    assert off["months"] == whole["months"] == "2025-04 to 2026-10"


def test_canadas_diversion_page_changes_by_the_amounts_worked_out_by_hand(store):
    now = trade_shift.run(store, "CAN")
    before = without_claims(store, lambda: trade_shift.run(store, "CAN"))
    assert store.covered_shares("CAN", "9903.05.29")["Stone and Glass"]["covered_share"] == COVER_HIGH
    market = dict(trade_shift.markets_for(store, "CAN", "additive", 10.0, 0.75)[0])["Stone and Glass"]
    assert (market.target, market.rest, market.target_rate) == (M, R, 0.0)
    assert market.rest_rate == pytest.approx(RATE_RATIO, rel=1e-12)

    assert stone(before)["extra"] == pytest.approx(0.1 * COVER_HIGH * 0.5, abs=1e-12)
    assert stone(now)["extra"] == pytest.approx(0.1 * COVER_HIGH * (1 - CLAIMED_OFF), abs=1e-12)
    assert stone(now)["claimed_share"] == CLAIMED_OFF and stone(before)["claimed_share"] is None

    for result, extra, country, others in ((before, 0.017268932, -535367929, 194670028),
                                           (now, 0.001946868, -61906570, 22322269)):
        assert stone(result)["extra"] == pytest.approx(extra, abs=5e-10)
        by_hand = ces_by_hand(stone(result)["extra"])
        assert (round(by_hand[0]), round(by_hand[1])) == (country, others)
        assert stone(result)["ces"]["target"] == pytest.approx(by_hand[0], rel=1e-9)
        assert stone(result)["ces"]["rest"] == pytest.approx(by_hand[1], rel=1e-9)
    assert round(stone(now)["ces"]["target"] - stone(before)["ces"]["target"]) == 473461359
    assert round(stone(now)["ces"]["rest"] - stone(before)["ces"]["rest"]) == -172347759


@pytest.mark.parametrize("iso3", ["CAN", "MEX"])
def test_every_group_with_trade_off_the_lists_uses_its_own_claimed_share(store, iso3):
    result = trade_shift.run(store, iso3)
    claims = store.usmca_claimed(iso3, analysis.CLAIMS_OFF_LISTS)
    assert result["usmca"]["months"] == "2025-04 to 2026-10" and result["usmca"]["scope"] == "note52"
    for g in result["groups"]:
        if g["group"] in claims:
            assert g["claimed_share"] == claims[g["group"]]["claimed_share"]
    # Fuels lie wholly on 52(b) (crude oil, natural gas): nothing is left off the lists, so nothing is measured, and
    # the assumed half applies to a covered share of zero.
    assert result["usmca"]["assumed"] == ["Fuels"]
    assert next(g for g in result["groups"] if g["group"] == "Fuels")["covered"] == 0


def test_the_whole_diversion_totals_move_with_the_claims(store):
    """From scripts/results.py, section 8: Canada's CES loss falls from $25.68 billion to $12.62 billion and
    Mexico's from $40.88 billion to $23.96 billion, because more than half of their trade off the lists was claimed
    in every group but transport equipment."""
    for iso3, before_bn, now_bn in (("CAN", -25.68, -12.62), ("MEX", -40.88, -23.96)):
        now = trade_shift.run(store, iso3)["totals"]["ces"]["target"]
        before = without_claims(store, lambda: trade_shift.run(store, iso3))["totals"]["ces"]["target"]
        assert (round(before / 1e9, 2), round(now / 1e9, 2)) == (before_bn, now_bn)


def test_the_every_origin_page_gives_canada_and_mexico_the_same_reach_and_cites_the_months(store):
    heading = analysis.default_heading(store, "CAN")
    groups, _, _ = analysis.inbound_groups(store, "CAN", heading["kind"], heading["points"],
                                           analysis.excepted_groups(heading))
    g = next(g for g in groups if g["group"] == "Stone and Glass")
    assert analysis.covered(g, 0.75)[0] * g["extra_rate"] == pytest.approx(0.1 * COVER_HIGH * (1 - CLAIMED_OFF),
                                                                           abs=1e-12)
    result = trade_shift.every_origin(store)
    before = without_claims(store, lambda: trade_shift.every_origin(store))
    assert set(result["usmca"]) == {"CAN", "MEX"} and before["usmca"] == {}
    assert {u["months"] for u in result["usmca"].values()} == {"2025-04 to 2026-10"}
    change = {r["iso3"]: r["change"] for r in result["rows"]}
    was = {r["iso3"]: r["change"] for r in before["rows"]}
    # From scripts/results.py, section 8. With most of its conditional trade claimed, Canada's own duty is lighter
    # than most origins', and it gains from buyers turning away from the others.
    assert (round(was["CAN"] / 1e9, 2), round(change["CAN"] / 1e9, 2)) == (-12.09, 0.84)
    assert (round(was["MEX"] / 1e9, 2), round(change["MEX"] / 1e9, 2)) == (-19.76, -2.84)
    assert (round(before["change"] / 1e9, 2), round(result["change"] / 1e9, 2)) == (-231.75, -210.98)


def test_the_pages_and_exports_name_the_claimed_share_and_the_months(browser):
    page = browser.text("/diversion/CAN")
    assert "Meets USMCA" in page and "2025-04 to 2026-10" in page and "94.4%" in page
    assert "note 52&#39;s unconditional lists" in page or "note 52's unconditional lists" in page
    assert "Fuels had no such trade in those months" in page
    china = browser.text("/diversion/CHN")
    assert "Meets USMCA" not in china and "with half the trade on lists that have a condition" in china
    rows = browser.rows("/export/diversion/CAN.csv")
    glass = next(r for r in rows if r["product_group"] == "Stone and Glass" and r["method"] == "ces")
    assert (glass["usmca_claimed_share_off_note52"], glass["usmca_claims_months"]) == ("0.943630921",
                                                                                        "2025-04 to 2026-10")
    assert round(float(glass["extra_points_after_coverage"]), 4) == 0.1947
    every = browser.text("/diversion/every-origin")
    assert "except for Canada and Mexico" in every and "Canada 2025-04 to 2026-10" in every
    rows = {r["iso3"]: r for r in browser.rows("/export/diversion/every-origin.csv")}
    assert rows["CAN"]["usmca_claims_months"] == rows["MEX"]["usmca_claims_months"] == "2025-04 to 2026-10"
    assert rows["CHN"]["usmca_claims_months"] == ""
