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
    def informal(price):
        return [n for n in assess(store, entry(price=price)).notes if "informal entry" in n]
    assert informal(2500) and not informal(2501)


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
    informal, carrier = assess(store, entry(price=2000)).notes
    assert "$2.77 instead of $34.58" in informal and "$3,059.61 a vessel" in carrier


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


def test_an_ocean_entry_that_bears_the_vessel_fee(store):
    """The worksheet of the first test, 7,985.70, plus the vessel's AQI fee of 3,059.61 = 11,045.31."""
    result = assess(store, entry(conveyance="vessel"))
    assert amounts(result)["APHIS agricultural inspection fee"] == 3059.61
    assert [s.per for s in result.steps if s.label.startswith("APHIS")] == ["arrival"]
    assert result.owed == pytest.approx(11045.31)
    assert not any("APHIS charges" in n for n in result.notes)
    assert any(n.startswith("CBP also charges the vessel a user fee of $604.47 an arrival") for n in result.notes)


def test_both_arrival_fees_of_a_vessel_add_cbps_fee_to_the_worksheet(store):
    """11,045.31 + CBP's 604.47 (19 CFR 24.22(b)(1)(i), CBP Dec. 26-14) = 11,649.78; only CBP's: 7,985.70 + 604.47."""
    both = assess(store, entry(conveyance="vessel", carrier_fees="both"))
    assert amounts(both)["CBP user fee"] == 604.47 and both.owed == pytest.approx(11649.78)
    assert not any("also charges" in n for n in both.notes)
    alone = assess(store, entry(conveyance="vessel", carrier_fees="cbp"))
    assert "APHIS agricultural inspection fee" not in amounts(alone) and alone.owed == pytest.approx(8590.17)
    assert any(n.startswith("APHIS also charges the vessel an inspection fee of $3,059.61") for n in alone.notes)


def test_an_entry_left_to_the_carrier_names_both_agencies_fees(store):
    (note,) = [n for n in assess(store, entry()).notes if "APHIS charges" in n]
    assert "$3,059.61 a vessel; $862.54 a Great Lakes or Cascadia vessel" in note
    assert "CBP charges its own user fee too ($604.47 a vessel, up to a yearly limit)" in note
    (note,) = [n for n in assess(store, entry(transport="air")).notes if "APHIS charges" in n]
    assert "$320.61 a aircraft" not in note and "$320.61 an aircraft" in note and "CBP charges" not in note


def test_a_manual_formal_entry_shows_the_surcharge_as_its_own_line(store):
    """173.20 + 4.15: owed 7,985.70 + 4.15 = 7,989.85."""
    result = assess(store, entry(filing="manual"))
    assert amounts(result)["Surcharge for manual entry"] == 4.15
    assert result.owed == pytest.approx(7989.85)
    assert "Surcharge for manual entry" not in amounts(assess(store, entry(filing="manual", fee_exempt=True)))


def test_a_capped_manual_entry_pays_the_cap_and_the_surcharge(store):
    result = assess(store, entry(price=1000000, filing="manual"))
    fees_paid = {k: v for k, v in amounts(result).items() if "Surcharge" in k or "processing" in k}
    assert fees_paid == {"Merchandise processing fee": 670.86, "Surcharge for manual entry": 4.15}


def test_a_truck_crossing_past_the_transponder_fee_is_charged_nothing(store):
    def fee(crossing):
        result = assess(store, entry("CAN", transport="land", conveyance="truck", prepaid=True, crossing=crossing))
        return amounts(result)["APHIS agricultural inspection fee"]
    assert (fee(1), fee(61), fee(62)) == (14.50, 0.60, 0.00)


def test_food_shows_the_prior_notice_step_and_owes_nothing_more(store):
    result = assess(store, entry(food=True))
    (step,) = [s for s in result.steps if s.part == "filing"]
    assert step.label == "FDA prior notice" and step.amount == 0 and "8 hours" in step.rule
    assert result.owed == pytest.approx(7985.70)
    truck = assess(store, entry("CAN", transport="land", conveyance="truck", food=True))
    assert "2 hours" in [s for s in truck.steps if s.part == "filing"][0].rule


@pytest.mark.parametrize("fields,message", [
    ({"conveyance": "vessel", "transport": "land"}, "vessel arrives by ocean"),
    ({"conveyance": "truck"}, "truck arrives by land"),
    ({"conveyance": "vessel", "prepaid": True}, "Only a truck"),
    ({"filing": "fax"}, "filing method"),
    ({"filing": "manual", "entry_type": "informal automated"}, "filed electronically"),
    ({"transport": "land", "conveyance": "truck", "crossing": 0}, "crossing"),
    ({"transport": "air", "conveyance": "aircraft", "carrier_fees": "both"}, "no fee on the arrival"),
    ({"conveyance": "lakes vessel", "prepaid": True}, "Only a truck"),
    ({"conveyance": "vessel", "carrier_fees": "all"}, "arrival fees passed on")])
def test_contradictory_fee_inputs_are_refused(fields, message):
    with pytest.raises(EntryError, match=message):
        entry(**fields)


def test_a_barge_from_canada_pays_cbps_barge_fee_not_a_ships(store):
    """CBP Dec. 26-14 table 1, 19 CFR 24.22(b)(2)(i): 152.15, not the commercial vessel's 604.47."""
    result = assess(store, entry(origin="CAN", conveyance="lakes barge", carrier_fees="aphis"))
    assert amounts(result)["APHIS agricultural inspection fee"] == 862.54
    assert any(n.startswith("CBP also charges the Great Lakes or Cascadia barge a user fee of $152.15 an arrival")
               for n in result.notes)
    left = [n for n in assess(store, entry()).notes if "APHIS charges" in n][0]
    assert "A barge or bulk carrier from Canada or Mexico pays CBP $152.15 an arrival instead, up to $2,074.83" in left
    assert "A private vessel pays CBP $38.04 once a calendar year, on its first arrival, and APHIS nothing." in left


def test_an_exempt_arrival_is_a_line_of_zero_quoting_its_rule(store):
    result = assess(store, entry(transport="air", conveyance="aircraft", exempt="small passenger aircraft"))
    (step,) = [s for s in result.steps if s.per == "arrival"]
    assert step.amount == 0 and step.per == "arrival"
    assert step.rule.startswith("not owed: a passenger aircraft of 64 seats or fewer")
    assert "7 CFR 354.3(e)(2)(iv): “Any passenger aircraft with 64 or fewer seats, which is not carrying" in step.rule
    assert result.owed == pytest.approx(assess(store, entry(transport="air")).owed)


def test_an_empty_railroad_car_still_pays_apHIS(store):
    """CBP charges "loaded or partially loaded" cars only (19 CFR 24.22(d)(1)); APHIS charges each car "(loaded or
    empty)" (7 CFR 354.3(d)(1)): 7.97 and a CBP line of 0."""
    result = assess(store, entry(origin="CAN", transport="land", conveyance="rail", carrier_fees="both",
                                 exempt="empty railroad car"))
    assert [s.amount for s in result.steps if s.per == "arrival"] == [7.97, 0]


@pytest.mark.parametrize("changes,message", [
    ({"conveyance": "private vessel", "carrier_fees": "both"}, "APHIS charges no fee on a private vessel"),
    ({"exempt": "ferry"}, "An exemption is for an arrival whose fees this entry bears"),
    ({"conveyance": "barge", "exempt": "ferry"}, "not a barge or bulk carrier")])
def test_a_private_craft_or_an_exemption_that_cannot_apply_is_refused(store, changes, message):
    with pytest.raises(EntryError, match=message):
        entry(**changes)
