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


def test_the_sample_tries_deposits_first_sales_and_informal_entries(store):
    assessed, _ = batch.assess_file(store, stored())
    results = [a.result for a in assessed]
    assert any(r.part("deposit") for r in results)
    assert any(r.entry.sale.first_sale for r in results)
    assert any(r.entry.entry_type != "formal" for r in results)


def test_the_sample_gives_codes_and_every_rate_comes_from_the_schedule(store):
    header = stored().decode("utf-8").splitlines()[0].split(",")
    assert "hts" in header and "rate" not in header
    assessed, _ = batch.assess_file(store, stored())
    assert all(a.result.entry.rate_from == "schedule" for a in assessed)
    kinds = {a.result.entry.rate.kind for a in assessed}
    assert kinds == {"free", "ad valorem", "specific", "compound"}
    assert any(a.result.entry.schedule.inherited for a in assessed)
