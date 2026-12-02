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
