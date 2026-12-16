"""Ad valorem equivalents of the ordinary rates per unit: the rate's parts, then lines worked by hand on a small
schedule in Spark and in SQLite, the AVE-inclusive averages of a group by hand, the two jobs against each other on
the stored data, and the committed files."""
import csv
import shutil

import pytest

from tariffatlas import unit_rates
from tariffatlas.tariff_book import TariffBook, digits

from test_ordinary_rates import RELEASE, java_runs, line, spark  # noqa: F401  (the shared Spark session)

GROUPS = [("01", "05", "Animal"), ("06", "15", "Vegetable"), ("16", "24", "Food Products"),
          ("72", "83", "Metals")]

# Rate texts as the schedule prints them (0105.11.00, 0407.21.00, 2202.10.00 and 8201.90.30 are the real lines;
# 30.9¢/kg + 14.9% is the compound rate of the issue, put on 0709.99.05).
SCHEDULE = [line("0105.11.00", "0.9¢ each"),
            line("0407.21.00", "2.8¢/doz."),
            line("0409.00.00", "1.9¢/kg"),
            line("0709.99.05", "30.9¢/kg + 14.9%"), line("0709.99.10", "11.3%"), line("0709.99.14", "Free"),
            line("0805.10.00", "Free"),
            line("2202.10.00", "0.2¢/liter"),
            line("8201.90.30", "2¢ each + 5.1%")]
# partner, year, hs6, value, net weight kg, quantity, Comtrade unit code (5 items, 7 liters, 8 kg)
TRADE = [("AAA", 2023, "010511", 300.0, 50.0, 100.0, 5),
         ("AAA", 2023, "040721", 1200.0, 150.0, 2400.0, 5),
         ("AAA", 2023, "040900", 900.0, 300.0, 300.0, 8),
         ("AAA", 2023, "070999", 600.0, 150.0, 150.0, 8),
         ("AAA", 2023, "080510", 3000.0, 2000.0, 2000.0, 8),
         ("AAA", 2023, "220210", 1000.0, 2100.0, 2000.0, 7),
         ("AAA", 2023, "820190", 500.0, 400.0, 400.0, 8)]

# Worked by hand. unit value = trade of the 6-digit code / its quantity in the rate's unit;
# AVE = dollars per unit / unit value x 100 + the ad valorem part.
#
#   0105.11.00 chickens  0.9¢ each      $300 / 100 items          = $3.00 an item;  0.009 / 3.00 x 100 = 0.30%
#   0407.21.00 eggs      2.8¢/doz.      2,400 items / 12 = 200 doz; $1,200 / 200  = $6.00 a dozen;
#                                                                    0.028 / 6.00 x 100 = 0.466667%
#   0409.00.00 honey     1.9¢/kg        $900 / 300 kg             = $3.00 a kg;     0.019 / 3.00 x 100 = 0.633333%
#   0709.99.05           30.9¢/kg + 14.9%  the code's $600 / 150 kg = $4.00 a kg (shared by its 3 subheadings,
#                                       so flagged spread);          0.309 / 4.00 x 100 + 14.9 = 7.725 + 14.9 = 22.625%
#   2202.10.00 water     0.2¢/liter     $1,000 / 2,000 liters     = $0.50 a liter;  0.002 / 0.50 x 100 = 0.40%
#   8201.90.30 tools     2¢ each + 5.1% Comtrade counts 8201.90 in kg (code 8), not items: no AVE, listed apart.
HAND = {"01051100": (3.0, 0.3, False), "04072100": (6.0, 0.466667, False), "04090000": (3.0, 0.633333, False),
        "07099905": (4.0, 22.625, True), "22021000": (0.5, 0.4, False)}
MISMATCH = ("82019030", "the rate is per item but Comtrade reports this code in kg (unit code 8)")

# The group averages with AVE, by hand.
#
# Vegetable: ad valorem lines 0709.99.10 11.3% ($200), 0709.99.14 Free ($200), 0805.10.00 Free ($3,000):
#   simple   = (11.3 + 0 + 0) / 3                         = 3.766667%
#   weighted = (200 x 11.3) / 3,400 = 2,260 / 3,400       = 0.664706%
# With the AVE of 0709.99.05 (22.625%, $200):
#   simple   = (11.3 + 0 + 0 + 22.625) / 4 = 33.925 / 4  = 8.48125%
#   weighted = (2,260 + 200 x 22.625) / 3,600 = 6,785 / 3,600 = 1.884722%
#   The compound rate is a sixth of the group's lines but its AVE nearly triples the weighted rate.
# Animal: no ad valorem line; AVEs 0.30% ($300), 0.466667% ($1,200), 0.633333% ($900):
#   simple   = (0.3 + 0.466667 + 0.633333) / 3 = 1.4 / 3  = 0.466667%
#   weighted = (90 + 560 + 570) / 2,400 = 1,220 / 2,400   = 0.508333%
# Metals: the one line has no AVE and no ad valorem line: no average either way.
AVERAGES = {"Animal": (None, None, 0.466667, 0.508333, 2400.0, 3),
            "Vegetable": (3.766667, 0.664706, 8.48125, 1.884722, 200.0, 1),
            "Food Products": (None, None, 0.4, 0.4, 1000.0, 1),
            "Metals": (None, None, None, None, 0.0, 0)}


def book():
    b = TariffBook(SCHEDULE, RELEASE)
    b.add_trade([{"partner": p, "year": y, "hs6": h, "value_usd": v, "net_wgt_kg": w, "qty": q, "qty_unit_code": u}
                 for p, y, h, v, w, q, u in TRADE])
    return b


# -- The rate's parts ---------------------------------------------------------

@pytest.mark.parametrize("text, unit, specific, percent", [
    ("1.9¢/kg", "kg", 0.019, 0.0), ("$1.035/kg + 17%", "kg", 1.035, 17.0), ("30.9¢/kg + 14.9%", "kg", 0.309, 14.9),
    ("44¢/kg +6.4%", "kg", 0.44, 6.4), ("0.9¢ each", "each", 0.009, 0.0), ("$2.25 each", "each", 2.25, 0.0),
    ("2¢ each + 5.1%", "each", 0.02, 5.1), ("2.8¢/doz.", "doz.", 0.028, 0.0), ("0.2¢/liter", "liter", 0.002, 0.0),
    ("23.5¢/ liter", "liter", 0.235, 0.0)])
def test_a_rate_per_unit_is_split_into_dollars_per_unit_and_a_percentage(text, unit, specific, percent):
    parts = unit_rates.rate_parts(text)
    assert (parts["unit"], parts["ad_valorem"], parts["reason"]) == (unit, percent, "")
    assert parts["specific_usd"] == pytest.approx(specific)


@pytest.mark.parametrize("text, reason", [
    ("3.3¢/kg on drained weight", unit_rates.PART_REASON), ("35.6¢/kg of total sugars", unit_rates.PART_REASON),
    ("10.5¢/bbl", unit_rates.NOT_PER_UNIT), ("21.3¢/pf.liter", unit_rates.NOT_PER_UNIT),
    ("0.9¢/pr. + 8%", unit_rates.NOT_PER_UNIT), ("17¢ each + 6.25% on the case + 5.3% on the battery",
                                                  unit_rates.NOT_PER_UNIT),
    ("2.5% on the value of the lead content", unit_rates.NOT_PER_UNIT)])
def test_other_forms_are_not_converted_and_say_why(text, reason):
    assert unit_rates.rate_parts(text) == {"unit": None, "specific_usd": None, "ad_valorem": None, "reason": reason}


def test_a_quantity_in_another_unit_is_refused_never_converted():
    assert unit_rates.unit_quantity("each", 400.0, 400.0, 8) == (
        None, "the rate is per item but Comtrade reports this code in kg (unit code 8)")
    assert unit_rates.unit_quantity("liter", 10.0, 10.0, -1) == (
        None, "the rate is per liter but Comtrade gives no quantity unit for this code")
    assert unit_rates.unit_quantity("kg", None, 5.0, 5) == (None, "Comtrade gives no net weight for this code")
    assert unit_rates.unit_quantity("doz.", 1.0, 2400.0, 5) == (200.0, "")
    assert unit_rates.unit_quantity("kg", 300.0, 9.0, 5) == (300.0, "")


# -- Spark, by hand -----------------------------------------------------------

def spark_run(spark):
    from tariffatlas.spark import ordinary_rates, unit_values
    trade = spark.createDataFrame(TRADE, "partner string, year int, hs6 string, value_usd double, net_wgt_kg double, "
                                         "qty double, qty_unit_code int")
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in SCHEDULE], "code string, general string")
    groups = spark.createDataFrame(GROUPS, "first_chapter string, last_chapter string, product_group string")
    averages, listed = ordinary_rates.ordinary_rates(trade.select("partner", "year", "hs6", "value_usd"), lines, groups)
    values = unit_values.unit_values(spark, listed, trade, lines).cache()
    return values.collect(), unit_values.with_ave(averages, values).collect()


@pytest.fixture(scope="module")
def by_hand(spark):  # noqa: F811
    return spark_run(spark)


def test_the_spark_job_gives_the_hand_computed_aves(by_hand):
    """A cents/kg rate, a per-item rate, a per-dozen rate from items, a per-liter rate and a compound rate."""
    values, _ = by_hand
    found = {r.subheading: r for r in values}
    assert set(found) == set(HAND) | {MISMATCH[0]}
    for code, (unit_value, ave, spread) in HAND.items():
        r = found[code]
        assert r.unit_value_usd == pytest.approx(unit_value, abs=1e-9), code
        assert abs(r.ave - ave) < 0.01 and round(r.ave, 6) == ave, code
        assert (r.spread, r.reason) == (spread, ""), code


def test_a_unit_mismatch_is_listed_apart_with_its_reason(by_hand):
    values, _ = by_hand
    r = next(r for r in values if r.subheading == MISMATCH[0])
    assert (r.ave, r.unit_value_usd, r.hs6_quantity, r.reason) == (None, None, None, MISMATCH[1])
    assert (r.unit, r.trade_usd) == ("each", 500.0)


# At FOB, by hand. AAA's totals: $1,250 CIF and $1,000 FOB, so fob_to_cif = 0.8 and every unit value is 0.8 of the
# CIF one: the chickens $3.00 x 0.8 = $2.40 an item, 0.009 / 2.40 x 100 = 0.375% (0.30% at CIF, 1.25 times as
# much: CIF / FOB); the compound rate $4.00 x 0.8 = $3.20 a kg, 0.309 / 3.20 x 100 + 14.9 = 9.65625 + 14.9 = 24.55625%
# (22.625% at CIF): only the specific part grows, the 14.9% is already on the customs value.
AAA_TOTALS = {"partner": "AAA", "year": "2023", "cif_usd": "1250", "fob_usd": "1000"}
AT_FOB = {"01051100": (2.4, 0.375, 3.0, 0.3), "07099905": (3.2, 24.55625, 4.0, 22.625)}


def test_the_spark_job_scales_each_unit_value_to_fob_by_hand(spark):  # noqa: F811
    from tariffatlas.spark import unit_values
    trade = spark.createDataFrame(TRADE, "partner string, year int, hs6 string, value_usd double, net_wgt_kg double, "
                                         "qty double, qty_unit_code int")
    lines = spark.createDataFrame([(digits(r["htsno"]), r["general"]) for r in SCHEDULE], "code string, general string")
    listed = spark.createDataFrame([("AAA", 2023, "Animal", "0105.11.00", "0.9¢ each", 300.0),
                                    ("AAA", 2023, "Vegetable", "0709.99.05", "30.9¢/kg + 14.9%", 200.0)],
                                   "partner string, year int, product_group string, subheading string, rate string, "
                                   "trade_usd double")
    basis = spark.createDataFrame([("AAA", 2023, 1000 / 1250)], "partner string, year int, fob_to_cif double")
    found = {r.subheading.replace(".", ""): r for r in unit_values.unit_values(spark, listed, trade, lines, basis).collect()}
    for code, (fob_value, fob_ave, cif_value, cif_ave) in AT_FOB.items():
        r = found[code]
        assert (r.fob_to_cif, r.unit_value_usd, r.unit_value_cif_usd) == pytest.approx((0.8, fob_value, cif_value))
        assert round(r.ave, 6) == fob_ave and round(r.ave_cif, 6) == cif_ave, code


def test_the_sql_query_scales_each_unit_value_to_fob_by_hand():
    b = book()
    b.add_valuation_basis([AAA_TOTALS])
    rows = {r[1]: r for r in b.unit_values("AAA", 2023)}
    for code, (fob_value, fob_ave, cif_value, cif_ave) in AT_FOB.items():
        r = rows[code]
        assert (r[6], r[9], r[10]) == pytest.approx((fob_value, 0.8, cif_value)), code
        assert round(r[7], 6) == fob_ave and round(r[11], 6) == cif_ave, code


def test_the_averages_with_ave_by_hand(by_hand):
    _, rates = by_hand
    got = {r.product_group: tuple(None if x is None else round(x, 6) for x in (
        r.simple_average, r.weighted_average, r.simple_average_with_ave, r.weighted_average_with_ave, r.ave_usd))
        + (r.ave_lines,) for r in rates}
    assert got == AVERAGES


# -- SQLite, by hand and against Spark on the stored data --------------------

def test_the_sql_query_gives_the_hand_computed_aves():
    rows = {r[1]: r for r in book().unit_values("AAA", 2023)}
    assert set(rows) == set(HAND) | {MISMATCH[0]}
    for code, (unit_value, ave, spread) in HAND.items():
        assert rows[code][6] == pytest.approx(unit_value) and abs(rows[code][7] - ave) < 0.01, code
        assert (rows[code][8] > 1) == spread, code
    assert rows[MISMATCH[0]][5:8] == (None, None, None)


@pytest.fixture(scope="module")
def stored(spark, store):  # noqa: F811
    from tariffatlas.paths import DATA
    from tariffatlas.spark import covered_shares, freight_by_code, ordinary_rates, unit_values
    trade = covered_shares.read_trade(spark)
    averages, listed = ordinary_rates.ordinary_rates(*ordinary_rates.inputs(
        spark, store, trade.select("partner", "year", "hs6", "value_usd")))
    lines = spark.createDataFrame(store.book.rate_lines(), "code string, general string")
    basis = ordinary_rates.basis_frame(spark, DATA / "comtrade" / "totals.csv")
    freight = freight_by_code.read_frame(spark, DATA / "comtrade" / "freight_by_code.csv")
    return unit_values.unit_values(spark, listed, trade, lines, basis, freight).collect()


def test_the_spark_job_and_the_sql_query_give_the_same_aves(stored, store):
    """Every listed subheading of every stored partner: an AVE in both or in neither, within 0.01 points, at FOB
    and at CIF, scaled by the same ratio: each code's own from Census's charges (freight_by_code.csv for Spark,
    census_charge for SQLite), the partner's where Census has no line."""
    partners = sorted({r.partner for r in stored})
    # 217 partners with trade by code, less 13: every code Eritrea, Guinea-Bissau, Heard and McDonald Islands, the
    # British Indian Ocean Territory, Kiribati, Norfolk Island, Niue, the Holy See, and of the partners merged on
    # 12 December 2026 Cuba, Greenland, Pitcairn, Turkmenistan and Timor-Leste sold is Free or a plain percentage
    # (ordinary_rates.csv: no dollar at another rate, none unmatched).
    assert len(partners) == 204 and not {"ERI", "GNB", "HMD", "IOT", "KIR", "NFK", "NIU", "VAT", "CUB", "GRL", "PCN",
                                         "TKM", "TLS"} & set(partners)
    converted = 0
    for partner in partners:
        spark_rows = {r.subheading: r for r in stored if r.partner == partner}
        sqlite = {r[1]: r for r in store.book.unit_values(partner, 2023)}
        assert set(spark_rows) == set(sqlite), partner
        for code, r in spark_rows.items():
            other = sqlite[code][7]
            assert (r.ave is None) == (other is None), (partner, code)
            if r.ave is not None:
                assert abs(r.ave - other) < 0.01 and abs(r.ave_cif - sqlite[code][11]) < 0.01, (partner, code)
                assert r.fob_to_cif == pytest.approx(sqlite[code][9], rel=1e-12) and r.fob_to_cif <= 1, (partner, code)
                assert r.ave >= r.ave_cif, (partner, code)
                converted += 1
    assert converted == sum(1 for r in stored if r.ave is not None) > 4000


# -- The committed files, through the base path ------------------------------

def test_the_jobs_write_the_committed_files_under_another_base(spark, store, tmp_path):  # noqa: F811
    """freight_by_code, ordinary_rates then unit_values, reading and writing a copy of data/comtrade under --base, give the
    committed ordinary_rates.csv (with its AVE columns; the four by subheading are the next job's, see
    test_unit_values_hts8.py) and unit_values.csv."""
    from tariffatlas.paths import DATA
    from tariffatlas.spark import base_path, freight_by_code, ordinary_rates, unit_values
    shutil.copytree(DATA / "comtrade" / "partners", tmp_path / "comtrade" / "partners")
    shutil.copy(DATA / "comtrade" / "totals.csv", tmp_path / "comtrade" / "totals.csv")  # the partners' ratios
    (tmp_path / "census").mkdir()
    shutil.copy(DATA / "census" / "charges_hts10.csv", tmp_path / "census" / "charges_hts10.csv")  # each code's
    base = base_path(["--base", str(tmp_path)])
    freight_by_code.run(spark, store, base)
    ordinary_rates.run(spark, store, base)
    unit_values.run(spark, store, base)

    def read(path):
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    for name in ("ordinary_rates.csv", "unit_values.csv"):
        fresh, committed = read(tmp_path / "comtrade" / name), read(DATA / "comtrade" / name)
        assert len(fresh) == len(committed) and list(fresh[0]) == list(committed[0]), name
        for a, b in zip(fresh, committed):
            for k in a:
                if "hts8" in k or k in ("covered_share_with_ave", "scenario_basis"):
                    continue  # written by unit_values_hts8.py, which this test does not run
                try:
                    assert float(a[k]) == pytest.approx(float(b[k]), abs=0.011), (name, k)
                except ValueError:
                    assert a[k] == b[k], (name, k)


FOB_CAN, UNIT_CAN, AVE_CAN = 0.995830, 13.0379, 24.938


def test_a_worked_line_of_the_stored_data():
    """Canada, 0403.20.50 (yogurt and the like, $1.035/kg + 17%): 0403.20 sold $62,388,453 for 4,765,209 kg, a
    unit value of $13.0925 a kg at CIF; AVE = 1.035 / 13.0925 x 100 + 17 = 7.905 + 17 = 24.905% at CIF. Census's
    lines of 0403.20 from Canada in 2023 carry $260,166 of charges on $62,128,287 of customs value, $62,388,453 at
    CIF (Comtrade's figure to the dollar), so the code's FOB / CIF is 62,128,287 / 62,388,453 = 0.995830 (it comes
    by truck: 0.4% freight, where Canada's over all goods is 0.976493 from totals.csv), the unit value at FOB
    13.0925 x 0.995830 = $13.0379 and the AVE 1.035 / 13.0379 x 100 + 17 = 7.938 + 17 = 24.938% (25.096% on
    Canada's ratio). 0403.20 has 4 subheadings, so the line is flagged spread (docs/HOW_IT_WORKS.md works it
    through)."""
    from tariffatlas.paths import DATA
    with (DATA / "comtrade" / "unit_values.csv").open(newline="", encoding="utf-8") as handle:
        row = next(r for r in csv.DictReader(handle) if (r["partner"], r["subheading"]) == ("CAN", "0403.20.50"))
    assert (row["rate"], row["hs6_trade_usd"], row["hs6_quantity"]) == ("$1.035/kg + 17%", "62388453.00", "4765209.000")
    assert round(62388453 / 4765209, 4) == 13.0925 == round(float(row["unit_value_cif_usd"]), 4)
    assert round(1.035 / (62388453 / 4765209) * 100 + 17, 3) == 24.905 == round(float(row["ave_cif"]), 3)
    with (DATA / "census" / "charges_hts10.csv").open(newline="", encoding="utf-8") as handle:
        lines = [r for r in csv.DictReader(handle) if r["partner"] == "CAN" and r["year"] == "2023"
                 and r["hts10"].startswith("040320")]
    customs, cif = sum(int(r["customs_usd"]) for r in lines), sum(int(r["cif_usd"]) for r in lines)
    assert (customs, cif) == (62128287, 62388453)
    ratio = customs / cif
    assert round(ratio, 6) == FOB_CAN == round(float(row["fob_to_cif"]), 6) and row["freight_basis"] == "census"
    assert round(1.035 / (62388453 / 4765209 * 419506270922 / 429604898391) * 100 + 17, 3) == 25.096
    assert round(62388453 / 4765209 * ratio, 4) == UNIT_CAN == round(float(row["unit_value_usd"]), 4)
    assert round(1.035 / (62388453 / 4765209 * ratio) * 100 + 17, 3) == AVE_CAN == round(float(row["ave"]), 3)
    assert (row["subheadings"], row["spread"]) == ("4", "yes")


def test_fijis_mineral_water_at_fob_is_worked_in_test_freight_by_code():
    """Fiji's mineral water is worked by hand from its own Census line, beside the partner-ratio figure, in
    tests/test_freight_by_code.py; here only the committed row: 0.3038% at FOB, 0.2786% at CIF."""
    from tariffatlas.paths import DATA
    with (DATA / "comtrade" / "unit_values.csv").open(newline="", encoding="utf-8") as handle:
        row = next(r for r in csv.DictReader(handle) if (r["partner"], r["subheading"]) == ("FJI", "2201.10.00"))
    assert (row["rate"], row["hs6_trade_usd"], row["hs6_quantity"], row["subheadings"]) == (
        "0.26¢/liter", "60258.00", "64564.000", "1")
    assert (round(float(row["ave"]), 4), round(float(row["ave_cif"]), 4)) == (0.3038, 0.2786)


# -- The page ----------------------------------------------------------------

def test_the_country_page_shows_both_averages_with_their_source(browser, store):
    html = browser.text("/country/TWN")
    assert "Simple, ad valorem only" in html and "Trade-weighted with AVE" in html
    assert "Source of the averages with AVE" in html and "tariffatlas/spark/unit_values.py" in html
    food = store.ordinary_rates("TWN")["Food Products"]
    assert "%.2f%%" % food["weighted_average"] in html and "%.2f%%" % food["weighted_average_with_ave"] in html
    assert "Comtrade reports this code in" in html
    exported = browser.text("/export/ordinary/TWN.csv")
    assert "simple_average_with_ave_pct,weighted_average_with_ave_pct" in exported.splitlines()[0]
