import pytest

from tariffatlas.customs import stacking


def points(store, iso3, ordinary=3.0, **options):
    return {layer.heading["htsno"]: layer.points for layer in stacking.layers(store, iso3, ordinary, **options)}


def test_exception_headings_really_say_what_the_rule_claims(store):
    """The rule is only as good as the schedule text behind it."""
    text = {h["htsno"]: h for h in store.headings}
    for program, number in stacking.SECTION_232_EXCEPTION.items():
        heading = text[number]
        assert heading["kind"] == "none" and heading["program"]["id"] == program
        for words in ("aluminum", "steel", "copper", "passenger vehicles", "medium- and heavy-duty vehicles",
                      "wood products", "patented pharmaceutical", "semiconductor"):
            assert words in heading["description"]


def test_an_additive_heading_adds_its_points(store):
    assert points(store, "CHN") == {"9903.05.31": 12.5}


@pytest.mark.parametrize("ordinary,extra", [(0.0, 12.5), (4.0, 8.5), (12.5, 0.0), (20.0, 0.0)])
def test_a_total_heading_only_tops_up(store, ordinary, extra):
    assert points(store, "JPN", ordinary) == {"9903.05.49": extra}


def test_metal_goods_pay_the_metals_duty_and_not_the_country_wide_one(store):
    assert points(store, "CHN", product_lists=["9903.82.02"]) == {"9903.82.02": 50.0, "9903.05.31": 0.0}


def test_a_section_301_list_does_not_remove_the_country_wide_duty(store):
    assert points(store, "CHN", product_lists=["9903.88.03"]) == {"9903.88.03": 25.0, "9903.05.31": 12.5}


def test_drones_are_not_on_the_list_of_excepted_goods(store):
    drone = next(h for h in stacking.product_list_choices(store, "CHN") if h["program"]["id"] == "s232-uas")
    assert points(store, "CHN", product_lists=[drone["htsno"]])["9903.05.31"] == 12.5


def test_brazil_has_two_headings_and_both_readings_are_available(store):
    assert points(store, "BRA") == {"9903.05.01": 25.0, "9903.05.27": 0.0}
    assert points(store, "BRA", two_headings="add") == {"9903.05.01": 25.0, "9903.05.27": 12.5}


def test_an_exception_removes_only_its_own_action(store):
    """Heading 9903.05.06 (pharmaceutical use) is an exception of the Brazil action alone."""
    assert points(store, "BRA", exception="9903.05.06") == {"9903.05.01": 0.0, "9903.05.27": 12.5}


def test_the_same_list_entered_twice_counts_once(store):
    assert points(store, "CHN", product_lists=["9903.88.03", "9903.88.03"])["9903.88.03"] == 25.0


@pytest.mark.parametrize("options", [
    {"product_lists": ["9903.01.01"]},               # ended
    {"product_lists": ["9903.89.99"]},               # does not exist
    {"exception": "9903.05.96"},                     # the United Kingdom's
    {"two_headings": "multiply"}])
def test_headings_that_cannot_apply_are_refused(store, options):
    with pytest.raises(stacking.StackingError):
        stacking.layers(store, "CHN", 3.0, **options)


def test_every_layer_has_a_reason(store):
    for iso3 in store.countries:
        assert all(layer.why for layer in stacking.layers(store, iso3, 3.0))


def test_exceptions_written_for_one_country(store):
    def numbers(iso3):
        return [h["htsno"] for h in stacking.named_exceptions(store, iso3)]
    assert numbers("CAN") == ["9903.05.93"] and numbers("MEX") == ["9903.05.94"]
    assert numbers("FRA") == ["9903.05.97"]                  # through the European Union
    assert numbers("CHN") == [] and numbers("ALB") == []


def test_every_total_country_wide_heading_has_a_twin_that_nobody_can_claim(store):
    twins = {"DEU": "9903.05.38", "JPN": "9903.05.48", "KOR": "9903.05.70", "CHE": "9903.05.73", "TWN": "9903.05.75"}
    for iso3, number in twins.items():
        assert store.country_wide(iso3)[0]["kind"] == "total"
        with pytest.raises(stacking.StackingError):
            stacking.layers(store, iso3, 0.0, exception=number)
