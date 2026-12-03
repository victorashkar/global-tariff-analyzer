import pytest

from tariffatlas import recorded


class Tiny:
    """Two partners and a world total typed in by hand."""
    us_imports = {"WLD": {2024: 1000.0, 2025: 1200.0},
                  "AAA": {2024: 400.0, 2025: 300.0},
                  "BBB": {2024: 100.0, 2025: 250.0},
                  "CCC": {2025: 50.0}}

    def name(self, iso3):
        return iso3


def test_changes_and_shares_worked_by_hand():
    result = recorded.shift(Tiny(), 2024, 2025)
    a, b = result["rows"]                       # largest fall first
    assert (a["iso3"], a["change"], a["change_pct"]) == ("AAA", -100.0, -25.0)
    assert (a["share_before"], a["share_after"], a["share_points"]) == (40.0, 25.0, -15.0)
    # 100 -> 250 is +150%; share 100/1000 = 10% and 250/1200 = 20.83%
    assert b["change_pct"] == 150.0
    assert b["share_after"] == pytest.approx(20.8333, abs=1e-4)
    assert b["share_points"] == pytest.approx(10.8333, abs=1e-4)
    assert result["missing"] == ["CCC"]
    # 1000 - 400 - 100 = 500 and 1200 - 300 - 250 = 650 are not assigned to a listed partner
    assert result["unassigned"] == {2024: 500.0, 2025: 650.0}
    assert result["world_change"] == 200.0


@pytest.mark.parametrize("base, latest", [(2025, 2024), (2024, 2024), (2019, 2025)])
def test_years_that_cannot_be_compared_are_refused(base, latest):
    with pytest.raises(recorded.YearError):
        recorded.shift(Tiny(), base, latest)


def test_china_and_taiwan_in_the_stored_data(store):
    rows = {r["iso3"]: r for r in recorded.shift(store, 2024, 2025)["rows"]}
    china, taiwan = rows["CHN"], rows["TWN"]
    # 308,379,722,302 - 438,947,386,145 = -130,567,663,843, which is -29.75% of 2024
    assert china["change"] == -130567663843.0
    assert round(china["change_pct"], 2) == -29.75
    # 438.947 / 3,267.389 billion = 13.43%; 308.380 / 3,415.747 billion = 9.03%
    assert (round(china["share_before"], 2), round(china["share_after"], 2)) == (13.43, 9.03)
    assert round(taiwan["change_pct"], 2) == 73.25


def test_the_page_and_export(browser):
    page = browser.text("/us-imports")
    assert "Where US imports came from, 2024 and 2025" in page
    assert "Recorded trade, not a model." in page
    rows = browser.rows("/export/us-imports.csv?base=2024&latest=2025")
    assert rows[0]["iso3"] == "CHN" and rows[0]["change_usd"] == "-130567663843"
    assert rows[-1]["iso3"] == "TWN"


def test_bad_years_keep_the_page_and_refuse_the_export(browser):
    assert "The first year must come before the second." in browser.text("/us-imports?base=2025&latest=2024")
    assert "Choose years from" in browser.text("/us-imports?base=abc")
    assert browser.client.get("/export/us-imports.csv?base=2025&latest=2024").status_code == 400


def test_the_country_page_shows_the_recorded_figure(browser):
    assert "US imports from Taiwan, recorded: $91.7 billion (2022)" in browser.text("/country/TWN")
    assert "the IMF publishes no figure" in browser.text("/country/PRI")
