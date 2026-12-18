"""The heading a good of a conditional list falls to when it does not meet the condition, and the UK's car quota
(issue 127).

A list given by a condition no code can show (the certified drones of note 43(d), certified truck parts 9903.74.09,
intermodal chassis 9903.91.12, ship-to-shore cranes 9903.91.14) is charged on the share of its trade the user states
meets the condition. Before, the rest paid nothing on that list. Now it pays the heading its note pairs it with
(the dbt model int_condition_pairs, from the seed condition_pairs): a drone whose critical components are not
certified falls to 9903.08.21 (+ 100) or 9903.08.22 (+ 25), whichever subdivision of note 43(c) names its code.

The UK's passenger vehicles (9903.94.01, + 25) have a tariff-rate quota (9903.94.31, note 33(i)): 7.5 within
100,000 vehicles a year and 25,000 a quarter, 25 beyond. Filled month by month from Census's 2025 counts (the mart
quota_fill_monthly, tests/test_quota_fill.py), $5,895,694,684.12 of the $7,211,473,115 the UK's 111,723 cars were
worth fit within the quota, so that share of their dollars is charged 7.5.

Every figure below is worked from the stored files: data/comtrade/us_imports_hs6.csv (2023 trade by code),
data/hts/list_codes.csv and chapters.jsonl (which lines a list names), data/hts/quotas.csv,
data/census/quota_lines_hts10.csv and quota_monthly_hts10.csv. A code's dollars are split evenly over its 8-digit subheadings, then over a
subheading's 10-digit lines (int_list_units).
"""
import csv
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from tariffatlas import analysis
from tariffatlas.paths import DATA
from tariffatlas.sources import census, list_notes

SAMPLES = Path(__file__).parent / "data" / "census" / "quota"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def uk_trade():
    """{hs6: dollars} of the UK's 2023 US imports by code."""
    return {r["hs6"]: float(r["value_usd"]) for r in read(DATA / "comtrade" / "us_imports_hs6.csv")
            if r["partner"] == "GBR" and r["year"] == "2023"}


def schedule():
    """({hs6: set of 8-digit subheadings}, {8-digit: set of 10-digit lines}) of the stored schedule."""
    subheadings, lines = {}, {}
    for line in (DATA / "hts" / "chapters.jsonl").read_text().splitlines():
        digits = json.loads(line)["htsno"].replace(".", "")
        if len(digits) >= 8:
            subheadings.setdefault(digits[:6], set()).add(digits[:8])
        if len(digits) == 10:
            lines.setdefault(digits[:8], set()).add(digits)
    return subheadings, lines


def exact(part):
    """The part with each group's covered_share put back to dollars over imports (the store keeps it rounded)."""
    return dict(part, groups={g: dict(r, covered_share=r["covered_usd"] / r["imports_usd"])
                              for g, r in part["groups"].items()})


def duty_usd(fields, imports):
    if "list_slices" in fields:
        return sum(share * imports * rate for share, rate, _ in fields["list_slices"])
    return fields["list_share"] * imports * fields["list_rate"]


# The pairs themselves ----------------------------------------------------------------------------------------------

def test_every_conditional_list_has_one_pair_quoted_from_the_stored_notes(store):
    """The seed names one pair for each of the five conditional lists, and each quote is in the stored text: the
    note's sentences for the list (data/hts/lists.csv) or the paired heading's own text (chapter99.json). The dbt
    tests every_conditional_heading_has_one_pair and condition_pairs_quote_the_notes hold the same in the build."""
    lists = {r["heading"]: r for r in read(DATA / "hts" / "lists.csv")}
    texts = {h["htsno"]: h["description"] for h in json.loads((DATA / "hts" / "chapter99.json").read_text())["headings"]}
    pairs = {r["heading"]: r for r in read(Path(__file__).parent.parent / "warehouse" / "seeds" / "condition_pairs.csv")}
    conditional = {h for h, r in lists.items() if r["statement"]}
    assert set(pairs) == conditional == {"9903.08.23", "9903.08.24", "9903.74.09", "9903.91.12", "9903.91.14"}
    for heading, pair in pairs.items():
        place = lists[heading]["quote"] + " " + lists[heading]["condition"] if pair["quote_place"] == "note" \
            else texts[pair["quote_place"]]
        assert pair["quote"] in place, heading
        assert all(h in texts for h in pair["paired_headings"].split()), heading
    assert pairs["9903.08.23"]["paired_headings"] == "9903.08.21 9903.08.22"
    assert pairs["9903.74.09"]["paired_headings"] == "9903.74.08"


# The UK's drones, 40% certified --------------------------------------------------------------------------------------

def test_the_uks_drones_at_40_percent_certified_by_hand_from_the_stored_files(store):
    """9903.08.23 (+ 10) names, among others, 8504.40.9580 and 8537.10.9170 (machinery) and 8806.21, .22, .23, .24,
    .92, 8807.10, .20, .30 and 8807.90.90 (transport equipment) that the UK sold in 2023. The splits:

        8504.40 has five subheadings and 8504.40.95 twelve lines: 1/5 x 1/12 = 1/60 of $171,357,896 = $2,855,964.93
        8537.10 has four subheadings and 8537.10.91 five lines:   1/4 x 1/5  = 1/20 of $367,225,186 = $18,361,259.30
        8807.90 has two subheadings: 8807.90.90 is half of $14,224,114 = $7,112,057
        every other code is named whole

    machinery $21,217,224.23; transport equipment 3,071 + 31,272 + 55,984 + 88,850 (8806.21/.22/.23/.92, $179,177)
    + 3,896,432 + 58,595,996 + 87,553,494 + 2,064,695,414 + 7,112,057 = $2,222,032,570.

    Every one of these lines is on 9903.08.21's list, so an uncertified drone pays its 100 points (the higher
    heading). At 40% certified:

        machinery   0.4 x 21,217,224.23 x 10% + 0.6 x 21,217,224.23 x 100%       =    $13,579,023.51
        transport   0.4 x 2,222,032,570 x 10% + 0.6 x 2,222,032,570 x 100%       = $1,422,100,844.80

    Claiming the lower heading: the six codes 8806.21, .22, .23, .91, .92, .93 are on both 9903.08.21 (with thermal
    imaging) and 9903.08.22 (+ 25, without), so the $179,177 of them pays 25:

        transport   88,881,302.80 + 0.6 x (2,222,032,570 - 179,177) x 100% + 0.6 x 179,177 x 25% = $1,422,020,215.15
    """
    trade = uk_trade()
    subheadings, lines = schedule()
    assert len(subheadings["850440"]) == 5 and len(lines["85044095"]) == 12
    assert len(subheadings["853710"]) == 4 and len(lines["85371091"]) == 5
    assert len(subheadings["880790"]) == 2
    codes = {r["hts_prefix"] for r in read(DATA / "hts" / "list_codes.csv") if r["heading"] == "9903.08.23"}
    assert {"8504409580", "8537109170", "88079090", "88062400", "88071000"} <= codes
    machinery = round(trade["850440"] / 60, 2) + round(trade["853710"] / 20, 2)
    assert (round(trade["850440"] / 60, 2), round(trade["853710"] / 20, 2)) == (2855964.93, 18361259.30)
    thermal = sum(trade[c] for c in ("880621", "880622", "880623", "880692"))
    assert thermal == 179177
    transport = thermal + sum(trade[c] for c in ("880624", "880710", "880720", "880730")) + trade["880790"] / 2
    assert (round(machinery, 2), transport) == (21217224.23, 2222032570.0)
    # The two parts by hand.
    by_hand = {"Mach and Elec": 0.4 * machinery * 0.10 + 0.6 * machinery,
               "Transportation": 0.4 * transport * 0.10 + 0.6 * transport}
    assert (round(by_hand["Mach and Elec"], 2), round(by_hand["Transportation"], 2)) == (13579023.51, 1422100844.80)
    lower = 0.4 * transport * 0.10 + 0.6 * (transport - thermal) + 0.6 * thermal * 0.25
    assert round(lower, 2) == 1422020215.15
    # The app, on the mart's dollars.
    part = exact(analysis.list_part(store, "GBR", "9903.08.23", stated=True, share=0.4))
    for group, want in by_hand.items():
        row = part["groups"][group]
        assert row["paired_headings"] == "9903.08.21 9903.08.22" and row["paired_usd"] == row["covered_usd"]
        fields = analysis.list_fields(part, group, 0.0)
        assert round(duty_usd(fields, row["imports_usd"]), 2) == round(want, 2), group
        assert fields["paired_points"] == 100.0
    row = part["groups"]["Transportation"]
    assert row["paired_points_lower"] == pytest.approx((transport - thermal + thermal * 0.25) / transport * 100,
                                                       abs=5e-9)
    fields = analysis.list_fields(dict(part, claim="lower"), "Transportation", 0.0)
    assert round(duty_usd(fields, row["imports_usd"]), 2) == 1422020215.15


# The UK's truck parts, 50% certified -------------------------------------------------------------------------------

def test_the_uks_truck_parts_at_50_percent_certified_pay_nothing_on_the_uncertified_half(store):
    """Certified truck parts, 9903.74.09 (+ 25, note 38(j)), reach $10,806,229,549.67 of the UK's transport
    equipment. Their pair is 9903.74.08 (+ 25), the truck-parts list of note 38(i). But note 38(j)(ii) leaves
    "articles classifiable in the provisions of subdivision (i) of this note" out of 9903.74.09's list, so no code of
    9903.74.08's list is on 9903.74.09's: an uncertified truck part of 9903.74.09's list is on no list at all and
    pays only the country-wide duty. At 50% certified:

        certified     0.5 x 10,806,229,549.67 x 25% = $1,350,778,693.71
        uncertified   0.5 x 10,806,229,549.67 x 0   = $0.00

    The issue expected the uncertified half to pay 9903.74.08; the stored note says it cannot."""
    rows = read(DATA / "hts" / "list_codes.csv")
    certified = {r["hts_prefix"] for r in rows if r["heading"] == "9903.74.09"}
    listed = {r["hts_prefix"] for r in rows if r["heading"] == "9903.74.08"}
    lists = {r["heading"]: r for r in read(DATA / "hts" / "lists.csv")}
    assert "(ii) articles classifiable in the provisions of subdivision (i) of this note" in \
        lists["9903.74.09"]["quote"] + " " + lists["9903.74.09"]["condition"]
    assert listed and certified and not certified & listed
    part = exact(analysis.list_part(store, "GBR", "9903.74.09", stated=True, share=0.5))
    row = part["groups"]["Transportation"]
    assert (row["covered_usd"], row["paired_usd"], row["unpaired_usd"]) == (10806229549.67, 0.0, 10806229549.67)
    fields = analysis.list_fields(part, "Transportation", 0.0)
    assert round(duty_usd(fields, row["imports_usd"]), 2) == round(0.5 * 10806229549.67 * 0.25, 2) == 1350778693.71
    assert fields["paired_share"] == 0.0 and fields["uncertified_share"] == pytest.approx(
        0.5 * 10806229549.67 / row["imports_usd"], rel=1e-12)


# The UK's cars within and beyond the quota ---------------------------------------------------------------------------

def test_the_quota_is_read_from_its_note():
    (quota,) = list_notes.quotas((DATA / "hts" / "notes_lists.txt").read_text())
    assert (quota["heading"], quota["list_key"], quota["partner"], quota["first_year"], quota["first_year_limit"],
            quota["annual_from"], quota["annual_limit"], quota["quarter_limit"]) == (
        "9903.94.31", "33b", "GBR", 2025, 65205, "2026-01-01", 100000, 25000)
    assert quota["subheadings"].split() == ["87032201", "87032301", "87032401", "87033101", "87033201", "87033301",
                                            "87034000", "87035000", "87036000", "87037000", "87038000", "87039001"]
    assert quota["quote"].endswith("Articles entered in excess of this quantity are subject to all applicable tariffs.")
    assert read(DATA / "hts" / "quotas.csv")[0]["annual_limit"] == "100000"
    with pytest.raises(list_notes.ListError, match="not worded as this reader expects"):
        list_notes.quotas("== quota 33b 9903.94.31 note 33(i) ==\nNo limits here.\n")


def test_the_uks_cars_within_and_beyond_the_quota_by_hand(store):
    """The quota's twelve subheadings are each the only subheading of their six-digit code, so the UK's 2023 sales
    of those twelve codes are the cars it names: $6,573,183,504 of the $6,574,280,137 on 9903.94.01's list in
    transport equipment (the other $1,096,633 is light trucks of 8704). The share within the quota is now filled from
    2026, the quota's own year (tests/test_quota_fill.py): Census's January to October, 79,181 cars, with November
    and December projected from 2025's, 14,941 more; no quarter reaches its room (25,000, 25,000, 27,885 and 26,589)
    and the year's 94,122 stay under 100,000, so all the cars' dollars ($6,895,152,709) are within:

        within     6,573,183,504 x 6,895,152,709 / 6,895,152,709        = $6,573,183,504.00  at 7.5 points
        beyond     6,574,280,137 - 6,573,183,504.00                     =     $1,096,633.00  at 25 points
        duty       6,573,183,504 x 7.5% + 1,096,633 x 25%
                   = 492,988,762.80 + 274,158.25                        =   $493,262,921.05

    With 2025's months standing in (111,723 cars, 32 lines, $7,211,473,115, of which $5,895,694,684.12 within, the
    first quarter's 46,747 cars against 25,000) the same sum was

        within     6,573,183,504 x 5,895,694,684.12 / 7,211,473,115     = $5,373,865,009.86  at 7.5 points
        duty       5,373,865,009.86 x 7.5% + 1,200,415,127.14 x 25%     =   $703,143,657.52

    so 2026's months take $209,880,736.47 off the UK's transport-equipment duty; all at 25 would be
    $1,643,570,034.25."""
    trade = uk_trade()
    subheadings, _ = schedule()
    (quota,) = read(DATA / "hts" / "quotas.csv")
    codes = quota["subheadings"].split()
    assert all(subheadings[c[:6]] == {c} for c in codes)
    cars = sum(trade[c[:6]] for c in codes)
    assert cars == 6573183504
    months = read(DATA / "census" / "quota_monthly_hts10.csv")
    assert {r["unit1"] for r in months} == {"NO"}
    year = {}
    for r in months:
        sums = year.setdefault((r["year"], int(r["month"])), [0, 0])
        sums[0] += int(r["quantity1"])
        sums[1] += int(r["value_usd"])
    real = [year["2026", m] for m in range(1, 11)]
    projected = [year["2025", m] for m in (11, 12)]
    assert sum(v for v, _ in real) == 79181 and sum(v for v, _ in projected) == 14941
    quarters = [sum(year["2026", m][0] for m in range(q, q + 3)) for q in (1, 4, 7)]
    assert quarters == [22115, 23411, 23962] and year["2026", 10][0] + 14941 == 24634
    assert 24634 <= 25000 + (25000 - 23411) and 23962 <= 25000 + (25000 - 22115) and 79181 + 14941 <= 100000
    dollars = sum(u for _, u in real + projected)
    assert dollars == 6895152709
    within = cars * dollars / dollars
    duty = within * 0.075 + (6574280137 - within) * 0.25
    assert round(duty, 2) == 493262921.05 and round(6574280137 * 0.25, 2) == 1643570034.25
    lines = read(DATA / "census" / "quota_lines_hts10.csv")
    assert len(lines) == 32 and sum(int(r["quantity1"]) for r in lines) == 111723
    stand_in = cars * 5895694684.12 / 7211473115
    assert round(stand_in, 2) == 5373865009.86 and sum(int(r["value_usd"]) for r in lines) == 7211473115
    before = stand_in * 0.075 + (6574280137 - stand_in) * 0.25
    assert round(before, 2) == 703143657.52 and round(before - duty, 2) == 209880736.47
    part = analysis.list_part(store, "GBR", "9903.94.01")
    row = part["groups"]["Transportation"]
    assert (row["covered_usd"], row["quota_usd"], row["within_quota_usd"], row["quota_heading"]) == (
        6574280137.0, 6573183504.0, 6573183504.0, "9903.94.31")
    assert row["quota_year"] == 2026 and row["quota_months"].startswith("2026-01 to 2026-10 from Census")
    fields = analysis.list_fields(exact(part), "Transportation", 0.0)
    assert round(duty_usd(fields, row["imports_usd"]), 2) == 493262921.05
    assert fields["quota_year"] == 2026
    assert fields["quota_points"] == 7.5 and fields["slice_names"] == ["within the quota of 9903.94.31",
                                                                      "beyond the quota"]
    # A partner without a quota pays 25 on all its cars.
    germany = analysis.list_part(store, "DEU", "9903.94.01")
    assert not germany["groups"]["Transportation"]["within_quota_usd"]


def test_the_quota_carries_into_a_pair_with_the_car_parts_list(store):
    """The UK's cars and car parts (9903.94.05, + 25) add on a good on both; none is on both, so the pair's duty on
    transport equipment is the cars' $493,262,921.05 plus the parts' 423,332,979.71 x 25% = $105,833,244.93."""
    first = analysis.list_part(store, "GBR", "9903.94.01")
    second = analysis.list_part(store, "GBR", "9903.94.05")
    pair = analysis.list_pair(store, "GBR", first, second)
    assert (pair["quota_heading"], pair["quota_side"], pair["quota_points"]) == ("9903.94.31", "first", 7.5)
    row = pair["groups"]["Transportation"]
    row = dict(row, **{k + "_share": row[k + "_usd"] / row["imports_usd"] for k in ("first_only", "second_only",
                                                                                  "both")})
    pair = dict(pair, groups=dict(pair["groups"], Transportation=row))
    assert (row["first_only_usd"], row["second_only_usd"], row["both_usd"]) == (6574280137.0, 423332979.71, 0.0)
    fields = analysis.list_fields(first, "Transportation", 0.0, second, pair)
    assert round(duty_usd(fields, row["imports_usd"]), 2) == round(493262921.05 + 105833244.93, 2)


def test_the_quota_lines_are_read_from_the_census_file(tmp_path, monkeypatch):
    """tests/data/census/quota/ holds every UK line of the quota's 32 ten-digit numbers in IMP_DETL.TXT of December
    2025 (424 lines, one per district, program and rate provision), one German line the reader must skip, and their
    CONCORD.TXT and COUNTRY.TXT lines. refresh_census_quota adds them up to the stored file, line for line."""
    import refresh                                  # scripts/refresh.py
    cache, data = tmp_path / "cache", tmp_path / "data"
    cache.mkdir()
    (data / "hts").mkdir(parents=True)
    shutil.copy(DATA / "hts" / "quotas.csv", data / "hts" / "quotas.csv")
    with zipfile.ZipFile(cache / ("IMDB%02d%02d.ZIP" % (census.UNITS_YEAR % 100, census.UNITS_MONTH)), "w") as handle:
        handle.writestr("IMP_DETL.txt", (SAMPLES / "imp_detl_2512_quota_sample.txt").read_bytes())
        handle.writestr("CONCORD.txt", (SAMPLES / "concord_quota_sample.txt").read_bytes())
        handle.writestr("COUNTRY.txt", (SAMPLES / "country_sample.txt").read_bytes())
    recorded = {}
    monkeypatch.setattr(refresh, "record", lambda name, **entry: recorded.update({name: entry}))
    rows = refresh.refresh_census_quota(cache=cache, data=data)
    assert len(rows) == 32 and sum(r["quantity1"] for r in rows) == 111723
    assert (data / "census" / census.QUOTA_FILE).read_text() == (DATA / "census" / census.QUOTA_FILE).read_text()
    assert recorded["census_quota"]["records"] == 32 and recorded["census_quota"]["quotas"] == ["9903.94.31"]


# The country page and its CSV ----------------------------------------------------------------------------------------

def test_the_country_page_shows_both_parts_of_the_stated_list(browser):
    """The UK's drones at 40% certified: in the page's table every uncertified dollar of transport equipment is under
    9903.08.21 at 100 points and none is off the lists (the page applies the mart's shares to the group's trade in its
    scenario); truck parts at 50% give their uncertified half off the lists, with nothing paired."""
    page = browser.text("/country/GBR?list=9903.08.23&stated=1&condition_share=40")
    table = page[page.index('id="condition-parts"'):]
    table = table[:table.index("</table>")]
    assert "falls to the heading the note pairs it with (9903.08.21 9903.08.22)" in table
    row = table[table.index("<td>Transportation</td>"):]
    row = row[:row.index("</tr>")]
    assert "<td>100.00</td>" in row and row.count("$0") == 1, row
    trucks = browser.text("/country/GBR?list=9903.74.09&stated=1&condition_share=50")
    table = trucks[trucks.index('id="condition-parts"'):]
    row = table[table.index("<td>Transportation</td>"):]
    row = row[:row.index("</tr>")]
    cells = [c.split("</td>")[0] for c in row.split("<td>")[1:]]
    assert cells[3] == cells[5] and cells[2] == cells[6] and cells[4] == "", cells   # nothing paired; all off


def test_the_country_csv_carries_both_parts(browser):
    rows = browser.rows("/export/analysis/GBR.csv?list=9903.08.23&stated=1&condition_share=40")
    transport = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Transportation")
    assert transport["paired_headings"] == "9903.08.21 9903.08.22"
    # The shares are of the mart's imports by code ($11,314,039,162 of UK transport equipment); the page applies
    # them to the group's trade in its scenario table (trade_before_usd).
    assert float(transport["uncertified_share"]) == pytest.approx(0.6 * 2222032570 / 11314039162, abs=1e-9)
    assert float(transport["uncertified_paired_share"]) == float(transport["uncertified_share"])
    assert float(transport["uncertified_paired_duty_usd"]) == pytest.approx(
        float(transport["uncertified_share"]) * float(transport["trade_before_usd"]), abs=0.01)


def test_the_country_page_shows_the_uks_cars_within_and_beyond_the_quota(browser):
    page = browser.text("/country/GBR?list=9903.94.01")
    table = page[page.index('id="quota-parts"'):]
    table = table[:table.index("</table>")]
    assert "Heading 9903.94.31" in table and "U.S. note 33(i)" in table
    row = table[table.index("<td>Transportation</td>"):]
    assert "<td>7.50</td>" in row and "<td>25.00</td>" in row
    rows = browser.rows("/export/analysis/GBR.csv?list=9903.94.01")
    transport = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Transportation")
    assert (transport["quota_heading"], transport["quota_points"]) == ("9903.94.31", "7.5")
    assert float(transport["within_quota_share"]) == pytest.approx(6573183504 / 11314039162, abs=1e-9)
    assert (transport["quota_year"], transport["quota_months"][:30]) == ("2026", "2026-01 to 2026-10 from Census")
    assert "The year filled is 2026" in table and "2026-01 to 2026-10 from Census" in table
    assert "2026-11 to 2026-12 projected from the same months of 2025" in table
