"""The valuation basis: each partner's FOB / CIF from Comtrade's totals (dbt model int_valuation_basis), the coverage
report flagged on the codes at FOB (each code by its own ratio from Census's charges, freight_by_code.csv; chapter 99
by the partner's), worked by hand from the stored files for Australia and Samoa, and the same ratios in the dbt
model, the Python report, the Spark jobs and the SQLite queries."""
import csv
import shutil

import pytest

from tariffatlas import trade_refresh
from tariffatlas.paths import DATA


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def stored(name, partner, key="partner"):
    return next(r for r in rows(DATA / name) if r[key] == partner)


def test_the_ratio_of_fiji_and_of_the_world_by_hand():
    """Fiji, 2023 (data/comtrade/totals.csv): $358,778,631 at CIF and $259,299,981 at FOB.

        fob_to_cif            259,299,981 / 358,778,631         = 0.7227
        freight               358,778,631 - 259,299,981         = $99,478,650
        freight share of FOB  99,478,650 / 259,299,981          = 38.4%

    The world: $3,168,471,121,076 and $3,080,052,528,515, fob_to_cif 0.9721, freight 2.9% of FOB."""
    fiji, world = stored("comtrade/totals.csv", "FJI"), stored("comtrade/totals.csv", "WLD")
    assert (fiji["cif_usd"], fiji["fob_usd"]) == ("358778631", "259299981")
    assert (world["cif_usd"], world["fob_usd"]) == ("3168471121076", "3080052528515")
    basis = trade_refresh.valuation_basis(DATA)
    assert round(259299981 / 358778631, 4) == 0.7227 == round(basis["FJI"]["fob_to_cif"], 4)
    assert basis["FJI"]["freight_usd"] == 358778631 - 259299981 == 99478650
    assert round(99478650 / 259299981 * 100, 1) == 38.4
    assert round(basis["WLD"]["fob_to_cif"], 4) == 0.9721
    assert round((3168471121076 - 3080052528515) / 3080052528515 * 100, 1) == 2.9
    row = stored("comtrade/valuation_basis.csv", "FJI")
    assert round(float(row["freight_share_of_fob"]), 4) == round(99478650 / 259299981, 4) == 0.3836


def test_every_partner_with_trade_has_a_ratio_below_one():
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    basis = trade_refresh.valuation_basis(DATA)
    assert len(basis) == 218 and all(0.5 < b["fob_to_cif"] < 1 for b in basis.values())
    assert all(r["partner"] in basis and r["fob_to_cif"] != "" for r in report)


@pytest.mark.parametrize("partner, cif, fob, codes, chapter99, imf, codes_fob, chapter99_fob, share_fob, vintage", [
    # Australia: its 2,420 codes at their own ratios (freight_by_code.csv) are $13,654,667,852 at FOB, chapter 99
    # 1,251,791,368 x 14,881,013,075 / 15,313,112,630 = $1,216,468,798; together / 15,955,150,097 = 0.9321, 6.79%
    # below the IMF figure (on the partner's ratio alone it was 0.9327). At CIF the same codes were 0.9598.
    ("AUS", 15313112630, 14881013075, 14061321262, 1251791368, 15955150097, 13654667852, 1216468798, 0.9321,
     -1074137022),
    # Samoa: its 34 codes at their own ratios are $6,054,501, chapter 99 112,557 x 6,163,422 / 6,474,489 = $107,149;
    # together / 6,688,139 = 0.9213, 7.87% below (0.9215 on the partner's ratio).
    ("WSM", 6474489, 6163422, 6361932, 112557, 6688139, 6054501, 107149, 0.9213, -524717),
])
def test_australia_and_samoa_are_flagged_at_fob_worked_by_hand(partner, cif, fob, codes, chapter99, imf, codes_fob,
                                                               chapter99_fob, share_fob, vintage):
    """Both were within 5% at CIF and are not at FOB: freight had hidden a gap. Their codes and chapter 99 add up
    to Comtrade's CIF total exactly; at FOB each code takes its own ratio from Census's charges and chapter 99 the
    partner's, and the gap left is the revision vintage: Comtrade's copy of the US customs value less the IMF's (no
    place counted inside either)."""
    total = stored("comtrade/totals.csv", partner)
    assert (int(total["cif_usd"]), int(total["fob_usd"])) == (cif, fob)
    assert sum(int(r["value_usd"]) for r in rows(DATA / "comtrade" / "us_imports_hs6.csv")
               if r["partner"] == partner and r["year"] == "2023") == codes
    assert int(stored("comtrade/chapter99.csv", partner)["chapter99_usd"]) == chapter99
    assert next(int(r["imports_usd"]) for r in rows(DATA / "imf" / "us_imports.csv")
                if (r["partner"], r["year"]) == (partner, "2023")) == imf
    assert codes + chapter99 == cif
    ratio = fob / cif
    by_code = [r for r in rows(DATA / "comtrade" / "freight_by_code.csv") if r["partner"] == partner]
    assert round(sum(float(r["value_usd"]) for r in by_code)) == codes
    assert round(sum(float(r["value_usd"]) * float(r["fob_to_cif"]) for r in by_code)) == codes_fob
    assert round(chapter99 * ratio) == chapter99_fob
    assert round((codes_fob + chapter99 * ratio) / imf, 4) == share_fob
    assert abs(share_fob - 1) > 0.05 and abs((codes + chapter99) / imf - 1) <= 0.05
    assert fob - imf == vintage

    row = stored("comtrade/coverage_report.csv", partner)
    assert (row["flagged_cif"], row["flagged"], row["reason"], int(row["reason_usd"])) == (
        "no", "yes", "revision_vintage", vintage)
    assert (row["comtrade_fob_usd"], row["chapter99_fob_usd"], row["share_with_chapter99_fob"]) == (
        str(codes_fob), str(chapter99_fob), "%.4f" % share_fob)
    assert row["note"].startswith("%.2f%% below the IMF total at FOB after chapter 99: revision vintage" % (
        (1 - (codes_fob + chapter99_fob) / imf) * 100))


def test_at_fob_serbia_australia_samoa_solomon_islands_and_palau_are_flagged():
    """Serbia is flagged at either valuation, for Kosovo, which Comtrade counts inside it (partner attribution). With
    each code at its own ratio the Solomon Islands (0.9460) and Palau (0.9482) cross the 5% line too: their codes'
    ratios (0.9038 and 0.8722) are below their ratios over all goods (0.9096 and 0.8805), which had kept them at
    0.9516 and 0.9567."""
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    assert {r["partner"]: r["reason"] for r in report if r["flagged"] == "yes"} == {
        "SRB": "partner_attribution", "AUS": "revision_vintage", "WSM": "revision_vintage",
        "SLB": "revision_vintage", "PLW": "revision_vintage"}
    assert sum(r["flagged_cif"] == "yes" for r in report) == 57
    serbia = stored("comtrade/coverage_report.csv", "SRB")
    assert (serbia["share_with_chapter99_cif"], serbia["share_with_chapter99_fob"]) == ("1.1896", "1.1294")
    for partner, partner_ratio, codes_ratio, share in (("SLB", "0.9096", "0.9038", "0.9460"),
                                                       ("PLW", "0.8805", "0.8722", "0.9482")):
        row = stored("comtrade/coverage_report.csv", partner)
        assert (row["fob_to_cif"], row["codes_fob_to_cif"], row["share_with_chapter99_fob"]) == (
            partner_ratio, codes_ratio, share)


def test_the_report_rebuilt_from_the_stored_files_is_the_committed_one(tmp_path):
    data = tmp_path / "data"
    for name in ("imf/us_imports.csv", "comtrade/us_imports_hs6.csv", "comtrade/chapter99.csv",
                 "comtrade/comtrade_imf_reconciliation.csv", "comtrade/valuation_basis.csv",
                 "comtrade/freight_by_code.csv"):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)
    trade_refresh.coverage_report(data)
    assert (data / "comtrade" / "coverage_report.csv").read_text() == (
        DATA / "comtrade" / "coverage_report.csv").read_text()


def test_the_dbt_model_gives_the_ratio_of_the_python_reader(tmp_path):
    """int_valuation_basis, built by dbt on DuckDB from the stored totals, is the committed valuation_basis.csv."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    data = tmp_path / "data"
    for name in ("imf/us_imports.csv", "comtrade/us_imports_hs6.csv", "comtrade/chapter99.csv", "comtrade/totals.csv",
                 "census/country_totals.csv"):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)
    warehouse.reconcile(data_dir=data)
    built = {r["partner"]: r for r in rows(data / "comtrade" / "valuation_basis.csv")}
    assert len(built) == 218
    for r in rows(DATA / "comtrade" / "totals.csv"):
        assert float(built[r["partner"]]["fob_to_cif"]) == pytest.approx(int(r["fob_usd"]) / int(r["cif_usd"]),
                                                                          rel=1e-12)
    assert (data / "comtrade" / "valuation_basis.csv").read_text() == (
        DATA / "comtrade" / "valuation_basis.csv").read_text()


def test_ordinary_rates_csv_and_the_country_page_show_the_basis(browser, store):
    """Every row of ordinary_rates.csv carries its group's codes at FOB over the same at CIF, each code at its own
    ratio (freight_by_code.csv); Fiji's page says FOB, gives Fiji's 0.7227 over all goods (freight 38.4% of the
    customs value) for the codes Census has no line of, the first group's ratio, and each code's ratio and AVE at
    CIF beside the one at FOB."""
    rates = rows(DATA / "comtrade" / "ordinary_rates.csv")
    assert all(0 < float(r["fob_to_cif"]) <= 1 for r in rates)
    # Fiji's Food Products: sum(trade x the code's ratio) / sum(trade), the trade split over subheadings as the job
    # splits it, so by code: the codes of chapters 16 to 24 with their whole trade.
    food = [r for r in rows(DATA / "comtrade" / "freight_by_code.csv") if r["partner"] == "FJI" and "16" <= r["hs6"][:2] <= "24"]
    ratio = sum(float(r["value_fob_usd"]) for r in food) / sum(float(r["value_usd"]) for r in food)
    assert store.ordinary_rates("FJI")["Food Products"]["fob_to_cif"] == pytest.approx(ratio, abs=5e-7)  # written to 6 decimals
    assert round(ratio, 4) == 0.7044
    html = browser.text("/country/FJI")
    assert "Valuation basis of the AVEs: FOB (customs value)" in html
    assert "<strong>0.7227</strong>" in html and "freight and insurance 38.4% of the customs value" in html
    assert "Over the Animal group the codes come to <strong>0.6985</strong>" in html
    assert "AVE from the 6-digit code at CIF" in html and "FOB / CIF of the code" in html
    water = next(o for o in store.non_ad_valorem_lines("FJI") if o["subheading"] == "2201.10.00")
    assert (round(water["ave"], 4), round(water["ave_cif"], 4), round(water["fob_to_cif"], 4)) == (0.3038, 0.2786,
                                                                                                  0.9170)
    assert water["freight_basis"] == "census" and "<td>0.9170</td>" in html
    exported = browser.text("/export/ordinary/FJI.csv").splitlines()
    header = exported[0].split(",")
    first = next(csv.reader([exported[1]]))
    assert first[header.index("ave_valuation_basis")] == "FOB"
    assert round(float(first[header.index("fob_to_cif")]), 4) == 0.6985  # the Animal group's codes, each at its own ratio
