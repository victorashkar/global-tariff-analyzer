"""A share for a list on a stated condition, and the heading an importer claims of a 'one of the two' pair (issue
113, ROADMAP 3).

The five lists given by a condition no code can show (the certified drones of note 43(d), 9903.08.23 for the UK and
9903.08.24 for the EU and four others, certified truck parts 9903.74.09, intermodal chassis 9903.91.12 and
ship-to-shore cranes 9903.91.14) take a share from 0 to 100% of the listed trade that meets the condition; the rest
of that trade is charged as if off the list. Where a good on two lists pays "one of the two" (Proclamation 10984,
clauses (9) and (12)), the importer claims the higher heading, the lower, or a named one.

The worked figures use the mart's dollars. The shares the store keeps are rounded (8704.60's share of Japan's
transport trade is stored as 0.00025757), so each test puts back the exact share, dollars over imports, before the
app's rule is applied: what is tested is the rule, on the mart's own dollars, to the cent.
"""
import io

import pytest
from openpyxl import load_workbook
from pptx import Presentation

from formula_evaluator import Evaluator
from tariffatlas import analysis, list_sets
from tariffatlas.customs import batch, deck, workbook


def exact_part(part):
    """The list part with each group's covered_share put back to covered dollars over imports."""
    groups = {g: dict(r, covered_share=r["covered_usd"] / r["imports_usd"]) for g, r in part["groups"].items()}
    return dict(part, groups=groups)


def exact_pair(pair):
    """The pair with each group's three shares put back to dollars over imports."""
    groups = {}
    for g, r in pair["groups"].items():
        groups[g] = dict(r, **{k + "_share": r[k + "_usd"] / r["imports_usd"]
                               for k in ("first_only", "second_only", "both")})
    return dict(pair, groups=groups)


def duty_usd(fields, imports):
    """Dollars of list duty on the listed trade before any change in quantity: each slice's share of the group's
    imports times its rate."""
    return sum(share * imports * rate for share, rate, _ in fields["list_slices"]) if "list_slices" in fields \
        else fields["list_share"] * imports * fields["list_rate"]


# The UK's and Germany's certified drones alone ---------------------------------------------------------------------

def test_the_uks_certified_drones_alone_at_0_40_and_100_percent_by_hand(store):
    """The UK's certified drones, 9903.08.23 (+ 10%), reach two of its groups (the mart, 2023 trade by code):
    machinery $21,217,224.23 and transport equipment $2,222,032,570.00. The part not certified is not off the lists:
    note 43(a) sends it to 9903.08.21 (+ 100%) or 9903.08.22 (+ 25%), and every one of these dollars is on 9903.08.21's
    list (int_condition_units), which the importer charged the higher heading pays. By hand:

        certified     machinery                                transport equipment
          0%          21,217,224.23 x 100%      = $21,217,224.23   2,222,032,570.00 x 100%     = $2,222,032,570.00
         40%          0.4 x 21,217,224.23 x 10%                0.4 x 2,222,032,570.00 x 10%
                      + 0.6 x 21,217,224.23 x 100%             + 0.6 x 2,222,032,570.00 x 100%
                      = $13,579,023.51                         = $1,422,100,844.80
        100%          $2,121,722.42                            $222,203,257.00

    Before the pairing the uncertified 60% paid nothing on top of the country-wide duty: $848,688.97 and
    $88,881,302.80 at 40%. tests/test_condition_pairs.py works the same dollars out from the stored files."""
    part = exact_part(analysis.list_part(store, "GBR", "9903.08.23", stated=True))
    by_hand = {0: (21217224.23, 2222032570.00), 40: (13579023.51, 1422100844.80), 100: (2121722.42, 222203257.00)}
    for percent, (machinery, transport) in by_hand.items():
        taken = dict(part, condition_share=percent / 100)
        got = []
        for group in ("Mach and Elec", "Transportation"):
            row = taken["groups"][group]
            fields = analysis.list_fields(taken, group, 0.0)
            assert fields["list_points"] == 10.0 and fields["condition_share"] == percent / 100
            got.append(round(duty_usd(fields, row["imports_usd"]), 2))
        assert got == [machinery, transport], percent
    assert round(0.4 * 21217224.23 * 0.10 + 0.6 * 21217224.23, 2) == 13579023.51
    assert round(0.4 * 2222032570.00 * 0.10 + 0.6 * 2222032570.00, 2) == 1422100844.80


def test_germanys_certified_drones_alone_pay_15_percent_in_all_on_the_certified_part(store):
    """Germany's certified drones, 9903.08.24, 15% in all with column 1: above the group's ordinary rate the cap
    leaves 15 - 2.21 = 12.79 points on transport equipment (WITS weighted average 2.21%) and 15 - 1.05 = 13.95 on
    machinery (1.05%). The mart's dollars: transport $867,716,195.50, machinery $67,088,910.10, every one of them on
    9903.08.21's list, so the uncertified part pays its 100 points (the importer charged the higher heading). By hand:

        certified     machinery                          transport equipment
          0%          67,088,910.10 x 100%               867,716,195.50 x 100%
                      = $67,088,910.10                   = $867,716,195.50
         40%          0.4 x 67,088,910.10 x 13.95%       0.4 x 867,716,195.50 x 12.79%
                      + 0.6 x 67,088,910.10 x 100%       + 0.6 x 867,716,195.50 x 100%
                      = $43,996,907.24                   = $565,022,077.86
        100%          $9,358,902.96                      $110,980,901.40

    Before the pairing the uncertified part paid nothing: $3,743,561.18 and $44,392,360.56 at 40%.
    """
    part = exact_part(analysis.list_part(store, "DEU", "9903.08.24", stated=True))
    rates = {row["group"]: analysis.usable_rate(row)[0] for row in store.table("USA", "DEU").products()}
    assert (rates["Mach and Elec"], rates["Transportation"]) == (1.05, 2.21)
    by_hand = {0: (67088910.10, 867716195.50), 40: (43996907.24, 565022077.86), 100: (9358902.96, 110980901.40)}
    for percent, want in by_hand.items():
        taken = dict(part, condition_share=percent / 100)
        got = tuple(round(duty_usd(analysis.list_fields(taken, g, rates[g]), taken["groups"][g]["imports_usd"]), 2)
                    for g in ("Mach and Elec", "Transportation"))
        assert got == want, percent
    assert round(0.4 * 67088910.10 * 0.1395 + 0.6 * 67088910.10, 2) == 43996907.24
    assert round(0.4 * 867716195.50 * 0.1279 + 0.6 * 867716195.50, 2) == 565022077.86
    assert round(0.4 * 67088910.10 * 0.1395, 2) == 3743561.18 and round(867716195.50 * 0.1279, 2) == 110980901.40


# The certified drones paired with the car parts list, by the mart's rule ------------------------------------------

def test_the_uks_certified_drones_with_car_parts_at_40_percent_by_hand(store):
    """The pair the mart holds by Proclamation 11055 ('both add': 10 + 25 = 35 on a part on both), UK machinery:
    $2,855,964.93 on the drone list only, $1,577,281,814.52 on the car parts list only, $18,361,259.30 on both. At
    40% certified, the uncertified 60% is under 9903.08.21 (+ 100), which the proclamation's clause (3) also adds to
    the car parts' 25 ('both add', int_condition_pair_rules): 125 on both.

        drone list only     2,855,964.93 x (0.4 x 10% + 0.6 x 100%)              =   1,827,817.56
        car parts only      1,577,281,814.52 x 25%                               = 394,320,453.63
        on both             18,361,259.30 x (0.4 x 35% + 0.6 x 125%)             =  16,341,520.78
                                                                                   ---------------
                                                                                   412,489,791.96

    At 0% the drone list's goods pay 100 alone and 125 on both ($420,127,992.69); at 100%, 10 and 35
    ($401,032,490.88). Before the pairing the uncertified 60% paid 0 and 25: $399,759,457.42 at 40%."""
    first = analysis.list_part(store, "GBR", "9903.08.23", stated=True, share=0.4)
    second = analysis.list_part(store, "GBR", "9903.94.05")
    pair = exact_pair(analysis.list_pair(store, "GBR", first, second))
    assert pair["on_both"] == "both add" and pair["on_both_document"] == "2026-16979"
    assert pair["paired_on_both"] == "both add" and pair["paired_headings"] == "9903.08.21 9903.08.22"
    row = pair["groups"]["Mach and Elec"]
    assert (row["first_only_usd"], row["second_only_usd"], row["both_usd"]) == (2855964.93, 1577281814.52, 18361259.30)
    assert row["paired"] == {"first_only": (2855964.93, 100.0, 100.0), "both": (18361259.30, 100.0, 100.0)}
    fields = analysis.list_fields(first, "Mach and Elec", 0.0, second, pair)
    assert round(duty_usd(fields, row["imports_usd"]), 2) == 412489791.96
    assert round(2855964.93 * (0.4 * 0.10 + 0.6) + 1577281814.52 * 0.25 + 18361259.30 * (0.4 * 0.35 + 0.6 * 1.25), 2) \
        == 412489791.96
    for share, want in ((0.0, 420127992.69), (1.0, 401032490.88)):
        fields = analysis.list_fields(dict(first, condition_share=share), "Mach and Elec", 0.0, second, pair)
        assert round(duty_usd(fields, row["imports_usd"]), 2) == want


def test_germanys_certified_drones_with_car_parts_cap_first_on_the_certified_part(store):
    """Germany, machinery, at column 1 2.7% (the docking-station part of tests/test_drone_cap.py): the cap leaves
    15 - 2.7 = 12.3 points, the EU's car parts (9903.94.53, 15% in all) 12.3 too, 24.6 on both ('cap, then add').
    $12,004,546.00 on the drone list only, $6,308,189,040.78 on car parts only, $55,084,364.10 on both. A drone not
    certified is under 9903.08.21 (+ 100), with no cap, and 9903.08.21 adds to the car parts ('both add'): 112.3 on
    both. By hand:

                        0% certified           40% certified                              100% certified
        drone only      12,004,546.00 x 100%   12,004,546.00 x (0.4 x 12.3 + 0.6 x 100)%   12,004,546.00 x 12.3%
        car parts only  6,308,189,040.78 x 12.3% in each
        on both         55,084,364.10 x 112.3% 55,084,364.10 x (0.4 x 24.6 + 0.6 x 112.3)%  55,084,364.10 x 24.6%
        total           $849,771,538.90        $826,236,749.24                            $790,934,564.74

    Before the pairing the uncertified part paid 0 alone and 12.3 on both: $785,983,403.18 at 40%."""
    first = analysis.list_part(store, "DEU", "9903.08.24", stated=True)
    second = analysis.list_part(store, "DEU", "9903.94.05")
    pair = exact_pair(analysis.list_pair(store, "DEU", first, second))
    assert pair["on_both"] == "cap, then add"
    row = pair["groups"]["Mach and Elec"]
    got = []
    for share in (0.0, 0.4, 1.0):
        fields = analysis.list_fields(dict(first, condition_share=share), "Mach and Elec", 2.7, second, pair)
        got.append(round(duty_usd(fields, row["imports_usd"]), 2))
    assert got == [849771538.90, 826236749.24, 790934564.74]
    assert round(12004546.00 * (0.4 * 0.123 + 0.6) + 6308189040.78 * 0.123
                 + 55084364.10 * (0.4 * 0.246 + 0.6 * 1.123), 2) == 826236749.24


def test_the_country_page_takes_the_certified_drones_with_another_list(store):
    """Before, a list on a stated condition was the scenario's only list. Now it pairs where the mart pairs it, and a
    list the mart pairs with nothing (certified truck parts) is refused with the reason."""
    result = analysis.analyse(store, "DEU", list_heading="9903.08.24", second_list="9903.94.05", list_stated=True,
                              condition_share=0.4, draws=50)
    assert result["list_pair"]["on_both"] == "cap, then add" and result["condition_share"] == 0.4
    assert result["stated_heading"] == "9903.08.24"
    with pytest.raises(ValueError, match="pair such a list only where a proclamation settles"):
        analysis.analyse(store, "MEX", list_heading="9903.74.09", second_list="9903.94.05", list_stated=True,
                         draws=50)


# The 8704.60 pair: passenger vehicles against trucks ----------------------------------------------------------------

def test_the_8704_60_pair_under_each_claim_to_the_cent(store):
    """Electric goods vehicles, 8704.60 (one subheading, 8704.60.00, column 1 rate 25%), are on the truck list
    (9903.74.01, + 25%) and the passenger-vehicle and light-truck list (9903.94.01); Proclamation 10984, clause (9),
    charges one of the two. Japan's and Germany's own rate on the passenger-vehicle list is 15% in all (9903.94.41,
    9903.94.51), which above a 25% column 1 rate adds nothing. Japan sold the US $13,528,069 of 8704.60 in 2023,
    Germany $1,396,433. By hand, at the subheading's own 25%:

                               Japan                         Germany
        higher, or 9903.74.01  13,528,069 x 25% = $3,382,017.25   1,396,433 x 25% = $349,108.25
        lower, or 9903.94.01   $0.00                          $0.00

    At the transport group's WITS average instead (Japan 2.4%, Germany 2.21%), the lower is 15 - 2.4 = 12.6 points,
    $1,704,536.69, and 15 - 2.21 = 12.79 points, $178,603.78: charging the larger always overstates the duty an
    importer who may claim the passenger-vehicle heading owes."""
    by_hand = {"JPN": {25.0: (3382017.25, 0.00), 2.4: (3382017.25, 1704536.69)},
               "DEU": {25.0: (349108.25, 0.00), 2.21: (349108.25, 178603.78)}}
    for iso3, cases in by_hand.items():
        first = analysis.list_part(store, iso3, "9903.74.01")
        second = analysis.list_part(store, iso3, "9903.94.01")
        pair = exact_pair(analysis.list_pair(store, iso3, first, second))
        assert pair["on_both"] == "one of the two" and "clause (9)" in pair["on_both_basis"]
        row = pair["groups"]["Transportation"]
        assert row["both_usd"] == {"JPN": 13528069.0, "DEU": 1396433.0}[iso3]
        for column_1, (higher, lower) in cases.items():
            for claim, want in (("higher", higher), ("9903.74.01", higher), ("lower", lower), ("9903.94.01", lower)):
                fields = analysis.list_fields(first, "Transportation", column_1, second, pair, claim)
                on_both = fields["list_slices"][2]
                assert round(on_both[0] * row["imports_usd"] * on_both[1], 2) == want, (iso3, column_1, claim)
    assert round(13528069 * 0.126, 2) == 1704536.69 and round(1396433 * 0.1279, 2) == 178603.78


def test_the_claim_folds_into_sets_of_three_and_four_lists():
    """list_sets.points with the claim: a part on truck parts, metals and car parts of China at column 1 0 charges
    truck or car parts (one of the two, 25 each) and leaves metals out; with points that differ the claim decides."""
    rule = {"on_part": "one of two, plus the others", "charged": ("T", "C", "L"), "one_of": ("T", "C")}
    effective = {"T": 25.0, "C": 12.5, "L": 25.0}
    assert list_sets.points(rule, effective) == 50.0
    assert list_sets.points(rule, effective, "lower") == 37.5
    assert list_sets.points(rule, effective, "C") == 37.5 and list_sets.points(rule, effective, "T") == 50.0


# The form fields ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, words", [
    ("", "Share meeting the condition: enter a percent"),
    ("140", "Share meeting the condition: 140% is outside 0 to 100"),
    ("-5", "Share meeting the condition: -5% is outside 0 to 100"),
    ("many", "Share meeting the condition: &#39;many&#39; is not a number")])
def test_an_empty_or_out_of_range_share_returns_the_page_with_a_message_naming_the_field(browser, text, words):
    page = browser.text("/country/GBR?list=9903.08.23&stated=1&condition_share=%s#analysis" % text)
    assert 'role="alert"' in page and words in page


def test_the_page_states_the_share_and_the_claim_used(browser):
    page = browser.text("/country/GBR?list=9903.08.23&stated=1&condition_share=40")
    part = page[page.index('id="list-part"'):]
    assert "You stated that 40% of the goods the condition could reach meet it" in part
    assert 'name="condition_share" value="40"' in page
    page = browser.text("/country/JPN?list=9903.74.01&list2=9903.94.01&claim=lower")
    pair = page[page.index('id="list-pair"'):]
    assert "the importer declares which, and you chose the lower rate in each group" in pair
    assert '<option value="lower" selected>' in page
    page = browser.text("/country/JPN?list=9903.74.01&list2=9903.94.01&claim=9903.94.01")
    assert "you chose heading 9903.94.01" in page[page.index('id="list-pair"'):]
    page = browser.text("/country/JPN?list=9903.74.01&list2=9903.94.01&claim=9903.99.99")
    assert 'role="alert"' in page and "Heading claimed: &#39;9903.99.99&#39; is not &#39;higher&#39;" in page


def test_the_country_csv_states_the_share_and_the_claim(browser):
    rows = browser.rows("/export/analysis/GBR.csv?list=9903.08.23&list2=9903.94.05&stated=1&condition_share=40"
                        "&claim=lower")
    transport = next(r for r in rows if r["side"] == "imports" and r["product_group"] == "Transportation")
    assert (transport["stated_list_heading"], transport["condition_share"], transport["claimed_heading"]) == (
        "9903.08.23", "0.4", "lower")
    assert float(transport["on_any_list_share"]) > float(transport["list_share"])   # 60% of the drones are off it
    plain = browser.rows("/export/analysis/JPN.csv?list=9903.74.01&list2=9903.94.01")
    transport = next(r for r in plain if r["side"] == "imports" and r["product_group"] == "Transportation")
    assert (transport["stated_list_heading"], transport["condition_share"], transport["claimed_heading"]) == (
        "", "", "higher")


# The shipment worksheet, its workbook and the brief -----------------------------------------------------------------

TRUCK = {"origin": "JPN", "price": "10000", "terms": "FOB", "hts": "8704.60.00.00", "transport": "ocean",
         "product_lists": "9903.74.01 9903.94.01"}
DRONE = {"origin": "DEU", "price": "10000", "terms": "FOB", "hts": "8537.10.91.70", "transport": "ocean",
         "product_lists": "9903.08.24 9903.94.05"}


def chapter_99(result):
    return [(s.label.split(",")[0], s.amount, s.layer.counted) for s in result.steps if s.part == "chapter 99"]


def test_a_shipment_on_both_truck_lists_pays_the_claimed_heading_only(store):
    """A $10,000 Japanese electric goods vehicle (8704.60.00.00, 25% column 1) entered under 9903.74.01 and
    9903.94.01 (+ 25% each as printed). Before, the worksheet charged both: 2,500 + 2,500 + 2,500 = $7,500 of duty.
    Clause (9) charges one: $5,000. The claim names which; the other line is shown at $0.00 and not counted."""
    result = batch.assess_text(store, TRUCK)
    assert chapter_99(result)[:2] == [("9903.74.01", 2500.0, True), ("9903.94.01", 0.0, False)]
    assert result.duty == 5000.00
    dropped = next(s for s in result.steps if s.label.startswith("9903.94.01"))
    assert dropped.rule.startswith("one of the two: the importer claims heading 9903.74.01 (the higher of the two)")
    assert "Proclamation 10984" in dropped.rule and "clause (9)" in dropped.rule
    named = batch.assess_text(store, dict(TRUCK, claim="9903.94.01"))
    assert chapter_99(named)[:2] == [("9903.74.01", 0.0, False), ("9903.94.01", 2500.0, True)]
    assert named.duty == 5000.00
    with pytest.raises(ValueError, match="Heading claimed"):
        batch.assess_text(store, dict(TRUCK, claim="9903.88.03"))


def test_a_shipment_part_certified_pays_the_cap_on_that_part_and_the_drone_duty_on_the_rest(store):
    """The German docking-station part of tests/test_drone_cap.py, $10,000 at 2.7%, 40% of it certified: the cap's
    12.3 points on 40% and the uncertified heading 9903.08.21's 100 points on the other 60%:

        0.4 x 12.3 + 0.6 x 100 = 64.92 points, $6,492.00; with 270 of column 1 and 2,500 of car parts, $9,262.00

    At 0% the drone line is $10,000 (100 points), at 100% $1,230 as before."""
    lines = {}
    for share in ("0", "40", "100"):
        result = batch.assess_text(store, dict(DRONE, condition_share=share))
        lines[share] = (chapter_99(result)[0][1], result.duty)
    assert lines == {"0": (10000.00, 12770.00), "40": (6492.00, 9262.00), "100": (1230.00, 4000.00)}
    result = batch.assess_text(store, dict(DRONE, condition_share="40"))
    cap = next(s for s in result.steps if s.label.startswith("9903.08.24"))
    assert cap.rule.startswith("40% of the value is stated to meet the condition of US note 43(d) and pays 12.3 "
                               "points; the other 60% pays heading 9903.08.21's 100 points")
    with pytest.raises(ValueError, match="Share meeting the condition must be from 0 to 100 percent"):
        batch.assess_text(store, dict(DRONE, condition_share="140"))


def test_the_workbook_keeps_the_share_as_a_live_input(store):
    result = batch.assess_text(store, dict(DRONE, condition_share="40"))
    book = load_workbook(io.BytesIO(workbook.shipment_workbook(store, result)))
    sheet = Evaluator(book)
    assert sheet.name("Condition_share") == 0.4
    assert sheet.name("Duty") == pytest.approx(9262.00, abs=1e-9)
    sheet.set_name("Condition_share", 1)
    assert sheet.name("Duty") == pytest.approx(4000.00, abs=1e-9)
    sheet.set_name("Condition_share", 0)
    assert sheet.name("Duty") == pytest.approx(12770.00, abs=1e-9)
    # Without a share below 100% the workbook is as before: no share input.
    plain = load_workbook(io.BytesIO(workbook.shipment_workbook(store, batch.assess_text(store, DRONE))))
    assert "Condition_share" not in plain.defined_names


def test_the_brief_table_shows_the_share_and_the_claim(store):
    def table(fields):
        result = batch.assess_text(store, fields)
        presentation = Presentation(io.BytesIO(deck.shipment_deck(store, result)))
        duty = [s for s in presentation.slides if s.shapes.title is not None
                and s.shapes.title.text.startswith("Duty and fees")][0]
        (rows,) = [[[c.text for c in row.cells] for row in shape.table.rows] for shape in duty.shapes
                   if shape.has_table]
        return dict(rows[1:])
    rows = table(dict(DRONE, condition_share="40"))
    assert rows["Share meeting the condition (heading 9903.08.24)"] == "40%"
    assert rows["Heading 9903.08.24, cap of 15% with column 1"] == "$6,492.00"
    rows = table(dict(TRUCK, claim="9903.94.01"))
    assert rows["Heading claimed, one of 9903.74.01 and 9903.94.01 (clause (9))"] == "9903.94.01, named"
    rows = table(TRUCK)
    assert rows["Heading claimed, one of 9903.74.01 and 9903.94.01 (clause (9))"] == "9903.74.01, the higher of the two"
