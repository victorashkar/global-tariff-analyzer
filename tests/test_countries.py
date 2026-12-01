from tariffatlas import countries

WITS = {"156": ("CHN", "China"), "642": ("ROM", "Romania"), "490": ("OAS", "Other Asia, nes"),
        "891": ("SER", "Serbia, FR")}


def build(*shapes):
    return {r["iso3"]: r for r in countries.build_registry(shapes, WITS, {"CHN": 2023, "ROM": 2022})}


def test_old_wits_codes_become_iso_codes():
    row = build(("642", "Romania"))["ROU"]
    assert row["wits_code"] == "ROM" and row["wits_year"] == 2022


def test_taiwan_uses_the_residual_code_and_says_so():
    row = build(("158", "Taiwan"))["TWN"]
    assert row["wits_code"] == "OAS" and row["wits_year"] == ""
    assert "Other Asia, nes" in countries.NOTES["TWN"]


def test_shapes_unknown_to_wits_stay_but_without_a_code():
    assert build(("630", "Puerto Rico"))["PRI"]["wits_code"] == ""


def test_shapes_without_an_iso_code_are_left_out():
    assert build((None, "Siachen Glacier"), ("156", "China")).keys() == {"CHN"}


def test_there_are_27_eu_members():
    assert len(countries.EU_MEMBERS) == 27


def test_a_territory_sharing_a_code_does_not_take_the_countrys_name():
    wits = {"036": ("AUS", "Australia")}
    for shapes in ([("036", "Australia"), ("036", "Ashmore and Cartier Is.")],
                   [("036", "Ashmore and Cartier Is."), ("036", "Australia")]):
        rows = countries.build_registry(shapes, wits, {})
        assert [r["name"] for r in rows] == ["Australia"]
