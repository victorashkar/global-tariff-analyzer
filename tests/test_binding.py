"""Binding overhang in the app (tariffatlas/binding.py), checked by hand against data/wits/bound.csv."""
import pytest

from tariffatlas import binding


def row(bound, share, mfn, year=2021):
    return {"reporter": "XXX", "product_group": "All Products", "year": year, "bound_simple": bound,
            "bound_lines_share": share, "mfn_simple": mfn}


@pytest.mark.parametrize("bound, share, mfn, expected, overhang", [
    (34.99, 99.98, 7.24, "fully bound", 27.75),     # 34.99 - 7.24
    (10.0, 99.0, 10.0, "fully bound", 0.0),          # exactly 99 lines in 100 counts as fully bound
    (51.96, 74.39, 14.85, "partly bound", None),
    (4.0, 100.0, 4.1, "not comparable", None),
    (11.0, 0.0, 9.0, "unbound", None),
    (11.0, None, 9.0, "unbound", None),
    (11.0, 100.0, None, "no applied rate", None),
])
def test_each_binding_and_its_overhang(bound, share, mfn, expected, overhang):
    judged = binding.judge(row(bound, share, mfn))
    assert (judged["binding"], judged["overhang"]) == (expected, overhang)
    assert (binding.why_not(judged) is None) == (overhang is not None)


def test_the_unbound_share_is_the_rest_of_the_lines():
    judged = binding.judge(row(51.96, 74.39, 14.85))
    assert judged["unbound_lines_share"] == 25.61 and judged["gap_of_averages"] == 37.11
    assert binding.why_not(judged).startswith("25.61% of lines are unbound")


def test_mexico_and_china_from_the_stored_rows(store):
    """data/wits/bound.csv, all products: Mexico 2022 bound 34.99, MFN 7.24, 99.98% bound -> 27.75 points;
    China 2021 bound 10.01, MFN 7.49, 99.98% bound -> 2.52 points."""
    mexico = {r["product_group"]: r for r in store.bindings("MEX")}
    china = {r["product_group"]: r for r in store.bindings("CHN")}
    assert [r["product_group"] for r in store.bindings("MEX")] == list(binding.GROUPS)
    assert (mexico["All Products"]["bound_simple"], mexico["All Products"]["mfn_simple"]) == (34.99, 7.24)
    assert mexico["All Products"]["overhang"] == 27.75 and mexico["All Products"]["year"] == 2022
    assert (china["All Products"]["bound_simple"], china["All Products"]["mfn_simple"]) == (10.01, 7.49)
    assert china["All Products"]["overhang"] == 2.52


def test_a_place_without_bound_rates_has_none(store):
    assert store.bindings("TWN") == []


def test_country_page_shows_the_overhang_and_the_reason_when_there_is_none(browser):
    mexico = browser.text("/country/MEX")
    assert "Room to raise tariffs under WTO bindings" in mexico and "<strong>27.75 points</strong>" in mexico
    india = browser.text("/country/IND")
    assert "25.61% of lines are unbound" in india
    assert "No bound rate" in browser.text("/country/TWN")


def test_bindings_export_and_map_measure(browser, client):
    rows = browser.rows("/export/bindings/MEX.csv")
    assert [(r["product_group"], r["overhang_points"]) for r in rows][0] == ("All Products", "27.75")
    data = client.get("/api/map?metric=overhang").get_json()
    by_iso = {c["iso3"]: c for c in data["countries"].values()}
    assert by_iso["MEX"]["value"] == 27.75 and by_iso["MEX"]["period"] == "2022"
    assert by_iso["IND"]["value"] is None and "unbound" in by_iso["IND"]["why"]
    assert by_iso["TWN"]["value"] is None and by_iso["TWN"]["why"]
