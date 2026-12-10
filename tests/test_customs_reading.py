import pytest

from tariffatlas.customs.reading import MAX_ROWS, ReadingError, read_entry, read_rows

GOOD = {"origin": "chn", "price": "$50,000", "rate": "3%"}


def problems(fields):
    with pytest.raises(ReadingError) as caught:
        read_entry(fields)
    return caught.value.problems


def test_money_signs_commas_and_lower_case_are_accepted():
    entry = read_entry(dict(GOOD, terms="cif", freight="1,200.50", transport="AIR", fee_exempt="Yes",
                            product_lists="9903.88.03; 9903.82.02"))
    assert (entry.origin, entry.sale.price, entry.sale.freight) == ("CHN", 50000, 1200.5)
    assert (entry.sale.terms, entry.transport, entry.fee_exempt) == ("CIF", "air", True)
    assert entry.product_lists == ("9903.88.03", "9903.82.02")


def test_blank_fields_take_the_defaults():
    entry = read_entry(dict(GOOD, terms="", transport=None))
    assert (entry.sale.terms, entry.transport, entry.fee_exempt, entry.exception) == ("FOB", "ocean", False, None)


def test_every_problem_is_reported_at_once():
    found = problems({"origin": "", "price": "ten", "rate": "lots", "freight": "x", "fee_exempt": "maybe"})
    assert len(found) == 5


@pytest.mark.parametrize("change,message", [
    ({"price": "nan"}, "out of range"), ({"price": "inf"}, "out of range"), ({"price": "1e13"}, "out of range"),
    ({"price": "0"}, "more than zero"), ({"freight": "-5"}, "Freight cannot be negative"),
    ({"rate": ""}, "Enter the ordinary duty rate"), ({"price": ""}, "Price is missing"),
    ({"terms": "DDP"}, "contains the duty"), ({"quantity": "-1"}, "quantity must be more than zero"),
    ({"origin": "USA"}, "US origin")])
def test_one_wrong_field_gives_one_clear_message(change, message):
    found = problems(dict(GOOD, **change))
    assert len(found) == 1 and message in found[0]


def test_rows_keep_their_line_numbers_and_ignore_a_byte_order_mark():
    rows = read_rows("﻿origin,price,rate\nCHN,1,Free\n\nJPN,2,3%\n".encode())
    assert [(line, row["origin"]) for line, row in rows] == [(2, "CHN"), (4, "JPN")]


@pytest.mark.parametrize("raw,message", [
    (b"", "empty"), (b"  \n", "empty"), (b"\xff\xfe\x00", "UTF-8"), (b"origin,price\nCHN,1", "Missing: rate"),
    (b"origin,price,rate\n", "no shipments"), (b"origin,price,rate,price\nCHN,1,5%,2", "appears twice"),
    (b"origin,price,rate\n" + b"CHN,1,5%\n" * (MAX_ROWS + 1), "the limit is"),
    (b"orig\x00in,price,rate\nCHN,1,5%\n", "not a readable CSV")])
def test_unusable_files_are_refused_with_a_reason(raw, message):
    with pytest.raises(ReadingError, match=message):
        read_rows(raw)


def test_deposit_rates_are_read_as_percentages():
    entry = read_entry(dict(GOOD, antidumping="25.5%", countervailing="10"))
    assert (entry.antidumping, entry.countervailing) == (0.255, 0.10)
    assert "The antidumping rate must be a number" in problems(dict(GOOD, antidumping="high"))[0]


def test_the_entry_type_is_read_whatever_its_case():
    assert read_entry(dict(GOOD, entry_type="Informal  by cbp")).entry_type == "informal by CBP"
    assert read_entry(GOOD).entry_type == "formal"


def test_empty_columns_a_spreadsheet_adds_at_the_end_are_ignored():
    rows = read_rows(b"origin,price,rate,,\nCHN,1,5%,,\nJPN,2,Free,,\n")
    assert [(line, row["origin"], row["price"]) for line, row in rows] == [(2, "CHN", "1"), (3, "JPN", "2")]
    with pytest.raises(ReadingError, match="appears twice"):
        read_rows(b"origin,price,rate,price,,\nCHN,1,5%,2,,\n")


def test_an_hts_code_fills_the_rate_from_the_stored_schedule(store):
    """0805.10.00.20, temple oranges: 1.9¢/kg from its 8-digit line 0805.10.00."""
    entry = read_entry({"origin": "MEX", "price": "5000", "hts": "0805.10.00.20", "quantity": "1000"}, store.book)
    assert (entry.rate.specific, entry.rate.unit, entry.rate_from) == (pytest.approx(0.019), "kg", "schedule")
    assert entry.schedule.rate_line.htsno == "0805.10.00" and entry.overridden is None


def test_a_typed_rate_is_used_instead_of_the_codes(store):
    entry = read_entry({"origin": "MEX", "price": "5000", "hts": "0805.10.00.20", "rate": "3%"}, store.book)
    assert (entry.rate.ad_valorem, entry.rate_from) == (0.03, "typed")
    assert entry.overridden.specific == pytest.approx(0.019)


def test_a_code_that_does_not_exist_is_one_message_naming_the_field(store):
    with pytest.raises(ReadingError) as caught:
        read_entry({"origin": "CHN", "price": "5000", "hts": "0101.99.99.99"}, store.book)
    assert len(caught.value.problems) == 1 and caught.value.problems[0].startswith("HTS code: 0101.99.99.99 is not")


def test_a_file_may_give_codes_instead_of_rates():
    rows = read_rows(b"origin,price,hts\nCHN,1,0101.30.00.00\n")
    assert rows[0][1]["hts"] == "0101.30.00.00"
    with pytest.raises(ReadingError, match="Missing: rate or hts"):
        read_rows(b"origin,price,quantity\nCHN,1,2\n")


def test_case_numbers_are_read_in_upper_case_and_checked_by_kind():
    entry = read_entry(dict(GOOD, antidumping_case="a-570-040", countervailing_case=" C-570-041 "))
    assert (entry.antidumping_case, entry.countervailing_case) == ("A-570-040", "C-570-041")
    assert "countervailing case number must look like C-570-900" in problems(dict(GOOD, countervailing_case="A-570-040"))[0]
