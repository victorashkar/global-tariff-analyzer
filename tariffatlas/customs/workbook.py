"""The shipment worksheet and a batch of shipments as Excel workbooks whose lines are formulas.

A CSV of the worksheet keeps the numbers and loses how each was reached. Here every line is an
Excel formula over a block of input cells (filled and in blue type, each with a defined name such
as Customs_value or MPF_cap), so a broker who changes the price, a rate or a fee limit sees every
line and the total move:

    customs value       the price (or first sale), less the freight and insurance a CFR or CIF price
                        holds, plus the additions; rounded to whole dollars as INT(x + 0.5)
    ordinary duty       ROUND(ad valorem rate x value + specific rate x quantity, 2)
    chapter 99          ROUND(value x points / 100, 2) for an additive heading; a total heading tops
                        the ordinary duty up: ROUND(MAX(0, points / 100 x value - ordinary duty), 2); a cap
                        that counts the column 1 rate (9903.08.24) is a MIN over named inputs, the duty without
                        the cap against what the cap leaves above the ordinary duty:
                        ROUND(MAX(0, MIN(uncapped / 100 x value, cap / 100 x value - ordinary duty)), 2)
    UK car quota        room left = MAX(0, MIN(quarter limit + carried in - used this quarter, yearly limit - used
                        this year)); within = MIN(vehicles, room left); 9903.94.31's line is value x 7.5 / 100 x
                        within / vehicles and 9903.94.01's value x 25 / 100 x beyond / vehicles; in a batch the
                        Quota sheet adds the file's earlier cars within, row by row in order of entry date
    deposit rate        the rate typed in, else the chosen company's, looked up on the Deposit rates sheet:
                        INDEX(rates, MATCH(case & "|" & company, keys, 0)); the company cell is a dropdown
                        of the case's producers and exporters and "All others"
    deposits            ROUND(value x deposit rate, 2), antidumping and countervailing
    processing fee      ROUND(MIN(MAX(value x 0.3464%, floor), cap), 2) on a formal entry, a flat fee
                        on an informal one, nothing when waived; the manual surcharge after the cap
    harbor fee          ROUND(value x 0.125%, 2) on ocean cargo
    APHIS arrival fee   the per-arrival fee, or for a prepaid conveyance what is left of the year's fee
    CBP arrival fee     ROUND(MIN(fee, MAX(yearly limit - (arrival number - 1) x fee, 0)), 2) for a vessel,
                        a barge or bulk carrier (its own lower fee and limit), a private vessel or aircraft
                        (whose limit is its one yearly fee), or a truck or railroad car prepaid for the year;
                        the fee alone otherwise. Each fee amount is a named input of the Fees sheet, with
                        who pays it and its rule
    exemptions          a 1/0 flag per arrival for APHIS's fee and for CBP's sets the line to 0; the rule
                        that waives it is quoted beside the flag and listed on the Fees sheet
    drawback            ROUND(paid x share exported x 99%, 2) on each line the rule allows; a chapter 99 line whose
                        proclamation sets conditions multiplies its 1/0 allowance by a named 1/0 input per
                        condition (Drawback_2026_16979_8c and the like), quoted on the Sources sheet

What the formulas cannot decide stays an input the app filled in: which chapter 99 headings apply
and whether each is counted (an exception, a goods list or the largest-heading rule can take one
off), for drawback whether each line's rule allows a refund, and whether each condition a proclamation
sets is met. The workbook says so beside them.
"""
import io

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName

from . import deposits, drawback, fees, rates, valuation
from .entry import DEPOSIT_RULE, rate_source

MIMETYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FONT = "Arial"
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
INPUT_FONT = Font(name=FONT, color="0000FF")
PLAIN = Font(name=FONT)
BOLD = Font(name=FONT, bold=True)
TITLE = Font(name=FONT, bold=True, size=13)
MONEY = '#,##0.00;(#,##0.00);"-"'
WHOLE = '#,##0'
PERCENT = '0.00##%'
VALUATION_RULE = "https://www.ecfr.gov/current/title-19/section-152.103"
INPUT_LEGEND = ("Cells filled light yellow with blue type are inputs: change one and every line below it is "
                "worked out again. All other figures are formulas.")


def _text(cell, value):
    """Text typed by a user is stored as text, so that '=...' in a reference is never run as a formula."""
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"
    return cell


def _name(book, name, sheet, ref):
    book.defined_names[name] = DefinedName(name, attr_text="'%s'!%s" % (sheet.title, _absolute(ref)))


def _absolute(ref):
    letters = "".join(c for c in ref if c.isalpha())
    return "$%s$%s" % (letters, ref[len(letters):])


def _input(cell, value, number_format=None):
    _text(cell, value)
    cell.fill, cell.font = INPUT_FILL, INPUT_FONT
    if number_format:
        cell.number_format = number_format
    return cell


def _save(book):
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


# -- one shipment ----------------------------------------------------------

DEPOSIT_SHEET = "Deposit rates"
DEPOSIT_HEADER = ("Key (case|company)", "Case", "Kind", "Exporter and producer (the choice)", "Exporter",
                  "Producer", "Deposit rate", "Set by", "Published", "Period", "Notice", "Printed under",
                  "Printed as")
RATE_LOOKUP = ('=IF(ISNUMBER({typed}),{typed},IF({company}="",0,INDEX(\'%s\'!$G:$G,MATCH({case}&"|"&{company},'
               '\'%s\'!$A:$A,0))))' % (DEPOSIT_SHEET, DEPOSIT_SHEET))


def _deposit_sheet(sheet, store, entry):
    """The rates of the shipment's cases, one row per company with percent rates and one for all others.
    Returns {case: "'Deposit rates'!$D$first:$D$last"}, the range each case's dropdown offers."""
    for col, text in enumerate(DEPOSIT_HEADER, 1):
        sheet.cell(1, col, text).font = BOLD
    row, ranges = 2, {}
    for kind in deposits.KINDS:
        case = getattr(entry, kind + "_case")
        if not case or case in ranges:
            continue
        rates, others = deposits.choices(store.book, case)
        lines = [(r.label, r.exporter, r.producer, r.rate, "%s%s %s" % (
                  "not examined one by one, named in the appendix of " if r.kind == "appendix" else "",
                  "review results" if r.segment == "review" else "order or determination", r.document_number),
                  r.document_date, " to ".join(p for p in (r.period_start, r.period_end) if p), r.url,
                  r.paragraph, r.quote)
                 for r in rates if r.unit == "percent"]
        if others is not None and others.unit == "percent":
            lines.append((deposits.ALL_OTHERS, "any producer or exporter not listed above", "", others.rate,
                          "%s, %s %s" % (others.basis, "review results" if others.segment == "review" else
                                         "order or determination", others.document_number), others.document_date,
                          " to ".join(p for p in (others.period_start, others.period_end) if p), others.url,
                          others.paragraph, others.quote))
        if not lines:
            continue
        first = row
        for label, exporter, producer, rate, set_by, published, period, url, paragraph, quote in lines:
            sheet.cell(row, 1, '=B%d&"|"&D%d' % (row, row)).font = PLAIN
            for col, value in enumerate((case, kind, label, exporter, producer), 2):
                _text(sheet.cell(row, col), value).font = PLAIN
            cell = sheet.cell(row, 7, rate / 100)
            cell.number_format, cell.font = PERCENT, PLAIN
            for col, value in enumerate((set_by, published, period, url, paragraph, quote), 8):
                _text(sheet.cell(row, col), value).font = PLAIN
            row += 1
        ranges[case] = "'%s'!$D$%d:$D$%d" % (DEPOSIT_SHEET, first, row - 1)
    note = sheet.cell(row + 1, 1, "Each company's rate is from the newest stored notice that names it, in its rate "
                                  "table or in its appendix of companies not examined one by one (those pay the rate "
                                  "the review set for them); a producer or exporter not listed pays the rate for all "
                                  "others. Rates per kilogram are left out.")
    note.font = PLAIN
    for col, width in enumerate((30, 11, 15, 60, 40, 30, 12, 40, 11, 24, 60, 30, 80)):
        sheet.column_dimensions[get_column_letter(col + 1)].width = width
    sheet.freeze_panes = "A2"
    return ranges


def _deposit_inputs(out, entry, kind, choices_range):
    """The case, the company (a dropdown of the case's rows), the rate typed in, and the deposit rate as a
    formula: the typed rate, else the chosen company's looked up by INDEX and MATCH."""
    name = kind.capitalize()
    pick = getattr(entry, kind + "_pick")
    from_list = pick is not None and pick.usable and not getattr(entry, kind + "_typed") and choices_range
    company = (deposits.ALL_OTHERS if pick.fallback else pick.found_as) if from_list else ""
    case = getattr(entry, kind + "_case")
    out.put("%s case" % name, case, name + "_case", "Commerce's case number of the order", None, True)
    ref = out.put("%s exporter and producer" % name, company, name + "_company",
                  "choose from the list (sheet Deposit rates), or leave blank and type the rate below", None, True)
    if choices_range:
        rule = DataValidation(type="list", formula1=choices_range, allow_blank=True)
        rule.error, rule.errorTitle = "Choose a company of this case from the list, or All others.", "Deposit rates"
        out.sheet.add_data_validation(rule)
        rule.add(ref)
    out.put("%s rate typed in" % name, None if from_list else getattr(entry, kind), name + "_typed_rate",
            "blank to use the chosen company's rate", PERCENT, True, DEPOSIT_RULE)
    out.put("%s deposit rate" % name, RATE_LOOKUP.format(typed=name + "_typed_rate", company=name + "_company",
                                                         case=name + "_case"),
            name + "_rate", "the typed rate, else the company's from Deposit rates (INDEX/MATCH on case and company)",
            PERCENT, source=pick.url if from_list else "")

class _Sheet:
    """Rows written top to bottom: a label in A, a value or formula in B, a note in C, a source in D."""

    def __init__(self, book, sheet):
        self.book, self.sheet, self.row = book, sheet, 1

    def heading(self, text, font=BOLD):
        self.sheet.cell(self.row, 1, text).font = font
        self.row += 1

    def blank(self):
        self.row += 1

    def put(self, label, value, name=None, note="", number_format=None, is_input=False, source="", font=PLAIN):
        self.sheet.cell(self.row, 1, label).font = font
        cell = self.sheet.cell(self.row, 2)
        if is_input:
            _input(cell, value, number_format)
        else:
            cell.value = value
            cell.font = font
            if number_format:
                cell.number_format = number_format
        _text(self.sheet.cell(self.row, 3), note).font = PLAIN
        if source:
            _text(self.sheet.cell(self.row, 4), source).font = PLAIN
        ref = "B%d" % self.row
        if name:
            _name(self.book, name, self.sheet, ref)
        self.row += 1
        return ref


def layer_name(step):
    return "Heading_" + step.layer.heading["htsno"].replace(".", "_")


def chapter_99_formula(kind, points, counted, value="Customs_value", ordinary="Ordinary_before_rounding",
                       uncapped=None, share=None, rest=None):
    """The formula of one chapter 99 line. uncapped: the name of a cap's duty without it. share and rest: for a
    heading on a stated condition met by part of the value, the names of that part and of the points the rest pays
    (stacking._shared): share x the heading's amount + (1 - share) x rest / 100 x value."""
    if uncapped is not None:
        amount = "MAX(0,MIN(%s/100*%s,%s/100*%s-%s))" % (uncapped, value, points, value, ordinary)
    elif kind == "total":
        amount = "MAX(0,%s/100*%s-%s)" % (points, value, ordinary)
    else:
        amount = "%s*%s/100" % (value, points)
    if share is not None:
        amount = "%s*%s+(1-%s)*%s/100*%s" % (share, amount, share, rest, value)
    return "=IF(%s=1,ROUND(%s,2),0)" % (counted, amount)


def _share_of(step, condition, rest, quota_shares):
    """The share and rest arguments of chapter_99_formula for one step: a quota line takes its part of the vehicles
    (quota_shares: {"within": ref, "beyond": ref}) and nothing on the rest; a heading on a stated condition the
    condition's share and the replaced heading's points; any other line neither."""
    if step.layer.quota is not None:
        return {"share": quota_shares[step.layer.quota_part], "rest": "0"}
    if step.layer.share is not None:
        return {"share": condition, "rest": rest}
    return {}


QUOTA_SHARES = {"within": "Quota_within_share", "beyond": "Quota_beyond_share"}
QUOTA_ROOM = "=MAX(0,MIN({limit}+{carried}-{quarter},{annual}-{year}))"


def _quota_limits(out, split):
    out.put("Quota: most vehicles a quarter", split.quarter_limit, "Quota_quarter_limit",
            "US note %s, before any unused quantity carried in" % split.note, WHOLE, True)
    out.put("Quota: most vehicles a year", split.annual_limit, "Quota_annual_limit", "US note %s" % split.note,
            WHOLE, True)


def _quota_inputs(out, split):
    """The UK's car quota on one shipment: the fill used before it (national, as typed or estimated), the limits,
    and the split as formulas."""
    fill = split.fill
    out.put("Date of entry", split.date.isoformat(), "Entry_date", "the quota is filled in order of entry; %s" %
            fill.label, None, True)
    _quota_limits(out, split)
    out.put("Quota used this quarter before this entry", fill.quarter_total, "Quota_quarter_used", fill.basis,
            WHOLE, True)
    out.put("Quota used this year before this entry", fill.year_total, "Quota_year_used", fill.basis, WHOLE, True)
    out.put("Quota carried into this quarter", fill.carried_in, "Quota_carried_in",
            "the first quarter's unused vehicles go to the third, the second's to the fourth", WHOLE, True)
    out.put("Quota: vehicles in this shipment", "=Quantity", "Quota_vehicles", "the quantity, in vehicles", WHOLE)
    out.put("Quota: room left", QUOTA_ROOM.format(limit="Quota_quarter_limit", carried="Quota_carried_in",
                                                  quarter="Quota_quarter_used", annual="Quota_annual_limit",
                                                  year="Quota_year_used"),
            "Quota_room", "MAX(0, MIN(quarter limit + carried in - used this quarter, yearly limit - used this year))",
            WHOLE)
    out.put("Quota: vehicles within", "=MIN(Quota_vehicles,Quota_room)", "Quota_within", "at heading %s's points"
            % split.heading, WHOLE)
    out.put("Quota: vehicles beyond", "=Quota_vehicles-Quota_within", "Quota_beyond",
            "at the passenger-vehicle list's points", WHOLE)
    out.put("Quota: share of the vehicles within", "=Quota_within/Quota_vehicles", "Quota_within_share",
            "the value is split at the shipment's own value per car", PERCENT)
    out.put("Quota: share of the vehicles beyond", "=Quota_beyond/Quota_vehicles", "Quota_beyond_share", "",
            PERCENT)


PROCESSING = ('=IF({exempt}=1,0,IF({kind}="formal",ROUND(MIN(MAX({value}*MPF_rate,MPF_floor),MPF_cap),2),'
              'IF({kind}="informal automated",Informal_automated_fee,IF({kind}="informal manual",'
              'Informal_manual_fee,Informal_by_CBP_fee))))')
SURCHARGE = '=IF(AND({exempt}=0,{kind}="formal",{filing}="manual"),Manual_surcharge,0)'
HARBOR = '=IF({transport}="ocean",ROUND({value}*HMF_rate,2),0)'
INSPECTION = ('=IF(OR({conveyance}="carrier",{passed}="cbp",{exempt}=1),0,IF({prepaid}=1,ROUND(MIN({fee},'
              'MAX({year}-({crossing}-1)*{fee},0)),2),{fee}))')
# CBP's fee stops at the yearly limit for every vessel, barge or private craft, and for a truck or a railroad car once
# the year is prepaid
LIMITED = [k for k, fee in fees.CBP_FISCAL_2027.items() if not fee.prepaid_only]
CARRIER = ('=IF(OR({conveyance}="carrier",{passed}="aphis",{exempt}=1),0,IF(OR({prepaid}=1,' +
           ",".join('{conveyance}="%s"' % k for k in LIMITED) +
           '),ROUND(MIN({fee},MAX({limit}-({crossing}-1)*{fee},0)),2),{fee}))')
FEES_SHEET = "Fees"
# Conveyances that pay another kind's fee: the Fees sheet has one row for both
AQI_ROW = {"barge": "vessel", "lakes barge": "lakes vessel"}
CBP_ROW = {"lakes vessel": "vessel", "lakes barge": "barge", "private vessel": "private",
           "private aircraft": "private"}
FEE_NAMES = {"vessel": "vessel", "lakes vessel": "Great Lakes or Cascadia vessel", "aircraft": "commercial aircraft",
             "truck": "truck", "rail": "railroad car", "barge": "barge or bulk carrier from Canada or Mexico",
             "private": "private vessel or private aircraft, first arrival of the calendar year (decal)"}


def arrival_fee_rows(aqi=fees.AQI_FISCAL_2027, cbp=fees.CBP_FISCAL_2027, passengers=fees.PASSENGER_FISCAL_2027):
    """[(defined name, fee, amount, charged per, who pays, rule, link)]: one row per APHIS and CBP fee on a
    carrier or a passenger, each a named input of the Fees sheet."""
    rows = []
    for key, fee in aqi.items():
        if key in AQI_ROW:
            continue                                    # a barge pays APHIS what a vessel pays
        name = "AQI_%s_fee" % key.replace(" ", "_")
        rows.append((name, "APHIS inspection fee, %s" % FEE_NAMES[key], fee.per_arrival, "arrival", fee.payer,
                     fee.cited, fees.AQI_RULE))
        if fee.prepaid is not None:
            rows.append(("AQI_%s_year_fee" % key, "APHIS inspection fee, %s, prepaid for the calendar year" %
                         FEE_NAMES[key], fee.prepaid, "calendar year", fee.payer, fee.cited, fees.AQI_RULE))
    for key, fee in passengers.items():
        rows.append(("AQI_%s_passenger_fee" % key, "APHIS inspection fee, international %s passenger" % key,
                     fee.per_passenger, "passenger, on the ticket; never on a cargo entry",
                     "the passenger; the ticket seller collects it", fee.cited, fees.AQI_RULE))
    for key, fee in cbp.items():
        if key in CBP_ROW and CBP_ROW[key] in cbp:
            continue                                    # the same fee and limit as the kind it is listed under
        row = CBP_ROW.get(key, key)
        if row == "private":                            # one fee a year, which is also the year's limit
            rows.append(("CBP_private_fee", "CBP user fee, %s" % FEE_NAMES[row], fee.per_arrival,
                         "calendar year, paid on the first arrival", "the master or person in charge of the private "
                         "vessel or aircraft, usually its owner", fee.cited, fees.CBP_SOURCE_URL))
            continue
        rows.append(("CBP_%s_fee" % row, "CBP user fee, %s" % FEE_NAMES[row], fee.per_arrival, "arrival", fee.payer,
                     fee.cited, fees.CBP_SOURCE_URL))
        rows.append(("CBP_%s_limit" % row, "CBP user fee, %s, most charged in a calendar year%s" % (
                     FEE_NAMES[row], " once prepaid" if fee.prepaid_only else ""), fee.limit, "calendar year",
                     fee.payer, fee.cited, fees.CBP_SOURCE_URL))
    return rows


def exemption_rows():
    """[(exemption, conveyances, fee waived, paragraph, quote)] of every arrival exemption the app offers."""
    return [(e.key, ", ".join(e.conveyances), agency.upper(), paragraph, quote)
            for e in fees.EXEMPTIONS.values() for agency, (paragraph, quote) in e.waives.items() if not e.refused]


def _arrival_fee_inputs(out):
    """The Fees sheet's table of arrival and passenger fees: each amount a named input, with who pays and the rule;
    then the exemptions, each with the words of the rule that waives the fee."""
    out.heading("APHIS and CBP fees on carriers and passengers, %s" % fees.YEAR_2027)
    for col, text in enumerate(("Fee", "US dollars", "Charged per; who pays; rule", "Source"), 1):
        out.sheet.cell(out.row, col, text).font = BOLD
    out.row += 1
    for name, label, amount, per, payer, cited, url in arrival_fee_rows():
        out.put(label, amount, name, "%s; %s; %s" % (per, payer, cited), MONEY, True, url)
    out.blank()
    out.heading("Arrivals that owe a fee nothing: set the arrival's APHIS or CBP exemption flag to 1")
    for col, text in enumerate(("Exemption (conveyances)", "Fee waived", "The rule's words", "Paragraph"), 1):
        out.sheet.cell(out.row, col, text).font = BOLD
    out.row += 1
    for key, kinds, agency, paragraph, quote in exemption_rows():
        for col, value in enumerate(("%s (%s)" % (key, kinds), agency, quote, paragraph), 1):
            _text(out.sheet.cell(out.row, col), value).font = PLAIN
        out.row += 1


def _pick(conveyance, names, default="0"):
    """A nested IF that gives the named input of the chosen conveyance: names is {conveyance: defined name}."""
    formula = default
    for key, name in reversed(list(names.items())):
        formula = 'IF(%s="%s",%s,%s)' % (conveyance, key, name, formula)
    return "=" + formula


AQI_PICK = {k: "AQI_%s_fee" % AQI_ROW.get(k, k).replace(" ", "_") for k in fees.AQI_FISCAL_2027}
AQI_YEAR_PICK = {k: "AQI_%s_year_fee" % k for k, f in fees.AQI_FISCAL_2027.items() if f.prepaid is not None}
CBP_PICK = {k: "CBP_%s_fee" % CBP_ROW.get(k, k) for k in fees.CBP_FISCAL_2027}
CBP_LIMIT_PICK = {k: "CBP_private_fee" if CBP_ROW.get(k) == "private" else "CBP_%s_limit" % CBP_ROW.get(k, k)
                  for k in fees.CBP_FISCAL_2027}


def exemption_flags(entry):
    """(APHIS flag, CBP flag, why): 1 where the arrival's exemption waives that agency's fee."""
    if entry.conveyance == "carrier" or not entry.exempt:
        return 0, 0, "no exemption claimed"
    exemption = fees.EXEMPTIONS[entry.exempt]
    why = "; ".join("%s: %s, \u201c%s\u201d" % (a.upper(), *exemption.waives[a]) for a in exemption.waives)
    return (1 if "aphis" in exemption.waives else 0), (1 if "cbp" in exemption.waives else 0), why


def _fee_inputs(out, schedule):
    out.put("Processing fee rate", fees.MPF_RATE, "MPF_rate", "19 CFR 24.23(b)(1)(i)(A)", PERCENT, True,
            fees.MPF_RULE)
    out.put("Processing fee minimum", schedule.floor, "MPF_floor", schedule.year, MONEY, True, schedule.source)
    out.put("Processing fee maximum", schedule.cap, "MPF_cap", schedule.year, MONEY, True, schedule.source)
    for kind, name in (("informal automated", "Informal_automated_fee"), ("informal manual", "Informal_manual_fee"),
                       ("informal by CBP", "Informal_by_CBP_fee")):
        out.put("Flat fee, %s entry" % kind, schedule.informal[kind], name, schedule.year, MONEY, True,
                schedule.source)
    out.put("Surcharge for manual entry", schedule.manual_surcharge, "Manual_surcharge",
            "added after the minimum and maximum, 19 CFR 24.23(b)(1)(ii)", MONEY, True, schedule.source)
    out.put("Harbor maintenance fee rate", fees.HMF_RATE, "HMF_rate", "ocean cargo only, 19 CFR 24.24", PERCENT,
            True, fees.HMF_RULE)


def shipment_workbook(store, result, refunds_wanted=None, orders=(), schedule=fees.FISCAL_2027,
                      aqi=fees.AQI_FISCAL_2027):
    """Bytes of an .xlsx for one Assessment. refunds_wanted: a drawback.Claim, (share exported 0 to 1, kind), or
    None."""
    entry, sale = result.entry, result.entry.sale
    claim = drawback.Claim(*refunds_wanted) if refunds_wanted else None
    book = Workbook()
    sheet = book.active
    sheet.title = "Worksheet"
    out = _Sheet(book, sheet)
    out.heading("Shipment worksheet: goods of %s (%s)" % (store.name(entry.origin), entry.origin), TITLE)
    out.heading(INPUT_LEGEND, PLAIN)
    out.heading("Chapter 99 data retrieved %s; fee limits of %s. Not a customs ruling." % (
        store.manifest["hts"]["retrieved"], schedule.year), PLAIN)
    out.blank()

    out.heading("Inputs: the sale")
    out.put("Price paid", sale.price, "Price_paid", "US dollars", MONEY, True)
    out.put("Sale terms", sale.terms, "Terms", "EXW, FOB, CFR or CIF: %s" % valuation.TERMS[sale.terms], None, True)
    out.put("International freight", sale.freight, "Freight", "taken out when the price holds it (CFR, CIF)",
            MONEY, True)
    out.put("International insurance", sale.insurance, "Insurance", "taken out when the price holds it (CIF)",
            MONEY, True)
    out.put("Freight from the factory to the export port", sale.inland_freight, "Inland_freight",
            "paid on top of an EXW price; not dutiable when shown separately", MONEY, True)
    for field, reason in valuation.ADDITIONS.items():
        out.put(field.replace("_", " ").capitalize(), getattr(sale, field), field.capitalize(), reason, MONEY, True)
    out.put("First sale (blank if none)", sale.first_sale, "First_sale",
            "price a middleman paid the producer, FOB; used instead of the price when filled in", MONEY, True)
    out.blank()

    out.heading("Inputs: rates")
    rate = entry.rate
    out.put("Ordinary duty, ad valorem", rate.ad_valorem, "Ad_valorem_rate", rate_source(entry), PERCENT, True,
            entry.schedule.url if entry.schedule else "")
    out.put("Ordinary duty, specific (US dollars per unit)", rate.specific, "Specific_rate",
            "per %s" % rate.unit if rate.unit else "none", "0.0000", True)
    out.put("Quantity", entry.quantity or 0, "Quantity", rate.unit or "needed only for a specific rate", "#,##0.###",
            True)
    ranges = _deposit_sheet(book.create_sheet("Deposit rates"), store, entry)
    for kind in deposits.KINDS:
        _deposit_inputs(out, entry, kind, ranges.get(getattr(entry, kind + "_case")))
    layers = [s for s in result.steps if s.part == "chapter 99"]
    if any(step.layer.share is not None for step in layers):
        out.put("Share meeting the condition", entry.condition_share, "Condition_share",
                "the part of the value stated to meet the condition of a heading whose note gives one no code can "
                "show; the rest pays the heading it would replace", PERCENT, True)
    for step in layers:
        heading = step.layer.heading
        if step.layer.share is not None and step.layer.cap is None:
            out.put("Heading %s: points the rest of the value pays" % heading["htsno"], step.layer.uncapped,
                    layer_name(step) + "_uncapped", "heading %s, which the condition would replace" %
                    step.layer.uncapped_heading if step.layer.uncapped_heading else "nothing of this heading",
                    "0.0##", True)
        if step.layer.cap is not None:
            out.put("Heading %s, cap with column 1, points (%s)" % (heading["htsno"], heading["program"]["name"]),
                    step.layer.cap, layer_name(step),
                    "the column 1 rate and this heading together no higher than this", "0.0##", True, heading["url"])
            out.put("Heading %s: the duty without the cap, points" % heading["htsno"], step.layer.uncapped,
                    layer_name(step) + "_uncapped", "the rate of heading %s, which the cap replaces" %
                    step.layer.uncapped_heading, "0.0##", True,
                    "https://hts.usitc.gov/search?query=" + step.layer.uncapped_heading)
        else:
            out.put("Heading %s, %s points (%s)" % (heading["htsno"], heading["kind"], heading["program"]["name"]),
                    heading["points"], layer_name(step),
                    "printed rate; an additive heading adds it, a total heading tops the ordinary duty up to it",
                    "0.0##", True, heading["url"])
        out.put("Heading %s counted (1 yes, 0 no)" % heading["htsno"], 1 if step.layer.counted else 0,
                layer_name(step) + "_counted", step.layer.why if not step.layer.counted else
                "counted; the app decides which headings apply, see Sources", "0", True)
    if result.quota is not None:
        _quota_inputs(out, result.quota)
    out.blank()

    out.heading("Inputs: entry and fees")
    out.put("Transport", entry.transport, "Transport", "ocean, air or land; the harbor fee is on ocean cargo",
            None, True)
    out.put("Entry type", entry.entry_type, "Entry_type", ", ".join(fees.ENTRY_TYPES), None, True)
    out.put("Filing of a formal entry", entry.filing, "Filing", "electronic or manual", None, True)
    out.put("Processing fee waived (1 yes, 0 no)", 1 if entry.fee_exempt else 0, "Fee_exempt",
            "originating goods under an agreement that waives it", "0", True)
    _fee_inputs(out, schedule)
    out.put("Arrival fees charged to this entry", entry.conveyance, "Conveyance",
            "carrier (not charged here), %s" % ", ".join(k for k in fees.CONVEYANCES if k != "carrier"), None, True,
            fees.AQI_RULE)
    out.put("Arrival fees the carrier passes on", entry.carrier_fees, "Carrier_fees",
            "aphis, cbp or both; CBP has no fee on a commercial aircraft, APHIS none on a private craft", None, True,
            fees.CBP_RULE)
    out.put("APHIS fee per arrival", _pick("Conveyance", AQI_PICK), "AQI_fee", "from the Fees sheet", MONEY)
    out.put("APHIS fee for the calendar year, if prepaid", _pick("Conveyance", AQI_YEAR_PICK), "AQI_year_fee",
            "truck transponder or railroad car, from the Fees sheet", MONEY)
    out.put("CBP fee per arrival", _pick("Conveyance", CBP_PICK), "CBP_fee", "from the Fees sheet", MONEY)
    out.put("CBP fees for the calendar year at most", _pick("Conveyance", CBP_LIMIT_PICK), "CBP_limit",
            "any vessel or barge; a private craft's one yearly fee; a truck or railroad car once prepaid", MONEY)
    out.put("Prepaid (1 yes, 0 no)", 1 if entry.prepaid else 0, "Prepaid", "", "0", True)
    out.put("Arrival number this calendar year", entry.crossing, "Crossing",
            "for a prepaid truck or railroad car, and for CBP's limit on a vessel, barge or private craft", "0", True)
    aphis_flag, cbp_flag, why = exemption_flags(entry)
    out.put("Exempt because", entry.exempt or "", "Exempt_because",
            "an exemption of the Fees sheet, or blank; the flags below decide", None, True, fees.CBP_RULE)
    out.put("APHIS fee waived for this arrival (1 yes, 0 no)", aphis_flag, "AQI_exempt", why, "0", True,
            fees.AQI_RULE)
    out.put("CBP fee waived for this arrival (1 yes, 0 no)", cbp_flag, "CBP_exempt", why, "0", True, fees.CBP_RULE)
    out.put("Share of the goods exported again", claim.share if claim else 0, "Share_exported",
            "for drawback; 0 when none", PERCENT, True)
    out.put("Kind of drawback", claim.kind if claim else "unused", "Drawback_kind",
            "unused or manufacturing", None, True, drawback.LAW)
    out.put("Share of the duty drawback refunds", drawback.SHARE, "Drawback_share", "19 U.S.C. 1313(l)", PERCENT,
            True, drawback.LAW)
    checks = drawback.checks_for(store, result, claim.declared if claim else ())
    named = {}
    for htsno, check in checks:
        condition = check.condition
        if condition.name in named:
            continue
        named[condition.name] = condition
        out.put("Drawback condition %s of %s met (1 yes, 0 no)" % (condition.paragraph, condition.document),
                1 if check.met else 0, condition.name, "heading %s: %s; the sentence is on the Sources sheet" % (
                    htsno, check.reason), "0", True, store.documents.get(condition.document, {}).get("html_url", ""))
    out.blank()

    out.heading("Worksheet: each line is a formula over the inputs")
    first = out.put("Price paid, or the first sale when there is one", "=IF(ISNUMBER(First_sale),First_sale,Price_paid)",
                    note="transaction value, 19 CFR 152.103", number_format=MONEY, source=VALUATION_RULE)
    out.put("Take out international freight inside the price",
            '=IF(AND(NOT(ISNUMBER(First_sale)),OR(Terms="CFR",Terms="CIF")),-Freight,0)',
            note="the US values goods at the export port (FOB basis)", number_format=MONEY)
    out.put("Take out international insurance inside the price",
            '=IF(AND(NOT(ISNUMBER(First_sale)),Terms="CIF"),-Insurance,0)', number_format=MONEY)
    last = out.put("Add packing, commission, assists, royalties and proceeds",
                   "=Packing+Selling_commission+Assists+Royalties+Proceeds", number_format=MONEY)
    out.put("Customs value (entered value)", "=INT(SUM(%s:%s)+0.5)" % (first, last), "Customs_value",
            "whole dollars, halves rounded up", WHOLE, font=BOLD)
    out.put("Ordinary duty before rounding", "=Ad_valorem_rate*Customs_value+Specific_rate*Quantity",
            "Ordinary_before_rounding", "a total heading tops this amount up", MONEY)
    duty_first = out.put("Ordinary duty", "=ROUND(Ordinary_before_rounding,2)", "Ordinary_duty",
                         "ad valorem rate x value + specific rate x quantity", MONEY,
                         source=entry.schedule.url if entry.schedule else "")
    layer_refs = {}
    for step in layers:
        name, heading = layer_name(step), step.layer.heading
        capped = step.layer.cap is not None
        if step.layer.quota is not None:
            note = "points x value / 100 x the share of the vehicles %s the quota (Quota_%s_share)" % (
                step.layer.quota_part, step.layer.quota_part)
        elif capped:
            note = ("cap: MAX(0, MIN(duty without the cap, cap x value / 100 - ordinary duty)); %s"
                    % step.rule.split("; ", 1)[-1])
        elif heading["kind"] == "additive":
            note = "points x value / 100"
        else:
            note = "MAX(0, points x value / 100 - ordinary duty)"
        layer_refs[name] = out.put(
            "Heading %s%s" % (heading["htsno"], ", cap of %g%% with column 1" % step.layer.cap if capped else ""),
            chapter_99_formula(heading["kind"], name, name + "_counted", uncapped=name + "_uncapped" if capped else None,
                               **_share_of(step, "Condition_share", name + "_uncapped", QUOTA_SHARES)),
            note=note, number_format=MONEY, source=heading["url"])
    out.put("Antidumping duty cash deposit", "=ROUND(Customs_value*Antidumping_rate,2)", "Antidumping_deposit",
            "value x deposit rate", MONEY)
    duty_last = out.put("Countervailing duty cash deposit", "=ROUND(Customs_value*Countervailing_rate,2)",
                        "Countervailing_deposit", "value x deposit rate", MONEY)
    duty = out.put("Duty", "=SUM(%s:%s)" % (duty_first, duty_last), "Duty", "ordinary, chapter 99 and deposits",
                   MONEY, font=BOLD)
    fee_first = out.put("Merchandise processing fee", PROCESSING.format(exempt="Fee_exempt", kind="Entry_type",
                                                                         value="Customs_value"),
                        "Processing_fee", "value x rate, no less than the minimum and no more than the maximum",
                        MONEY, source=fees.MPF_RULE)
    out.put("Surcharge for manual entry", SURCHARGE.format(exempt="Fee_exempt", kind="Entry_type", filing="Filing"),
            "Surcharge", "formal entry filed on paper", MONEY, source=fees.SURCHARGE_RULE)
    out.put("Harbor maintenance fee", HARBOR.format(transport="Transport", value="Customs_value"), "Harbor_fee",
            "value x rate, ocean cargo", MONEY, source=fees.HMF_RULE)
    out.put("APHIS agricultural inspection fee", INSPECTION.format(
        conveyance="Conveyance", passed="Carrier_fees", prepaid="Prepaid", fee="AQI_fee", year="AQI_year_fee",
        crossing="Crossing", exempt="AQI_exempt"),
        "Inspection_fee", "per arrival; a prepaid conveyance pays until the year's fee is reached", MONEY,
        source=fees.AQI_RULE)
    fee_last = out.put("CBP user fee on the arrival", CARRIER.format(
        conveyance="Conveyance", passed="Carrier_fees", prepaid="Prepaid", fee="CBP_fee", limit="CBP_limit",
        crossing="Crossing", exempt="CBP_exempt"), "Carrier_fee",
        "per arrival, MIN of what is left of the yearly limit: any vessel, barge or private craft, or a prepaid "
        "truck or railroad car; 0 when exempt",
        MONEY, source=fees.CBP_RULE)
    out.put("Fees", "=SUM(%s:%s)" % (fee_first, fee_last), "Fees", "", MONEY, font=BOLD)
    out.put("Duty and fees owed", "=%s+Fees" % duty, "Owed", "", MONEY, font=BOLD)
    out.put("Goods, freight, insurance and additions",
            '=Price_paid+Packing+Selling_commission+Assists+Royalties+Proceeds+IF(Terms="EXW",Inland_freight,0)'
            '+IF(OR(Terms="EXW",Terms="FOB"),Freight,0)+IF(Terms<>"CIF",Insurance,0)', "Goods_cost",
            "what the buyer pays before the border", MONEY)
    out.put("Landed cost", "=Goods_cost+Owed", "Landed_cost", "", MONEY, font=BOLD)
    out.put("Duty as a share of value", "=Duty/Customs_value", "Effective_rate", "fees left out", PERCENT)
    out.blank()

    out.heading("Drawback: refunded on the share exported where each line's rule allows it")
    for col, text in enumerate(("Line", "Refund (formula)", "Allowed if unused (1/0)",
                                "Allowed if manufacturing (1/0)", "Rule"), 1):
        sheet.cell(out.row, col, text).font = BOLD
    out.row += 1
    rules = {p["id"]: p.get("drawback") for p in store.programs}
    lines = [("Ordinary duty", "Ordinary_duty", _Line("duty"))] + [
        ("Heading %s" % s.layer.heading["htsno"], layer_refs[layer_name(s)], s) for s in layers] + [
        ("Antidumping duty cash deposit", "Antidumping_deposit", _Line("deposit")),
        ("Countervailing duty cash deposit", "Countervailing_deposit", _Line("deposit"))]
    refund_first = out.row
    for label, paid, step in lines:
        unused, manufacturing = (drawback.rule_allows(step, rules.get(step.program), kind)
                                 for kind in ("unused", "manufacturing"))
        found = drawback.conditions(rules.get(step.program), step.program) if step.part == "chapter 99" else []
        met = "".join("*" + c.name for c in found)
        if found:
            paragraphs = ", ".join(c.paragraph for c in found)
            unused = (unused[0], "%s; if conditions %s are met" % (unused[1], paragraphs))
            manufacturing = (manufacturing[0], "%s; if conditions %s are met" % (manufacturing[1], paragraphs))
        sheet.cell(out.row, 1, label).font = PLAIN
        cell = sheet.cell(out.row, 2, '=IF(IF(Drawback_kind="manufacturing",D{r},C{r}){met}=1,ROUND({paid}*'
                                      'Share_exported*Drawback_share,2),0)'.format(r=out.row, paid=paid, met=met))
        cell.number_format, cell.font = MONEY, PLAIN
        _input(sheet.cell(out.row, 3), 1 if unused[0] else 0, "0")
        _input(sheet.cell(out.row, 4), 1 if manufacturing[0] else 0, "0")
        why = unused[1] if unused == manufacturing else "unused: %s; manufacturing: %s" % (unused[1], manufacturing[1])
        _text(sheet.cell(out.row, 5), why).font = PLAIN
        out.row += 1
    out.put("Refunded", "=SUM(B%d:B%d)" % (refund_first, out.row - 1), "Refunded", "fees are left out", MONEY,
            font=BOLD)
    out.put("Duty and fees owed after drawback", "=Owed-Refunded", "Owed_after_drawback", "", MONEY, font=BOLD)

    out.blank()
    out.heading("The app's figures when this file was made, to check the formulas against")
    out.put("Customs value", result.entered_value, number_format=WHOLE)
    out.put("Duty and fees owed", round(result.owed, 2), number_format=MONEY)
    out.put("Landed cost", round(result.landed_cost, 2), number_format=MONEY)
    sheet.column_dimensions["A"].width = 52
    sheet.column_dimensions["B"].width = 16
    sheet.column_dimensions["C"].width = 70
    sheet.column_dimensions["D"].width = 50
    sheet.column_dimensions["E"].width = 70
    sheet.freeze_panes = "B5"

    fee_sheet = _Sheet(book, book.create_sheet(FEES_SHEET, 1))
    _arrival_fee_inputs(fee_sheet)
    _fee_widths(fee_sheet.sheet)
    _sources(book.create_sheet("Sources"), store, result, orders, schedule, aqi)
    return _save(book)


def _fee_widths(sheet):
    for col, width in zip("ABCD", (56, 14, 110, 60)):
        sheet.column_dimensions[col].width = width


class _Line:
    """An ordinary-duty or deposit line, as drawback.allowed reads a step: its part and no program."""

    def __init__(self, part):
        self.part, self.program = part, ""


def source_rows(store, result, orders=(), schedule=fees.FISCAL_2027, aqi=fees.AQI_FISCAL_2027,
                cbp=fees.CBP_FISCAL_2027):
    """[(item, rule or document, link)] behind each line of one shipment, for the Sources sheet and the deck."""
    entry = result.entry
    rows = [("Customs value", "Transaction value, 19 CFR 152.103; the US leaves out freight and insurance from the "
             "export port", VALUATION_RULE)]
    if entry.sale.first_sale is not None:
        rows.append(("First sale", "Accepted if the sale was at arm's length and the goods were already meant for the "
                     "US (Nissho Iwai v. United States, 1992)", ""))
    rows.append(("Ordinary duty", rate_source(entry), entry.schedule.url if entry.schedule else ""))
    for step in result.steps:
        if step.part != "chapter 99":
            continue
        heading = step.layer.heading
        rows.append(("Heading %s" % heading["htsno"], "%s: %s" % (heading["program"]["name"], step.rule),
                     heading["url"]))
        for evidence in heading["program"].get("evidence", []):
            document = store.documents.get(evidence["document"], {})
            annex = ", %s" % evidence["part"] if evidence.get("part", "body") != "body" else ""
            rows.append(("  status of %s" % heading["htsno"], "%s, Federal Register %s (%s)%s: “%s”" % (
                heading["program"]["status"], evidence["document"], document.get("title", "stored document"),
                annex, evidence["quote"]), document.get("html_url", "")))
    if entry.antidumping or entry.countervailing:
        rows.append(("Deposits", "Cash deposit at the rate of the exporter and producer under the order; the final "
                     "duty is set on review", DEPOSIT_RULE))
    for kind in deposits.KINDS:
        pick = getattr(entry, kind + "_pick")
        if pick is not None:
            rows.append(("%s rate" % kind.capitalize(), pick.why, pick.url))
    for order in orders:
        rows.append(("Order %s" % order.case_number, "%s duty order: %s; scope names HTS %s, the written scope "
                     "decides" % (order.kind, order.product, order.listed), order.url))
    rows += [("Processing fee", "0.3464%% of value between the minimum and maximum of %s; flat fees of informal "
              "entries; 19 CFR 24.23" % schedule.year, fees.MPF_RULE),
             ("Fee limits", "CBP Dec. 26-14, FR Doc. 2026-15530, table 2", schedule.source),
             ("Surcharge for manual entry", "19 CFR 24.23(b)(1)(ii), added after the minimum and maximum",
              fees.SURCHARGE_RULE),
             ("Harbor maintenance fee", "0.125% of the value of ocean cargo, 19 CFR 24.24", fees.HMF_RULE),
             ("APHIS inspection fee", "%s: vessel $%s, Great Lakes or Cascadia vessel $%s, aircraft $%s, truck $%s, "
              "railroad car $%s per arrival (%s); every amount on the Fees sheet" % (
                 fees.AQI_SOURCE, format(aqi["vessel"].per_arrival, ",.2f"),
                 format(aqi["lakes vessel"].per_arrival, ",.2f"), format(aqi["aircraft"].per_arrival, ",.2f"),
                 format(aqi["truck"].per_arrival, ",.2f"), format(aqi["rail"].per_arrival, ",.2f"),
                 aqi["vessel"].year), fees.AQI_RULE),
             ("CBP user fee on carriers", cbp_summary(cbp), fees.CBP_SOURCE_URL)]
    if entry.exempt and entry.conveyance != "carrier":
        exemption = fees.EXEMPTIONS[entry.exempt]
        for agency, (paragraph, quote) in exemption.waives.items():
            rows.append(("%s fee not owed" % agency.upper(), "%s, %s: \u201c%s\u201d" % (exemption.label, paragraph,
                                                                                     quote),
                         fees.CBP_RULE if agency == "cbp" else fees.AQI_RULE))
    if entry.food:
        rows.append(("FDA prior notice", "Required for food, no fee; 21 CFR 1.279", fees.PRIOR_NOTICE_RULE))
    rows.append(("Drawback", "99% of the duty on the share exported, 19 U.S.C. 1313; each chapter 99 duty follows "
                 "its proclamation's rule; deposits are not refunded (19 CFR 191.3(c))", drawback.LAW))
    seen = set()
    for htsno, condition in drawback.applying(result, store.programs):
        if condition.id in seen:
            continue
        seen.add(condition.id)
        document = store.documents.get(condition.document, {})
        rows.append(("Drawback condition %s" % condition.paragraph, "Heading %s, Federal Register %s (%s), paragraph "
                     "%s: \u201c%s\u201d (input %s)" % (htsno, condition.document, document.get("title", "stored "
                     "document"), condition.paragraph, condition.quote, condition.name), document.get("html_url", "")))
        if condition.note and condition.note not in seen:
            seen.add(condition.note)
            rows.append(("Drawback conditions", condition.note, document.get("html_url", "")))
    rows += [("Note", note, "") for note in result.notes]
    return rows


def cbp_summary(cbp=fees.CBP_FISCAL_2027):
    """CBP's arrival fees in one sentence, each amount as read from Table 1 of CBP Dec. 26-14."""
    return ("19 CFR 24.22 as adjusted by %s: vessel $%s up to $%s a calendar year, truck $%s and railroad car $%s per "
            "arrival, up to $%s a year once prepaid; a barge or bulk carrier from Canada or Mexico $%s up to $%s a "
            "year; a private vessel or aircraft $%s once a calendar year" % (
                fees.CBP_SOURCE, format(cbp["vessel"].per_arrival, ",.2f"), format(cbp["vessel"].limit, ",.2f"),
                format(cbp["truck"].per_arrival, ",.2f"), format(cbp["rail"].per_arrival, ",.2f"),
                format(cbp["truck"].limit, ",.2f"), format(cbp["barge"].per_arrival, ",.2f"),
                format(cbp["barge"].limit, ",.2f"), format(cbp["private vessel"].per_arrival, ",.2f")))


def _sources(sheet, store, result, orders, schedule, aqi):
    _table(sheet, ("Item", "Rule or document", "Link"), source_rows(store, result, orders, schedule, aqi),
           (34, 110, 60))


def _table(sheet, header, rows, widths):
    for col, text in enumerate(header, 1):
        sheet.cell(1, col, text).font = BOLD
    for r, row in enumerate(rows, 2):
        for col, value in enumerate(row, 1):
            _text(sheet.cell(r, col), value).font = PLAIN
    for col, width in enumerate(widths):
        sheet.column_dimensions[chr(ord("A") + col)].width = width
    sheet.freeze_panes = "A2"


# -- many shipments --------------------------------------------------------

BATCH_INPUTS = [  # (header, width, number format)
    ("Line", 6, "0"), ("Reference", 14, None), ("Origin", 8, None), ("HTS code", 15, None),
    ("Price paid", 13, MONEY), ("Terms", 7, None), ("Freight", 11, MONEY), ("Insurance", 11, MONEY),
    ("Inland freight (EXW)", 11, MONEY), ("Additions", 11, MONEY), ("First sale", 12, MONEY),
    ("Ad valorem rate", 10, PERCENT), ("Specific rate", 10, "0.0000"), ("Quantity", 10, "#,##0.###"),
    ("Antidumping rate", 11, PERCENT), ("Countervailing rate", 11, PERCENT), ("Transport", 9, None),
    ("Entry type", 17, None), ("Filing", 10, None), ("Fee waived", 7, "0"), ("Conveyance", 10, None),
    ("Fees passed on", 8, None), ("Prepaid", 7, "0"), ("Crossing", 8, "0"), ("Exempt because", 14, None),
    ("APHIS exempt", 7, "0"), ("CBP exempt", 7, "0"), ("First row of its arrival", 9, "0")]
BATCH_FORMULAS = [  # (header, name of the column, formula with {c[...]} column letters and {r} row)
    ("APHIS fee per arrival", "aqi", _pick("{c[Conveyance]}{r}", AQI_PICK)),
    ("APHIS fee for the year", "aqi year", _pick("{c[Conveyance]}{r}", AQI_YEAR_PICK)),
    ("CBP fee per arrival", "cbp", _pick("{c[Conveyance]}{r}", CBP_PICK)),
    ("CBP limit for the year", "cbp limit", _pick("{c[Conveyance]}{r}", CBP_LIMIT_PICK)),
    ("Customs value", "value",
     '=INT(IF(ISNUMBER({c[First sale]}{r}),{c[First sale]}{r},{c[Price paid]}{r}'
     '-IF(OR({c[Terms]}{r}="CFR",{c[Terms]}{r}="CIF"),{c[Freight]}{r},0)-IF({c[Terms]}{r}="CIF",{c[Insurance]}{r},0))'
     '+{c[Additions]}{r}+0.5)'),
    ("Ordinary duty", "ordinary",
     '=ROUND({c[Ad valorem rate]}{r}*{c[Customs value]}{r}+{c[Specific rate]}{r}*{c[Quantity]}{r},2)'),
    ("Chapter 99 duty", "chapter 99", "=SUMIF('Chapter 99'!$A:$A,{c[Line]}{r},'Chapter 99'!$I:$I)"),
    ("Deposits", "deposits",
     '=ROUND({c[Customs value]}{r}*{c[Antidumping rate]}{r},2)+ROUND({c[Customs value]}{r}*{c[Countervailing rate]}{r},2)'),
    ("Processing fee", "processing", PROCESSING.format(exempt="{c[Fee waived]}{r}", kind="{c[Entry type]}{r}",
                                                       value="{c[Customs value]}{r}")),
    ("Manual surcharge", "surcharge", SURCHARGE.format(exempt="{c[Fee waived]}{r}", kind="{c[Entry type]}{r}",
                                                       filing="{c[Filing]}{r}")),
    ("Harbor fee", "harbor", HARBOR.format(transport="{c[Transport]}{r}", value="{c[Customs value]}{r}")),
    ("APHIS fee", "inspection", "=IF({c[First row of its arrival]}{r}=0,0," + INSPECTION[1:].format(
        conveyance="{c[Conveyance]}{r}", passed="{c[Fees passed on]}{r}", prepaid="{c[Prepaid]}{r}",
        fee="{c[APHIS fee per arrival]}{r}", year="{c[APHIS fee for the year]}{r}", crossing="{c[Crossing]}{r}",
        exempt="{c[APHIS exempt]}{r}") + ")"),
    ("CBP fee", "carrier", "=IF({c[First row of its arrival]}{r}=0,0," + CARRIER[1:].format(
        conveyance="{c[Conveyance]}{r}", passed="{c[Fees passed on]}{r}", prepaid="{c[Prepaid]}{r}",
        fee="{c[CBP fee per arrival]}{r}", limit="{c[CBP limit for the year]}{r}", crossing="{c[Crossing]}{r}",
        exempt="{c[CBP exempt]}{r}") + ")"),
    ("Duty and fees owed", "owed", "=SUM({c[Ordinary duty]}{r}:{c[CBP fee]}{r})"),
    ("Goods cost", "goods",
     '={c[Price paid]}{r}+{c[Additions]}{r}+IF({c[Terms]}{r}="EXW",{c[Inland freight (EXW)]}{r},0)'
     '+IF(OR({c[Terms]}{r}="EXW",{c[Terms]}{r}="FOB"),{c[Freight]}{r},0)+IF({c[Terms]}{r}<>"CIF",{c[Insurance]}{r},0)'),
    ("Landed cost", "landed", "={c[Goods cost]}{r}+{c[Duty and fees owed]}{r}")]
SUMMED = ("Customs value", "Ordinary duty", "Chapter 99 duty", "Deposits", "Processing fee", "Manual surcharge",
          "Harbor fee", "APHIS fee", "CBP fee", "Duty and fees owed", "Goods cost", "Landed cost")


QUOTA_HEADER = (  # (header, key, width, number format)
    ("Line", "line", 6, "0"), ("Reference", "reference", 14, None), ("Date of entry", "date", 12, None),
    ("Year", "year", 6, "0"), ("Quarter", "quarter", 8, "0"), ("Vehicles", "vehicles", 9, WHOLE),
    ("National used this quarter", "national quarter", 12, WHOLE),
    ("National used this year", "national year", 12, WHOLE), ("Carried in", "carried", 9, WHOLE),
    ("Fill source", "source", 40, None), ("File's earlier cars within, this quarter", "file quarter", 12, WHOLE),
    ("File's earlier cars within, this year", "file year", 12, WHOLE), ("Used this quarter", "quarter used", 11, WHOLE),
    ("Used this year", "year used", 11, WHOLE), ("Room left", "room", 10, WHOLE), ("Within", "within", 9, WHOLE),
    ("Beyond", "beyond", 9, WHOLE), ("Within share", "within share", 10, PERCENT),
    ("Beyond share", "beyond share", 10, PERCENT))
QUOTA_COLUMNS = {key: get_column_letter(i) for i, (_, key, _, _) in enumerate(QUOTA_HEADER, 1)}
QUOTA_INPUTS = ("national quarter", "national year", "carried")   # the fill used, typed or estimated: inputs
QUOTA_FIRST = 7                                   # the first row of the table on the Quota sheet


def _quota_sheet(book, store, assessed, columns, rows_of):
    """The Quota sheet of a batch: one row per shipment the UK's car quota reaches, in order of entry date then line,
    each filling the quota after the file's earlier rows of its quarter and year. Returns {line: its row}."""
    from . import quota
    reached = quota.in_entry_order(assessed, lambda a: a.result.quota)
    if not reached:
        return {}
    sheet = book.create_sheet("Quota")
    out = _Sheet(book, sheet)
    split = reached[0][0].result.quota
    out.heading("The UK's car quota (heading %s, US note %s), filled row by row in order of entry" % (
        split.heading, split.note), TITLE)
    out.heading("Each row uses the national fill before it (typed as CBP reports it, or estimated from Census's "
                "months, as the source says) plus the file's own earlier cars within, of the same quarter and year.",
                PLAIN)
    _quota_limits(out, split)
    out.blank()
    header_row = QUOTA_FIRST - 1
    for col, (text, _, width, _) in enumerate(QUOTA_HEADER, 1):
        cell = sheet.cell(header_row, col, text)
        cell.font, cell.alignment = BOLD, Alignment(wrap_text=True, vertical="top")
        sheet.column_dimensions[get_column_letter(col)].width = width
    c, found = QUOTA_COLUMNS, {}
    for r, (item, _, _) in enumerate(reached, QUOTA_FIRST):
        split, fill = item.result.quota, item.result.quota.fill
        found[item.line] = r
        values = {"line": item.line, "reference": item.reference, "date": split.date.isoformat(), "year": fill.year,
                  "quarter": fill.quarter, "national quarter": fill.quarter_used, "national year": fill.year_used,
                  "carried": fill.carried_in, "source": "%s: %s" % (quota.SOURCES[fill.source], fill.basis)}
        first = r == QUOTA_FIRST
        formulas = {
            "vehicles": "=Shipments!%s%d" % (columns["Quantity"], rows_of[item.line]),
            "file quarter": "=0" if first else "=IF(AND({y}{r}={y}{p},{q}{r}={q}{p}),{fq}{p}+{w}{p},0)".format(
                y=c["year"], q=c["quarter"], fq=c["file quarter"], w=c["within"], r=r, p=r - 1),
            "file year": "=0" if first else "=IF({y}{r}={y}{p},{fy}{p}+{w}{p},0)".format(
                y=c["year"], fy=c["file year"], w=c["within"], r=r, p=r - 1),
            "quarter used": "={a}{r}+{b}{r}".format(a=c["national quarter"], b=c["file quarter"], r=r),
            "year used": "={a}{r}+{b}{r}".format(a=c["national year"], b=c["file year"], r=r),
            "room": QUOTA_ROOM.format(limit="Quota_quarter_limit", carried="%s%d" % (c["carried"], r),
                                      quarter="%s%d" % (c["quarter used"], r), annual="Quota_annual_limit",
                                      year="%s%d" % (c["year used"], r)),
            "within": "=MIN({v}{r},{room}{r})".format(v=c["vehicles"], room=c["room"], r=r),
            "beyond": "={v}{r}-{w}{r}".format(v=c["vehicles"], w=c["within"], r=r),
            "within share": "={w}{r}/{v}{r}".format(w=c["within"], v=c["vehicles"], r=r),
            "beyond share": "={b}{r}/{v}{r}".format(b=c["beyond"], v=c["vehicles"], r=r)}
        for col, (_, key, _, number_format) in enumerate(QUOTA_HEADER, 1):
            cell = sheet.cell(r, col)
            if key in QUOTA_INPUTS:
                _input(cell, values[key], number_format)
                continue
            if key in values:
                _text(cell, values[key])
            else:
                cell.value = formulas[key]
            cell.font = PLAIN
            if number_format:
                cell.number_format = number_format
    sheet.freeze_panes = "C%d" % QUOTA_FIRST
    return found


def _batch_row(item):
    entry, sale = item.result.entry, item.result.entry.sale
    shared = any(s.per == "arrival" and s.rule.startswith("charged once") for s in item.result.steps)
    return [item.line, item.reference, entry.origin, entry.schedule.code if entry.schedule else "", sale.price,
            sale.terms, sale.freight, sale.insurance, sale.inland_freight,
            sum(getattr(sale, name) for name in valuation.ADDITIONS), sale.first_sale, entry.rate.ad_valorem,
            entry.rate.specific, entry.quantity or 0, entry.antidumping, entry.countervailing, entry.transport,
            entry.entry_type, entry.filing, 1 if entry.fee_exempt else 0, entry.conveyance, entry.carrier_fees,
            1 if entry.prepaid else 0, entry.crossing, entry.exempt, *exemption_flags(entry)[:2], 0 if shared else 1]


def batch_workbook(store, assessed, rejected, synthetic=False, schedule=fees.FISCAL_2027):
    """Bytes of an .xlsx for a file of shipments: one row per shipment with its formulas, a totals row of
    SUMs, one row per chapter 99 layer, the rows that could not be read, and the sources."""
    book = Workbook()
    rates_sheet = book.active
    rates_sheet.title = "Fees"
    out = _Sheet(book, rates_sheet)
    out.heading("Fee rates and limits used by every row of Shipments", TITLE)
    out.heading(INPUT_LEGEND, PLAIN)
    out.blank()
    _fee_inputs(out, schedule)
    out.blank()
    _arrival_fee_inputs(out)
    _fee_widths(rates_sheet)

    sheet = book.create_sheet("Shipments")
    headers = [h for h, _, _ in BATCH_INPUTS] + [h for h, _, _ in BATCH_FORMULAS]
    columns = {h: get_column_letter(i) for i, h in enumerate(headers, 1)}
    sheet.cell(1, 1, "Shipments%s: inputs in the coloured columns, results in the columns after them" % (
        " (synthetic sample)" if synthetic else "")).font = TITLE
    for i, header in enumerate(headers, 1):
        cell = sheet.cell(2, i, header)
        cell.font, cell.alignment = BOLD, Alignment(wrap_text=True, vertical="top")
    for i, (_, width, _) in enumerate(BATCH_INPUTS + [(h, 14, None) for h, _, _ in BATCH_FORMULAS], 1):
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet["%s2" % columns["First row of its arrival"]].comment = Comment(
        "1 on the first row naming an arrival, 0 on the others: one arrival owes its APHIS and CBP fees once.",
        "tariffatlas")
    first = 3
    for r, item in enumerate(sorted(assessed, key=lambda a: a.line), first):
        for i, ((_, _, number_format), value) in enumerate(zip(BATCH_INPUTS, _batch_row(item)), 1):
            _input(sheet.cell(r, i), value, number_format)
        for header, _, formula in BATCH_FORMULAS:
            cell = sheet.cell(r, column_index_from_string(columns[header]), formula.format(c=columns, r=r))
            cell.font, cell.number_format = PLAIN, MONEY if header != "Customs value" else WHOLE
    last = first + len(assessed) - 1
    total = last + 1
    sheet.cell(total, 1, "Total").font = BOLD
    for header in SUMMED:
        col = columns[header]
        cell = sheet.cell(total, column_index_from_string(col), "=SUM(%s%d:%s%d)" % (col, first, col, last) if assessed else 0)
        cell.font, cell.number_format = BOLD, MONEY
        _name(book, "Total_" + header.replace(" ", "_"), sheet, "%s%d" % (col, total))
    sheet.freeze_panes = "C3"

    quota_rows = _quota_sheet(book, store, assessed, columns, {item.line: r for r, item in enumerate(
        sorted(assessed, key=lambda a: a.line), first)})
    layers = book.create_sheet("Chapter 99")
    layer_header = ("Line", "Reference", "Heading", "Action", "Kind", "Points", "Counted (1/0)", "Why",
                    "Amount (formula)")
    for col, text in enumerate(layer_header, 1):
        layers.cell(1, col, text).font = BOLD
    row = 2
    rows_of = {item.line: r for r, item in enumerate(sorted(assessed, key=lambda a: a.line), first)}
    for item in sorted(assessed, key=lambda a: a.line):
        r = rows_of[item.line]
        for step in item.result.steps:
            if step.part != "chapter 99":
                continue
            heading = step.layer.heading
            values = (item.line, item.reference, heading["htsno"], heading["program"]["name"], heading["kind"])
            for col, value in enumerate(values, 1):
                _text(layers.cell(row, col), value).font = PLAIN
            # a heading met by part of the value (stacking._shared) is entered at the points worked out for it
            shared = step.layer.share is not None
            quota_ref = quota_rows.get(item.line)
            _input(layers.cell(row, 6), round(step.layer.points, 6) if shared else heading["points"], "0.0##")
            _input(layers.cell(row, 7), 1 if step.layer.counted else 0, "0")
            _text(layers.cell(row, 8), step.layer.why).font = PLAIN
            value = "Shipments!%s%d" % (columns["Customs value"], r)
            ordinary = "(Shipments!{a}{r}*{v}+Shipments!{s}{r}*Shipments!{q}{r})".format(
                a=columns["Ad valorem rate"], s=columns["Specific rate"], q=columns["Quantity"], r=r, v=value)
            parts = {}
            if step.layer.quota is not None:
                parts = {"share": "Quota!%s%d" % (QUOTA_COLUMNS[step.layer.quota_part + " share"], quota_ref),
                         "rest": "0"}
            cell = layers.cell(row, 9, chapter_99_formula("additive" if shared else heading["kind"], "F%d" % row,
                                                          "G%d" % row, value, ordinary, **parts))
            cell.font, cell.number_format = PLAIN, MONEY
            row += 1
    for col, width in enumerate((6, 14, 12, 50, 9, 8, 9, 70, 14)):
        layers.column_dimensions[chr(ord("A") + col)].width = width
    layers.freeze_panes = "A2"

    _table(book.create_sheet("Not read"), ("Line", "Reference", "Why it could not be assessed"),
           [(r.line, r.reference, " ".join(r.problems)) for r in rejected], (6, 16, 120))
    sources = [("Customs value", "Transaction value, 19 CFR 152.103 (FOB basis); the first sale replaces the price "
                "when given", VALUATION_RULE),
               ("Ordinary duty", "The rate printed for each row's HTS code in the stored schedule (a 10-digit line "
                "takes its 8-digit line's rate), or the rate typed in the file", rates.PUBLIC_URL),
               ("Chapter 99", "One row per heading on the Chapter 99 sheet; which headings apply is decided by the "
                "app from the origin, the code and its lists, as on the one-shipment page", "")]
    seen = set()
    for item in assessed:
        for step in item.result.steps:
            if step.part == "chapter 99" and step.layer.heading["htsno"] not in seen:
                seen.add(step.layer.heading["htsno"])
                sources.append(("Heading %s" % step.layer.heading["htsno"], step.layer.heading["program"]["name"],
                                step.layer.heading["url"]))
    sources += [("Processing fee", "0.3464%% of value between the minimum and maximum of %s, 19 CFR 24.23" %
                 schedule.year, fees.MPF_RULE),
                ("Fee limits", "CBP Dec. 26-14, FR Doc. 2026-15530, table 2", schedule.source),
                ("Harbor maintenance fee", "0.125% of the value of ocean cargo, 19 CFR 24.24", fees.HMF_RULE),
                ("APHIS inspection fee", "%s; charged once per arrival named in the file; amounts on the Fees "
                 "sheet" % fees.AQI_SOURCE, fees.AQI_RULE),
                ("CBP user fee on carriers", "19 CFR 24.22 as adjusted by %s; charged once per arrival named in the "
                 "file, up to the yearly limit; amounts on the Fees sheet" % fees.CBP_SOURCE, fees.CBP_SOURCE_URL),
                ("Arrival exemptions", "A row's APHIS or CBP exemption flag sets that fee to 0; the rule's words "
                 "for each exemption are on the Fees sheet", fees.CBP_RULE),
                ("Deposits", "Cash deposit at the producer's rate in the order", DEPOSIT_RULE)]
    if synthetic:
        sources.insert(0, ("Data", "The shipments are synthetic, made by scripts/make_synthetic_shipments.py", ""))
    _table(book.create_sheet("Sources"), ("Item", "Rule or document", "Link"), sources, (24, 110, 60))
    return _save(book)
