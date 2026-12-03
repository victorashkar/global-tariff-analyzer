import pytest

from tariffatlas.sources import imf

HEAD = ('<?xml version="1.0"?><message:StructureSpecificData '
        'xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"><message:DataSet>')
TAIL = "</message:DataSet></message:StructureSpecificData>"


def series(partner, observations, indicator="MG_CIF_USD"):
    obs = "".join('<Obs TIME_PERIOD="%s" OBS_VALUE="%s"/>' % pair for pair in observations)
    return ('<Series COUNTRY="USA" INDICATOR="%s" COUNTERPART_COUNTRY="%s" FREQUENCY="A" SCALE="6">%s</Series>'
            % (indicator, partner, obs))


def test_values_are_read_in_dollars_and_codes_mapped():
    text = HEAD + series("TWN", [(2024, "116264026887"), (2025, "201422724726")]) + series(
        "WBG", [(2025, "5097226")]) + TAIL
    assert imf.parse(text) == {"TWN": {2024: 116264026887.0, 2025: 201422724726.0}, "PSE": {2025: 5097226.0}}


def test_empty_observations_are_left_out_and_an_empty_series_is_dropped():
    text = HEAD + series("PRK", [(2022, "1"), (2023, "NaN")]) + series("ABW", [(2023, "")]) + TAIL
    assert imf.parse(text) == {"PRK": {2022: 1.0}}


def test_an_answer_without_series_is_refused():
    with pytest.raises(ValueError):
        imf.parse(HEAD + TAIL)


def test_another_indicator_is_refused_rather_than_stored_as_imports():
    with pytest.raises(ValueError):
        imf.parse(HEAD + series("CHN", [(2024, "5")], indicator="XG_FOB_USD") + TAIL)


def test_regions_are_told_from_countries():
    assert [c for c in ("G001", "GX170", "TX598", "GBR", "GHA", "CHN") if imf.is_aggregate(c)] == [
        "G001", "GX170", "TX598"]


def test_the_query_asks_for_every_us_partner_yearly():
    assert imf.url() == ("https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IMTS/"
                         "USA.MG_CIF_USD..A?startPeriod=2022")


def test_the_stored_extract_is_in_dollars(store):
    world = store.us_imports["WLD"]
    assert sorted(world) == [2022, 2023, 2024, 2025]
    # The US imports a few trillion dollars a year; in millions this would be off by a factor of a million.
    assert all(2e12 < v < 5e12 for v in world.values())
    assert store.manifest["imf"]["records"] == sum(len(v) for v in store.us_imports.values())


def test_taiwan_has_a_figure_where_wits_has_none(store):
    assert store.gap("USA", "TWN") == "WITS publishes trade values but no tariff averages"
    figure = store.recorded_imports("TWN")
    assert figure["years"][2025] == 201422724726.0
    assert figure["url"] == imf.DATASET_URL
    assert store.recorded_imports("PRI") is None   # Puerto Rico is inside the US customs area
