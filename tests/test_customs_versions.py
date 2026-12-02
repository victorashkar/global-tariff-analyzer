import pytest

from tariffatlas.customs import rates, versions
from tariffatlas.customs.entry import Entry, assess
from tariffatlas.customs.valuation import Sale


def result(store, **fields):
    return assess(store, Entry("CHN", Sale(price=50000), rates.parse("3%"), transport="air", **fields))


def test_a_product_list_adds_one_line_and_zeroes_another(store):
    """9903.82.02 adds 50% = 25,000 and takes away the 12.5% heading's 6,250: owed rises by 18,750."""
    found = {line.label.split(",")[0]: line for line in versions.compare(
        result(store), result(store, product_lists=("9903.82.02",)))}
    assert found["9903.82.02"].before is None and found["9903.82.02"].change == 25000
    assert found["9903.05.31"].change == -6250
    assert found["Duty and fees owed"].change == pytest.approx(18750)
    assert "Merchandise processing fee" not in found and "Entered value" not in found


def test_a_line_dropped_from_the_later_version_comes_last(store):
    changes = versions.compare(result(store, antidumping=0.1), result(store))
    assert changes[-1].label == "Antidumping duty cash deposit" and changes[-1].change == -5000


def test_the_same_worksheet_has_no_changes(store):
    assert versions.compare(result(store), result(store)) == []


def test_changed_inputs_ignore_blanks_and_spaces():
    before = {"price": "50000", "rate": "3%", "freight": ""}
    after = {"price": " 50000", "rate": "5%", "quantity": ""}
    assert versions.changed_inputs(before, after) == [("rate", "3%", "5%")]
