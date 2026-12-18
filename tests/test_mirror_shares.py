"""The listed share of a code read on both sides (issue 162): the partner side from the EU member's imports from the US by
CN line (Eurostat), the US side from US exports to it by Schedule B line (Census) through the seed
schedule_b_cn_lines. Worked by hand from the stored files, then held to the mart partner_measures_on_us and the
country page.

Germany's 9001.10, optical fibres, fibre bundles and cables, under G/L/1237/Suppl.2 (25%):

    partner side  CN 9001 10 10 image conductor cables   EUR    297,170   printed
                  CN 9001 10 90 other                     EUR 24,095,484   not printed
                  297,170 / 24,392,654 = 1.22% of the code                 -> $330,120.80 of Comtrade's $27,097,360
    US side       Schedule B 9001.10.00, the whole code   $27,091,385      spans both CN lines
                  a Schedule B number cannot show which CN line a good falls in, so the line counts whole: 100%
                                                                           -> $27,097,360
    gap           98.78 points of the code

Germany's 7307.22, threaded stainless steel fittings, under G/L/1237/Suppl.1 (25%), where both sides split the code
the same way (sleeves, and elbows and bends) and disagree:

    partner side  CN 7307 22 10 sleeves                   EUR  1,959,622   printed
                  CN 7307 22 90 elbows and bends          EUR  9,437,724   not printed
                  1,959,622 / 11,397,346 = 17.19% of the code
    US side       Schedule B 7307.22.10 sleeves           $15,434,509      listed (CN 7307 22 10 only)
                  Schedule B 7307.22.50 elbows and bends   $3,657,267      not listed (CN 7307 22 90 only)
                  15,434,509 / 19,091,776 = 80.84% of the code
    gap           63.65 points of the code

The same goods, recorded once by the US as exports and once by Germany as imports, fall mostly under sleeves on one
side and mostly under elbows on the other. Neither figure is the true one; the page shows both.
"""
import csv

import pytest

from tariffatlas import measures
from tariffatlas.paths import DATA

SUPPL1, SUPPL2 = "G/L/1237/Suppl.1", "G/L/1237/Suppl.2"


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def files():
    return {"cn": read(DATA / "eurostat" / "imports_from_us_cn8.csv"), "sb": read(DATA / "census" / "exports_sb8.csv"),
            "comtrade": read(DATA / "wto" / "us_exports_hs6.csv"), "notices": read(DATA / "wto" / "notice_lines.csv"),
            "seed": read(DATA.parent / "warehouse" / "seeds" / "schedule_b_cn_lines.csv")}


@pytest.fixture(scope="module")
def mart():
    rows = read(DATA / "history" / "partner_measures_on_us.csv")
    newest = max(r["as_of"] for r in rows)
    return [r for r in rows if r["as_of"] == newest]


def row(mart, partner, symbol, group):
    (found,) = [r for r in mart if (r["partner"], r["symbol"], r["product_group"]) == (partner, symbol, group)]
    return found


def code_lines(files, side, partner, hs6):
    key, value = ("cn8", "value_eur") if side == "cn" else ("sb8", "value_usd")
    return {r[key]: int(r[value]) for r in files[side] if r["partner"] == partner and r["hs6"] == hs6}


def comtrade(files, partner, hs6):
    (value,) = [float(r["value_usd"]) for r in files["comtrade"] if (r["partner"], r["hs6"]) == (partner, hs6)]
    return value


def printed(files, symbol, hs6):
    return {r["code"] for r in files["notices"] if r["symbol"] == symbol and r["hs6"] == hs6}


def falls_in(files, sb8):
    return {r["cn8"] for r in files["seed"] if r["sb8"] == sb8}


def test_germanys_optical_fibres_on_both_sides_by_hand(files):
    cn = code_lines(files, "cn", "DEU", "900110")
    sb = code_lines(files, "sb", "DEU", "900110")
    assert cn == {"90011010": 297170, "90011090": 24095484} and sb == {"90011000": 27091385}
    assert printed(files, SUPPL2, "900110") == {"90011010"}
    dollars = comtrade(files, "DEU", "900110")
    assert dollars == 27097360

    partner_side = cn["90011010"] / sum(cn.values())
    assert round(partner_side * 100, 2) == 1.22
    assert round(dollars * partner_side, 2) == 330120.80

    # The one Schedule B line can fall in the printed line and the unprinted one: it cannot be split, so it counts
    # whole, as the 6-digit match counts the code.
    assert falls_in(files, "90011000") == {"90011010", "90011090"}
    us_side = 1.0
    assert dollars * us_side == 27097360
    assert round((us_side - partner_side) * 100, 2) == 98.78


def test_germanys_stainless_fittings_split_the_same_way_and_disagree_by_hand(files):
    cn = code_lines(files, "cn", "DEU", "730722")
    sb = code_lines(files, "sb", "DEU", "730722")
    assert cn == {"73072210": 1959622, "73072290": 9437724}
    assert sb == {"73072210": 15434509, "73072250": 3657267}
    assert printed(files, SUPPL1, "730722") == {"73072210"}
    assert falls_in(files, "73072210") == {"73072210"} and falls_in(files, "73072250") == {"73072290"}
    partner_side = cn["73072210"] / sum(cn.values())
    us_side = sb["73072210"] / sum(sb.values())
    assert round(partner_side * 100, 2) == 17.19 and round(us_side * 100, 2) == 80.84
    assert round((us_side - partner_side) * 100, 2) == 63.65
    # Census's two lines add up to Comtrade's dollars for the code to the dollar.
    assert sum(sb.values()) == comtrade(files, "DEU", "730722") == 19091776


def test_the_mart_carries_both_sides_of_germanys_miscellaneous_under_suppl2(mart):
    """9001.10 is the only code of the group where the sides differ: the US side keeps its $27,097,360 whole and marks
    it undecided, so the group's US side is the 6-digit figure, 6.88%, and the partner side 6.55%."""
    r = row(mart, "DEU", SUPPL2, "Miscellaneous")
    assert (r["basis"], r["basis_us"]) == ("CN lines, partner side", "Schedule B lines, US side")
    assert float(r["listed_usd"]) == pytest.approx(523812019.80, abs=0.01)
    assert float(r["listed_usd_us"]) == float(r["listed_usd_upper"]) == 550579259
    assert float(r["undecided_usd_us"]) == 27097360
    assert round(float(r["covered_share"]), 2) == 6.55 and round(float(r["covered_share_us"]), 2) == 6.88
    assert float(r["share_gap"]) == pytest.approx((550579259 - 523812019.80) / 7998337276 * 100, abs=1e-6)
    assert int(r["codes_on_sb_lines"]) == int(r["codes_listed"]) == 28


def test_the_mart_carries_germanys_fittings_gap_in_metals_under_suppl1(mart, files):
    """In Germany's Metals under Suppl.1 the fittings move the two sides apart by their dollars times the gap in
    shares: $19,091,776 x (80.84% - 17.19%), with 7307.22 the one code the US side splits differently."""
    r = row(mart, "DEU", SUPPL1, "Metals")
    fittings = 19091776 * (15434509 / 19091776 - 1959622 / 11397346)
    assert float(r["listed_usd"]) == pytest.approx(215572912.03, abs=0.01)
    assert float(r["listed_usd_us"]) == 228938163
    assert round(float(r["covered_share"]), 2) == 9.93 and round(float(r["covered_share_us"]), 2) == 10.54
    # The fittings are $12,151,932.14 of the $13,365,250.97 between the two sides; the rest is in other codes, among
    # them Schedule B lines that span listed and unlisted CN lines ($2,003,488 of them, counted whole on the US side).
    assert float(r["listed_usd_us"]) - float(r["listed_usd"]) == pytest.approx(13365250.97, abs=0.01)
    assert fittings == pytest.approx(12151932.14, abs=0.01)
    assert float(r["undecided_usd_us"]) == 2003488


def test_every_row_has_both_sides_and_neither_is_above_the_six_digit_match(mart):
    for r in mart:
        assert r["basis_us"] == "Schedule B lines, US side"
        assert float(r["listed_usd_us"]) <= float(r["listed_usd_upper"]) + 0.01
        assert float(r["undecided_usd_us"]) <= float(r["listed_usd_us"]) + 0.01
        assert float(r["share_gap"]) == pytest.approx(float(r["covered_share_us"]) - float(r["covered_share"]),
                                                      abs=1e-5)


def test_the_country_page_shows_both_sides_with_the_gap(client, store):
    page = client.get("/country/DEU").get_data(as_text=True)
    assert "G/L/1237/Suppl.2: share listed, US side (gap in points)" in page
    view = measures.view(store, "DEU")
    misc = next(g for g in view["rows"] if g["group"] == "Miscellaneous")
    suppl2 = next(c for c in misc["notices"] if c and c["symbol"] == SUPPL2)
    assert round(suppl2["covered_share_us"], 2) == 6.88 and round(suppl2["share_gap"], 2) == 0.33
    assert "6.88% <span class=\"small\">(+0.33)</span>" in page
    assert "Two sides of the same trade" in page and "Census's December export file</a> (read 2026-12-17)" in page
    assert view["basis"] == measures.LINES and view["basis_us"] == measures.US_LINES
