import pytest

from tariffatlas.customs.rates import DutyRate, RateError, parse


@pytest.mark.parametrize("text,expected", [
    ("Free", DutyRate()),
    ("5%", DutyRate(0.05)),
    ("2.4¢/kg", DutyRate(0.0, 0.024, "kg")),
    ("30.9¢/kg + 14.9%", DutyRate(0.149, 0.309, "kg")),
    ("14.9% + 30.9 ¢/kg", DutyRate(0.149, 0.309, "kg")),
    ("$1.50 each", DutyRate(0.0, 1.5, "each")),
    ("90¢/pr.  + 20%", DutyRate(0.2, 0.9, "pair")),
    ("37.5%", DutyRate(0.375))])
def test_rates_are_read_as_the_schedule_prints_them(text, expected):
    rate = parse(text)
    assert rate.ad_valorem == pytest.approx(expected.ad_valorem)
    assert rate.specific == pytest.approx(expected.specific) and rate.unit == expected.unit


@pytest.mark.parametrize("text,kind", [("free", "free"), ("3%", "ad valorem"), ("3¢/kg", "specific"),
                                       ("3¢/kg + 3%", "compound")])
def test_kind(text, kind):
    assert parse(text).kind == kind


def test_compound_duty_by_hand():
    """1,000 kg worth $5,000 at 2.4¢/kg + 5%: 24 + 250 = 274, which is 5.48% of the value."""
    rate = parse("2.4¢/kg + 5%")
    assert rate.duty(5000, 1000) == pytest.approx(274)
    assert rate.equivalent(5000, 1000) == pytest.approx(0.0548)


def test_a_specific_rate_weighs_more_on_cheap_goods():
    rate = parse("10¢/kg")
    assert rate.equivalent(500, 1000) == pytest.approx(0.20)
    assert rate.equivalent(2000, 1000) == pytest.approx(0.05)


def test_a_specific_rate_without_a_quantity_is_refused():
    with pytest.raises(RateError, match="quantity in kg"):
        parse("2.4¢/kg").duty(5000)


@pytest.mark.parametrize("text", ["", "  ", "five percent", "5% + 6%", "2¢/kg + 3¢/kg", "-5%", "5", "3¢/furlong", "5% +"])
def test_other_text_is_refused_with_a_message(text):
    with pytest.raises(RateError):
        parse(text)
