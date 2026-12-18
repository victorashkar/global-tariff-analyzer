"""The dbt seed schedule_b_cn_lines (tariffatlas/schedule_b.py): which CN lines each Schedule B line's goods can fall in,
for the codes some EU notice lists only in part. Checked against the stored CN lines, notice lines and Schedule B lines,
with a few matches read by hand."""
import csv
from collections import defaultdict

import pytest

from tariffatlas import schedule_b
from tariffatlas.paths import DATA, ROOT

SEED = ROOT / "warehouse" / "seeds" / "schedule_b_cn_lines.csv"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def seed():
    return read(SEED)


@pytest.fixture(scope="module")
def stored():
    eurostat = read(DATA / "eurostat" / "imports_from_us_cn8.csv")
    notices = read(DATA / "wto" / "notice_lines.csv")
    return eurostat, notices, schedule_b.cn_lines(eurostat, notices)


def sets(seed):
    out = defaultdict(set)
    for r in seed:
        out[r["sb8"]].add(r["cn8"])
    return out


def test_the_seed_holds_exactly_the_codes_some_notice_lists_in_part(seed, stored):
    _, notices, lines = stored
    partial = schedule_b.partial(notices, lines)
    assert sorted({r["hs6"] for r in seed}) == partial
    assert len(partial) == 89 and len(seed) == 557
    assert list(seed[0]) == schedule_b.FIELDS


def test_every_cn_line_named_is_a_cn_line_of_the_code_and_every_rule_follows_from_the_sets(seed, stored):
    _, _, lines = stored
    by_line = sets(seed)
    rules = {r["sb8"]: r["rule"] for r in seed}
    splits = defaultdict(set)
    for r in seed:
        splits[r["hs6"]].add(r["sb8"])
        assert r["cn8"] in lines[r["hs6"]] and r["sb8"][:6] == r["cn8"][:6] == r["hs6"]
        assert r["reason"] and r["sb_description"]
    for sb8, cns in by_line.items():
        expected = schedule_b.rule_of(sb8, sorted(cns), len(splits[sb8[:6]]) > 1)
        assert rules[sb8] == expected, sb8
    # A code Schedule B does not split: its one line falls in every CN line of the code.
    for sb8, rule in rules.items():
        if rule == "Schedule B does not split the code":
            assert by_line[sb8] == lines[sb8[:6]]


def test_every_hand_match_is_used_and_every_split_line_is_matched_by_hand(seed):
    split = {r["sb8"] for r in seed if r["rule"] != "Schedule B does not split the code"}
    assert split == set(schedule_b.HAND)
    by_line = sets(seed)
    for sb8, (cns, _) in schedule_b.HAND.items():
        assert by_line[sb8] == set(cns), sb8


def test_equal_digits_are_not_taken_for_equal_goods(seed):
    """Schedule B 0713.33.30, navy beans other than seed, has no CN line of its digits and is CN 0713 33 90; Schedule B
    3824.99.75 (naphthenic acids) is CN 3824 99 30, while CN 3824 99 75 is undoped lithium niobate wafers; Schedule B
    7307.22.10 and the CN's 7307 22 10 are both stainless sleeves."""
    rows = {(r["sb8"], r["cn8"]): r for r in seed}
    assert rows[("07133330", "07133390")]["rule"] == "same goods, other digits"
    assert rows[("38249975", "38249930")]["rule"] == "same goods, other digits"
    assert ("38249975", "38249975") not in rows
    assert rows[("73072210", "73072210")]["rule"] == "national digits agree"
    assert rows[("73072210", "73072210")]["cn_description"] == "Sleeves, of stainless steel, threaded (excl. cast products)"
    assert rows[("73072250", "73072290")]["sb_description"] == "STAINLESS STEEL PIPE ELBOWS AND BENDS"


def test_germanys_optical_fibres_cannot_be_split_by_schedule_b(seed):
    """Schedule B has one line for 9001.10, 9001.10.00; the CN two, image conductor cables (9001 10 10, listed by
    G/L/1237/Suppl.2) and other fibres and cables (9001 10 90, not listed by it)."""
    rows = [r for r in seed if r["hs6"] == "900110"]
    assert {(r["sb8"], r["cn8"], r["rule"]) for r in rows} == {
        ("90011000", "90011010", "Schedule B does not split the code"),
        ("90011000", "90011090", "Schedule B does not split the code")}
    assert "the CN 2" in rows[0]["reason"]


def test_place_of_production_lines_are_left_out_and_the_reexports_are_stated(seed):
    """US whisky other than bourbon cannot be Scotch, so Schedule B 2208.30.90 falls only in the CN's other whisky;
    the reason gives the line's re-exports, which could be. $409,057,385 is the line's total to the 27 in the stored
    file."""
    by_line = sets(seed)
    assert by_line["22083090"] == {"22083082", "22083088"}
    reason = next(r["reason"] for r in seed if r["sb8"] == "22083090")
    assert "$50,979,550 of the line's $409,057,385" in reason
    total = sum(int(r["value_usd"]) for r in read(DATA / "census" / "exports_sb8.csv") if r["sb8"] == "22083090")
    assert total == 409057385
    assert by_line["22042140"] == {"220421" + e for e in ("93", "94", "95", "96", "97", "98")}
    assert "22089045" not in by_line["22089090"]


def test_every_schedule_b_line_exported_under_a_seeded_code_is_in_the_seed(seed):
    """What the dbt test schedule_b_cn_lines_cover_the_exported_lines checks, on the stored files."""
    seeded = {r["hs6"] for r in seed}
    missing = {r["sb8"] for r in read(DATA / "census" / "exports_sb8.csv")
               if r["hs6"] in seeded and r["sb8"] not in sets(seed)}
    assert missing == set()


def test_rows_refuses_a_split_line_not_matched_by_hand(stored):
    eurostat, notices, _ = stored
    concordance = {"9001101000": "FIBRES OF ONE KIND", "9001109000": "FIBRES OF ANOTHER"}
    with pytest.raises(ValueError, match="90011010 splits 900110 and is not matched by hand"):
        schedule_b.rows(concordance, eurostat, notices, {})
    # Two 10-digit numbers under one 8-digit line do not split the code: the line falls in both CN lines.
    rows = schedule_b.rows({"9001100010": "OPTICAL FIBERS", "9001100020": "CABLES"}, eurostat, notices, {"90011010": "Image (2017-2500);x"})
    fibres = [r for r in rows if r["hs6"] == "900110"]
    assert [r["cn8"] for r in fibres] == ["90011010", "90011090"] and fibres[0]["cn_description"] == "Image"


def test_the_cn_label_drops_the_labels_of_earlier_years():
    assert schedule_b.label("Aerial filters and separators(2017-2500);Aerial filters and separators(2007-2016)") == \
        "Aerial filters and separators"
    assert schedule_b.label("Copper ores and concentrates") == "Copper ores and concentrates"
