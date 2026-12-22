"""Passenger vehicles and wood products taken out of the country-wide scenarios: the Census reader of the 10-digit
lines of chapters 44, 87 and 94, the dbt models stg_census_hts10, int_vehicles_wood_lines and vehicles_wood_off_lists
(on the stored data and on a refresh made by hand), and the scenario rule that charges the country-wide duty only on
each group's trade off the two lists.

The hand-made refresh. Lists (live headings): 9903.94.01 names 8703.23.01 and 8704.21.01 (passenger vehicles and
light trucks); 9903.76.01 names both 4407 and 4407.11.00 (so the line 4407.11.0000 is named twice and must count
once); 9903.76.02 names the 10-digit line 9401.61.4011. Japan's 2025 Census lines and 2023 trade by code:

    code     Census 10-digit lines (2025)                       on a list            Comtrade (2023)
    870323   8703230110 $600, 8703230190 $400                   vehicles, whole        $2,000
    870421   8704210100 $300                                    vehicles, whole          $100
    870422   8704221120 $700                                    none                   $1,000
    870899   (no line)                                          cannot be split          $300
    880240   (chapter 88, not in the file)                      none                   $5,000
    440711   4407110000 $500                                    wood, whole              $800
    440910   4409100500 $250                                    none                     $200
    480100   (chapter 48, not in the file)                      none                   $1,000
    940161   9401614011 $900, 9401614001 $100                   wood, 900 of 1,000     $1,000

By hand, each Comtrade dollar times its code's share on a list:

    Transportation  imports 8,400  vehicles 2,000 + 100 = 2,100  off 6,300  share 0.75
                    split 3,100 (870323, 870421, 870422), unsplit 300 (870899)
                    Census: 2,000 in all, 1,300 on the vehicle list, 700 off
    Wood            imports 2,000  wood 800                       off 1,200  share 0.6
                    Census: 750 in all, 500 on the wood lists
    Miscellaneous   imports 1,000  wood 1,000 * 900/1,000 = 900   off   100  share 0.1
                    Census: 1,000 in all, 900 on the wood lists
"""
import csv
import json
import zipfile
from collections import defaultdict

import pytest

from tariffatlas import analysis, impact
from tariffatlas.paths import DATA, ROOT
from tariffatlas.sources import census

SAMPLES = ROOT / "tests" / "data" / "census" / "vehicles_wood"
HTS10 = DATA / "census" / census.HTS10_FILE
HS6 = DATA / "census" / census.HS6_FILE
MART = DATA / "history" / "vehicles_wood_off_lists.csv"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def zipped(tmp_path):
    archive = tmp_path / "IMDB2512.ZIP"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "imp_detl_2512_jpn_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "country_sample.txt").read_bytes())
    return archive


# -- The reader --------------------------------------------------------------------------------------------------

def test_the_reader_adds_up_districts_programs_and_rate_provisions_to_the_stored_rows(tmp_path):
    """tests/data/census/vehicles_wood/ holds every Japanese line of 8704.21, 8704.22 and 9401.61 in IMP_DETL.TXT of
    December 2025 (145 lines, one per district of entry and unlading, program and rate provision) and Japan's line
    of COUNTRY.TXT. 8704.21.0100 has 32 lines, from $2,057 to $460,371, adding up to $1,629,770, the stored row."""
    archive = zipped(tmp_path)
    countries = census.country_codes(census.zipped_lines(archive, census.COUNTRIES), {"JAPAN": "JPN"})
    assert countries == {"5880": "JPN"}
    lines = list(census.detail_lines(archive))
    assert len(lines) == 145
    rows, totals = census.chapter_lines(lines, countries)
    stored = {(r["partner"], r["hts10"]): int(r["value_usd"]) for r in read(HTS10)}
    assert len(rows) == 14
    assert all(r["value_usd"] == stored[r["partner"], r["hts10"]] for r in rows)
    assert {r["hts10"]: r["value_usd"] for r in rows}["8704210100"] == 1629770
    stored_totals = {(r["partner"], r["hs6"]): int(r["value_usd"]) for r in read(HS6)}
    assert [(r["hs6"], r["value_usd"]) for r in totals] == [("870421", 1629770), ("870422", 194815447),
                                                            ("940161", 2284010)]
    assert all(r["value_usd"] == stored_totals[r["partner"], r["hs6"]] for r in totals)


def test_a_line_of_another_month_or_a_short_line_stops_the_reader(tmp_path):
    lines = list(census.detail_lines(zipped(tmp_path)))
    with pytest.raises(census.CensusError, match="not 2025-11"):
        census.chapter_lines(lines, {"5880": "JPN"}, month=11)
    with pytest.raises(census.CensusError, match="fewer than the layout"):
        census.chapter_lines([lines[0][:300]], {"5880": "JPN"})


def test_only_the_three_chapters_and_known_countries_are_read(tmp_path):
    lines = list(census.detail_lines(zipped(tmp_path)))
    assert census.chapter_lines(lines, {"5880": "JPN"}, chapters=("44",)) == ([], [])
    assert census.chapter_lines(lines, {"1220": "CAN"}) == ([], [])


def test_the_stored_10_digit_lines_add_up_to_the_stored_6_digit_totals():
    """The two files of scripts/refresh.py census_hts10: 22,538 lines of 187 partners, 8,972 six-digit totals."""
    lines, totals = read(HTS10), read(HS6)
    assert (len(lines), len(totals), len({r["partner"] for r in lines})) == (22538, 8972, 187)
    added = defaultdict(int)
    for r in lines:
        assert r["hts10"][:2] in census.LIST_CHAPTERS and r["year"] == "2025" and len(r["hts10"]) == 10
        added[r["partner"], r["hts10"][:6]] += int(r["value_usd"])
    assert added == {(r["partner"], r["hs6"]): int(r["value_usd"]) for r in totals}


def test_the_manifest_records_the_file_and_its_source():
    entry = json.loads((DATA / "manifest.json").read_text())["census_hts10"]
    assert entry["files"] == ["data/census/" + census.HTS10_FILE, "data/census/" + census.HS6_FILE]
    assert entry["months"] == "2025-01 to 2025-12" and entry["records"] == 22538
    assert entry["monthly_files"] == ["https://www.census.gov/trade/downloads/2025/Merch/im_m/IMDB2512.ZIP"]


# -- Japan by hand from the stored files -------------------------------------------------------------------------

VEHICLES = ["87032201", "87032301", "87032401", "87033101", "87033201", "87033301", "87034000", "87035000",
            "87036000", "87037000", "87038000", "87039001", "87042101", "87043101", "87044100", "87045100", "87046000"]


def mart():
    rows = read(MART)
    newest = max(r["as_of"] for r in rows)
    return {(r["partner"], r["product_group"]): r for r in rows if r["as_of"] == newest}


def test_the_vehicle_list_is_the_17_entries_of_note_33b():
    named = sorted(r["hts_prefix"] for r in read(DATA / "hts" / "list_codes.csv") if r["heading"] == "9903.94.01")
    assert named == VEHICLES


def test_japans_transport_equipment_off_the_vehicle_list_by_hand_to_the_dollar():
    """Japan's 2023 trade by code in the WITS group Transportation (chapters 86 to 89, data/comtrade/
    us_imports_hs6.csv) is $52,521,848,207. Its 2025 Census lines in chapter 87 (data/census/
    imports_hts10_ch44_87_94.csv) put each of 15 codes wholly on the vehicle list (every 10-digit line of the code
    starts with one of the 17 entries of note 33(b)), and none of its other codes has a line on it:

        870323  cars, 1,500 to 3,000 cc, spark ignition   $17,323,071,936   Census $14,193,873,638, all on
        870324  cars, over 3,000 cc                        $9,015,648,421   Census  $4,602,928,570, all on
        870340  hybrids, not plug-in                       $7,050,749,185   Census $10,849,435,662, all on
        870322  cars, 1,000 to 1,500 cc                    $2,924,353,744   Census  $1,904,768,578, all on
        870360  plug-in hybrids                            $2,402,386,921   Census  $3,811,117,157, all on
        870380  electric cars                              $2,131,655,124   Census  $1,592,743,412, all on
        and nine more codes                                   $48,085,362
                                                          ---------------
        on the vehicle list                               $40,895,950,693
        off it: 52,521,848,207 - 40,895,950,693 =         $11,625,897,514   share 0.221353549

    In Census's own dollars, Japan's chapter 87 lines of codes it also sold in 2023 add up to $45,872,939,285, of
    which $36,980,523,312 are on the list and $8,892,415,973 off it. (Six codes Japan sold in 2025 but not in 2023,
    $100,718 in all, have no Comtrade dollars to split.)"""
    trade = {r["hs6"]: float(r["value_usd"]) for r in read(DATA / "comtrade" / "us_imports_hs6.csv")
             if r["partner"] == "JPN" and "86" <= r["hs6"][:2] <= "89"}
    lines = defaultdict(lambda: [0, 0])
    for r in read(HTS10):
        if r["partner"] == "JPN" and r["hts10"][:2] == "87":
            lines[r["hts10"][:6]][0 if any(r["hts10"].startswith(p) for p in VEHICLES) else 1] += int(r["value_usd"])
    whole = sorted(code for code, (on, off) in lines.items() if on and code in trade)
    assert len(whole) == 15 and all(lines[code][1] == 0 for code in whole)
    assert not any(on for code, (on, _) in lines.items() if code not in whole)
    on_list = sum(trade[code] for code in whole)
    big = {"870323": 17323071936, "870324": 9015648421, "870340": 7050749185, "870322": 2924353744,
           "870360": 2402386921, "870380": 2131655124}
    assert {code: trade[code] for code in big} == big and on_list - sum(big.values()) == 48085362
    assert (sum(trade.values()), on_list) == (52521848207, 40895950693)

    row = mart()["JPN", "Transportation"]
    assert (row["year"], row["census_year"]) == ("2023", "2025")
    assert float(row["imports_usd"]) == 52521848207
    assert float(row["vehicles_usd"]) == 40895950693 and float(row["wood_usd"]) == 0
    assert float(row["off_lists_usd"]) == 52521848207 - 40895950693 == 11625897514
    assert float(row["off_lists_share"]) == 0.221353549
    shared = [code for code in lines if code in trade]
    assert sum(sum(lines[code]) for code in shared) == float(row["census_usd"]) == 45872939285
    assert float(row["census_vehicles_usd"]) == 36980523312 and float(row["census_off_lists_usd"]) == 8892415973
    assert sum(sum(v) for code, v in lines.items() if code not in trade) == 100718


def test_a_6_digit_code_of_furniture_is_split_by_its_10_digit_lines():
    """9401.61, upholstered seats with wooden frames: of Japan's $2,284,010 in 2025, the four lines note 37(d) names
    (9401.61.4011 $975,641, 9401.61.4031 $282,620, 9401.61.6011 $325,847, 9401.61.6031 $477,216) are $2,061,324,
    90.25%; the other six lines ($222,686) pay no section 232 duty, so the country-wide duty still reaches them."""
    lines = {r["hts10"]: int(r["value_usd"]) for r in read(HTS10) if r["partner"] == "JPN" and r["hts10"][:6] == "940161"}
    named = [r["hts_prefix"] for r in read(DATA / "hts" / "list_codes.csv") if r["heading"] == "9903.76.02"]
    on = sum(v for code, v in lines.items() if code in named)
    assert (sum(lines.values()), on, sum(lines.values()) - on) == (2284010, 2061324, 222686)
    assert round(on / sum(lines.values()), 4) == 0.9025


def test_the_mart_keeps_every_dollar_and_only_the_three_groups():
    rows = mart()
    assert {group for _, group in rows} == {"Wood", "Transportation", "Miscellaneous"}
    for row in rows.values():
        imports, off = float(row["imports_usd"]), float(row["off_lists_usd"])
        assert -0.01 <= off <= imports + 0.01
        assert abs(imports - float(row["vehicles_usd"]) - float(row["wood_usd"]) - off) < 0.02
        assert float(row["split_usd"]) + float(row["unsplit_usd"]) <= imports + 0.01


# -- The scenario rule -------------------------------------------------------------------------------------------

def test_off_the_lists_by_hand():
    """A group 40% on the lists: with no list part 60% of it is charged; with the vehicle list chosen and 30% of the
    group on its slice, 10% of the group is still on the lists, out of the 70% left: 1 - 0.1 / 0.7."""
    assert analysis.off_vehicles_wood(0.4) == pytest.approx(0.6)
    assert analysis.off_vehicles_wood(0.4, 0.3) == pytest.approx(1 - 0.1 / 0.7)
    assert analysis.off_vehicles_wood(0.4, 0.5) == 1.0
    assert analysis.off_vehicles_wood(1.0, 1.0) == 1.0


def test_the_coverage_is_charged_on_the_share_off_the_lists():
    group = {"cover_high": 0.9, "cover_low": 0.5, "off_vehicles_wood": 0.25}
    assert impact.group_coverage(group, 0.75, 0.5) == pytest.approx((0.9 - 0.5 * 0.4) * 0.25)
    assert impact.group_coverage({"off_vehicles_wood": 0.5}, 0.75, 0.5) == 0.375
    assert impact.group_coverage({"cover_high": 0.9, "cover_low": 0.5}, 0.75, 0.5) == pytest.approx(0.7)


def test_japans_country_scenario_charges_the_country_wide_duty_off_the_lists(store):
    """Japan's country-wide heading 9903.05.49 (15% in all, less the column 1 rate) is excepted by 9903.05.90 for
    passenger vehicles and wood products. Transportation is charged on 22.1% of its trade; before this change it
    was charged on all of it. Central figures, US imports side (in the CHANGELOG with the old ones):

                                         before              now
        lost sales                   $26,265,293,066   $18,238,327,318
        extra duty                    $9,780,406,337    $6,909,959,175
        Transportation, lost sales   $10,695,323,740    $2,671,237,097
    """
    result = analysis.analyse(store, "JPN", draws=200)
    central = result["imports"]["central"]
    assert (round(central["lost_sales"]), round(central["extra_duty"])) == (18238327318, 6909959175)
    groups = {g["group"]: g for g in result["imports"]["groups"]}
    transport = groups["Transportation"]
    assert transport["off_vehicles_wood"] == pytest.approx(0.221353549)
    assert round(transport["lost_sales"]) == 2671237097
    assert "off_vehicles_wood" not in groups["Mach and Elec"]
    before = [{k: v for k, v in g.items() if k != "off_vehicles_wood"} for g in result["imports"]["groups"]]
    old = impact.central(before, analysis.import_ranges(before))
    assert (round(old["lost_sales"]), round(old["extra_duty"])) == (26265293066, 9780406337)


def test_with_the_vehicle_list_chosen_its_cars_are_not_taken_out_twice(store):
    """Japan with the vehicle list (9903.94.41, 15% in all): the list's slice of Transportation pays the list duty
    and no country-wide duty (it does not stack under the section 232 exception), and the rest of the group is
    charged the country-wide duty off the lists again only for what the list part has not already cut out."""
    result = analysis.analyse(store, "JPN", draws=200, list_heading="9903.94.01")
    transport = next(g for g in result["imports"]["groups"] if g["group"] == "Transportation")
    assert not result["list_part"]["stacks"]
    assert transport["vehicles_wood_listed"] == transport["list_share"]
    expected = analysis.off_vehicles_wood(transport["vehicles_wood_share"], transport["list_share"])
    assert transport["off_vehicles_wood"] == pytest.approx(expected)
    # The list part and the Census split name the same codes for Japan, so nearly all of the rest is off the lists.
    assert transport["off_vehicles_wood"] > 0.99


def test_the_country_page_and_its_csv_say_so(browser):
    page = browser.text("/country/JPN")
    assert 'id="vehicles-wood"' in page and "Transportation 22.1% off" in page
    assert "times 22.1% off the vehicle and wood lists" in page
    rows = {r["product_group"]: r for r in browser.rows("/export/analysis/JPN.csv") if r["side"] == "imports"}
    assert float(rows["Transportation"]["off_vehicles_wood_charged"]) == pytest.approx(0.221353549)
    assert rows["Mach and Elec"]["off_vehicles_wood_charged"] == ""


def test_the_every_origin_page_charges_each_origin_off_its_lists(store):
    """Japan's transport goods off the vehicle list are those the every-origin run charges; with the vehicle list
    chosen there, the listed slice is not cut out twice either."""
    from tariffatlas import trade_shift
    plain = {r["iso3"]: r for r in trade_shift.every_origin(store, compare=False)["rows"]}
    listed = {r["iso3"]: r for r in trade_shift.every_origin(store, list_heading="9903.94.01", compare=False)["rows"]}
    assert plain["JPN"]["change"] < 0 and listed["JPN"]["listed_before"] > 0


# -- dbt on a refresh made by hand -------------------------------------------------------------------------------

LINES_2025 = [("8703230110", 600), ("8703230190", 400), ("8704210100", 300), ("8704221120", 700),
              ("4407110000", 500), ("4409100500", 250), ("9401614011", 900), ("9401614001", 100)]
TRADE_2023 = [("870323", 2000), ("870421", 100), ("870422", 1000), ("870899", 300), ("880240", 5000),
              ("440711", 800), ("440910", 200), ("480100", 1000), ("940161", 1000)]
HEADINGS = [
    {"htsno": "9903.94.01", "description": "Passenger vehicles and light trucks, as specified in U.S. note 33",
     "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
     "countries": [], "url": "https://hts.usitc.gov/search?query=9903.94.01"},
    {"htsno": "9903.76.01", "description": "Softwood timber and lumber products, U.S. note 37",
     "general": "The duty provided in the applicable subheading + 10%", "kind": "additive", "points": 10.0,
     "countries": [], "url": "https://hts.usitc.gov/search?query=9903.76.01"},
    {"htsno": "9903.76.02", "description": "Upholstered wooden furniture products, U.S. note 37",
     "general": "The duty provided in the applicable subheading + 25%", "kind": "additive", "points": 25.0,
     "countries": [], "url": "https://hts.usitc.gov/search?query=9903.76.02"}]
PROGRAMS = [{"id": "s232-autos", "name": "Passenger vehicles", "ranges": [["9903.94.01", "9903.94.99"]],
             "status": "in force", "evidence": [{"document": "2026-00001", "quote": "shall apply"}]},
            {"id": "s232-wood", "name": "Wood products", "ranges": [["9903.76.01", "9903.76.04"]],
             "status": "in force", "evidence": [{"document": "2026-00002", "quote": "shall apply"}]}]


def write_refresh(folder):
    from test_usmca_claimed_share import write_refresh as usmca_refresh
    usmca_refresh(folder, months={})
    (folder / "census" / "usmca_monthly").mkdir(parents=True, exist_ok=True)
    (folder / "census" / "usmca_monthly" / "2025-04.csv").write_text(
        "year,month,partner,hs6,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n")
    (folder / "programs.json").write_text(json.dumps(PROGRAMS))
    (folder / "hts" / "chapter99.json").write_text(json.dumps({"release": {"name": "test"}, "headings": HEADINGS}))
    (folder / "hts" / "chapters.jsonl").write_text("".join(
        json.dumps({"htsno": code, "indent": 1, "description": "Line " + code, "units": [], "general": "Free",
                    "special": "", "other": ""}) + "\n" for code in ("8703.23.01", "4407.11.00", "9401.61.40")))
    (folder / "hts" / "lists.csv").write_text(
        "list_key,heading,note,subdivision,what,quote,condition,not_subject_to,exclusive_with,excludes,statement\n"
        "33b,9903.94.01,33,(b),Passenger vehicles and light trucks,(b) apply to,,,,,\n"
        "37b,9903.76.01,37,(b),Softwood timber and lumber,(b) apply to,,,,,\n"
        "37d,9903.76.02,37,(d),Upholstered wooden furniture,(d) apply to,,,,,\n")
    (folder / "hts" / "list_codes.csv").write_text(
        "list_key,heading,title,entry,hts_prefix\n"
        "33b,9903.94.01,(b),8703.23.01,87032301\n33b,9903.94.01,(b),8704.21.01,87042101\n"
        "37b,9903.76.01,(b),4407,4407\n37b,9903.76.01,(b),4407.11.00,44071100\n"
        "37d,9903.76.02,(d),9401.61.4011,9401614011\n")
    (folder / "comtrade" / "us_imports_hs6.csv").write_text("partner,year,hs6,value_usd\n" + "".join(
        "JPN,2023,%s,%d\n" % row for row in TRADE_2023))
    (folder / "census" / census.HTS10_FILE).write_text("partner,year,hts10,value_usd\n" + "".join(
        "JPN,2025,%s,%d\n" % row for row in LINES_2025))
    totals = defaultdict(int)
    for code, value in LINES_2025:
        totals[code[:6]] += value
    (folder / "census" / census.HS6_FILE).write_text("partner,year,hs6,value_usd\n" + "".join(
        "JPN,2025,%s,%d\n" % row for row in sorted(totals.items())))
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["census_hts10"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["wto_notifications"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["us_exports"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["eurostat_cn8"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["census_exports_sb8"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["bound_lines"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["hs_correlation"] = {"files": [], "retrieved": "2026-12-13"}
    manifest["bound_unit_aves"] = {"files": [], "retrieved": "2026-12-13"}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    return folder


@pytest.fixture(scope="module")
def hand_made(tmp_path_factory):
    pytest.importorskip("dbt.cli.main")
    import warehouse
    root = tmp_path_factory.mktemp("vehicles_wood")
    warehouse.record(write_refresh(root / "data"), root / "history", database=root / "build.duckdb")
    return {r["product_group"]: r for r in read(root / "history" / "vehicles_wood_off_lists.csv")}, root


def figures(row, names):
    return tuple(float(row[n]) for n in names)


def test_the_mart_matches_the_hand_made_refresh_worked_out_by_hand(hand_made):
    rows, _ = hand_made
    assert sorted(rows) == ["Miscellaneous", "Transportation", "Wood"]
    names = ("imports_usd", "split_usd", "unsplit_usd", "vehicles_usd", "wood_usd", "off_lists_usd", "off_lists_share")
    assert figures(rows["Transportation"], names) == (8400, 3100, 300, 2100, 0, 6300, 0.75)
    assert figures(rows["Wood"], names) == (2000, 1000, 0, 0, 800, 1200, 0.6)
    assert figures(rows["Miscellaneous"], names) == (1000, 1000, 0, 0, 900, 100, 0.1)
    census_names = ("census_usd", "census_vehicles_usd", "census_wood_usd", "census_off_lists_usd")
    assert figures(rows["Transportation"], census_names) == (2000, 1300, 0, 700)
    assert figures(rows["Wood"], census_names) == (750, 0, 500, 250)
    assert figures(rows["Miscellaneous"], census_names) == (1000, 0, 900, 100)
    assert (rows["Wood"]["as_of"], rows["Wood"]["year"], rows["Wood"]["census_year"]) == ("2026-12-13", "2023", "2025")


def test_a_line_two_entries_of_one_list_name_is_one_row(hand_made):
    import duckdb
    _, root = hand_made
    with duckdb.connect(str(root / "build.duckdb")) as connection:
        rows = connection.execute("select hts10, on_vehicles, on_wood, wood_heading from main.int_vehicles_wood_lines "
                                  "order by hts10").fetchall()
    assert len(rows) == len(LINES_2025)
    assert ("4407110000", False, True, "9903.76.01") in rows
    assert ("8704221120", False, False, None) in rows and ("9401614001", False, False, None) in rows


def test_the_lines_must_add_up_to_the_6_digit_totals(tmp_path):
    """A 6-digit total the lines do not add up to (a line lost on the way) fails the dbt test
    hts10_lines_add_up_to_census_hs6, and the build with it."""
    pytest.importorskip("dbt.cli.main")
    import warehouse
    folder = write_refresh(tmp_path / "data")
    path = folder / "census" / census.HS6_FILE
    path.write_text(path.read_text().replace("JPN,2025,870323,1000", "JPN,2025,870323,1001"))
    with pytest.raises(warehouse.WarehouseError, match="hts10_lines_add_up_to_census_hs6"):
        warehouse.record(folder, tmp_path / "history", database=tmp_path / "build.duckdb")
