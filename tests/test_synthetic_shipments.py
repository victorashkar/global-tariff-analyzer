from make_synthetic_shipments import make

from tariffatlas.customs import batch
from tariffatlas.customs.reading import read_rows
from tariffatlas.paths import SYNTHETIC_SHIPMENTS


def stored():
    return SYNTHETIC_SHIPMENTS.read_bytes()


def test_the_stored_file_is_what_the_script_writes():
    rows = [row for _, row in read_rows(stored())]
    assert rows == make()


def test_every_reference_says_it_is_synthetic():
    assert all(row["reference"].startswith("SYN-") for row in make())


def test_every_synthetic_shipment_can_be_assessed(store):
    assessed, rejected = batch.assess_file(store, stored())
    assert len(assessed) == 60 and rejected == []
