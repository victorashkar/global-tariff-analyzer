"""The punishment workbook of the optimal-tariff page, worked out by tests/formula_evaluator.py.

The straight-line case by hand (docs/HOW_IT_WORKS.md, section 6): every elasticity 1, $1 billion each way. The
optimal duty is (1 + 1) / (1 x 3) = 2/3, the prohibitive one (1 + 1) / (1 x 1) = 2. At 2/3 sellers' price falls by
1/3 and 2/3 of the trade is left, so the importer gains 1/3 x 2/3 - 1/3 x 1/3 / 2 = 1/6: T = $166,666,666.67. A
punishment of 200% is a duty of 4/3: the fall is 2/3, the trade left 1/3, the exporters lose 2/3 x 4/3 / 2 = 4/9
($444,444,444.44) and d = (1/6) / (4/9) = 3/8. At 100% the loss is 1/3 x 5/3 / 2 = 5/18 and d = 3/5; from 300% on
trade has stopped, the loss is 1/2 and d = 1/3.
"""
import io
from urllib.parse import urlencode

import pytest
from formula_evaluator import Evaluator
from openpyxl import load_workbook

from tariffatlas.terms_of_trade import INFINITE, LINEAR, Side, punished
from tariffatlas.web.terms_pages import patience_text

HAND = {"demand": 1, "supply": 1, "partner_demand": 1, "partner_pass_through": 50, "shape": "lines"}


def workbook(client, **query):
    response = client.get("/export/punishment.xlsx?" + urlencode(query))
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return response, load_workbook(io.BytesIO(response.data))


def test_the_hand_worked_case_comes_out_of_the_formulas(client):
    response, book = workbook(client, punishment=200, **HAND)
    assert 'filename="punishment_lines.xlsx"' in response.headers["Content-Disposition"]
    assert book.sheetnames == ["Inputs", "Table"]
    calc = Evaluator(book)
    assert calc.name("Punishment") == 2.0
    assert calc.name("Home_optimal") == pytest.approx(2 / 3, abs=1e-12)
    assert calc.name("Home_prohibitive") == pytest.approx(2.0, abs=1e-12)
    assert calc.name("Home_cheat_gain") == pytest.approx(1e9 / 6, abs=0.01)
    assert calc.name("Against_you") == pytest.approx(4 / 3, abs=1e-12)
    assert calc.name("Your_loss") == pytest.approx(4e9 / 9, abs=0.01)
    assert round(calc.name("Your_patience"), 4) == round(calc.name("Partner_patience"), 4) == 0.375
    assert calc.name("Credible") == "no"
    for share, patience, credible in ((1.0, 0.6, "yes"), (0.5, "none below 1", "yes"), (3.0, 1 / 3, "no"),
                                      (4.0, 1 / 3, "no")):            # above the prohibitive tariff: nothing changes
        calc.set_name("Punishment", share)
        if isinstance(patience, str):
            assert calc.name("Your_patience") == patience
        else:
            assert round(calc.name("Your_patience"), 4) == round(patience, 4)
        assert calc.name("Credible") == credible


def test_the_formulas_are_formulas_over_named_inputs(client):
    _, book = workbook(client, punishment=200, **HAND)
    inputs = book["Inputs"]
    names = set(book.defined_names)
    assert {"Home_demand", "Home_supply", "Partner_demand", "Partner_supply", "Imports", "Exports",
            "Punishment"} <= names
    formulas = [c.value for row in inputs.iter_rows() for c in row if c.data_type == "f"]
    assert any("Punishment*Partner_optimal" in f for f in formulas)
    assert all(c.data_type == "f" for c in book["Table"]["B"][1:])


def test_every_row_of_the_table_matches_the_page_to_four_decimals(client):
    """The default sides with straight lines (unequal: the slider ends at 2100%, in steps of 10)."""
    _, book = workbook(client, shape="lines")
    from tariffatlas.web.terms_pages import punishment_study, read
    study = punishment_study(read({"shape": "lines"}))
    calc = Evaluator(book)
    table = book["Table"]
    assert table.max_row - 1 == len(study["curve"]) == 211
    for r, point in enumerate(study["curve"], 2):
        assert calc.value("Table", "A%d" % r) == point.share
        assert round(calc.value("Table", "B%d" % r), 4) == round(point.against_home, 4)
        assert round(calc.value("Table", "G%d" % r), 4) == round(point.against_partner, 4)
        for col, patience in (("F", point.home_patience), ("K", point.partner_patience)):
            value = calc.value("Table", "%s%d" % (col, r))
            if patience == INFINITE:
                assert value == "none below 1"
            else:
                assert round(value, 4) == round(patience, 4)
                assert patience_text(value) == patience_text(patience)
        assert calc.value("Table", "L%d" % r) == ("yes" if point.partner_credible and point.home_credible else "no")


def test_changing_an_elasticity_works_the_table_out_again(client):
    """Make your demand elasticity 3: the formulas follow terms_of_trade.punished() with the new sides."""
    _, book = workbook(client, **HAND)
    calc = Evaluator(book)
    calc.set_name("Home_demand", 3)
    calc.set_name("Exports", 2e9)
    home, partner = Side(3.0, 1.0, 1e9, LINEAR), Side(1.0, 1.0, 2e9, LINEAR)
    for r in range(2, 8):
        point = punished(home, partner, calc.value("Table", "A%d" % r))
        for col, patience in (("F", point.home_patience), ("K", point.partner_patience)):
            value = calc.value("Table", "%s%d" % (col, r))
            assert value == "none below 1" if patience == INFINITE else round(value, 4) == round(patience, 4)


def test_constant_elasticity_gives_the_pages_figures_as_values(client):
    response, book = workbook(client, supply=4, demand=2, partner_demand=2, partner_pass_through=66.6667,
                              punishment=200)
    assert 'filename="punishment_constant.xlsx"' in response.headers["Content-Disposition"]
    assert "as values" in book["Inputs"]["A2"].value
    assert not any(c.data_type == "f" for sheet in book for row in sheet.iter_rows() for c in row)
    calc = Evaluator(book)
    assert round(calc.name("Your_patience"), 3) == 0.347                  # as the page and its browser test
    row = next(r for r in book["Table"].iter_rows(min_row=2, values_only=True) if r[0] == 2.0)
    assert row[:3] == (2.0, pytest.approx(0.5, abs=1e-5), pytest.approx(0.347, abs=5e-4))   # 2 x 25%


def test_the_page_links_its_workbook(browser):
    html = browser.text("/terms-of-trade?shape=lines")
    assert 'id="punishment-export" href="/export/punishment.xlsx?shape=lines"' in html
    assert "Export the punishment table (Excel, with live formulas)" in html
