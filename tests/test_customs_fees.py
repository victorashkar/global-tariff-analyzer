import pytest

from tariffatlas.customs import fees


@pytest.mark.parametrize("value,expected", [
    (1000, 34.58),          # 3.46 is below the floor
    (50000, 173.20),        # 50,000 x 0.003464
    (1000000, 670.86)])     # 3,464 is above the cap
def test_merchandise_processing_fee_by_hand(value, expected):
    assert fees.merchandise_processing(value) == expected


def test_the_floor_and_the_cap_start_where_the_formula_crosses_them():
    """34.58 / 0.003464 = 9,982.7 and 670.86 / 0.003464 = 193,666.3."""
    assert fees.merchandise_processing(9982) == 34.58 < fees.merchandise_processing(9990)
    assert fees.merchandise_processing(193660) < 670.86 == fees.merchandise_processing(193670)


def test_originating_goods_pay_no_processing_fee():
    assert fees.merchandise_processing(50000, exempt=True) == 0


def test_harbor_fee_is_for_ocean_cargo_only():
    assert fees.harbor_maintenance(50000, "ocean") == 62.50
    assert fees.harbor_maintenance(50000, "air") == fees.harbor_maintenance(50000, "land") == 0


@pytest.mark.parametrize("entry_type,fee", [
    ("informal automated", 2.77), ("informal manual", 8.30), ("informal by CBP", 12.45)])
def test_an_informal_entry_pays_the_flat_fee_of_fiscal_2027(entry_type, fee):
    assert fees.merchandise_processing(2000, entry_type=entry_type) == fee
    assert fees.merchandise_processing(2000, exempt=True, entry_type=entry_type) == 0


def test_a_manual_formal_entry_adds_the_surcharge_on_top_of_the_capped_fee():
    """19 CFR 24.23(b)(1)(i)(B) caps the ad valorem fee; (b)(1)(ii) adds the surcharge to it afterwards.
    1,000,000 x 0.003464 = 3,464, capped at 670.86; + 4.15 = 675.01, above the cap."""
    fee = fees.merchandise_processing(1000000)
    surcharge = fees.manual_surcharge(filing="manual")
    assert (fee, surcharge) == (670.86, 4.15)
    assert round(fee + surcharge, 2) == 675.01 > fees.FISCAL_2027.cap


def test_the_surcharge_is_for_manual_formal_entries_of_goods_that_pay_the_fee():
    assert fees.manual_surcharge(filing="electronic") == 0
    assert fees.manual_surcharge(filing="manual", exempt=True) == 0
    assert fees.manual_surcharge(filing="manual", entry_type="informal manual") == 0


def test_a_vessel_pays_on_every_arrival_without_a_yearly_limit():
    assert fees.inspection("vessel") == fees.inspection("vessel", crossing=40) == 3059.61
    with pytest.raises(fees.FeeError, match="cannot be prepaid"):
        fees.inspection("vessel", prepaid=True)


@pytest.mark.parametrize("crossing,fee", [
    (1, 14.50),
    (60, 14.50),    # 870.60 - 59 x 14.50 = 15.10 still left, more than one fee
    (61, 0.60),     # 870.60 - 60 x 14.50 = 0.60 left
    (62, 0.00)])    # the transponder has covered the year
def test_a_truck_with_a_transponder_stops_paying_at_the_yearly_fee(crossing, fee):
    assert fees.inspection("truck", crossing, prepaid=True) == fee


def test_a_transponder_year_adds_up_to_the_prepaid_fee_and_a_truck_without_one_keeps_paying():
    assert round(sum(fees.inspection("truck", n, prepaid=True) for n in range(1, 101)), 2) == 870.60
    assert fees.inspection("truck", 61) == 14.50
    assert round(sum(fees.inspection("truck", n) for n in range(1, 101)), 2) == 1450.00


def test_a_prepaid_railroad_car_is_covered_after_48_arrivals():
    """382.56 = 48 x 7.97, so the 48th arrival takes the last 7.97."""
    assert fees.inspection("rail", 48, prepaid=True) == 7.97
    assert fees.inspection("rail", 49, prepaid=True) == 0


def test_half_a_cent_is_rounded_up_as_a_spreadsheet_does():
    """26,564 x 0.125% = 33.205: Python's round(33.205, 2) gives 33.2 because the float is just below,
    Excel's ROUND gives 33.21. 25,293 x 12.5% = 3,161.625 -> 3,161.63; 3,161.6249999999995 is float noise
    for the same half cent."""
    assert round(26564 * 0.00125, 2) == 33.2
    assert fees.harbor_maintenance(26564, "ocean") == 33.21
    assert fees.cents(25293 * 12.5 / 100) == 3161.63
    assert fees.cents(3161.6249999999995) == 3161.63
    assert fees.cents(3161.624) == 3161.62


# -- the APHIS fees added for fiscal 2027 and CBP's own fees on carriers (19 CFR 24.22) --------------------------

def test_an_aircraft_and_a_great_lakes_vessel_pay_their_own_aphis_fee_on_every_arrival():
    """7 CFR 354.3(e)(1) table 5 and (b)(3) table 2, rows of 1 October 2026: 320.61 and 862.54, no yearly limit."""
    assert fees.inspection("aircraft") == fees.inspection("aircraft", crossing=300) == 320.61
    assert fees.inspection("lakes vessel") == fees.inspection("lakes vessel", crossing=40) == 862.54
    for conveyance in ("aircraft", "lakes vessel"):
        with pytest.raises(fees.FeeError, match="cannot be prepaid"):
            fees.inspection(conveyance, prepaid=True)


@pytest.mark.parametrize("kind,passengers,fee", [
    ("air", 1, 3.98), ("air", 150, 597.00),               # 150 x 3.98, table 6
    ("cruise", 1, 1.34), ("cruise", 2000, 2680.00)])      # 2,000 x 1.34, table 7
def test_the_passenger_fees_are_per_passenger(kind, passengers, fee):
    assert fees.passenger_inspection(kind, passengers) == fee


@pytest.mark.parametrize("arrival,fee", [
    (1, 604.47),
    (13, 604.47),     # 8,237.06 - 12 x 604.47 = 983.42 still left
    (14, 378.95),     # 8,237.06 - 13 x 604.47 = 8,237.06 - 7,858.11 = 378.95 left
    (15, 0.00)])      # the calendar year's limit is reached
def test_cbp_charges_a_vessel_until_its_yearly_limit(arrival, fee):
    """CBP Dec. 26-14 table 1: 604.47 an arrival, at most 8,237.06 a calendar year (19 CFR 24.22(b)(1)(ii)).
    The limit needs no prepayment."""
    assert fees.carrier_fee("vessel", arrival) == fees.carrier_fee("lakes vessel", arrival) == fee
    assert round(sum(fees.carrier_fee("vessel", n) for n in range(1, 31)), 2) == 8237.06


@pytest.mark.parametrize("conveyance,crossing,prepaid,fee", [
    ("truck", 50, False, 7.60),     # no transponder: every crossing pays
    ("truck", 18, True, 7.60),      # 138.32 - 17 x 7.60 = 9.12 left
    ("truck", 19, True, 1.52),      # 138.32 - 18 x 7.60 = 1.52 left
    ("truck", 20, True, 0.00),
    ("rail", 50, False, 11.41),
    ("rail", 12, True, 11.41),      # 138.32 - 11 x 11.41 = 12.81 left
    ("rail", 13, True, 1.40),       # 138.32 - 12 x 11.41 = 1.40 left
    ("rail", 14, True, 0.00)])
def test_cbp_charges_a_truck_or_railroad_car_until_the_prepaid_year(conveyance, crossing, prepaid, fee):
    """CBP Dec. 26-14 table 1: truck 7.60 and railroad car 11.41 an arrival; 138.32 prepays either for the
    calendar year (19 CFR 24.22(c)(2), (d)(2))."""
    assert fees.carrier_fee(conveyance, crossing, prepaid) == fee


def test_a_prepaid_years_cbp_fees_add_up_to_the_prepayment():
    for conveyance in ("truck", "rail"):
        assert round(sum(fees.carrier_fee(conveyance, n, True) for n in range(1, 61)), 2) == 138.32


def test_cbp_has_no_fee_on_an_aircraft_arrival():
    with pytest.raises(fees.FeeError, match="no fee on the arrival of a commercial aircraft"):
        fees.carrier_fee("aircraft")
    assert "aircraft" not in fees.CBP_FISCAL_2027
