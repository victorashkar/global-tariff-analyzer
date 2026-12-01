import pytest

from tariffatlas import structure
from tariffatlas.sources.wits import STAGE_GROUPS
from tariffatlas.store import US, WORLD


def test_summary_by_hand():
    """Half the trade at 0% and half at 20%: average 10, TRI sqrt(0.5 x 400) = 14.142, spread 10."""
    s = structure.summary([("A", 50.0, 0.0), ("B", 50.0, 20.0)])
    assert s["average"] == 10 and s["tri"] == pytest.approx(14.1421, abs=1e-4) and s["spread"] == pytest.approx(10)
    assert s["peaks"] == ["B"] and s["peak_share"] == 0.5 and s["highest"][0] == "B"


def test_a_uniform_tariff_has_no_spread_and_equals_its_index():
    s = structure.summary([("A", 10.0, 7.0), ("B", 90.0, 7.0)])
    assert s["tri"] == pytest.approx(7) and s["spread"] == pytest.approx(0, abs=1e-6)


def test_the_index_is_the_average_and_the_spread_combined_for_every_table(store):
    for table in store.tables.values():
        s = structure.summary(structure.weighted_rates(table))
        if s:
            assert s["tri"] >= s["average"] - 1e-9
            assert s["tri"] ** 2 == pytest.approx(s["average"] ** 2 + s["spread"] ** 2)


def test_the_weighted_average_of_groups_is_close_to_the_published_total(store):
    table = store.table(US, WORLD)
    ours = structure.summary(structure.weighted_rates(table))["average"]
    assert ours == pytest.approx(table.total["ahs_weighted"], abs=0.1)


def test_no_trade_gives_no_summary():
    assert structure.summary([]) is None


def test_stages_are_the_ones_wits_publishes(store):
    assert set(structure.STAGES) < set(STAGE_GROUPS)
    assert structure.escalation(store.table("IND", WORLD), "mfn") == [
        ("Raw materials", 1.81), ("Intermediate goods", 8.42), ("Consumer goods", 13.57)]


def test_effective_protection_by_hand():
    """Cloth at 20%, yarn at 5%, yarn is 60% of the value: (20 - 3) / 0.4 = 42.5%."""
    assert structure.effective_protection(20, 5, 0.6) == pytest.approx(42.5)


def test_effective_protection_invariants():
    assert structure.effective_protection(10, 10, 0.7) == pytest.approx(10)     # no escalation
    assert structure.effective_protection(10, 5, 0) == 10                       # no bought inputs
    assert structure.effective_protection(2, 10, 0.5) < 0                       # dear inputs tax the maker


@pytest.mark.parametrize("share", [1, 1.2, -0.1, float("nan")])
def test_an_impossible_input_share_is_refused(share):
    with pytest.raises(ValueError):
        structure.effective_protection(10, 5, share)


def test_rank_counts_the_countries_above(store):
    places = [structure.rank(store, iso3, WORLD) for iso3 in store.countries]
    places = [p for p in places if p]
    assert min(p[0] for p in places) == 1 and max(p[0] for p in places) <= len(places) == places[0][1]
    assert structure.rank(store, "PRI", WORLD) is None
