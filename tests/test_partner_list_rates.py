"""A partner's own heading on a product list, worked by hand for Japan's car parts on the country and diversion pages.

Japan's car parts are on the list of US note 33(g), whose heading 9903.94.05 charges 25 points on top of the column 1
rate. Note 33(g) also names 9903.94.43, which charges parts of Japan "15%" in all where column 1 is under 15
percent, so the mart scenario_list_coverage gives Japan that rate on the list (stg_partner_list_rates).

Transportation, from the stored files:

    Japan's US imports (WITS, USA from JPN)           $52,521,628,400   old rate 2.40%
    share on the list (scenario_list_coverage)          0.085207915
    listed slice                 52,521,628,400 x 0.085207915 = $4,475,258,448.37
    Japan's points on the list   max(0, 15 - 2.40)            = 12.60   (25 under the list heading alone)

The country page (impact.slice_effect, pass-through 0.95, elasticity 2.53):

    price    1 + 0.95 x 0.126 / 1.024                 = 1.11689453
    quantity 1.11689453 ^ -2.53                        = 0.75601293
    sales    4,475,258,448.37 x 0.75601293 x 1.11689453 x 1.024 / 1.15 = $3,364,818,365.31
    lost     $1,110,440,083.06; list duty 0.126 x 3,364,818,365.31 = $423,967,114.03
    at 25 points the slice would have lost $1,860,990,589.69

The diversion page (two-level CES, sigma 2.53, eta 1.53) runs the listed slice as a market of its own:

    other origins' imports    417,928,601,060 (world) - 52,521,628,400 = $365,406,972,660
    their share on the list   every other partner's dollars on it over their imports = 0.174441472
    their slice               365,406,972,660 x 0.174441472                   = $63,742,130,286.75
    their old rate            (0.82% x 417,928,601,060 - 2.40% x 52,521,628,400) / 365,406,972,660 = 0.5929%
    their points on the list  each partner's own (Korea and Germany 15 - 0.59 = 14.41, Mexico and Canada 25),
                              weighted by its dollars on the list                              = 22.78
    cost factors              Japan (1.024 + 0.126) / 1.024 = 1.12304688; others (1.005929 + 0.227812) / 1.005929
                              = 1.22646904
    Japan's share of spending 4,475,258,448.37 x 1.024 / (that + 63,742,130,286.75 x 1.005929) = 0.06670281
    price index               (0.0667 x 1.12305 ^ -1.53 + 0.9333 x 1.22647 ^ -1.53) ^ (1 / -1.53) = 1.21881479
    Japan's change            4,475,258,448.37 x (1.12305 ^ -2.53 x 1.21881 ^ 1.00 - 1) = -$408,492,396.65

At 25 points, the rate of the list heading, Japan's listed slice would have lost $1,313,962,466.16: the agreed rate
leaves Japan's car parts about 10 points cheaper than its rivals', and the model moves buyers by that difference.
"""
import csv

import pytest

from tariffatlas import analysis, diversion, impact, trade_shift
from tariffatlas.paths import DATA

CENTS = 0.005


def test_the_country_page_charges_japans_car_parts_their_own_15_percent_in_all(store, browser):
    result = analysis.analyse(store, "JPN", list_heading="9903.94.05", draws=100)
    part = result["list_part"]
    assert (part["rate_heading"], part["rate_kind"], part["points"]) == ("9903.94.43", "total", 15.0)
    assert (part["list_points"], part["list_rate_kind"]) == (25.0, "additive")
    assert part["rate_text"].startswith("Parts of passenger vehicles and light trucks that are products of Japan")
    group = next(g for g in result["imports"]["groups"] if g["group"] == "Transportation")
    assert (group["imports"], group["old_rate"], group["list_share"]) == (52521628400.0, 0.024, 0.085207915)
    assert group["list_points"] == pytest.approx(15 - 2.40) and group["list_stacks"] is False
    listed = 52521628400 * 0.085207915
    assert listed == pytest.approx(4475258448.37, abs=CENTS)
    price = 1 + 0.95 * 0.126 / 1.024
    quantity = price ** -2.53
    sales = listed * quantity * price * 1.024 / 1.15
    assert (round(price, 8), round(quantity, 8), round(sales, 2)) == (1.11689453, 0.75601293, 3364818365.31)
    assert group["list_duty"] == pytest.approx(0.126 * sales, abs=CENTS) == pytest.approx(423967114.03, abs=CENTS)
    on_list = impact.slice_effect(listed, 0.024, 0.126, 2.53, 0.95)
    assert on_list["lost_sales"] == pytest.approx(1110440083.06, abs=CENTS)
    assert impact.slice_effect(listed, 0.024, 0.25, 2.53, 0.95)["lost_sales"] == pytest.approx(1860990589.69,
                                                                                               abs=CENTS)
    page = browser.text("/country/JPN?list=9903.94.05")
    part_html = page[page.index('id="list-part"'):]
    assert "15% in all, the column 1 rate included, the rate heading 9903.94.43 prints for Japan" in part_html
    assert "in place of heading 9903.94.05's 25 points" in part_html
    assert "max(0, 15 - the group's old rate)" in part_html


def others(store):
    """Every partner but Japan on the car parts list in Transportation, read from the committed CSV file with no app
    code: (dollars on the list, imports, dollars x points above an old rate of 0.5929%)."""
    with (DATA / "history" / "scenario_list_coverage.csv").open(newline="", encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if r["as_of"] == "2026-12-12" and r["heading"] == "9903.94.05"
                and r["product_group"] == "Transportation" and r["partner"] != "JPN"]
    rate = (0.82 * 417928601060 - 2.40 * 52521628400) / 365406972660
    covered = sum(float(r["covered_usd"]) for r in rows)
    imports = sum(float(r["imports_usd"]) for r in rows)
    duty = sum(float(r["covered_usd"]) * (max(0.0, float(r["points"]) - rate) if r["rate_kind"] == "total"
                                          else float(r["points"])) for r in rows)
    return {r["partner"]: r for r in rows}, covered, imports, duty, rate


def test_the_other_origins_on_the_list_each_pay_their_own_rate(store):
    rows, covered, imports, duty, rate = others(store)
    assert round(rate, 4) == 0.5929
    assert (rows["KOR"]["rate_heading"], rows["DEU"]["rate_heading"], rows["TWN"]["rate_heading"]) == \
        ("9903.94.63", "9903.94.53", "9903.94.67")
    assert (rows["MEX"]["rate_heading"], rows["CAN"]["rate_heading"]) == ("9903.94.05", "9903.94.05")
    found = trade_shift.others_on_lists(store, "JPN", store.list_part("JPN", "9903.94.05"), None, "Transportation",
                                        rate / 100)
    assert found == [(pytest.approx(covered / imports, abs=1e-12), pytest.approx(duty / covered, abs=1e-9))]
    assert (round(covered / imports, 9), round(duty / covered, 2)) == (0.174441472, 22.78)


def test_the_diversion_page_moves_buyers_by_the_difference_between_japans_rate_and_its_rivals(store, browser):
    result = trade_shift.run(store, "JPN", list_heading="9903.94.05")
    group = next(g for g in result["groups"] if g["group"] == "Transportation")
    listed, off = group["slices"]
    assert (listed["name"], off["name"]) == ("on the list", "off the lists")
    t, r = 4475258448.368786, 365406972660 * 0.17444147226510695
    assert listed["imports"] == pytest.approx(t, abs=CENTS) and listed["rest"] == pytest.approx(r, abs=CENTS)
    assert round(r, 2) == 63742130286.75
    rate = (0.0082 * 417928601060 - 0.024 * 52521628400) / 365406972660
    assert (listed["extra"], round(listed["rest_extra"], 6)) == (pytest.approx(0.126), 0.227812)
    k, kr = 1.15 / 1.024, (1 + rate + listed["rest_extra"]) / (1 + rate)
    share = t * 1.024 / (t * 1.024 + r * (1 + rate))
    index = (share * k ** -1.53 + (1 - share) * kr ** -1.53) ** (1 / -1.53)
    assert (round(k, 8), round(kr, 8), round(share, 8), round(index, 8)) == \
        (1.12304688, 1.22646904, 0.06670281, 1.21881479)
    change = t * (k ** -2.53 * index ** (2.53 - 1.53) - 1)
    assert round(change, 2) == -408492396.65
    assert listed["ces"]["target"] == pytest.approx(change, abs=CENTS)
    # Under the list heading's 25 points, as before the partner's own headings, the slice lost three times as much.
    k25 = 1.274 / 1.024
    index25 = (share * k25 ** -1.53 + (1 - share) * kr ** -1.53) ** (1 / -1.53)
    assert round(t * (k25 ** -2.53 * index25 - 1), 2) == -1313962466.16
    # The rest of the group is a market of goods on no list, at Japan's country-wide 12.5% in all.
    assert off["imports"] == pytest.approx(52521628400 - t, abs=CENTS) and off["rest_extra"] == 0.0
    assert group["ces"]["target"] == pytest.approx(listed["ces"]["target"] + off["ces"]["target"])
    page = browser.text("/diversion/JPN?list=9903.94.05")
    part = page[page.index('id="list-part"'):]
    assert "9903.94.43" in part and "15% in all" in part and "-$408.5 million" in part


def test_every_origin_charges_each_its_own_rate_on_the_list(store, browser):
    """The car parts list on the every-origin page: Japan, Korea, Germany and Taiwan pay 15% in all, Mexico, Canada
    and China 25 on top, and the listed goods of the first lose a smaller share than those of the second."""
    result = trade_shift.every_origin(store, list_heading="9903.94.05")
    rows = {r["iso3"]: r for r in result["rows"]}
    assert {iso: rows[iso]["list_rate"]["rate_heading"] for iso in ("JPN", "KOR", "DEU", "TWN", "MEX", "CAN")} == {
        "JPN": "9903.94.43", "KOR": "9903.94.63", "DEU": "9903.94.53", "TWN": "9903.94.67", "MEX": "9903.94.05",
        "CAN": "9903.94.05"}
    loss = {iso: rows[iso]["listed_change"] / rows[iso]["listed_before"] for iso in ("JPN", "KOR", "DEU", "MEX", "CAN")}
    assert max(loss[i] for i in ("JPN", "KOR", "DEU")) > -0.15 > -0.30 > max(loss["MEX"], loss["CAN"])
    # Each origin's listed goods are its imports in a group times its share on the list, over the groups its
    # country-wide heading reaches: Japan's Metals (locks, springs and other car parts of chapters 72 to 83) stay out
    # under the section 232 exception, as they do without a list.
    japan = store.list_part("JPN", "9903.94.05")["groups"]
    heading, kind, points, _ = analysis.starting_duty(store, "JPN", None)
    found, skipped, _ = analysis.inbound_groups(store, "JPN", kind, points, analysis.excepted_groups(heading))
    assert [name for name, _ in skipped] == ["Metals"]
    want = sum(g["imports"] * japan[g["group"]]["covered_share"] for g in found)
    assert rows["JPN"]["listed_before"] == pytest.approx(want, rel=1e-12)
    # Without a list the page is as before: the same origins, the same total.
    plain = trade_shift.every_origin(store)
    assert plain["list"] is None and all(r["listed_before"] == 0 for r in plain["rows"])
    page = browser.text("/diversion/every-origin?list=9903.94.05")
    part = page[page.index('id="list-part"'):]
    assert "9903.94.43" in part and "15% in all" in part and "Goods on the list, largest first" in part
    assert 'role="alert"' in browser.text("/diversion/every-origin?list=9903.88.01")


def test_the_diversion_page_takes_two_lists_and_a_stated_condition_as_the_country_page_does(store, browser):
    result = trade_shift.run(store, "MLT", list_heading="9903.74.08", second_list="9903.94.05")
    assert result["list_pair"]["on_both"] == "one of the two"
    group = next(g for g in result["groups"] if g["group"] == "Transportation")
    assert [s["name"] for s in group["slices"]] == ["second only", "on both", "off the lists"]
    both = next(s for s in group["slices"] if s["name"] == "on both")
    assert both["extra"] == pytest.approx(0.25)              # the larger of 25 and Malta's 15 - 2.5 in all
    with pytest.raises(ValueError, match="states"):
        trade_shift.run(store, "MEX", list_heading="9903.74.09")
    assert trade_shift.run(store, "MEX", list_heading="9903.74.09", stated=True)["list_part"]["stated"]
    page = browser.text("/diversion/MEX?list=9903.74.09")
    assert 'role="alert"' in page and 'name="stated"' in page
    rows = browser.rows("/export/diversion/JPN.csv?list=9903.94.05")
    transport = next(r for r in rows if r["product_group"] == "Transportation" and r["method"] == "ces")
    assert (transport["list_headings"], transport["share_on_the_lists"]) == ("9903.94.05", "0.085208")
    rows = browser.rows("/export/diversion/every-origin.csv?list=9903.94.05")
    japan = next(r for r in rows if r["iso3"] == "JPN")
    assert (japan["list_heading"], japan["list_rate_heading"]) == ("9903.94.05", "9903.94.43")


def test_a_list_that_reaches_only_the_country_gives_the_others_its_mix_and_no_list_duty(store):
    """List 4A of section 301 names China only: no other partner is in the mart for it, so the other origins hold
    China's own share of each group on the list and pay no list duty there."""
    part = store.list_part("CHN", "9903.88.15")
    assert trade_shift.others_on_lists(store, "CHN", part, None, "Mach and Elec", 0.01) is None
    result = trade_shift.run(store, "CHN", list_heading="9903.88.15")
    group = next(g for g in result["groups"] if g["group"] == "Mach and Elec")
    listed = group["slices"][0]
    share = part["groups"]["Mach and Elec"]["covered_share"]
    assert listed["rest"] / (listed["rest"] + group["slices"][1]["rest"]) == pytest.approx(share)
    assert listed["rest_extra"] == 0.0
