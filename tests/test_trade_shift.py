import pytest

from tariffatlas import diversion, trade_shift
from tariffatlas.store import US, WORLD


def test_markets_use_the_stored_tables(store):
    markets = dict(trade_shift.markets_for(store, "CHN", "additive", 10, 0.5)[0])
    row, world = store.table(US, "CHN").rows["Metals"], store.table(US, WORLD).rows["Metals"]
    metals = markets["Metals"]
    assert metals.target == row["import_kusd"] * 1000
    assert metals.target + metals.rest == pytest.approx(world["import_kusd"] * 1000)
    # China's covered share of Metals from trade by code replaces the 50% passed in: high - 0.5 x (high - low).
    shares = store.covered_shares("CHN", "9903.05.31")["Metals"]
    reach = shares["covered_share"] - 0.5 * (shares["covered_share"] - shares["covered_share_if_conditions_met"])
    assert metals.extra == pytest.approx(0.10 * reach) and 0 < reach < 1
    average = (metals.target * metals.target_rate + metals.rest * metals.rest_rate) / (metals.target + metals.rest)
    assert average == pytest.approx(world["ahs_weighted"] / 100)


def test_no_country_sells_more_than_the_world_total(store):
    for iso3 in store.countries:
        if store.gap(US, iso3) is None:
            _, skipped = trade_shift.markets_for(store, iso3, "additive", 10, 1)
            assert not any("exceed" in why for _, why in skipped), iso3


def test_totals_are_the_sum_of_the_groups(store):
    result = trade_shift.run(store, "CHN", points=25)
    for method in diversion.METHODS:
        for field in ("target", "rest", "total"):
            assert result["totals"][method][field] == pytest.approx(sum(g[method][field] for g in result["groups"]))


def test_diversion_matters_more_for_a_big_supplier(store):
    """The single elasticity and CES agree for a small origin and part ways for a large one."""
    def gap(iso3):
        totals = trade_shift.run(store, iso3, points=25)["totals"]
        return 1 - totals["ces"]["target"] / totals["single"]["target"]
    assert gap("ALB") < 0.01 < gap("CHN")


def test_a_country_without_a_table_or_trade_by_code_gives_the_reason(store):
    assert "publishes no table" in trade_shift.run(store, "GUM")["problem"]


def test_taiwan_has_no_wits_table_but_gets_its_groups_from_trade_by_code(store):
    """WITS has no US tariff averages for Taiwan, so its groups are its US imports by code from covered_shares.csv
    at the ordinary rate weighted by its own trade, rates per unit included as ad valorem equivalents
    (ordinary_rates.csv). Its heading 9903.05.76 is 10% in total. Footwear's MFN rate weighted over all origins is
    11.95%, above 10, so the duty would add nothing there; over Taiwan's own footwear it is 4.936210% with the AVEs
    by code (4.593965% on the ad valorem lines alone) and 5.217547% with those by subheading, which the scenario
    takes because they cover 97.1% of the group's trade against 96.0% by code (scenario_basis). So 9903.05.76 adds
    10 - 5.217547 = 4.782453 points."""
    result = trade_shift.run(store, "TWN")
    assert result["problem"] is None and result["source"] == "trade by code" and result["code_year"] == 2023
    groups = {g["group"]: g for g in result["groups"]}
    assert groups["Mach and Elec"]["imports"] == store.covered_shares("TWN", "9903.05.76")["Mach and Elec"]["imports_usd"]
    assert groups["Footwear"]["extra"] == pytest.approx(0.04782453)
    assert "Metals" in dict(result["skipped"])                      # 9903.05.90 keeps metals out


def test_every_origin_adds_up_and_loses_trade(store):
    result = trade_shift.every_origin(store)
    assert result["change"] == pytest.approx(sum(r["change"] for r in result["rows"]) + result["rest"]["change"])
    assert result["before"] == pytest.approx(store.table(US, WORLD).rows["All Products"]["import_kusd"] * 1000,
                                             rel=0.01)
    assert result["change"] < 0 and result["rows"][0]["heading"] is not None


def test_origins_without_a_duty_gain_when_buyers_switch_more_easily_than_they_stop(store):
    rows = trade_shift.every_origin(store)["rows"]
    free = [r for r in rows if r["heading"] is None and r["before"] > 1e9]
    assert free and all(r["change"] > 0 for r in free)


def test_the_coverage_assumption_reaches_only_origins_without_covered_shares(store):
    """With the assumed share at 0, only the origins whose covered shares are stored still face a duty."""
    result = trade_shift.every_origin(store, coverage=0)
    by_code = set(result["covered_by_code"])
    assert by_code == set(store.covered_partners())
    # Four origins on covered shares still gain: so little of their trade is under their duty that the trade turned
    # away from the others outweighs it. From data/comtrade/covered_shares.csv (imports x covered share, summed over
    # the groups): Libya (its crude oil is off the lists) and Russia; and Canada and Mexico, whose trade on the USMCA
    # condition meets it in the share Census recorded as claimed off note 52's lists and off the car and wood lists
    # (read by 10-digit line in the 13 chapters of census.CLAIM_CHAPTERS, as is the covered share there since its codes
    # are measured by their 10-digit lines): Canada's duty reaches $27.7 billion of its $395.3 billion (7.0%; $27.6
    # billion with the even split, $37.2 billion while its cars, claimed but dutiable, lowered the share of the trade
    # off the car list) and it gains $4.59 billion ($4.61 billion with the even split); Mexico's reaches $69.1 billion
    # of $461.4 billion (15.0%; $69.0 billion with the even split, $78.9 billion before) and it gains $1.38 billion
    # ($1.39 billion with the even split), where it lost $487 million. (Read by line in chapters 44, 87 and 94 alone:
    # $27.5 and $69.1 billion reached, gains of $4.63 and $1.38 billion.) Slovenia loses $8.7 million. Slovakia gains too since its cars
    # pay their own section 232 heading and no country-wide duty: 98.0% of its $6.65 billion of transport equipment is
    # on the car list (data/history/vehicles_wood_off_lists.csv), so its duty reaches $1.47 billion of its $8.35
    # billion (17.7%), and it gains $9.4 million (fewer buyers turn from Canada and Mexico now that they lose less).
    gainers = {r["iso3"] for r in result["rows"] if r["iso3"] in by_code and r["change"] >= 0}
    assert gainers == {"CAN", "LBY", "MEX", "RUS", "SVK"}
    rows = {r["iso3"]: r for r in result["rows"]}
    assert round(rows["SVK"]["change"] / 1e5) == 94
    # Canada $4.64 and Mexico $1.40 billion since every chapter's covered share and the claims of the codes note 52
    # lists in part are read by line ($4.63 with those claims spread over each code's dollars; $4.59 and $1.38 before
    # the covered share of every chapter)
    assert round(rows["CAN"]["change"] / 1e7) == 464 and round(rows["MEX"]["change"] / 1e7) == 140
    assert all(r["change"] > 0 for r in result["rows"] if r["iso3"] not in by_code and r["before"] > 1e9)


def test_taiwan_joins_the_every_origin_scenario_with_its_share(store):
    result = trade_shift.every_origin(store)
    taiwan = next(r for r in result["rows"] if r["iso3"] == "TWN")
    assert result["from_code_trade"] == ["TWN"] and "TWN" not in result["without"]
    assert taiwan["source"] == "trade by code" and taiwan["heading"]["htsno"] == "9903.05.76"
    assert taiwan["change"] < 0 and taiwan["before"] > 80e9


def test_canada_and_mexico_are_flagged_for_their_own_exceptions(store):
    assert {"CAN", "MEX"} <= set(trade_shift.every_origin(store)["own_exceptions"])
