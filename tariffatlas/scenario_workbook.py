"""The scenario page as an Excel workbook whose impact rows are formulas over the scenario's inputs.

Scenario   the elasticities, the assumed coverage and one row per scenario row: how the duty is read (points or
           total) and its size, both inputs; a blank row of the page is written with its live heading's duty
Impact     one row per origin and product group, the pooled other origins included, with the stored imports,
           ordinary rate and covered share as values and the rest as formulas (scenario.py's docstring):
               extra points   IF(mode = "total", MAX(0, duty - ordinary rate x 100), duty)
               extra rate     d = extra points / 100 x covered share
               spending share s = M (1 + t) / SUMIF(group, M (1 + t))
               cost factor    k = (1 + t + d) / (1 + t)
               price index    P = SUMIF(group, s k^(1 - sigma))^(1 / (1 - sigma))
               change         M (k^-sigma P^(sigma - eta) - 1)
               duty collected d (M + change)
Summary    the three tiles and the change by origin, as SUM and SUMIF over the Impact sheet
Sources    where each origin's figures come from, with dates

The price index needs sigma other than 1 (the page's 2.53); the workbook says so beside the input.
"""
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation

from .customs.workbook import BOLD, INPUT_LEGEND, PLAIN, TITLE, _input, _name, _save, _text
from .scenario import OTHERS

DOLLARS = '#,##0;(#,##0);"-"'
RATE = "0.0000%"
FACTOR = "0.000000"
IMPACT_HEADER = ("Product group", "Origin", "Scenario row", "Imports before, US$", "Ordinary rate",
                 "Covered share", "Extra points", "Extra rate charged", "Spending with duty",
                 "Spending share in group", "Cost factor", "Share x factor^(1-sigma)", "Group price index",
                 "Change in imports, US$", "Imports after, US$", "Extra duty collected, US$", "Gain, US$")
FIRST = 5          # the first row of the Impact sheet's table and of the Scenario sheet's rows


def _header(sheet, row, names, widths):
    for col, (name, width) in enumerate(zip(names, widths), 1):
        _text(sheet.cell(row, col), name).font = BOLD
        sheet.column_dimensions[sheet.cell(row, col).column_letter].width = width


def scenario_workbook(result):
    """result: scenario.run, with at least one market."""
    book = Workbook()
    inputs = book.active
    inputs.title = "Scenario"
    _text(inputs["A1"], "Tariff scenario: duties by country and product group, two-level CES").font = TITLE
    _text(inputs["A2"], INPUT_LEGEND).font = PLAIN
    settings = (("Sigma", "Elasticity between origins (sigma)", result["sigma"], "0.00", "must differ from 1"),
                ("Eta", "Elasticity of the product group (eta)", result["eta"], "0.00", ""),
                ("Coverage", "Share of a group the duty reaches where none is stored by code", result["coverage"],
                 "0%", "covered shares from trade by code are values on the Impact sheet"))
    for i, (name, label, value, fmt, note) in enumerate(settings):
        r = 3 + i
        _text(inputs.cell(r, 1), label).font = PLAIN
        _input(inputs.cell(r, 2), value, fmt)
        _name(book, name, inputs, "B%d" % r)
        if note:
            _text(inputs.cell(r, 3), note).font = PLAIN
    head = 7
    _header(inputs, head, ("Row", "Country code", "Country", "Product group", "Duty is (points or total)",
                           "Duty, points or %", "As the page read it"), (8, 14, 28, 24, 24, 18, 60))
    mode_list = DataValidation(type="list", formula1='"points,total"', allow_blank=False)
    inputs.add_data_validation(mode_list)
    row_of = {}
    for i, a in enumerate(result["rows"]):
        r = head + 1 + i
        row_of[a["row"]] = r
        inputs.cell(r, 1).value = a["row"]
        _text(inputs.cell(r, 2), a["iso3"])
        _text(inputs.cell(r, 3), a["name"])
        _text(inputs.cell(r, 4), a["group"])
        _input(inputs.cell(r, 5), "total" if a["kind"] == "total" else "points")
        mode_list.add(inputs.cell(r, 5))
        _input(inputs.cell(r, 6), a["points"], "0.00")
        _text(inputs.cell(r, 7), a["words"] if a["typed"] else "blank on the page: " + a["words"])

    impact = book.create_sheet("Impact")
    _text(impact["A1"], "Impact by origin and product group").font = TITLE
    _text(impact["A2"], "Imports, ordinary rates and covered shares are the stored figures (Sources sheet); every "
                        "other column is a formula over them and the Scenario sheet.").font = PLAIN
    _header(impact, FIRST - 1, IMPACT_HEADER, (22, 26, 10, 18, 12, 12, 12, 14, 18, 14, 12, 16, 14, 18, 18, 18, 14))
    r = FIRST
    for market in result["markets"]:
        for c in market["origins"]:
            _text(impact.cell(r, 1), c["group"])
            _text(impact.cell(r, 2), c["name"])
            impact.cell(r, 3).value = c["row"]
            impact.cell(r, 4).value = c["imports"]
            impact.cell(r, 5).value = c["old_rate"]
            if c["covered_from"] == "assumed":
                impact.cell(r, 6).value = "=Coverage"
            else:
                impact.cell(r, 6).value = c["covered"]
            if c["row"] is None:
                impact.cell(r, 7).value = 0
            else:
                s = row_of[c["row"]]
                impact.cell(r, 7).value = ('=IF(Scenario!$E$%d="total",MAX(0,Scenario!$F$%d-E%d*100),Scenario!$F$%d)'
                                           % (s, s, r, s))
            impact.cell(r, 8).value = "=G%d/100*F%d" % (r, r)
            impact.cell(r, 9).value = "=D%d*(1+E%d)" % (r, r)
            impact.cell(r, 10).value = "=I%d/SUMIF($A:$A,A%d,$I:$I)" % (r, r)
            impact.cell(r, 11).value = "=(1+E%d+H%d)/(1+E%d)" % (r, r, r)
            impact.cell(r, 12).value = "=J%d*K%d^(1-Sigma)" % (r, r)
            impact.cell(r, 13).value = "=SUMIF($A:$A,A%d,$L:$L)^(1/(1-Sigma))" % r
            impact.cell(r, 14).value = "=D%d*(K%d^(-Sigma)*M%d^(Sigma-Eta)-1)" % (r, r, r)
            impact.cell(r, 15).value = "=D%d+N%d" % (r, r)
            impact.cell(r, 16).value = "=H%d*O%d" % (r, r)
            impact.cell(r, 17).value = "=MAX(0,N%d)" % r
            for col, fmt in ((4, DOLLARS), (5, RATE), (6, "0.00%"), (7, "0.00"), (8, RATE), (9, DOLLARS),
                             (10, RATE), (11, FACTOR), (12, FACTOR), (13, FACTOR), (14, DOLLARS), (15, DOLLARS),
                             (16, DOLLARS), (17, DOLLARS)):
                impact.cell(r, col).number_format = fmt
            r += 1
    last = r - 1

    summary = book.create_sheet("Summary", 0)
    _text(summary["A1"], "Impact of the scenario, before duty").font = TITLE
    _text(summary["A2"], "Formulas over the Impact sheet; change an input on the Scenario sheet and these follow."
          ).font = PLAIN
    summary.column_dimensions["A"].width = 52
    summary.column_dimensions["B"].width = 20
    tiles = (("Duty", "Extra duty collected on the goods still bought", "=SUM(Impact!P%d:P%d)" % (FIRST, last)),
             ("Lost", "US imports lost (all origins)", "=-SUM(Impact!N%d:N%d)" % (FIRST, last)),
             ("Diverted", "Trade diverted to origins whose sales rise", "=SUM(Impact!Q%d:Q%d)" % (FIRST, last)),
             ("Before", "Imports before, in the groups the rows reach", "=SUM(Impact!D%d:D%d)" % (FIRST, last)))
    for i, (name, label, formula) in enumerate(tiles):
        row = 4 + i
        _text(summary.cell(row, 1), label).font = PLAIN
        summary.cell(row, 2).value = formula
        summary.cell(row, 2).number_format = DOLLARS
        _name(book, name, summary, "B%d" % row)
    head = 4 + len(tiles) + 1
    _header(summary, head, ("Origin", "Change in imports, US$", "Extra duty collected, US$"), (52, 20, 22))
    for i, origin in enumerate(result["origins"]):
        row = head + 1 + i
        _text(summary.cell(row, 1), origin["name"])
        summary.cell(row, 2).value = "=SUMIF(Impact!$B$%d:$B$%d,A%d,Impact!$N$%d:$N$%d)" % (FIRST, last, row, FIRST,
                                                                                              last)
        summary.cell(row, 3).value = "=SUMIF(Impact!$B$%d:$B$%d,A%d,Impact!$P$%d:$P$%d)" % (FIRST, last, row, FIRST,
                                                                                              last)
        summary.cell(row, 2).number_format = summary.cell(row, 3).number_format = DOLLARS

    sources = book.create_sheet("Sources")
    _text(sources["A1"], "Sources").font = TITLE
    _header(sources, 3, ("Figures", "Source", "Period", "Retrieved", "Link"), (34, 90, 12, 24, 60))
    lines = [("US imports from the world by group, and its average rate", result["world_citation"])]
    for iso3, src in result["sources"].items():
        lines.append(("Imports and ordinary rates of %s (%s)" % (iso3, src["from"]), src["citation"]))
        if "covered" in src:
            lines.append(("Covered shares of %s" % iso3, src["covered"]))
    for i, (what, c) in enumerate(lines):
        row = 4 + i
        for col, value in enumerate((what, c["source"], c["period"], c["retrieved"], c["url"]), 1):
            _text(sources.cell(row, col), value)
    _text(sources.cell(6 + len(lines), 1), "The pooled other origins hold the world's imports in a group less the "
          "rows' origins, at the rate that keeps the world's average (Impact, column E), with no extra duty.")
    return _save(book)
