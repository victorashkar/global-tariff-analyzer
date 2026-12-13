"""The stacking rules a proclamation sets beyond the schedule's text (the dbt seed warehouse/seeds/stacking_rules.csv),
read by the mart list_pair_overlap before the headings' exceptions, and the pair they move, checked by hand.

The hand check is Malta's trade in WITS group Transportation, 2023, on the truck parts list (heading 9903.74.08,
note 38(i)) and the car parts list (9903.94.05, note 33(g)). Only one of Malta's codes is on both lists:

    8708.30, brakes and servo-brakes and their parts       $6,962,786 (UN Comtrade, US imports from Malta, 2023)

The schedule splits 8708.30 into two subheadings, 8708.30.10 (two statistical lines, .10 and .90) and 8708.30.50
(four lines, .20, .30, .40 and .90). Each subheading carries half of the code; each line its share of that half:

    car parts list    names 8708.30 whole                                   1
    truck parts list  names 8708.30.50 whole            1/2
                      and the line 8708.30.10.10         1/4               3/4
    on both           the units both name                                   3/4

    both lists        3/4 x 6,962,786 = $5,222,089.50
    car parts only    6,962,786 - 5,222,089.50 = $1,740,696.50
    truck parts only  $0

Before the seed, notes 33 and 38 alone settled the pair as 'both add': the goods on both lists paid 25 + 25 = 50
points, $2,611,044.75. Proclamation 10984, clause (12), has the part declared under one of the two duties: 25
points, $1,305,522.38 (5,222,089.50 x 0.25 = 1,305,522.375, half a cent rounded up).
"""
import csv
import json
from decimal import ROUND_HALF_UP, Decimal

import pytest

from tariffatlas import analysis, programs
from tariffatlas.paths import DATA, ROOT

SEED = ROOT / "warehouse" / "seeds" / "stacking_rules.csv"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def rules():
    return read_csv(SEED)


@pytest.fixture(scope="module")
def documents():
    lines = (DATA / "federal_register" / "documents.jsonl").read_text(encoding="utf-8").splitlines()
    return {d["document_number"]: d for d in map(json.loads, lines)}


def test_every_rule_quotes_a_stored_document_word_for_word(rules, documents):
    assert rules
    for rule in rules:
        document = documents[rule["document_number"]]
        assert rule["quote"] in document["text"], rule
        number, citation = rule["citation"].split(", ", 1)
        assert number == "Proclamation " + document["proclamation_number"]
        assert citation == document["citation"]
        assert rule["clause"].split()[-1] in document["text"]         # "(12)" is printed in the text
        if rule["clause"].startswith("Annex"):                         # "Annex I, paragraph 2": in that annex alone
            assert rule["quote"] in programs.quoted_text(document, rule["clause"].split(", ")[0]), rule


def test_every_rule_pairs_two_live_stored_lists_in_number_order(rules):
    """A list on a stated condition is paired only through a rule: the certified drones of note 43(d)."""
    stored = read_csv(DATA / "hts" / "lists.csv")
    lists = {r["heading"] for r in stored}
    stated = {r["heading"] for r in stored if r["statement"]}
    headings = {h["htsno"]: h for h in json.loads((DATA / "hts" / "chapter99.json").read_text())["headings"]}
    for rule in rules:
        assert rule["heading_a"] < rule["heading_b"]
        assert {rule["heading_a"], rule["heading_b"]} <= lists
        assert {rule["heading_a"], rule["heading_b"]} & stated <= {"9903.08.23", "9903.08.24"}
        assert rule["on_both"] in ("both add", "A only", "B only", "one of the two", "cap, then add")
        if rule["on_both"] == "one of the two":
            # The rule gives one duty, not which: it settles the amount only where both rates are the same.
            assert headings[rule["heading_a"]]["points"] == headings[rule["heading_b"]]["points"]
        if rule["on_both"] == "cap, then add":
            # A is the cap, printed as a total ("15%"); B an addition ("The duty provided in the applicable subheading
            # + 25%").
            assert (headings[rule["heading_a"]]["kind"], headings[rule["heading_b"]]["kind"]) == ("total", "additive")
    assert [(r["heading_a"], r["heading_b"]) for r in rules if r["on_both"] == "cap, then add"] == [
        ("9903.08.24", "9903.94.05")]
    assert len({(r["heading_a"], r["heading_b"]) for r in rules}) == len(rules)


def test_truck_parts_against_car_parts_is_the_first_rule(rules):
    rule = next(r for r in rules if (r["heading_a"], r["heading_b"]) == ("9903.74.08", "9903.94.05"))
    assert (rule["on_both"], rule["document_number"], rule["clause"]) == ("one of the two", "2025-19639", "clause (12)")
    assert rule["quote"].startswith("An importer of record may declare an automobile part or MHDVP")


@pytest.fixture(scope="module")
def malta():
    rows = read_csv(DATA / "history" / "list_pair_overlap.csv")
    newest = max(r["as_of"] for r in rows)
    return {r["product_group"]: r for r in rows if r["as_of"] == newest and r["partner"] == "MLT"
            and (r["heading_a"], r["heading_b"]) == ("9903.74.08", "9903.94.05")}


def test_the_hand_split_of_maltas_brakes_matches_the_stored_schedule_and_lists():
    lines = [json.loads(line)["htsno"] for line in (DATA / "hts" / "chapters.jsonl").read_text().splitlines()]
    under = [code for code in lines if code.replace(".", "").startswith("870830") and len(code) > 7]
    assert under == ["8708.30.10", "8708.30.10.10", "8708.30.10.90", "8708.30.50", "8708.30.50.20",
                     "8708.30.50.30", "8708.30.50.40", "8708.30.50.90"]
    codes = read_csv(DATA / "hts" / "list_codes.csv")
    assert sorted(c["hts_prefix"] for c in codes if c["heading"] == "9903.74.08" and c["hts_prefix"][:6] == "870830") \
        == ["8708301010", "87083050"]
    assert [c["hts_prefix"] for c in codes if c["heading"] == "9903.94.05" and c["hts_prefix"][:6] == "870830"] \
        == ["870830"]
    trade = [r for r in read_csv(DATA / "comtrade" / "us_imports_hs6.csv") if r["partner"] == "MLT"]
    assert [(r["year"], r["value_usd"]) for r in trade if r["hs6"] == "870830"] == [("2023", "6962786")]


def test_maltas_brakes_on_both_lists_now_pay_one_duty_to_the_dollar(malta):
    row = malta["Transportation"]
    assert (row["year"], row["codes_on_both"]) == ("2023", "1")
    assert (float(row["list_a_usd"]), float(row["list_b_usd"]), float(row["both_usd"])) == \
        (5222089.50, 6962786.0, 5222089.50)
    assert (float(row["a_only_usd"]), float(row["b_only_usd"])) == (0.0, 1740696.50)
    assert (row["on_both"], row["on_both_document"]) == ("one of the two", "2025-19639")
    assert "clause (12)" in row["on_both_basis"]
    # Malta is a member of the EU, so its car parts pay 9903.94.53, 15% in all, on the car parts list: what that
    # adds depends on the good's column 1 rate, so the mart leaves on_both_points blank and says how to work it out.
    assert (row["rate_heading_a"], row["rate_kind_a"], row["points_a"]) == ("9903.74.08", "additive", "25.0")
    assert (row["rate_heading_b"], row["rate_kind_b"], row["points_b"]) == ("9903.94.53", "total", "15.0")
    assert row["on_both_points"] == ""
    # One of the two duties, the larger: the truck parts' 25 points, whatever the column 1 rate.
    cents = Decimal("0.01")
    owed = (Decimal(row["both_usd"]) * Decimal(25) / 100).quantize(cents, ROUND_HALF_UP)
    added = (Decimal(row["both_usd"]) * (Decimal(row["points_a"]) + Decimal(25)) / 100).quantize(cents)
    assert (owed, added) == (Decimal("1305522.38"), Decimal("2611044.75"))


def test_the_rule_moves_every_group_of_the_pair_and_no_other_pair(malta):
    rows = read_csv(DATA / "history" / "list_pair_overlap.csv")
    newest = max(r["as_of"] for r in rows)
    ruled = {(r["heading_a"], r["heading_b"]) for r in rows if r["as_of"] == newest and r["on_both_document"]}
    seeded = {(r["heading_a"], r["heading_b"]) for r in read_csv(SEED)}
    assert ruled <= seeded and ("9903.74.08", "9903.94.05") in ruled
    pair = [r for r in rows if r["as_of"] == newest and (r["heading_a"], r["heading_b"]) == ("9903.74.08", "9903.94.05")]
    assert pair and all(r["on_both"] == "one of the two" for r in pair)
    # 25 points on both where each side charges 25 on top; blank where the partner's car parts pay its own 15% in
    # all (the EU's members, Japan, Korea, Taiwan), which the app and the Power BI measure work out from column 1.
    assert all(r["on_both_points"] == ("" if r["rate_kind_b"] == "total" else "25.0") for r in pair)
    assert {r["rate_heading_b"] for r in pair if r["rate_kind_b"] == "total"} == {"9903.94.53", "9903.94.43",
                                                                                 "9903.94.63", "9903.94.67"}


def test_the_app_charges_25_points_on_maltas_parts_on_both_lists(store):
    first = analysis.list_part(store, "MLT", "9903.74.08")
    second = analysis.list_part(store, "MLT", "9903.94.05")
    pair = analysis.list_pair(store, "MLT", first, second)
    assert (pair["on_both"], pair["on_both_document"]) == ("one of the two", "2025-19639")
    fields = analysis.list_fields(first, "Transportation", 0.0, second, pair)
    # The car parts list at the EU's 15% in all (9903.94.53), 15 points above a column 1 rate of 0; on both lists
    # one of the two, the larger, 25.
    assert second["rate_heading"] == "9903.94.53"
    assert (fields["list_points"], fields["second_points"], fields["both_points"]) == (25.0, 15.0, 25.0)
    fields = analysis.list_fields(first, "Transportation", 2.5, second, pair)
    assert (fields["list_points"], fields["second_points"], fields["both_points"]) == (25.0, 12.5, 25.0)
    assert fields["both_share"] == pytest.approx(5222089.50 / 7634675.0, abs=1e-9)
    # In the other order the rule is the same.
    assert analysis.list_pair(store, "MLT", second, first)["on_both"] == "one of the two"


def test_drones_with_and_without_thermal_imaging_pay_one_of_the_two_the_larger_when_the_code_cannot_tell(store):
    first = analysis.list_part(store, "CHN", "9903.08.21")
    second = analysis.list_part(store, "CHN", "9903.08.22")
    pair = analysis.list_pair(store, "CHN", first, second)
    assert (pair["on_both"], pair["on_both_document"]) == ("one of the two", "")
    assert "mutually exclusive" in pair["on_both_basis"]
    assert analysis.both_points(pair, 100.0, 25.0) == 100.0


def test_a_list_given_by_a_condition_needs_the_user_to_state_it(store):
    with pytest.raises(ValueError, match="applies only to goods the user states"):
        analysis.list_part(store, "MEX", "9903.74.09")
    part = analysis.list_part(store, "MEX", "9903.74.09", stated=True)
    assert part["stated"] and part["statement"].startswith("(j) Heading 9903.74.09 applies to parts of medium-")
    other = analysis.list_part(store, "MEX", "9903.94.05")
    # Certified truck parts are paired with nothing: no proclamation settles what a good on them and the car parts
    # list pays, so the marts hold no such pair (only the certified drones of note 43(d) are paired, by a rule).
    with pytest.raises(ValueError, match="pair such a list only where a proclamation settles"):
        analysis.list_pair(store, "MEX", part, other)


def test_the_country_page_asks_for_the_statement_and_quotes_the_proclamation(browser):
    page = browser.text("/country/MEX?list=9903.74.09")
    assert "applies only to goods the user states meet its note" in page
    assert 'name="stated"' in page and "on a stated condition" in page
    page = browser.text("/country/MEX?list=9903.74.09&stated=1")
    part = page[page.index('id="list-part"'):]
    assert "The note gives a condition instead of a code list" in part
    page = browser.text("/country/MLT?list=9903.74.08&list2=9903.94.05")
    pair = page[page.index('id="list-pair"'):]
    assert "one heading's duty, not both; the code cannot show which, so the larger" in pair
    assert "(a proclamation sets it: Proclamation 10984" in pair
    assert "9903.94.53" in pair and "15% in all" in pair
    page = browser.text("/country/MEX?list=9903.74.08&list2=9903.94.05")
    pair = page[page.index('id="list-pair"'):]
    assert "one heading's duty, not both: 25 points either way (a proclamation sets it: Proclamation 10984" in pair
    assert "https://www.federalregister.gov/d/2025-19639" in pair
