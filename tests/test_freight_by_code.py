"""Freight by code: Census's import charges by country and 10-digit line (the reader on a stored sample of real
lines, the stored file against Census's country totals), the dbt models that give each partner and 6-digit code its
own FOB / CIF with their tests, Fiji's waters worked by hand, and a file that drops a line refused by the build."""
import csv
import json
import shutil
import zipfile
from collections import defaultdict

import pytest

from tariffatlas.paths import DATA
from tariffatlas.sources import census

SAMPLES = DATA.parent / "tests" / "data" / "census" / "charges"
CHARGES = DATA / "census" / census.CHARGES_FILE


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def zipped(tmp_path):
    archive = tmp_path / "IMDB2312.ZIP"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "imp_detl_2312_fji_2201_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "country_sample.txt").read_bytes())
    return archive


# -- The reader --------------------------------------------------------------------------------------------------

def test_the_reader_adds_up_fijis_water_lines_to_the_stored_rows(tmp_path):
    """tests/data/census/charges/ holds every Fijian line of heading 2201 in IMP_DETL.TXT of December 2023 (16
    lines, one per district of entry and unlading, program and rate provision) and Fiji's line of COUNTRY.TXT.

    2201.10.0000 (mineral waters) has four lines of general imports:
        customs value  2,814 + 31,206 + 21,234 + 0  = $55,254
        charges        2 + 2 + 5,000 + 0             =  $5,004
        CIF            2,816 + 31,208 + 26,234 + 0  = $60,258   (customs value + charges)
    2201.90.0000 (other waters, Fiji Water among them) has 12, $149,821,259 + $87,748,964 = $237,570,223."""
    archive = zipped(tmp_path)
    countries = census.country_codes(census.zipped_lines(archive, census.COUNTRIES), {"FIJI": "FJI"})
    assert countries == {"6863": "FJI"}
    lines = list(census.detail_lines(archive))
    assert len(lines) == 16
    found = census.charge_lines(lines, countries, 2023)
    assert found == [
        {"partner": "FJI", "year": 2023, "hts10": "2201100000", "customs_usd": 55254, "charges_usd": 5004,
         "cif_usd": 60258},
        {"partner": "FJI", "year": 2023, "hts10": "2201900000", "customs_usd": 149821259, "charges_usd": 87748964,
         "cif_usd": 237570223}]
    assert 2814 + 31206 + 21234 == 55254 and 2 + 2 + 5000 == 5004 and 55254 + 5004 == 60258
    stored = {(r["partner"], r["year"], r["hts10"]): r for r in rows(CHARGES)}
    for r in found:
        kept = stored["FJI", "2023", r["hts10"]]
        assert (int(kept["customs_usd"]), int(kept["charges_usd"]), int(kept["cif_usd"])) == (
            r["customs_usd"], r["charges_usd"], r["cif_usd"])


def test_a_line_of_another_year_or_a_short_line_stops_the_reader(tmp_path):
    lines = list(census.detail_lines(zipped(tmp_path)))
    with pytest.raises(census.CensusError, match="not 2025-12"):
        census.charge_lines(lines, {"6863": "FJI"}, 2025)
    with pytest.raises(census.CensusError, match="fewer than the layout"):
        census.charge_lines([lines[0][:530]], {"6863": "FJI"}, 2023)
    assert census.charge_lines(lines, {"1220": "CAN"}, 2023) == []


def test_the_stored_lines_add_up_to_censuss_country_totals_to_the_dollar():
    """data/census/charges_hts10.csv: 688,078 lines of 2023 and 2025. Each line's CIF value is its customs value
    plus its charges, and every country's lines add up to its general imports in country_totals.csv (IMP_CTY.TXT
    of the same file), all 436 country-years, at each of the three values."""
    lines = rows(CHARGES)
    assert len(lines) == 688078 and {r["year"] for r in lines} == {"2023", "2025"}
    added = defaultdict(lambda: [0, 0, 0])
    for r in lines:
        customs, charges, cif = int(r["customs_usd"]), int(r["charges_usd"]), int(r["cif_usd"])
        assert customs + charges == cif and min(customs, charges) >= 0 and len(r["hts10"]) == 10
        total = added[r["partner"], r["year"]]
        total[0], total[1], total[2] = total[0] + customs, total[1] + charges, total[2] + cif
    totals = {(r["partner"], r["year"]): [int(r["general_customs_usd"]), int(r["general_charges_usd"]),
                                          int(r["general_cif_usd"])] for r in rows(DATA / "census" / "country_totals.csv")}
    assert len(totals) == 436 and dict(added) == totals


def test_the_manifest_records_the_file_and_its_source():
    entry = json.loads((DATA / "manifest.json").read_text())["census_charges"]
    assert entry["files"] == ["data/census/charges_hts10.csv"] and entry["records"] == 688078
    assert entry["years"] == [2023, 2025] and entry["monthly_files"] == [
        "https://www.census.gov/trade/downloads/2023/Merch/im_m/IMDB2312.ZIP",
        "https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2512.ZIP"]


# -- The dbt models ----------------------------------------------------------------------------------------------

INPUTS = ("comtrade/us_imports_hs6.csv", "comtrade/totals.csv", "census/charges_hts10.csv",
          "census/country_totals.csv")
# The Airflow task census_charges builds the same selection.
SELECTOR = "+freight_by_code census_charges_add_up_to_country_totals"


def copy_inputs(data):
    for name in INPUTS:
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, data / name)


def build(data):
    """dbt build of freight_by_code and everything upstream, with their tests, on the files under `data`; the
    mart's rows as dicts by (partner, hs6)."""
    import duckdb

    import warehouse
    database = data.parent / "build.duckdb"
    warehouse.dbt("build", "--select", *SELECTOR.split(), "--indirect-selection", "cautious",
                  data_dir=data.resolve(), history_dir=data.parent / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.freight_by_code")
        names = [d[0] for d in cursor.description]
        return {(r[0], r[2]): dict(zip(names, r)) for r in cursor.fetchall()}


@pytest.fixture(scope="module")
def mart(tmp_path_factory):
    pytest.importorskip("dbt.cli.main")
    data = tmp_path_factory.mktemp("freight") / "data"
    copy_inputs(data)
    return build(data)


def test_the_mart_gives_fijis_waters_their_own_ratios_by_hand(mart):
    """Fiji, 2023. Its ratio over all goods (Comtrade's totals) is 259,299,981 / 358,778,631 = 0.7227: freight and
    insurance 38.4% of the customs value. Its own lines say otherwise for each water:

        2201.10 mineral waters  55,254 / 60,258           = 0.9170   charges 5,004 / 55,254      = 9.1%
        2201.90 other waters    149,821,259 / 237,570,223  = 0.6306   charges 87,748,964 / 149,821,259 = 58.6%

    Comtrade's CIF value of each code is Census's CIF value to the dollar ($60,258 and $237,570,223)."""
    small, large = mart["FJI", "220110"], mart["FJI", "220190"]
    assert (small["value_usd"], small["census_cif_usd"], small["census_customs_usd"]) == (60258, 60258, 55254)
    assert round(small["fob_to_cif"], 4) == round(55254 / 60258, 4) == 0.9170
    assert round(small["partner_fob_to_cif"], 4) == round(259299981 / 358778631, 4) == 0.7227
    assert (small["basis"], small["reason"], small["value_fob_usd"]) == ("census", "", 55254)
    assert round(5004 / 55254 * 100, 1) == 9.1 and round(87748964 / 149821259 * 100, 1) == 58.6
    assert (large["value_usd"], large["census_cif_usd"]) == (237570223, 237570223)
    assert round(large["fob_to_cif"], 4) == round(149821259 / 237570223, 4) == 0.6306


def test_every_code_has_a_ratio_between_0_and_1_and_says_where_it_came_from(mart):
    """154,337 codes of 217 partners: 153,683 from their own Census lines, 654 on the partner's ratio because Census
    has no line of the code from the partner in 2023 ($883,800,807 of $3,043,406,781,630)."""
    assert len(mart) == 154337 and len({p for p, _ in mart}) == 217
    by_basis = defaultdict(list)
    for r in mart.values():
        assert 0 < r["fob_to_cif"] <= 1
        by_basis[r["basis"]].append(r)
    assert {b: len(v) for b, v in by_basis.items()} == {"census": 153683, "partner": 654}
    assert {r["reason"] for r in by_basis["partner"]} == {"Census has no line of this code from this partner in 2023"}
    assert all(r["fob_to_cif"] == r["partner_fob_to_cif"] for r in by_basis["partner"])
    assert round(sum(r["value_usd"] for r in by_basis["partner"])) == 883800807
    assert round(sum(r["value_usd"] for r in mart.values())) == 3043406781630


def test_a_file_that_drops_a_line_fails_the_build(tmp_path):
    """Without Fiji's mineral-water line its codes no longer add up to Fiji's Census total ($5,004 of charges
    short), and the test census_charges_add_up_to_country_totals stops the build."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    data = tmp_path / "data"
    copy_inputs(data)
    path = data / "census" / "charges_hts10.csv"
    kept = [line for line in path.read_text().splitlines(keepends=True) if not line.startswith("FJI,2023,2201100000,")]
    path.write_text("".join(kept))
    with pytest.raises(warehouse.WarehouseError, match="census_charges_add_up_to_country_totals"):
        build(data)


# -- The Spark job -----------------------------------------------------------------------------------------------

from test_ordinary_rates import spark  # noqa: E402,F401  (the shared Spark session)

# Two partners by hand. AAA's totals: $1,250 CIF and $1,000 FOB, fob_to_cif 0.8. Census has two lines of 0101.21
# from AAA ($90 + $60 customs value, $10 + $40 charges: 150 / 200 = 0.75), one of 0201.10 with charges alone (no
# customs value), none of 0301.11. BBB has neither a total nor a Census line.
HAND_TRADE = [("AAA", 2023, "010121", 200.0), ("AAA", 2023, "020110", 50.0), ("AAA", 2023, "030111", 100.0),
              ("BBB", 2023, "010121", 40.0)]
HAND_CHARGES = [("AAA", 2023, "0101210010", 90, 10, 100), ("AAA", 2023, "0101210020", 60, 40, 100),
                ("AAA", 2023, "0201100000", 0, 5, 5), ("AAA", 2025, "0301110000", 70, 30, 100)]
#                   fob_to_cif  basis      value_fob_usd   reason
HAND = {("AAA", "010121"): (0.75, "census", 150.0, ""),
        ("AAA", "020110"): (0.8, "partner", 40.0, "Census's lines of this code from this partner carry no customs value"),
        ("AAA", "030111"): (0.8, "partner", 80.0, "Census has no line of this code from this partner in 2023"),
        ("BBB", "010121"): (None, "", None, "Census has no line of this code from this partner in 2023; no Comtrade "
                                            "total at FOB either, so the code stays at CIF")}


def test_the_spark_job_gives_each_code_its_ratio_or_the_partners_with_the_reason_by_hand(spark):  # noqa: F811
    """0101.21 from AAA: (90 + 60) / (100 + 100) = 0.75 from its own lines, $200 x 0.75 = $150 at FOB; 0201.10 and
    0301.11 (whose only line is of 2025) take AAA's 0.8; BBB's code stays at CIF."""
    from tariffatlas.spark import freight_by_code as job
    trade = spark.createDataFrame(HAND_TRADE, "partner string, year int, hs6 string, value_usd double")
    charges = spark.createDataFrame(HAND_CHARGES, job.CHARGES_SCHEMA)
    basis = spark.createDataFrame([("AAA", 2023, 1000 / 1250)], "partner string, year int, fob_to_cif double")
    found = {(r.partner, r.hs6): r for r in job.freight_by_code(trade, charges, basis).collect()}
    assert set(found) == set(HAND)
    for key, (ratio, basis_, fob, reason) in HAND.items():
        r = found[key]
        assert (r.fob_to_cif, r.basis, r.value_fob_usd, r.reason) == (pytest.approx(ratio) if ratio else None, basis_,
                                                                      pytest.approx(fob) if fob else None, reason), key
    assert (found["AAA", "010121"].census_customs_usd, found["AAA", "010121"].census_charges_usd) == (150, 50)


@pytest.fixture(scope="module")
def spark_file(spark, store, tmp_path_factory):  # noqa: F811
    """freight_by_code.run over copies of the stored partner files, totals and Census charges under another base."""
    from tariffatlas.spark import base_path, freight_by_code
    base = tmp_path_factory.mktemp("spark_base")
    shutil.copytree(DATA / "comtrade" / "partners", base / "comtrade" / "partners")
    for name in ("comtrade/totals.csv", "census/charges_hts10.csv"):
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA / name, base / name)
    freight_by_code.run(spark, store, base_path(["--base", str(base)]))
    return base / "comtrade" / "freight_by_code.csv"


def test_the_spark_job_writes_the_committed_file(spark_file):
    assert spark_file.read_text() == (DATA / "comtrade" / "freight_by_code.csv").read_text()


def test_the_spark_job_and_the_dbt_mart_agree_on_every_code(spark_file, mart):
    """All 154,337 codes: the same basis and reason, the ratio within 1e-12 and the value at FOB within a cent."""
    written = rows(spark_file)
    assert len(written) == len(mart) == 154337
    for r in written:
        other = mart[r["partner"], r["hs6"]]
        assert (r["basis"], r["reason"], int(r["year"])) == (other["basis"], other["reason"], other["year"])
        assert float(r["fob_to_cif"]) == pytest.approx(other["fob_to_cif"], abs=1e-12)
        assert abs(float(r["value_fob_usd"]) - other["value_fob_usd"]) < 0.01


def test_the_sql_query_gives_the_ratios_of_the_spark_job(store):
    """freight_by_code.sql on SQLite, for every code of Fiji, Canada and China."""
    written = defaultdict(dict)
    for r in rows(DATA / "comtrade" / "freight_by_code.csv"):
        if r["partner"] in ("FJI", "CAN", "CHN"):
            written[r["partner"]][r["hs6"]] = r
    for partner, codes in written.items():
        found = {hs6: (ratio, basis) for hs6, _, ratio, basis in store.book.freight_by_code(partner, 2023)}
        assert set(found) == set(codes), partner
        for hs6, r in codes.items():
            assert found[hs6][0] == pytest.approx(float(r["fob_to_cif"]), abs=1e-12) and found[hs6][1] == r["basis"]


def test_fijis_mineral_water_ave_from_its_own_line_beside_the_partner_ratio_by_hand(store):
    """Fiji, 2201.10.00 (mineral and aerated waters, 0.26¢ a liter), the only subheading of its code: $60,258 for
    64,564 liters in 2023 (Comtrade, CIF).

        unit value at CIF       60,258 / 64,564                 = $0.933306 a liter
        AVE at CIF              0.0026 / 0.933306 x 100         = 0.2786%
      the partner's ratio (one for all Fiji's goods, the figure before this change):
        fob_to_cif              259,299,981 / 358,778,631       = 0.722730   (Comtrade's totals)
        unit value              0.933306 x 0.722730             = $0.674528
        AVE                     0.0026 / 0.674528 x 100         = 0.3855%
      the code's own line (Census, general imports of 2201.10 from Fiji in 2023):
        fob_to_cif              55,254 / 60,258                 = 0.916957   (charges $5,004: 9.1% of the customs value)
        unit value              0.933306 x 0.916957             = $0.855802
        AVE                     0.0026 / 0.855802 x 100         = 0.3038%

    Fiji's freight over all goods is 38.4% of the customs value, but most of it rides on its other waters (2201.90:
    $87,748,964 of charges on $149,821,259, 58.6%); mineral water came in carrying 9.1%, so the partner's ratio put
    0.0816 points too much on its AVE."""
    row = next(r for r in rows(DATA / "comtrade" / "unit_values.csv")
               if (r["partner"], r["subheading"]) == ("FJI", "2201.10.00"))
    cif_value = 60258 / 64564
    assert round(cif_value, 6) == 0.933306 == round(float(row["unit_value_cif_usd"]), 6)
    assert round(0.0026 / cif_value * 100, 4) == 0.2786 == round(float(row["ave_cif"]), 4)
    partner = 259299981 / 358778631
    assert (round(partner, 6), round(cif_value * partner, 6), round(0.0026 / (cif_value * partner) * 100, 4)) == (
        0.722730, 0.674528, 0.3855)
    own = 55254 / 60258
    assert round(own, 6) == 0.916957 == round(float(row["fob_to_cif"]), 6) and row["freight_basis"] == "census"
    assert round(cif_value * own, 6) == 0.855802 == round(float(row["unit_value_usd"]), 6)
    assert round(0.0026 / (cif_value * own) * 100, 4) == 0.3038 == round(float(row["ave"]), 4)
    assert round(0.0026 / (cif_value * partner) * 100 - 0.0026 / (cif_value * own) * 100, 4) == 0.0816
    sqlite = {r[1]: r for r in store.book.unit_values("FJI", 2023)}["22011000"]
    assert round(sqlite[7], 4) == 0.3038 and sqlite[9] == pytest.approx(own, abs=1e-12)
