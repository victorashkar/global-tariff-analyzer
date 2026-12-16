"""Why Comtrade counts more than the IMF: the stored inputs, the dbt mart comtrade_imf_reconciliation and the
reason it gives the coverage report.

Panama, Fiji and Serbia are worked by hand from the stored files (docs/HOW_IT_WORKS.md does the same sums in
words). The readers are tested on stored copies of what the sources answered: real IMP_CTY.TXT and IMP_DETL.TXT
lines of Census's December 2023 file, the IMF's data message and codelists, Census's guide page as text, and
Comtrade's answer for every partner's total cut to five areas.
"""
import collections
import csv
import json
import shutil

import pytest

from tariffatlas import trade_refresh
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census, comtrade, imf

SAMPLES = ROOT / "tests" / "data"
STORED = DATA / "comtrade" / "comtrade_imf_reconciliation.csv"


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def stored_inputs(partner, year=2023):
    """Every figure the bridges of one partner rest on, read from the stored files in plain Python."""
    imf_usd = next(int(r["imports_usd"]) for r in rows(DATA / "imf" / "us_imports.csv")
                   if r["partner"] == partner and r["year"] == str(year))
    total = next(r for r in rows(DATA / "comtrade" / "totals.csv") if r["partner"] == partner)
    chapter99 = next(int(r["chapter99_usd"]) for r in rows(DATA / "comtrade" / "chapter99.csv") if r["partner"] == partner)
    codes = sum(int(r["value_usd"]) for r in rows(DATA / "comtrade" / "us_imports_hs6.csv")
                if r["partner"] == partner and r["year"] == str(year))
    own = next(r for r in rows(DATA / "census" / "country_totals.csv") if r["partner"] == partner and r["year"] == str(year))
    return {"imf": imf_usd, "fob": int(total["fob_usd"]), "cif": int(total["cif_usd"]), "chapter99": chapter99,
            "codes": codes, "chapter98_census": int(own["chapter98_cif_usd"]),
            "chapter99_census": int(own["chapter99_cif_usd"]), "charges_census": int(own["general_charges_usd"])}


def bridges(partner):
    return {r["bridge"]: int(r["usd"]) for r in rows(STORED) if r["partner"] == partner}


def test_panama_from_the_imf_figure_to_its_codes_by_hand():
    """Panama, 105.0% of the IMF total with chapter 99. The IMF's $527,130,936 is Comtrade's total at FOB to the
    dollar (no revision); at CIF it is $553,633,326, so freight and insurance are $26,502,390. Comtrade's chapter 99,
    $176,184,715, is Census's chapter 98 ($168,661,141, mostly US goods returned) and its low-value estimate
    ($6,783,013) and $740,561 more. What is left is the codes, $377,448,611, with nothing unexplained."""
    got = stored_inputs("PAN")
    assert got == {"imf": 527130936, "fob": 527130936, "cif": 553633326, "chapter99": 176184715, "codes": 377448611,
                   "chapter98_census": 168661141, "chapter99_census": 6783013, "charges_census": 26464003}
    assert 527130936 - 527130936 == 0                          # revision vintage
    assert 553633326 - 527130936 == 26502390                   # valuation basis
    assert 176184715 - 168661141 - 6783013 == 740561           # the rest of Comtrade's chapter 99
    assert 377448611 + 176184715 - 553633326 == 0              # unexplained remainder
    assert 527130936 + 26502390 - 168661141 - 6783013 - 740561 == 377448611
    assert round((377448611 + 176184715) / 527130936, 3) == 1.050
    assert bridges("PAN") == {"partner_attribution": 0, "revision_vintage": 0, "valuation_basis": 26502390,
                              "chapter_98": -168661141, "chapter_99_low_value": -6783013, "chapter_99_other": -740561,
                              "unexplained_remainder": 0}


def test_fiji_from_the_imf_figure_to_its_codes_by_hand():
    """Fiji, 138.2%. Comtrade's FOB, $259,299,981, is $219,998 below the IMF's $259,519,979 (a later or earlier copy
    of the same customs value). At CIF it is $358,778,631: $99,478,650 of freight and insurance, 38.4% of the goods'
    value, for water, sugar and fish shipped across the Pacific. Census's charges today are $99,481,358, $2,708 apart.
    Chapter 99 is Census's chapter 98 and low-value lines exactly, and the codes are what is left."""
    got = stored_inputs("FJI")
    assert got == {"imf": 259519979, "fob": 259299981, "cif": 358778631, "chapter99": 2238554, "codes": 356540077,
                   "chapter98_census": 1033814, "chapter99_census": 1204740, "charges_census": 99481358}
    assert 259299981 - 259519979 == -219998
    assert 358778631 - 259299981 == 99478650
    assert round(99478650 / 259299981, 4) == 0.3836
    assert 1033814 + 1204740 == 2238554
    assert 356540077 + 2238554 - 358778631 == 0
    assert 259519979 - 219998 + 99478650 - 1033814 - 1204740 == 356540077
    assert round((356540077 + 2238554) / 259519979, 3) == 1.382
    assert bridges("FJI") == {"partner_attribution": 0, "revision_vintage": -219998, "valuation_basis": 99478650,
                              "chapter_98": -1033814, "chapter_99_low_value": -1204740, "chapter_99_other": 0,
                              "unexplained_remainder": 0}
    reason = next(r for r in rows(STORED) if r["partner"] == "FJI" and r["is_reason"] == "true")
    assert reason["bridge"] == "valuation_basis"


def test_serbias_comtrade_area_takes_in_kosovo():
    """Comtrade's Serbia at FOB is $833,968,362; the IMF's $731,262,705. Census counts Kosovo apart, $102,535,262
    in 2023, and with it the gap is $170,395, so the reason is partner attribution, not valuation ($35,955,265)."""
    kosovo = next(int(r["general_customs_usd"]) for r in rows(DATA / "census" / "country_totals.csv")
                  if r["partner"] == "XKX" and r["year"] == "2023")
    assert kosovo == 102535262
    assert 833968362 - 731262705 - 102535262 == 170395
    got = bridges("SRB")
    assert (got["partner_attribution"], got["revision_vintage"], got["valuation_basis"]) == (102535262, 170395, 35955265)
    assert next(r["note"] for r in rows(STORED) if r["partner"] == "SRB" and r["step"] == "1") == "Kosovo"


def test_every_partners_bridges_add_up_from_the_imf_figure_to_its_codes():
    by = collections.defaultdict(list)
    for r in rows(STORED):
        by[r["partner"]].append(r)
    assert len(by) == 203
    for partner, steps in by.items():
        assert [int(s["step"]) for s in steps] == list(range(1, 8))
        imf_usd, codes = int(steps[0]["imf_usd"]), int(steps[0]["codes_usd"])
        assert imf_usd + sum(int(s["usd"]) for s in steps) == codes == int(steps[-1]["end_usd"]), partner
        assert sum(s["is_reason"] == "true" for s in steps) == 1
    # Only Canada has a remainder: its codes and chapter 99 are $81,700,422 below Comtrade's own total at CIF.
    assert {p: int(s[6]["usd"]) for p, s in by.items() if s[6]["usd"] != "0"} == {"CAN": -81700422}


def test_every_flagged_partner_has_a_reason_and_its_remainder_in_dollars():
    """At CIF 57 partners are flagged, 56 of them for the valuation basis; at FOB, each code times its own FOB / CIF
    (freight_by_code.csv) and chapter 99 times the partner's, five are: Serbia for Kosovo and Australia, Samoa, the
    Solomon Islands and Palau for the revision vintage. The last two were within 5% on the partner's ratio alone."""
    report = rows(DATA / "comtrade" / "coverage_report.csv")
    at_cif = [r for r in report if r["flagged_cif"] == "yes"]
    assert len(at_cif) == 57
    assert collections.Counter(r["reason_cif"] for r in at_cif) == {"valuation_basis": 56, "partner_attribution": 1}
    flagged = [r for r in report if r["flagged"] == "yes"]
    assert {r["partner"]: r["reason"] for r in flagged} == {
        "SRB": "partner_attribution", "AUS": "revision_vintage", "WSM": "revision_vintage",
        "SLB": "revision_vintage", "PLW": "revision_vintage"}
    for r in flagged:
        assert r["reason_usd"] and r["unexplained_usd"] == "0", r["partner"]
        assert "at FOB" in r["note"] and r["note"].endswith("unexplained remainder $0")
    assert next(r for r in flagged if r["partner"] == "SRB")["note"].startswith(
        "12.94% above the IMF total at FOB with chapter 99: partner attribution, $102,535,262 (Comtrade's area for "
        "the partner takes in Kosovo")
    # Fiji was flagged at CIF for freight; at FOB it is 0.33% below the IMF total, and the note says why it moved.
    fiji = next(r for r in report if r["partner"] == "FJI")
    assert (fiji["flagged_cif"], fiji["reason_cif"], fiji["flagged"], fiji["reason"]) == (
        "yes", "valuation_basis", "no", "")
    assert fiji["note"] == ("flagged at CIF only: 38.25% above the IMF total with chapter 99 at CIF, 0.33% below at "
                            "FOB; Comtrade's CIF total is $99,478,650 above its FOB total (freight and insurance to "
                            "the US port, which the customs value leaves out)")
    # Unflagged partners keep their note and no reason.
    assert all(r["reason"] == "" for r in report if r["flagged"] != "yes")
    assert all(r["reason_cif"] == "" for r in report if r["flagged_cif"] != "yes")


def test_the_report_names_a_remainder_as_the_reason_and_says_when_no_reconciliation_is_stored(tmp_path):
    data = tmp_path / "data"
    (data / "comtrade").mkdir(parents=True)
    (data / "imf").mkdir()
    (data / "comtrade" / "us_imports_hs6.csv").write_text(
        "partner,year,hs6,value_usd,net_wgt_kg,qty,qty_unit_code\nAAA,2023,010121,1300,,,\n")
    (data / "comtrade" / "chapter99.csv").write_text("partner,partner_code,year,chapter99_usd,reason\nAAA,1,2023,0,\n")
    (data / "imf" / "us_imports.csv").write_text("partner,year,imports_usd\nAAA,2023,1000\nAAA,2025,1000\n")
    assert trade_refresh.coverage_report(data)[0]["note"] == (
        "no valuation basis stored; flagged at CIF: 30.00% above the IMF total with chapter 99: nothing is missing; "
        "no reconciliation is stored to say why Comtrade counts more")
    steps = [("partner_attribution", 0), ("revision_vintage", 0), ("valuation_basis", 20),
             ("chapter_98", 0), ("chapter_99_low_value", 0), ("chapter_99_other", 0), ("unexplained_remainder", 280)]
    lines = ["partner,year,step,bridge,label,usd,is_reason,is_reason_fob,note"]
    lines += ["AAA,2023,%d,%s,%s,%d,%s,%s," % (n + 1, b, "Unexplained remainder" if b.startswith("unex") else b, usd,
                                              *["true" if b.startswith("unex") else "false"] * 2)
              for n, (b, usd) in enumerate(steps)]
    (data / "comtrade" / trade_refresh.RECONCILIATION).write_text("\n".join(lines) + "\n")
    # FOB is 0.98 of CIF here (the $20 of valuation basis on $1,000 FOB), so the codes are $1,274 at FOB:
    # 1,300 x 0.98 = 1,274, 27.40% above the IMF total, still flagged for the remainder.
    (data / "comtrade" / trade_refresh.VALUATION_BASIS).write_text(
        "partner,year,cif_usd,fob_usd,freight_usd,fob_to_cif,freight_share_of_fob\nAAA,2023,1020,1000,20,0.98,0.02\n")
    row = trade_refresh.coverage_report(data)[0]
    assert (row["reason_cif"], row["reason"], row["reason_usd"], row["unexplained_usd"]) == (
        "unexplained_remainder", "unexplained_remainder", 280, 280)
    assert (row["fob_to_cif"], row["comtrade_fob_usd"], row["share_with_chapter99_fob"]) == ("0.9800", "1274", "1.2740")
    assert row["note"] == ("27.40% above the IMF total at FOB with chapter 99: unexplained remainder, $280 (no stored "
                           "figure explains it); unexplained remainder $280")


def test_the_committed_reconciliation_is_the_one_dbt_builds_from_the_stored_files(tmp_path):
    pytest.importorskip("dbt.cli.main")
    import warehouse
    data = tmp_path / "data"
    for name in ("imf/us_imports.csv", "comtrade/us_imports_hs6.csv", "comtrade/chapter99.csv", "comtrade/totals.csv",
                 "census/country_totals.csv"):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)
    assert warehouse.reconcile(data_dir=data) == {"rows": 1421, "partners": 203}
    assert (data / "comtrade" / STORED.name).read_text() == STORED.read_text()
    basis = DATA / "comtrade" / "valuation_basis.csv"
    assert (data / "comtrade" / basis.name).read_text() == basis.read_text()


# The readers, on stored copies of what the sources answered.

def test_census_totals_on_every_basis_from_real_lines_of_the_december_2023_file():
    countries = census.totals_countries((SAMPLES / "census_totals" / "country_sample.txt").read_text().splitlines(),
                                        {"2250": "PAN", "4801": "SRB", "6863": "FJI"})
    assert countries == {"2250": "PAN", "4801": "SRB", "4803": "XKX", "6863": "FJI"}
    got = census.country_totals((SAMPLES / "census_totals" / "imp_cty_sample.txt").read_text().splitlines(),
                                (SAMPLES / "census_totals" / "imp_detl_special_sample.txt").read_text().splitlines(),
                                countries, 2023)
    stored = {r["partner"]: r for r in rows(DATA / "census" / "country_totals.csv") if r["year"] == "2023"}
    assert [r["partner"] for r in got] == ["FJI", "PAN", "SRB", "XKX"]
    for row in got:
        own = stored[row["partner"]]
        assert {k: str(v) for k, v in row.items()} == own if row["partner"] in ("FJI", "PAN") else \
            {k: str(v) for k, v in row.items() if not k.startswith("chapter")} == \
            {k: v for k, v in own.items() if not k.startswith("chapter")}
        # CIF is customs value plus charges, on both bases.
        assert row["general_cif_usd"] == row["general_customs_usd"] + row["general_charges_usd"]
        assert row["consumption_cif_usd"] == row["consumption_customs_usd"] + row["consumption_charges_usd"]
    with pytest.raises(census.CensusError):
        census.country_totals((SAMPLES / "census_totals" / "imp_cty_sample.txt").read_text().splitlines(), [], countries, 2025)


def test_the_stored_notes_are_what_the_imf_and_census_published():
    notes = json.loads((DATA / "imf" / "notes.json").read_text())
    series = imf.series_notes((SAMPLES / "imf" / "imts_notes.xml").read_text())
    assert {k: notes["imf"][k] for k in ("dataset", "indicator", "series")} == series
    # The IMF labels the US series CIF, though its figure is Comtrade's FOB (Panama to the dollar, above).
    assert series["indicator"]["VALUATION"] == "CIF" and series["series"]["PAN"]["DERIVATION_TYPE"] == ["M"]
    for key, entry in notes["imf"]["codes"].items():
        attribute, code = key.split("=")
        assert imf.code_text((SAMPLES / "imf" / ("%s.xml" % entry["codelist"])).read_text(), code) == \
            (entry["name"], entry["description"])
    assert "timing differences in the collection, processing and publication" in \
        notes["imf"]["codes"]["OVERLAP=OL"]["description"]
    text = (SAMPLES / "census_totals" / "guide_sec2.txt").read_text()
    assert census.definitions(text) == notes["census"]["definitions"]
    assert "excluding U.S. import duties, freight, insurance" in notes["census"]["definitions"]["customs_value"]
    with pytest.raises(census.CensusError):
        census.definitions(text.replace("Country of origin for imports", "Origin"))


def test_comtrades_values_are_cif_and_its_totals_give_fob_too():
    answer = (SAMPLES / "comtrade_totals_answer.json").read_text()
    assert all(r["primaryValue"] == r["cifvalue"] for r in json.loads(answer)["data"])
    totals = comtrade.partner_totals(answer)
    assert totals[591] == {"cif_usd": 553633326.0, "fob_usd": 527130936.0}      # Panama
    assert totals[242] == {"cif_usd": 358778631.0, "fob_usd": 259299981.0}      # Fiji
    assert sorted(totals) == [0, 124, 242, 591, 688]
    assert comtrade.totals_url(2023).endswith("reporterCode=842&period=2023&flowCode=M&cmdCode=TOTAL")


def test_fetch_totals_names_each_area_by_the_stored_partner_codes(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "comtrade").mkdir(parents=True)
    (data / "comtrade" / "partner_codes.csv").write_text("iso3,partner_code,comtrade_name\nFJI,242,Fiji\nVIR,,\n")
    monkeypatch.setattr(comtrade.http, "get_text", lambda url, **kw: (SAMPLES / "comtrade_totals_answer.json").read_text())
    assert trade_refresh.fetch_totals(data, pause=0) == [
        {"partner": "FJI", "partner_code": 242, "year": 2023, "cif_usd": "358778631", "fob_usd": "259299981"},
        {"partner": "WLD", "partner_code": 0, "year": 2023, "cif_usd": "3168471121076", "fob_usd": "3080052528515"}]
