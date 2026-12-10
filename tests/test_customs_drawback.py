import pytest

from tariffatlas.customs import drawback, rates
from tariffatlas.customs.entry import Entry, assess
from tariffatlas.customs.valuation import Sale


def assessed(store, lists=(), **fields):
    entry = Entry("CHN", Sale(price=10000), rates.parse("4%"), transport="air", product_lists=lists, **fields)
    return assess(store, entry)


def by_label(refunds):
    return {r.label.split(",")[0]: r for r in refunds}


def test_ordinary_and_country_wide_duty_by_hand(store):
    """Half exported unused: 99% x 50% x 400 = 198; 99% x 50% x 1,250 = 618.75."""
    found = by_label(drawback.refunds(assessed(store), store.programs, 0.5, "unused"))
    assert found["Ordinary duty (ad valorem)"].refunded == 198.0
    assert found["9903.05.31"].refunded == 618.75 and "general law is assumed" in found["9903.05.31"].why


def test_a_proclamation_that_bars_drawback_is_quoted(store):
    """Heading 9903.82.02 (metals) allows manufacturing drawback only."""
    result = assessed(store, ("9903.82.02",))
    unused = by_label(drawback.refunds(result, store.programs, 1.0, "unused"))["9903.82.02"]
    made = by_label(drawback.refunds(result, store.programs, 1.0, "manufacturing"))["9903.82.02"]
    assert unused.refunded == 0 and unused.why.startswith("only manufacturing drawback, document 2026-06960")
    assert made.refunded == pytest.approx(0.99 * made.paid)


def test_deposits_and_fees_are_not_refunded(store):
    found = drawback.refunds(assessed(store, antidumping=0.2), store.programs, 1.0, "unused")
    deposit = by_label(found)["Antidumping duty cash deposit"]
    assert deposit.paid == 2000 and deposit.refunded == 0
    assert not any("fee" in r.label for r in found)


def test_nothing_comes_back_beyond_99_percent_of_what_was_paid(store):
    for share in (0.01, 0.37, 1.0):
        for kind in drawback.KINDS:
            for r in drawback.refunds(assessed(store, ("9903.82.02",)), store.programs, share, kind):
                assert 0 <= r.refunded <= 0.99 * share * r.paid + 0.005


def test_every_rule_in_the_data_is_one_the_module_reads(store):
    rules = {p["drawback"]["rule"] for p in store.programs if "drawback" in p}
    assert rules <= {"all", "manufacturing", "none"} and "none" in rules


@pytest.mark.parametrize("share,kind,message", [(0, "unused", "more than 0%"), (1.2, "unused", "at most 100%"),
                                                (0.5, "export", "must be one of")])
def test_wrong_claims_are_refused(store, share, kind, message):
    with pytest.raises(drawback.DrawbackError, match=message):
        drawback.refunds(assessed(store), store.programs, share, kind)


def test_a_proclamation_that_refuses_drawback_on_goods_under_an_order(store):
    """No stored proclamation states such a rule, so the rule here is written for the test: the metals heading's
    duty, with goods under the Chinese truck and bus tire and steel wheel orders, comes back only when no order is found."""
    result = assessed(store, ("9903.82.02",))
    programs = [dict(p, drawback=dict(p["drawback"], under_order={"document": "test", "quote": "no drawback on goods "
                                                                   "subject to an antidumping duty order"}))
                if p.get("drawback") else p for p in store.programs]
    orders = store.orders_for("4011.20.1015", "CHN")
    refused = by_label(drawback.refunds(result, programs, 1.0, "manufacturing", orders))["9903.82.02"]
    allowed = by_label(drawback.refunds(result, programs, 1.0, "manufacturing", []))["9903.82.02"]
    assert refused.refunded == 0 and refused.why.startswith("the goods may be under order A-570-040, A-570-082, C-570-041, C-570-083")
    assert allowed.refunded == pytest.approx(0.99 * allowed.paid)


def test_no_stored_proclamation_yet_states_a_rule_for_goods_under_an_order(store):
    assert not any(p.get("drawback", {}).get("under_order") for p in store.programs)
