"""The punishment table of the optimal-tariff page as an Excel workbook.

With straight lines every figure is a live formula over named inputs (both sides' demand and supply elasticities,
imports, exports and the punishment), so a reader can change one and check a row by hand:

    optimal tariff       (eta + eps) / (eps (2 eta + eps))
    prohibitive tariff   (eta + eps) / (eta eps)
    a duty t             sellers' price falls by eta t / (eta + eps), quantity 1 - eps x that fall
    national gain        fall x quantity - rise x (1 - quantity) / 2, the rise being eps t / (eta + eps)
    exporters' loss      fall x (1 + quantity) / 2
    patience             T / F: T the cheater's gain at its optimal tariff, F what the punishment costs its exporters

Constant elasticities need powers (a price raised to minus the elasticity); the workbook then holds the page's
figures as values and says so.
"""
from openpyxl import Workbook

from .customs.workbook import BOLD, INPUT_LEGEND, PLAIN, TITLE, _input, _name, _save, _text
from .terms_of_trade import HIGHEST_TARIFF, INFINITE, LINEAR

SHARE = "0%"
FACTOR = "0.0000"
TARIFF = "0.00%"
DOLLARS = '#,##0.00;(#,##0.00);"-"'
TOLERANCE = "0.000000001"          # is_credible()'s 1e-9


def _row(sheet, row, label, value, number_format=None, note="", as_input=False):
    _text(sheet.cell(row, 1), label).font = PLAIN
    cell = sheet.cell(row, 2)
    if as_input:
        _input(cell, value, number_format)
    else:
        cell.value = value
        if number_format:
            cell.number_format = number_format
    if note:
        _text(sheet.cell(row, 3), note).font = PLAIN
    return cell


def _named(book, sheet, row, name, label, value, number_format=None, note="", as_input=False):
    _row(sheet, row, label, value, number_format, note, as_input)
    _name(book, name, sheet, "B%d" % row)


def _side_formulas(demand, supply):
    optimal = "(%s+%s)/(%s*(2*%s+%s))" % (demand, supply, supply, demand, supply)
    prohibitive = "(%s+%s)/(%s*%s)" % (demand, supply, demand, supply)
    return optimal, prohibitive


def _gain_at(demand, supply, tariff):
    """National gain per dollar of imports at a duty below the prohibitive one, as one formula."""
    fall = "%s*%s/(%s+%s)" % (demand, tariff, demand, supply)
    rise = "%s*%s/(%s+%s)" % (supply, tariff, demand, supply)
    quantity = "(1-%s*%s)" % (supply, fall)
    return "(%s)*%s-(%s)*(1-%s)/2" % (fall, quantity, rise, quantity)


def _patience(gain, loss):
    return 'IF(%s<=0,0,IF(%s<=%s,"none below 1",%s/%s))' % (gain, loss, gain, gain, loss)


def punishment_workbook(study):
    """study: punishment_study() of tariffatlas/web/terms_pages.py, without a problem."""
    home, partner, linear = study["home"], study["partner"], study["home"].shape == LINEAR
    book = Workbook()
    sheet = book.active
    sheet.title = "Inputs"
    _text(sheet["A1"], "The repeated tariff game: patience for free trade against the size of the punishment").font = TITLE
    if linear:
        _text(sheet["A2"], "Straight-line demand and supply. " + INPUT_LEGEND).font = PLAIN
    else:
        _text(sheet["A2"], "Constant elasticities, whose formulas need powers: the figures below and on the Table sheet "
                           "are the page's, as values. Choose straight lines on the page for a workbook of live "
                           "formulas.").font = PLAIN
    for col, width in (("A", 46), ("B", 16), ("C", 90)):
        sheet.column_dimensions[col].width = width

    inputs = (("Home_demand", "Your import demand elasticity", home.demand, FACTOR),
              ("Home_supply", "Supply elasticity of the goods you buy", home.supply, FACTOR),
              ("Partner_demand", "The partner's import demand elasticity", partner.demand, FACTOR),
              ("Partner_supply", "Supply elasticity of the goods it buys (your exports)", partner.supply, FACTOR),
              ("Imports", "Your imports before, US dollars", home.imports, DOLLARS),
              ("Exports", "Your exports to the partner before, US dollars", partner.imports, DOLLARS),
              ("Punishment", "Punishment, share of the punisher's optimal tariff", study["at"] / 100, SHARE))
    row = 4
    for name, label, value, number_format in inputs:
        _named(book, sheet, row, name, label, value, number_format, as_input=linear)
        row += 1
    row += 1
    _text(sheet.cell(row, 1), "Worked out").font = BOLD
    row += 1
    if linear:
        home_optimal, home_prohibitive = _side_formulas("Home_demand", "Home_supply")
        partner_optimal, partner_prohibitive = _side_formulas("Partner_demand", "Partner_supply")
        worked = (
            ("Home_optimal", "Your optimal tariff", "=" + home_optimal, TARIFF, "(eta + eps) / (eps (2 eta + eps))"),
            ("Home_prohibitive", "Your prohibitive tariff", "=" + home_prohibitive, TARIFF,
             "(eta + eps) / (eta eps): imports stop"),
            ("Partner_optimal", "The partner's optimal tariff", "=" + partner_optimal, TARIFF, ""),
            ("Partner_prohibitive", "The partner's prohibitive tariff", "=" + partner_prohibitive, TARIFF, ""),
            ("Home_cheat_gain", "T for you: your gain a year at your optimal tariff",
             "=Imports*(%s)" % _gain_at("Home_demand", "Home_supply", "Home_optimal"), DOLLARS,
             "terms-of-trade gain - deadweight loss, times imports"),
            ("Partner_cheat_gain", "T for the partner: its gain a year at its optimal tariff",
             "=Exports*(%s)" % _gain_at("Partner_demand", "Partner_supply", "Partner_optimal"), DOLLARS, ""),
            ("Against_you", "The partner's punishment, as a tariff",
             "=MIN(Punishment*Partner_optimal,Partner_prohibitive,%g)" % HIGHEST_TARIFF, TARIFF,
             "no higher than the prohibitive tariff: above it there is no trade left to stop"),
            ("Your_loss", "F for you: what it costs your exporters a year", "=" + _loss("Against_you", "Partner", "Exports"),
             DOLLARS, "sellers' price fall x (1 + quantity) / 2, times exports"),
            ("Your_patience", "Smallest discount factor at which you keep free trade",
             "=" + _patience("Home_cheat_gain", "Your_loss"), FACTOR, "T / F"),
            ("Against_partner", "Your punishment, as a tariff",
             "=MIN(Punishment*Home_optimal,Home_prohibitive,%g)" % HIGHEST_TARIFF, TARIFF, ""),
            ("Partner_loss", "F for the partner: what it costs its exporters a year",
             "=" + _loss("Against_partner", "Home", "Imports"), DOLLARS, ""),
            ("Partner_patience", "Smallest discount factor at which the partner keeps free trade",
             "=" + _patience("Partner_cheat_gain", "Partner_loss"), FACTOR, "T / F"),
            ("Credible", "Both punishments credible",
             '=IF(AND(Against_you<=Partner_optimal+%s,Against_partner<=Home_optimal+%s),"yes","no")'
             % (TOLERANCE, TOLERANCE), None, "no higher than the punisher's own optimal tariff"))
    else:
        chosen = next(p for p in study["curve"] if round(p.share * 100, 4) == round(study["at"], 4))
        worked = (("Home_optimal", "Your optimal tariff", home.optimal, TARIFF, "1 / eps"),
                  ("Partner_optimal", "The partner's optimal tariff", partner.optimal, TARIFF, "1 / eps"),
                  ("Against_you", "The partner's punishment, as a tariff", chosen.against_home, TARIFF, ""),
                  ("Your_patience", "Smallest discount factor at which you keep free trade",
                   _value(chosen.home_patience), FACTOR, ""),
                  ("Against_partner", "Your punishment, as a tariff", chosen.against_partner, TARIFF, ""),
                  ("Partner_patience", "Smallest discount factor at which the partner keeps free trade",
                   _value(chosen.partner_patience), FACTOR, ""),
                  ("Credible", "Both punishments credible",
                   "yes" if chosen.partner_credible and chosen.home_credible else "no", None, ""))
    for name, label, value, number_format, note in worked:
        _named(book, sheet, row, name, label, value, number_format, note)
        row += 1
    _table(book.create_sheet("Table"), study, linear)
    return _save(book)


def _loss(tariff, punisher, scale):
    """What a punisher's duty costs the cheater's exporters a year: the punisher's elasticities, the cheater's sales."""
    demand, supply = punisher + "_demand", punisher + "_supply"
    fall = "%s*%s/(%s+%s)" % (demand, tariff, demand, supply)
    return "%s*(%s)*(1+1-%s*%s)/2" % (scale, fall, supply, fall)


def _value(patience):
    return "none below 1" if patience == INFINITE else patience


def _table(sheet, study, linear):
    if linear:
        heads = ("Punishment", "Tariff against you", "Sellers' price fall", "Quantity", "F for you, US dollars",
                 "Your d", "Tariff against the partner", "Sellers' price fall", "Quantity",
                 "F for the partner, US dollars", "Partner's d", "Credible")
    else:
        heads = ("Punishment", "Tariff against you", "Your d", "Tariff against the partner", "Partner's d", "Credible")
    for col, head in enumerate(heads, 1):
        _text(sheet.cell(1, col), head).font = BOLD
        sheet.column_dimensions[sheet.cell(1, col).column_letter].width = 16
    for r, point in enumerate(study["curve"], 2):
        sheet.cell(r, 1, point.share).number_format = TARIFF
        if not linear:
            values = (point.against_home, _value(point.home_patience), point.against_partner,
                      _value(point.partner_patience), "yes" if point.partner_credible and point.home_credible else "no")
            for col, value in enumerate(values, 2):
                sheet.cell(r, col, value).number_format = (TARIFF, FACTOR, TARIFF, FACTOR, "General")[col - 2]
            continue
        cells = (
            ("=MIN(A{r}*Partner_optimal,Partner_prohibitive,%g)" % HIGHEST_TARIFF, TARIFF),
            ("=Partner_demand*B{r}/(Partner_demand+Partner_supply)", FACTOR),
            ("=1-Partner_supply*C{r}", FACTOR),
            ("=Exports*C{r}*(1+D{r})/2", DOLLARS),
            ("=" + _patience("Home_cheat_gain", "E{r}"), FACTOR),
            ("=MIN(A{r}*Home_optimal,Home_prohibitive,%g)" % HIGHEST_TARIFF, TARIFF),
            ("=Home_demand*G{r}/(Home_demand+Home_supply)", FACTOR),
            ("=1-Home_supply*H{r}", FACTOR),
            ("=Imports*H{r}*(1+I{r})/2", DOLLARS),
            ("=" + _patience("Partner_cheat_gain", "J{r}"), FACTOR),
            ('=IF(AND(B{r}<=Partner_optimal+%s,G{r}<=Home_optimal+%s),"yes","no")' % (TOLERANCE, TOLERANCE),
             "General"))
        for col, (formula, number_format) in enumerate(cells, 2):
            cell = sheet.cell(r, col, formula.replace("{r}", str(r)))
            cell.number_format = number_format
    sheet.freeze_panes = "B2"
