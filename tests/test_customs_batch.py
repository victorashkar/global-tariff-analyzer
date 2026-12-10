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
