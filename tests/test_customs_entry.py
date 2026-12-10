import pytest

from tariffatlas.customs import rates
from tariffatlas.customs.entry import Entry, EntryError, assess, whole_dollars
from tariffatlas.customs.valuation import Sale


def entry(origin="CHN", price=50000, rate="3%", **fields):
    sale = fields.pop("sale", None) or Sale(price=price, freight=2000, insurance=200)
    return Entry(origin, sale, rates.parse(rate), **fields)


def amounts(result):
    return {s.label.split(",")[0]: s.amount for s in result.steps if s.part != "value"}


def test_ocean_shipment_from_china_by_hand(store):
    """Value 50,000. Duty 3% = 1,500. Heading +12.5 = 6,250. MPF 173.20. HMF 62.50.
    Owed 7,985.70; landed 50,000 + 2,000 + 200 + 7,985.70 = 60,185.70."""
    result = assess(store, entry())
    assert amounts(result) == {"Ordinary duty (ad valorem)": 1500, "9903.05.31": 6250,
                               "Merchandise processing fee": 173.20, "Harbor maintenance fee": 62.50}
    assert result.owed == pytest.approx(7985.70)
    assert result.landed_cost == pytest.approx(60185.70)
    assert result.effective_rate == pytest.approx(0.155)


def test_a_total_heading_uses_the_equivalent_of_a_specific_rate(store):
    """Japan, 10,000 kg at 10¢/kg on 50,000: 1,000 is 2%, so 12.5% in all adds 10.5% = 5,250."""
    result = assess(store, entry("JPN", rate="10¢/kg", quantity=10000))
    assert amounts(result)["9903.05.49"] == pytest.approx(5250)
    assert result.duty == pytest.approx(0.125 * 50000)


def test_a_higher_declared_value_never_lowers_what_is_owed(store):
    owed = [assess(store, entry(price=p)).owed for p in (100, 9000, 10000, 193000, 200000, 1000000)]
    assert owed == sorted(owed)


def test_sale_terms_do_not_change_what_is_owed(store):
    fob = assess(store, entry())
    cif = assess(store, entry(sale=Sale(price=52200, terms="CIF", freight=2000, insurance=200)))
    assert fob.owed == cif.owed and fob.landed_cost == cif.landed_cost


def test_landed_cost_is_goods_plus_every_charge(store):
    result = assess(store, entry("CHN", product_lists=("9903.82.02",)))
    charges = sum(s.amount for s in result.steps if s.part != "value")
    assert result.landed_cost == pytest.approx(52200 + charges)


def test_agreement_goods_by_truck_pay_nothing_when_the_rate_is_free(store):
    """Albania is named by no live country-wide heading; it stands for any origin without one."""
    result = assess(store, entry("ALB", rate="Free", transport="land", fee_exempt=True))
    assert store.country_wide("ALB") == [] and result.owed == 0


def test_value_is_stated_in_whole_dollars(store):
    assert (whole_dollars(10.49), whole_dollars(10.5)) == (10, 11)
    assert assess(store, entry(price=999.6)).entered_value == 1000


def test_small_values_carry_a_note(store):
    assert assess(store, entry(price=2500)).notes and not assess(store, entry(price=2501)).notes


@pytest.mark.parametrize("fields,message", [
    ({"origin": "USA"}, "US origin"), ({"transport": "rocket"}, "Transport must be"), ({"quantity": 0}, "quantity")])
def test_wrong_entries_are_refused(fields, message):
    with pytest.raises(EntryError, match=message):
        entry(**fields)


def test_unknown_origin_and_tiny_value_are_refused(store):
    with pytest.raises(EntryError, match="Unknown country"):
        assess(store, entry("XXX"))
    with pytest.raises(EntryError, match="rounds to zero"):
        assess(store, entry(price=0.3))


def test_antidumping_and_countervailing_deposits_by_hand(store):
    """25.5% and 10% of 50,000 are 12,750 and 5,000, on top of the 7,985.70 of the plain case."""
    result = assess(store, entry(antidumping=0.255, countervailing=0.10))
    assert amounts(result)["Antidumping duty cash deposit"] == 12750
    assert amounts(result)["Countervailing duty cash deposit"] == 5000
    assert result.owed == pytest.approx(25735.70) and result.effective_rate == pytest.approx(0.155 + 0.355)


def test_deposits_do_not_change_the_other_layers(store):
    plain, with_deposit = assess(store, entry()), assess(store, entry(antidumping=1.5))
    assert [s for s in with_deposit.steps if s.part != "deposit"] == plain.steps


@pytest.mark.parametrize("rate", [-0.01, 10.5])
def test_deposit_rates_out_of_range_are_refused(rate):
    with pytest.raises(EntryError, match="antidumping deposit rate must be between 0% and 1000%"):
        entry(antidumping=rate)


def test_an_informal_entry_pays_the_flat_fee_and_the_harbor_fee(store):
    """Value 2,000 at 3%: duty 60, heading 12.5 = 250, flat fee 2.77, harbor 0.125% = 2.50."""
    result = assess(store, entry(price=2000, entry_type="informal automated"))
    assert amounts(result)["Merchandise processing fee"] == 2.77
    assert result.owed == pytest.approx(60 + 250 + 2.77 + 2.50)
    assert "quota" in result.notes[0]


def test_a_formal_entry_under_the_limit_says_what_an_informal_one_would_cost(store):
    (note,) = assess(store, entry(price=2000)).notes
    assert "$2.77 instead of $34.58" in note


def test_an_informal_entry_above_the_limit_is_refused(store):
    with pytest.raises(EntryError, match=r"\$2,500 or less; these are worth \$2,501"):
        assess(store, entry(price=2501, entry_type="informal manual"))


def test_an_unknown_entry_type_is_refused():
    with pytest.raises(EntryError, match="entry type must be one of formal"):
        entry(entry_type="express")


def test_first_sale_lowers_every_duty_that_follows_value_and_says_by_how_much(store):
    """Value 40,000 instead of 50,000. Duty 3% = 1,200, heading 12.5% = 5,000, MPF 138.56, HMF 50.
    Owed 6,388.56 against 7,985.70: 1,597.14 saved."""
    result = assess(store, entry(sale=Sale(price=50000, freight=2000, insurance=200, first_sale=40000)))
    assert result.entered_value == 40000 and result.owed == pytest.approx(6388.56)
    assert result.landed_cost == pytest.approx(52200 + 6388.56)
    assert "duty and fees $7,985.70, so the first sale saves $1,597.14" in result.notes[0]


def test_a_looked_up_rate_is_cited_with_its_line_and_release(store):
    """Mexico, 1,000 kg of temple oranges worth $5,000 at 1.9¢/kg: $19.00 of ordinary duty."""
    from tariffatlas.customs.reading import read_entry
    result = assess(store, read_entry({"origin": "MEX", "price": "5000", "hts": "0805100020", "quantity": "1000",
                                       "transport": "land"}, store.book))
    step = next(s for s in result.steps if s.part == "duty")
    assert step.amount == 19.00 and step.url.endswith("0805.10.00")
    assert "rate printed on its 8-digit line 0805.10.00" in step.rule and "2026 HTS Revision 24" in step.rule
    assert any("(USMCA) (S) this line prints Free" in note for note in result.notes)


def test_the_worksheet_says_when_a_typed_rate_replaced_the_codes(store):
    from tariffatlas.customs.reading import read_entry
    result = assess(store, read_entry({"origin": "MEX", "price": "5000", "hts": "0805.10.00.20", "rate": "3%"},
                                      store.book))
    step = next(s for s in result.steps if s.part == "duty")
    assert step.amount == 150 and step.rule.startswith("rate typed in, used instead of the 1.9¢/kg rate of HTS")
