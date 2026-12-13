import pytest

from tariffatlas.customs import batch, drawback, rates
from tariffatlas.customs.entry import Entry, assess
from tariffatlas.customs.valuation import Sale


def assessed(store, lists=(), origin="CHN", **fields):
    entry = Entry(origin, Sale(price=10000), rates.parse("4%"), transport="air", product_lists=lists, **fields)
    return assess(store, entry)


def by_label(refunds):
    return {r.label.split(",")[0]: r for r in refunds}


def test_ordinary_and_country_wide_duty_by_hand(store):
    """Half exported unused: 99% x 50% x 400 = 198; 99% x 50% x 1,250 = 618.75."""
    found = by_label(drawback.refunds(assessed(store), store.programs, 0.5, "unused"))
    assert found["Ordinary duty (ad valorem)"].refunded == 198.0
    assert found["9903.05.31"].refunded == 618.75 and "general law is assumed" in found["9903.05.31"].why


def test_a_proclamation_that_bars_drawback_is_quoted(store):
    """Heading 9903.82.02 (metals) allows manufacturing drawback only, and only on articles that meet conditions
    (13)(a) to (13)(d). With a typed rate there is no HTS code to look orders up by, so (13)(a) and (13)(b) must be
    declared, as must (13)(d); (13)(c) is decided by the origin, and goods of China are not of a Trade Agreement
    Partner, so the heading's duty does not come back whatever is declared. Goods of Japan, all declared, get it."""
    result = assessed(store, ("9903.82.02",))
    unused = by_label(drawback.refunds(result, store.programs, 1.0, "unused"))["9903.82.02"]
    made = by_label(drawback.refunds(result, store.programs, 1.0, "manufacturing"))["9903.82.02"]
    assert unused.refunded == 0 and unused.why.startswith("only manufacturing drawback, document 2026-06960 (13)")
    assert made.refunded == 0 and "condition (13)(a), (13)(b), (13)(c), (13)(d) is not met" in made.why
    declared = {"2026-06960 (13)(a)", "2026-06960 (13)(b)", "2026-06960 (13)(d)"}
    china = by_label(drawback.refunds(result, store.programs, 1.0, "manufacturing", None, declared))["9903.82.02"]
    assert china.refunded == 0 and "condition (13)(c) is not met" in china.why
    japan = by_label(drawback.refunds(assessed(store, ("9903.82.02",), origin="JPN"), store.programs, 1.0,
                                      "manufacturing", None, declared))["9903.82.02"]
    assert japan.refunded == pytest.approx(0.99 * japan.paid) and "conditions (13)(a), (13)(b), (13)(c), (13)(d) met" in japan.why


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


# Conditions a proclamation sets on drawback of its duty --------------------------------------------------------------

def stored_text(store, document):
    return store.documents[document]["text"]


def test_each_condition_is_the_stored_text_word_for_word_inside_its_own_paragraph(store):
    """Paragraph (8) of 2026-16979 and paragraph (13) of 2026-06960: the rule opens the paragraph, and each condition
    is printed after it as "(a) ...", before the next paragraph starts."""
    found = []
    for program in store.programs:
        rule = program.get("drawback")
        if not rule:
            continue
        text = stored_text(store, rule["document"])
        opening = text.index("%s %s" % (rule["paragraph"], rule["quote"]))
        number = int(rule["paragraph"].strip("()"))
        following = text.find("(%d) " % (number + 1), opening)
        for condition in rule.get("conditions", ()):
            assert condition["paragraph"].startswith(rule["paragraph"])
            letter = condition["paragraph"][len(rule["paragraph"]):]
            at = text.index("%s %s" % (letter, condition["quote"]), opening)
            assert following == -1 or at < following, condition["paragraph"]
            assert condition["test"] in drawback.TESTS
            found.append("%s %s" % (rule["document"], condition["paragraph"]))
    assert found == ["2026-16979 (8)(a)", "2026-16979 (8)(b)", "2026-16979 (8)(c)",
                     "2026-06960 (13)(a)", "2026-06960 (13)(b)", "2026-06960 (13)(c)", "2026-06960 (13)(d)"]


def test_the_partners_of_condition_8b_are_the_ones_the_sentence_names(store):
    uas = next(p for p in store.programs if p["id"] == "s232-uas")["drawback"]["conditions"][1]
    names = {"GBR": "the United Kingdom", "EU": "the European Union", "CHE": "Switzerland", "LIE": "Liechtenstein",
             "JPN": "Japan", "KOR": "the Republic of Korea", "MEX": "Mexico", "CAN": "Canada"}
    assert set(uas["partners"]) == set(names) and all(name in uas["quote"] for name in names.values())
    assert drawback.is_partner("DEU", uas["partners"]) and not drawback.is_partner("CHN", uas["partners"])


DRONES = {"origin": "GBR", "hts": "8806.22.00.00", "price": "23456", "terms": "FOB", "transport": "air",
          "product_lists": "9903.08.23"}
CONTENT = "2026-16979 (8)(c)"


def test_drones_of_the_united_kingdom_with_and_without_condition_8c_by_hand(store):
    """Value 23,456, free of ordinary duty; heading 9903.08.23 at 10% = 2,345.60 and the UK's country-wide
    9903.05.81 at 10% = 2,345.60; processing fee 0.3464% x 23,456 = 81.25; owed 4,772.45. 60% used to make exports:
    99% x 60% x 2,345.60 = 1,393.2864, so 1,393.29 a line. No stored order names 8806.22 ((8)(a) met) and the UK is a
    partner ((8)(b) met). With 85% partner content declared ((8)(c)) both lines come back: 2,786.58, leaving
    4,772.45 - 2,786.58 = 1,985.87. Without it heading 9903.08.23 is refused: 1,393.29, leaving 3,379.16."""
    result = batch.assess_text(store, DRONES)
    assert result.owed == pytest.approx(4772.45, abs=1e-9)
    orders = drawback.orders_of_type(store, result)
    assert orders == []
    met = by_label(drawback.refunds(result, store.programs, 0.6, "manufacturing", orders, {CONTENT}))
    unmet = by_label(drawback.refunds(result, store.programs, 0.6, "manufacturing", orders, set()))
    assert met["9903.08.23"].refunded == 1393.29 and met["9903.05.81"].refunded == 1393.29
    assert unmet["9903.08.23"].refunded == 0 and unmet["9903.05.81"].refunded == 1393.29
    assert "condition (8)(c) is not met: not confirmed by the user" in unmet["9903.08.23"].why
    assert [(c.condition.paragraph, c.met) for c in met["9903.08.23"].checks] == [
        ("(8)(a)", True), ("(8)(b)", True), ("(8)(c)", True)]
    assert round(result.owed - sum(r.refunded for r in met.values()), 2) == 1985.87
    assert round(result.owed - sum(r.refunded for r in unmet.values()), 2) == 3379.16


def test_a_drone_of_a_country_the_paragraph_does_not_name_is_refused_whatever_is_declared(store):
    result = batch.assess_text(store, dict(DRONES, origin="CHN", product_lists="9903.08.21"))
    line = by_label(drawback.refunds(result, store.programs, 1.0, "manufacturing", [], {CONTENT}))["9903.08.21"]
    assert line.refunded == 0 and "CHN is not a partner the paragraph names" in line.why


def test_an_order_on_goods_of_another_country_refuses_drawback_of_the_metals_duty(store):
    """Aluminum profiles of Germany, 7604.29.10.90 at 5%, value 10,000, under 9903.82.02 at 50%: the orders on
    aluminum extrusions of China (A-570-967, C-570-968) name 7604.29, and condition (13)(b) holds "without regard to
    whether the article is from the country or countries listed in the order(s)". So the 5,000.00 of the heading is
    refused even with (13)(a) declared; the ordinary duty's 99% x 500 = 495.00 still comes back."""
    result = batch.assess_text(store, {"origin": "DEU", "hts": "7604.29.10.90", "price": "10000", "terms": "FOB",
                                       "transport": "ocean", "product_lists": "9903.82.02"})
    assert store.orders_for("7604.29.10.90", "DEU") == []
    orders = drawback.orders_of_type(store, result)
    assert [o.case_number for o in orders] == ["A-570-967", "C-570-968"]
    found = by_label(drawback.refunds(result, store.programs, 1.0, "manufacturing", orders, {"2026-06960 (13)(a)"}))
    assert found["9903.82.02"].paid == 5000 and found["9903.82.02"].refunded == 0
    assert "under order A-570-967, C-570-968" in found["9903.82.02"].why
    assert found["Ordinary duty (ad valorem)"].refunded == 495.0


def test_the_claim_is_read_from_the_form():
    from werkzeug.datastructures import MultiDict
    assert drawback.read_claim(MultiDict()) is None
    claim = drawback.read_claim(MultiDict([("exported", "60"), ("drawback", "manufacturing"),
                                           ("drawback_met", CONTENT), ("drawback_met", "2026-06960 (13)(a)")]))
    assert claim == drawback.Claim(0.6, "manufacturing", frozenset({CONTENT, "2026-06960 (13)(a)"}))
    for args, message in (({"exported": "150"}, "between 0 and 100"), ({"exported": "x"}, "as a number"),
                          ({"exported": "5", "drawback": "export"}, "must be one of")):
        with pytest.raises(drawback.DrawbackError, match=message):
            drawback.read_claim(args)


def test_the_rule_summary_names_each_heading_rule_and_condition(store):
    result = batch.assess_text(store, DRONES)
    assert drawback.rule_summary(result, store.programs) == (
        "9903.08.23: manufacturing only (2026-16979 (8)) if (8)(a), (8)(b), (8)(c); 9903.05.81: no rule stated")
    assert drawback.rule_summary(assessed(store), store.programs) == "9903.05.31: no rule stated"


def test_the_metals_proclamation_is_stored_whole_with_all_four_conditions_of_paragraph_13(store):
    """Cut at a paragraph end before 24,000 characters, the stored text stopped after condition (13)(b), at character
    23,745; stored whole, it gives (13)(c), a product of a Trade Agreement Partner (from character 23,750), and
    (13)(d), metal smelted, cast, melted or poured in one (from 24,012)."""
    document = store.documents["2026-06960"]
    rule = next(p for p in store.programs if p["id"] == "s232-metals")["drawback"]
    assert len(document["text"]) == document["text_chars"] == 31368
    assert [c["paragraph"] for c in rule["conditions"]] == ["(13)(a)", "(13)(b)", "(13)(c)", "(13)(d)"]
    assert "conditions_note" not in rule
    assert [document["text"].find(c["quote"]) for c in rule["conditions"]] == [23341, 23551, 23750, 24012]
