"""The concordance of USMCA Annex 4-B Section C's renumbered US lines (the dbt seed
warehouse/seeds/section_c_concordance.csv), held to the stored Section C table, to the stored USITC change records
(data/hts/change_records/) and to today's stored schedule, with three renumberings worked by hand from the records:

    straight    2202.90.10, chocolate milk drink (2202.90.cc). The 2017 record:
                    2202.90.10 Deleted January 1, 2017 PP 9549
                    2202.99.10 Added January 1, 2017 PP 9549
                HS 2017 opened 2202.91 for non-alcoholic beer, so the rest of 2202.90 became 2202.99; the 2016 and
                2017 editions print the same words, "Chocolate milk drink". One line in, one line out.
    split       8708.29.20, body stampings (8708.29.aa). The 2005 Supplement 1 record:
                    8708.29.2000 Deleted 2004/12/18 P.L. 108-429
                    8708.29.2100 Added 2004/12/18 P.L. 108-429
                    8708.29.2500 Added 2004/12/18 P.L. 108-429
                The 2005 Supplement prints "Body stampings:" over .21 "For tractors suitable for agricultural use"
                and .25 "Other": one line in, two out, every body stamping in one of them.
    merge       8507.40.40 (8507.40.aa) and 8507.80.40 (8507.80.aa), batteries used as the primary source of power
                of electric vehicles. The 2022 record:
                    8507.40.40  Deleted  January 27, 2022  PP 10326
                    8507.80.40  Deleted  January 27, 2022  PP 10326
                    8507.80.41  Added  January 27, 2022  PP 10326
                HS 2022 deleted 8507.40 (nickel-iron batteries) and left them to 8507.80 (other storage batteries),
                whose new line .41 has the same words: two lines in, one out.
"""
import csv
import io
import re
from urllib.parse import urlencode

import pytest

from tariffatlas.customs import tariff_shift
from tariffatlas.customs.regional_value import Costs
from tariffatlas.customs.tariff_shift import Material
from tariffatlas.paths import DATA, SECTION_C_CONCORDANCE
from tariffatlas.sources import hts_changes, usmca
from tariffatlas.web import origin_pages

RECORDS = DATA / "hts" / "change_records"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


@pytest.fixture(scope="module")
def seed():
    with open(SECTION_C_CONCORDANCE, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def records():
    return {key: (RECORDS / (key + ".txt")).read_text(encoding="utf-8") for key in hts_changes.RECORDS}


def stored_lines():
    import json
    with open(DATA / "hts" / "chapters.jsonl", encoding="utf-8") as handle:
        codes = (json.loads(text)["htsno"].replace(".", "") for text in handle if text.strip())
        return {code[:8] for code in codes if len(code) >= 8}


def digits(code):
    return code.replace(".", "")


def test_the_33_are_the_us_lines_of_the_stored_section_c_table_no_longer_in_the_stored_schedule(seed):
    items = usmca.parse_section_c((DATA / "usmca" / "annex_4b_section_c.txt").read_text(encoding="utf-8"))
    us_lines = {line["line"] for item in items for line in item["usa"] if line["line"]}
    gone = us_lines - stored_lines()
    assert len(us_lines) == 236 and len(gone) == 33
    assert {digits(r["section_c_line"]) for r in seed} == gone


def test_every_step_quotes_entries_of_its_stored_record_word_for_word(seed, records):
    for row in seed:
        text = records[row["record"]]
        stored = {raw.strip() for raw in text.splitlines()}
        quoted = row["record_entries"].split(" | ")
        assert all(entry in stored for entry in quoted), row
        about = {(hts_changes.line_of(m.group("item")), m.group("nature"))
                 for m in (hts_changes.ENTRY.match(entry) for entry in quoted)}
        # The old line leaves the schedule; the new one is added, or the old one is "Redesignated as" it.
        assert any(line == digits(row["from_line"]) and hts_changes.deleted(nature) for line, nature in about), row
        assert any(line == digits(row["to_line"]) and hts_changes.added(nature) for line, nature in about) or any(
            line == digits(row["from_line"]) and digits(row["to_line"]) in digits(nature) for line, nature in about), row


def test_every_quote_carries_the_steps_date_and_source(seed):
    for row in seed:
        year, month, day = map(int, row["effective"].split("-"))
        dates = ("%s %d, %d" % (MONTHS[month - 1], day, year), "%s %d,%d" % (MONTHS[month - 1], day, year),
                 "%d/%02d/%02d" % (year, month, day))
        for entry in row["record_entries"].split(" | "):
            assert any(d in entry for d in dates) and row["source"] in re.sub(r"\s+", " ", entry), (row, entry)


def test_every_section_c_line_ends_on_a_line_of_todays_stored_schedule(store, seed):
    live = stored_lines()
    for line in {r["section_c_line"] for r in seed}:
        ends = store.book.successors(line)
        assert ends and all(s.line in live for s in ends), line
    counts = store.book.origin_item_counts()
    assert (counts["us_lines_renumbered"], counts["us_lines_followed"], counts["today_lines"]) == (33, 33, 45)


def test_a_straight_renumbering_by_hand(store, records):
    assert hts_changes.entries(records["2017_basic"], "2202.90.10") == [
        ("2202.90.10", "Deleted January 1, 2017 PP 9549", "2202.90.10 Deleted January 1, 2017 PP 9549")]
    assert [e[2] for e in hts_changes.entries(records["2017_basic"], "2202.99.10")] == [
        "2202.99.10 Added January 1, 2017 PP 9549"]
    (step,) = store.book.successors("2202.90.10")
    assert (step.printed, step.steps, step.changes) == ("2202.99.10", 1, "renumbered")
    assert step.path == "2202.90.10 > 2202.99.10 (PP 9549, 2017-01-01, renumbered)"
    (item,) = [i for i in store.book.origin_items(item="220290cc")]
    assert item.description == "Beverages containing milk"
    assert {"22029910", "22029922", "22029924", "22029928"} <= item.lines


def test_a_split_by_hand(store, records):
    assert [e[2] for e in hts_changes.entries(records["2005_supplement_1"], "8708.29.20")] == [
        "8708.29.2000 Deleted 2004/12/18 P.L. 108-429"]
    assert [e[2] for line in ("8708.29.21", "8708.29.25") for e in hts_changes.entries(records["2005_supplement_1"], line)] == [
        "8708.29.2100 Added 2004/12/18 P.L. 108-429", "8708.29.2500 Added 2004/12/18 P.L. 108-429"]
    steps = store.book.successors("8708.29.20")
    assert [(s.printed, s.changes, s.share) for s in steps] == [
        ("8708.29.21", "split", "for tractors suitable for agricultural use"), ("8708.29.25", "split", "other")]
    # A body stamping on either line of today takes 8708.29.aa, "Body stampings", as the item's line.
    for line in ("87082921", "87082925"):
        assert [item for item, _ in store.book.renumbered_to(line)] == ["870829aa"]


def test_a_merge_by_hand(store, records):
    text = records["2022_basic"]
    assert [e[2] for line in ("8507.40.40", "8507.80.40", "8507.80.41") for e in hts_changes.entries(text, line)] == [
        "8507.40.40  Deleted  January 27, 2022  PP 10326", "8507.80.40  Deleted  January 27, 2022  PP 10326",
        "8507.80.41  Added  January 27, 2022  PP 10326"]
    assert [(item, s.path) for item, s in store.book.renumbered_to("8507.80.41")] == [
        ("850740aa", "8507.40.40 > 8507.80.41 (PP 10326, 2022-01-27, merged)"),
        ("850780aa", "8507.80.40 > 8507.80.41 (PP 10326, 2022-01-27, merged)")]
    # Today's line holds the batteries of both items, so from either item's side it is only partly its own.
    assert all(s.holds_more for _, s in store.book.renumbered_to("8507.80.41"))


def test_a_line_renumbered_twice_keeps_both_steps(store):
    (step,) = store.book.successors("8473.10.40")
    assert step.steps == 2 and step.changes == "renumbered, merged"
    assert step.path == ("8473.10.40 > 8473.10.41 (PP 9466, 2016-07-01, renumbered) > "
                         "8473.40.41 (PP 9549, 2017-01-01, merged)")


def test_the_kinds_of_change_over_the_33_lines(store, seed):
    kinds = {}
    for line in sorted({r["section_c_line"] for r in seed}):
        for s in store.book.successors(line):
            kinds.setdefault(s.changes, set()).add(line)
    assert {k: len(v) for k, v in kinds.items()} == {"renumbered": 19, "split": 9, "merged": 3,
                                                       "renumbered, merged": 1, "split and merged": 1}
    assert sum(len(store.book.successors(line)) for line in {r["section_c_line"] for r in seed}) == 48


def test_dbt_walks_the_seed_to_the_same_lines_as_sqlite(store, tmp_path):
    pytest.importorskip("dbt.cli.main")
    import duckdb
    import warehouse
    database = tmp_path / "concordance.duckdb"
    # The selection includes stg_tariff_lines, so that the test section_c_lines_resolve_to_live_lines runs on the
    # committed schedule too.
    warehouse.dbt("build", "--select", "+stg_section_c_concordance", "stg_tariff_lines", "--indirect-selection", "cautious",
                  data_dir=DATA.resolve(), history_dir=tmp_path / "history", database=database)
    with duckdb.connect(str(database)) as connection:
        rows = connection.execute("select section_c_line, today_line, path, changes, share, holds_more "
                                  "from main.stg_section_c_concordance order by 1, 2").fetchall()
    sqlite = [(s.section_c_line, s.line, s.path, s.changes, s.share, s.holds_more)
              for line in sorted({r[0] for r in rows}) for s in store.book.successors(line)]
    assert len(rows) == 48 and rows == sqlite


def test_the_dbt_test_fails_a_schedule_without_a_line_the_concordance_ends_on(store, seed, tmp_path):
    # A whole schedule (every 8-digit line ending a step, and one line in each other chapter, so the test judges it)
    # without 2202.99.10, today's line of 2202.90.10: the build fails. With it, the build passes.
    pytest.importorskip("dbt.cli.main")
    import json
    import warehouse
    ends = {s.printed for line in {r["section_c_line"] for r in seed} for s in store.book.successors(line)}
    chapters = ["%02d01.00.00" % c for c in range(1, 98) if c != 77]
    (tmp_path / "hts").mkdir()

    def write(codes):
        (tmp_path / "hts" / "chapters.jsonl").write_text("".join(
            json.dumps({"htsno": code, "indent": 1, "description": "", "units": [], "general": "", "special": "",
                        "other": ""}) + "\n" for code in sorted(codes)))
    write(ends | set(chapters))
    # 14 nodes: the seed, two models, and 11 tests, section_c_lines_resolve_to_live_lines among them.
    assert warehouse.build_models("+stg_section_c_concordance stg_tariff_lines", data_dir=tmp_path) == 14
    write((ends - {"2202.99.10"}) | set(chapters))
    with pytest.raises(warehouse.WarehouseError, match="section_c_lines_resolve_to_live_lines"):
        warehouse.build_models("+stg_section_c_concordance stg_tariff_lines", data_dir=tmp_path)


# -- the rules on today's lines -------------------------------------------------------------------------

DRINK = [Material("04021000", 3000, "skimmed milk powder"), Material("18050000", 500, "cocoa powder"),
         Material("17019910", 400, "sugar")]
DRINK_COSTS = Costs(10000, 3900, 0, 9000, 500)


def test_a_good_on_todays_line_takes_the_section_c_items_rule(store):
    # 2202.99.10 is no subheading of the rules (written in HS 2012), and no line of Section C: only the concordance
    # finds 2202.90.cc. Its rule excepts chapter 4: the milk powder, $3,000 = 30% of $10,000, fails and is more than
    # the $1,000 of de minimis (10% of the higher of $10,000 and $9,000). The good does not originate.
    assert store.book.origin_rules("2202.99.10") == []
    found = tariff_shift.assess(store.book, "2202.99.10", DRINK, DRINK_COSTS)
    assert found.item.printed == "2202.90.cc" and [r.rule.printed for r in found.rules] == ["2202.90.cc"]
    assert [s.path for _, s in found.paths] == ["2202.90.10 > 2202.99.10 (PP 9549, 2017-01-01, renumbered)"]
    (way,) = found.rules[0].results
    assert [c.passes for c in way.checks] == [False, True, True]
    assert way.failing_value == 3000 and way.de_minimis_limit == 1000
    assert found.verdict == "fails"
    # The rule of subheading 2202.90, "from any other chapter", which the item's displaces (Section A(c)), would
    # let the milk powder through: the same materials meet it on the old line's subheading.
    (subheading,) = store.book.origin_rules("2202.90")
    assert subheading.text == "A change to subheading 2202.90 from any other chapter."
    assert tariff_shift.assess(store.book, "2202.90", DRINK, DRINK_COSTS).verdict == "meets"


def test_a_material_on_todays_line_is_matched_as_the_item_a_rule_excepts(store):
    # 2202.90.cc also excepts tariff item 1901.90.aa, whose Section C line 1901.90.42 is 1901.90.61 since 2017.
    # A dairy preparation of 1901.90.61 worth $1,500 (15%) is excepted, and more than de minimis forgives.
    found = tariff_shift.assess(store.book, "2202.99.10", [Material("19019061", 1500, "dairy preparation"),
                                                           Material("18050000", 500, "cocoa powder")], Costs(10000, 2000))
    preparation, cocoa = found.rules[0].results[0].checks
    assert preparation.passes is False and cocoa.passes is True
    assert preparation.reason == ("the rule excepts 1901.90.aa (a Party-specific tariff item: 1901.90.61 is one of "
                                  "its US lines, Section C's 1901.90.42 as renumbered: 1901.90.42 > 1901.90.61 "
                                  "(PP 9549, 2017-01-01, split))")
    assert found.verdict == "fails"


def test_a_line_two_items_were_merged_into_takes_both_rules(store):
    # 8473.40.41 took in parts of word processing machines (8473.10.40, item 8473.10.aa: "from any other heading")
    # and of typewriters (8473.10.60, item 8473.10.bb: the same, or a regional value content of 60% / 50%). A part
    # made from $3,000 of materials of the same heading (8473.40.86) in a $10,000 good: way 1 of either fails
    # ($3,000 = 30%, over de minimis); 8473.10.bb's way 2 scores (10,000 - 3,000) / 10,000 = 70% >= 60%. So the
    # verdict depends on which machine the part is for.
    found = tariff_shift.assess(store.book, "8473.40.41", [Material("84734086", 3000, "other part")], Costs(10000, 3000))
    assert [r.rule.printed for r in found.rules] == ["8473.10.aa", "8473.10.bb"]
    assert [r.verdict for r in found.rules] == ["fails", "meets"] and found.verdict == "depends"
    assert found.partial and [i.printed for i in found.applying] == ["8473.10.aa", "8473.10.bb"]


# -- the page and the workbook --------------------------------------------------------------------------

def test_the_page_shows_the_renumbering_path_and_applies_the_items_rule(browser):
    html = browser.text("/origin?" + urlencode(origin_pages.RENUMBERED_EXAMPLE))
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&gt;", ">")
    assert "the USITC change records follow 2202.90.10, a US line of Party-specific tariff item 2202.90.cc" in text
    assert "2202.90.10 > 2202.99.10 (PP 9549, 2017-01-01, renumbered)" in text
    assert "2017_basic: 2202.90.10 Deleted January 1, 2017 PP 9549 | 2202.99.10 Added January 1, 2017 PP 9549" in text
    assert "So the rule of 2202.90.cc applies in place of any rule of subheading 2202.99" in text
    assert "Section A(c)" in text and "The good does not meet the product-specific rule of 2202.99.10" in text
    assert "skimmed milk powder (0402.10.00), $3,000: does not make the change; the rule excepts chapter 4." in text
    assert "$3,000, 30.00% of the transaction value $10,000, more than 10% ($1,000)" in text
    assert "This is an invented example." in text


def test_a_merged_line_shows_both_items_on_the_page(browser):
    args = {"agreement": "USMCA", "hts": "8473.40.41", "value": "10000", "materials": "8473.40.86, 3000, other part"}
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", browser.text("/origin?" + urlencode(args))))
    assert "So the rule of 8473.10.aa and the rule of 8473.10.bb apply in place of the rule of 8473.40" in text
    assert "the line alone cannot say which item a good of it was" in text
    assert "may or may not meet, depending on which goods of the code it is," in text


def drink_workbook(store, **extra):
    from openpyxl import load_workbook
    from formula_evaluator import Evaluator
    from tariffatlas.customs import origin_workbook
    result = origin_pages.assess(dict(origin_pages.RENUMBERED_EXAMPLE, **extra), store)
    book = load_workbook(io.BytesIO(origin_workbook.origin_workbook(store, result)))
    return result, book, Evaluator(book)


def test_the_workbooks_rule_cell_looks_the_good_up_on_the_concordance_sheet(store):
    result, book, calc = drink_workbook(store)
    assert book.sheetnames == ["Origin check", "Way 1", "Items", "Concordance", "Sources"]
    sheet, ref = next(iter(book.defined_names["Rule_applied"].destinations))
    assert book[sheet][ref.replace("$", "")].value.startswith(
        "=IF(Concordance_hits>0,INDEX(Concordance_rule,MATCH(LEFT(Good_code,8),Concordance_today,0))")
    assert calc.name("Concordance_hits") == 1 and calc.name("Section_C_line") == "22029010"
    assert calc.name("Renumbering_path") == "2202.90.10 > 2202.99.10 (PP 9549, 2017-01-01, renumbered)"
    assert calc.name("Rule_applied") == "rule of tariff item 2202.90.cc" and calc.name("Way_sheets_fit") == 1
    # The way sheet's formulas reach the page's verdict: the milk powder ($3,000) fails, over the $1,000 limit.
    assert (calc.name("Way1_Failing_value"), calc.name("De_minimis_limit")) == (3000, 1000)
    assert calc.name("Verdict") == "does not meet" and result["shift"].verdict == "fails"
    # 48 rows: every Section C line no longer in the schedule with each line of today it ends on.
    concordance = book["Concordance"]
    assert sum(1 for r in range(2, 60) if concordance["D%d" % r].value) == 48


def test_retyping_a_material_or_the_good_in_the_workbook(store):
    _, book, calc = drink_workbook(store)
    # The milk powder retyped as a dairy preparation of 1901.90.61 (Section C's 1901.90.42, 1901.90.aa): the Items
    # sheet lists today's line under the item, so the rule's exception still catches it.
    assert "19019061" in [c.value for c in book["Items"]["C"]]
    calc.set("Origin check", "B16", "19019061")
    assert calc.value("Way 1", "E6") == 1 and calc.name("Verdict") == "does not meet"
    # As 1901.90.69 (articles over 10% sugar, no line of 1901.90.aa) it makes the change: the drink then meets.
    calc.set("Origin check", "B16", "19019069")
    assert calc.value("Way 1", "E6") == 0 and calc.name("Verdict") == "meets"
    # Another line of the same item: the lookup gives the same rule, so the way sheet still fits.
    calc.set_name("Good_code", "22029922")
    assert calc.name("Rule_applied") == "rule of tariff item 2202.90.cc" and calc.name("Way_sheets_fit") == 1
    # A line of 2202.90.aa (fortified juice) takes another rule: the cell says the way sheet no longer fits.
    calc.set_name("Good_code", "22029930")
    assert calc.name("Rule_applied") == "rule of tariff item 2202.90.aa" and calc.name("Way_sheets_fit") == 0
