import pytest

from tariffatlas.customs import batch

FILE = """reference,origin,price,rate,transport
A,CHN,50000,3%,ocean
B,CHN,10000,Free,air
C,JPN,20000,4%,air
D,XXX,100,5%,air
E,CHN,abc,5%,air
F,CHN,100,5%,air,surplus
"""


def test_good_rows_count_and_bad_rows_are_reported(store):
    assessed, rejected = batch.assess_file(store, FILE)
    assert [a.reference for a in assessed] == ["A", "B", "C"]
    assert {r.reference: r.line for r in rejected} == {"D": 5, "E": 6, "F": 7}
    reasons = {r.reference: r.problems[0] for r in rejected}
    assert "Unknown country" in reasons["D"] and "must be a number" in reasons["E"] and "more cells" in reasons["F"]


def test_totals_by_origin_by_hand(store):
    """China: ordinary 1,500 + 0; chapter 99 12.5% of 60,000 = 7,500; fees 173.20 + 62.50 + 34.64.
    Japan: ordinary 800; tops 4% up to 12.5% of 20,000 = 1,700."""
    china, japan = batch.by_origin(batch.assess_file(store, FILE)[0])
    assert (china["origin"], china["shipments"], china["value"]) == ("CHN", 2, 60000)
    assert (china["ordinary"], china["chapter_99"]) == (1500, 7500)
    assert china["fees"] == pytest.approx(270.34) and china["rate"] == pytest.approx(0.15)
    assert (japan["ordinary"], japan["chapter_99"], japan["rate"]) == (800, 1700, pytest.approx(0.125))


def test_totals_equal_the_sum_of_the_shipments(store):
    assessed, _ = batch.assess_file(store, FILE)
    rows = batch.by_origin(assessed)
    assert sum(r["ordinary"] + r["chapter_99"] + r["fees"] for r in rows) == pytest.approx(
        sum(a.result.owed for a in assessed))


def test_a_rate_per_unit_without_a_quantity_is_a_row_problem(store):
    _, rejected = batch.assess_file(store, "origin,price,rate\nCHN,10,5¢/kg\n")
    assert "quantity in kg" in rejected[0].problems[0] and rejected[0].reference == "line 2"


def test_deposits_count_in_the_duty_rate_of_their_origin(store):
    """China, 10,000 at Free: the 12.5-point heading is 1,250 and a 30% deposit 3,000, so 42.5% in all."""
    assessed, _ = batch.assess_file(store, "origin,price,rate,transport,antidumping\nCHN,10000,Free,air,30\n")
    (china,) = batch.by_origin(assessed)
    assert (china["chapter_99"], china["deposits"]) == (1250, 3000) and china["rate"] == pytest.approx(0.425)


def test_a_row_with_a_value_under_a_blank_column_name_is_still_reported(store):
    assessed, rejected = batch.assess_file(store, "origin,price,rate,,\nCHN,1000,Free,,\nJPN,1000,Free,x,\n")
    assert [a.line for a in assessed] == [2]
    assert [(r.line, r.problems) for r in rejected] == [(3, ["The row has a value in a column with no name."])]


def test_a_file_with_codes_instead_of_rates(store):
    """Asses 6.8% of 10,000 = 680; clementines 1.9¢/kg x 2,000 kg = 38; a code that does not exist is listed."""
    raw = ("reference,origin,price,hts,quantity,transport\nA,JPN,10000,0101.30.00.00,,air\n"
           "B,MEX,4000,0805.22.00.00,2000,land\nC,CHN,100,0101.99.99.99,,air\n")
    assessed, rejected = batch.assess_file(store, raw)
    duty = {a.reference: a.result.part("duty") for a in assessed}
    assert duty == {"A": 680, "B": 38}
    assert rejected[0].reference == "C" and rejected[0].problems[0].startswith("HTS code:")


THREE_ON_ONE_VESSEL = ("reference,origin,price,rate,transport,conveyance,arrival\n"
                       "A,CHN,50000,3%,ocean,vessel,V-118\n"
                       "B,CHN,20000,Free,ocean,vessel,V-118\n"
                       "C,VNM,30000,Free,ocean,vessel,V-118\n")


def aqi(item):
    return sum(s.amount for s in item.result.steps if s.per == "arrival")


def test_three_lines_on_one_vessel_pay_its_fee_once(store):
    """One arrival, 3,059.61 on line 2 and nothing on lines 3 and 4. Line A is the worksheet of
    test_ocean_shipment_from_china_by_hand: 7,985.70 + 3,059.61 = 11,045.31."""
    assessed, rejected = batch.assess_file(store, THREE_ON_ONE_VESSEL)
    assert not rejected and [aqi(a) for a in assessed] == [3059.61, 0, 0]
    assert "charged once for arrival V-118, on line 2" in [s.rule for s in assessed[1].result.steps][-1]
    assert assessed[0].result.owed == pytest.approx(11045.31)
    assert sum(r["fees"] for r in batch.by_origin(assessed)) == pytest.approx(
        3059.61 + sum(a.result.part("fee") - aqi(a) for a in assessed))


def test_lines_without_an_arrival_are_each_an_arrival_of_their_own(store):
    assessed, _ = batch.assess_file(store, THREE_ON_ONE_VESSEL.replace(",V-118", ","))
    assert [aqi(a) for a in assessed] == [3059.61] * 3


def test_an_arrival_described_two_ways_is_refused_on_the_later_line(store):
    text = ("reference,origin,price,rate,transport,conveyance,prepaid,crossing,arrival\n"
            "A,CAN,1000,Free,land,truck,yes,3,TRK-7\n"
            "B,CAN,1000,Free,land,truck,yes,4,TRK-7\n")
    assessed, rejected = batch.assess_file(store, text)
    assert [a.reference for a in assessed] == ["A"] and aqi(assessed[0]) == 14.50
    assert rejected[0].line == 3 and "truck on line 2" in rejected[0].problems[0]


def test_fee_columns_are_read_with_one_message_each(store):
    _, rejected = batch.assess_file(store, "origin,price,rate,food,crossing\nCHN,1000,Free,maybe,2.5\n")
    assert rejected[0].problems == ["Food must be yes or no, not 'maybe'.",
                                    "The crossing must be a whole number, not '2.5'."]


THREE_ON_ONE_AIRCRAFT = ("reference,origin,price,rate,transport,conveyance,arrival\n"
                         "A,CHN,50000,3%,air,aircraft,AF-62\n"
                         "B,CHN,20000,Free,air,aircraft,AF-62\n"
                         "C,CHN,30000,Free,air,aircraft,AF-62\n")


def test_three_lines_on_one_aircraft_pay_its_fee_once_to_the_cent(store):
    """APHIS charges 320.61 an aircraft arrival (7 CFR 354.3(e)(1), table 5): once, on line 2. Line A by air is
    the README worksheet without the harbor fee: 1,500 + 6,250 + 173.20 = 7,923.20, + 320.61 = 8,243.81.
    Line B: 12.5% of 20,000 = 2,500 + 69.28 (0.3464%) = 2,569.28. Line C: 3,750 + 103.92 = 3,853.92."""
    assessed, rejected = batch.assess_file(store, THREE_ON_ONE_AIRCRAFT)
    assert not rejected and [aqi(a) for a in assessed] == [320.61, 0, 0]
    assert [round(a.result.owed, 2) for a in assessed] == [8243.81, 2569.28, 3853.92]
    assert round(sum(a.result.owed for a in assessed), 2) == 14667.01
    assert "charged once for arrival AF-62, on line 2" in assessed[2].result.steps[-1].rule


def test_both_fees_of_one_vessel_arrival_are_charged_once(store):
    """APHIS 3,059.61 and CBP 604.47 (first arrival of the year) on line 2, nothing on lines 3 and 4."""
    text = THREE_ON_ONE_VESSEL.replace("arrival\n", "arrival,carrier_fees\n").replace("V-118\n", "V-118,both\n")
    assessed, rejected = batch.assess_file(store, text)
    assert not rejected and [aqi(a) for a in assessed] == [3664.08, 0, 0]
    labels = [s.label for s in assessed[0].result.steps if s.per == "arrival"]
    assert labels == ["APHIS agricultural inspection fee, vessel arrival, V-118", "CBP user fee, vessel arrival, V-118"]


def test_an_arrival_with_two_choices_of_fees_is_refused(store):
    text = ("reference,origin,price,rate,transport,conveyance,carrier_fees,arrival\n"
            "A,CAN,1000,Free,land,truck,both,TRK-7\nB,CAN,1000,Free,land,truck,aphis,TRK-7\n")
    assessed, rejected = batch.assess_file(store, text)
    assert aqi(assessed[0]) == 22.10                      # 14.50 + 7.60, CBP Dec. 26-14 footnote 2
    assert "fees passed on: both" in rejected[0].problems[0]


def test_the_fees_passed_on_are_read_and_checked(store):
    _, rejected = batch.assess_file(store, "origin,price,rate,transport,conveyance,carrier_fees\n"
                                           "CHN,1000,Free,air,aircraft,both\nCHN,1000,Free,ocean,vessel,some\n")
    assert rejected[0].problems == ["CBP charges no fee on the arrival of a commercial aircraft; choose the APHIS "
                                    "fee only."]
    assert rejected[1].problems == ["The arrival fees passed on must be one of aphis, cbp, both."]


THREE_BARGE_ARRIVALS = ("reference,origin,price,rate,transport,conveyance,carrier_fees,crossing,arrival\n"
                        "G-13,CAN,40000,Free,ocean,lakes barge,both,13,B-13\n"
                        "G-14,CAN,40000,Free,ocean,lakes barge,both,14,B-14\n"
                        "G-14b,CAN,10000,Free,ocean,lakes barge,both,14,B-14\n"
                        "G-15,CAN,40000,Free,ocean,lakes barge,both,15,B-15\n")


def test_three_barge_arrivals_reach_the_yearly_limit_on_the_right_row(store):
    """One barge from Canada on the Great Lakes, its 13th, 14th and 15th arrivals of the year; the 14th carries two
    entries. CBP (CBP Dec. 26-14 table 1): 152.15 an arrival up to 2,074.83 a year. Before arrival 13 the barge has
    paid 12 x 152.15 = 1,825.80, so arrival 13 pays a whole 152.15 (1,977.95 paid); arrival 14 pays what is left,
    2,074.83 - 1,977.95 = 96.88, once, on G-14 only; arrival 15 pays nothing. APHIS charges the Great Lakes fee,
    862.54, on each arrival (no yearly limit). Free goods, ocean: processing fee 0.3464% x 40,000 = 138.56 and harbor
    fee 0.125% x 40,000 = 50.00; G-14b 34.64 is above the 34.58 floor, harbor 12.50.
    G-13: 138.56 + 50 + 862.54 + 152.15 = 1,203.25. G-14: 138.56 + 50 + 862.54 + 96.88 = 1,147.98.
    G-14b: 34.64 + 12.50 = 47.14. G-15: 138.56 + 50 + 862.54 + 0 = 1,051.10. (The duty, the stored 10-point
    heading on goods of Canada, does not touch the fees.)"""
    assessed, rejected = batch.assess_file(store, THREE_BARGE_ARRIVALS)
    assert not rejected
    cbp = [[s.amount for s in a.result.steps if s.label.startswith("CBP")][0] for a in assessed]
    assert cbp == [152.15, 96.88, 0, 0]
    assert [round(a.result.part("fee"), 2) for a in assessed] == [1203.25, 1147.98, 47.14, 1051.10]
    assert round(sum(cbp), 2) == 249.03
    assert "charged once for arrival B-14, on line 3" in assessed[2].result.steps[-1].rule


def test_an_arrival_named_exempt_on_one_row_only_is_refused(store):
    text = ("reference,origin,price,rate,transport,conveyance,carrier_fees,arrival,exempt\n"
            "A,CAN,1000,Free,ocean,vessel,both,F-1,ferry\nB,CAN,1000,Free,ocean,vessel,both,F-1,\n")
    assessed, rejected = batch.assess_file(store, text)
    assert aqi(assessed[0]) == 0
    assert "exempt: ferry" in rejected[0].problems[0] and rejected[0].line == 3


def test_an_exemption_in_a_file_is_read_in_any_case_and_checked(store):
    text = ("origin,price,rate,transport,conveyance,carrier_fees,exempt\n"
            "CAN,1000,Free,air,aircraft,aphis,Small Passenger  Aircraft\n"
            "CAN,1000,Free,land,truck,aphis,truck on a vessel\n"
            "CAN,1000,Free,ocean,private vessel,,\n")
    assessed, rejected = batch.assess_file(store, text)
    assert [aqi(a) for a in assessed] == [0, 38.04]
    assert rejected[0].problems == ["The exemption of a truck carried in on a vessel other than a ferry (CBP only) "
                                    "waives only CBP's fee, which this entry does not charge."]
