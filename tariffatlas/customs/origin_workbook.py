"""The USMCA origin check as an Excel workbook whose tests are live formulas, for a broker documenting a claim.

A reviewer of a USMCA claim wants to recalculate it, not to trust a page. The workbook lays the check out
the way Chapter 4 of the agreement runs it, each step a formula over named inputs (filled light yellow,
blue type):

    Origin check    the good's code, its transaction value, total cost and excluded costs, the 10% of
                    de minimis and an Accumulation switch; one row per material listed, with its code,
                    value and the country it originates in, if any. A material marked CA, MX or US
                    counts as originating when Accumulation is 1 (Article 4.11.2):
                        originating = IF(AND(Accumulation=1, party<>""), 1, 0)
                    A material bought from a supplier carries the supplier's figures (Article 4.11.3):
                        in region  = IF(OR(supplier="CA", supplier="MX", supplier="US"), 1, 0)
                        moved      = IF(AND(originating=0, in region=1, ISNUMBER(supplier's VNM)),
                                        MAX(value - supplier's VNM, 0), 0)
                    VNM = the materials not counted as originating, plus any value given no code, less
                    the production moved (Supplier_production_moved);
                    RVC by transaction value (TV - VNM) / TV and by net cost (NC - VNM) / NC, with
                    NC = total cost - excluded costs; de minimis limit = 10% x MAX(TV, total cost).
    Way 1, Way 2    one sheet per way the rule offers ("; or" in the annex). Per material:
                        excepted   OR over the codes the rule excepts, as text comparisons on the
                                   code's first digits (a Party-specific item: COUNTIF over its US
                                   lines on the Items sheet)
                        allowed    OR over the codes the rule lets a material come from anyway
                        shift      the material's chapter, heading or subheading differs from the
                                   good's: LEFT(code, n) <> LEFT(Good_code, n); for "any other tariff
                                   item" under a Party-specific item, COUNTIF(the item's lines, code) = 0
                        passes     IF(originating, 1, IF(excepted, 0, IF(allowed, 1, shift)))
                    then the value that fails, de minimis (no more than the limit, no failing material
                    Annex 4-A excludes), or for a textile good de minimis by weight (Article 4.12.4 sends
                    it to Articles 6.1.2 and 6.1.3), switched on by Textile_good:
                        weight that fails  = SUM of the failing materials' weights
                        weight saves       = IF(AND(Textile_good=1, every failing material weighed,
                                                weight that fails <= 10% x Component_weight,
                                                elastomeric weight that fails <= 7% x Component_weight), 1, 0)
                        De minimis saves   = IF(Textile_good=1, weight saves, the value test)
                    the weights, the component's weight and the two percentages are named inputs; the rule's regional value content
                    thresholds where the way asks for them (not needed when VNM is within the limit,
                    Article 4.12.3), and whether the way is met.
    Items           the US lines Section C of Annex 4-B gives each Party-specific item the check uses, and
                    the lines of today those no longer in the schedule were renumbered to, each item a
                    named range.
    Concordance     the 33 US lines of Section C no longer in the schedule, each with the lines of today it
                    ends on through the USITC change records (one row per pair, 48), the path, the record's
                    entries and the rule a good of that line takes. The Origin check's rule cell looks the
                    good's line up there:
                        Rule_applied = IF(COUNTIF(Concordance_today, LEFT(Good_code,8))>0,
                                          INDEX(Concordance_rule, MATCH(LEFT(Good_code,8), Concordance_today, 0)),
                                          the rule of a line Section C prints, or of the subheading)
                    and a cell says whether the way sheets apply that rule, so a reviewer who types another
                    code sees when they no longer fit.
    Automotive      for a passenger vehicle or light truck, the four tests of the Appendix to Annex 4-B, each a
                    formula over named inputs: RVC_met (RVC_net_cost of this sheet >= Vehicle_RVC_threshold),
                    Core_parts_met (every core part's (NC - VNM) / NC >= Core_part_threshold, or the super-core's,
                    a battery of 8507.60 left out), Steel_aluminum_met (both shares >= 70%) and LVC_met
                    (Material_points + MIN(technology share, 10%) + assembly credit >= LVC_threshold, with
                    Material_points >= LVC_material_threshold, purchases counted only from plants paying at least
                    High_wage_rate); the thresholds that differ for a light truck are IF formulas on Vehicle_type.
    Sources         the rule's words, Section A(a) and (c) of the annex when an item's rule applies, the
                    item's row of Section C (or, for the three items Section C leaves out, the passage of
                    General Note 11 that gives their lines), Articles 4.11 and 4.12, Articles 6.1.2 and 6.1.3
                    for a textile good, and the Annex 4-A exclusions found.

KORUS and CAFTA-DR. The same sheets, with each agreement's own terms (tariff_shift.TERMS): the value is the adjusted
value (Adjusted_value), de minimis is 10% of it alone (KORUS Article 6.6.1, CAFTA-DR Article 4.6.1):
    De_minimis_limit = De_minimis_percent x Adjusted_value
the exclusions are those of KORUS Annex 6-B or CAFTA-DR Annex 4.6 (Exceptions_name_good in place of
Annex_4A_names_good), the content is RVC_build_down = (AV - VNM) / AV and RVC_build_up = VOM / AV (and net cost for
the KORUS rules that allow it), and a way that asks for it always needs it (Value content needed = 1: neither
agreement waives it as USMCA Article 4.12.3 does). A CAFTA-DR textile or apparel good is weighed under Article 3.25.7
(10% of the component that determines its classification) and 3.25.8 (Elastomeric_limit_percent is 0: no
non-originating elastomeric yarn), a KORUS one under Article 4.2.7 (7% of that component, and no non-originating
elastomeric yarn), its rule from Annex 4-A. For a textile good a De minimis sheet sets out, for each way read, every
material line by line:
    Fails the way      = 1 - the way sheet's Passes
    Weight that fails  = the way sheet's weight that fails (0 for a material that passes)
    Share              = IF(Component_weight>0, weight that fails / Component_weight, 0)
then the shares added (DM_Way1_Share), the test (DM_Way1_Saves: the share no more than Weight_de_minimis_percent, no
elastomeric weight that fails, every failing material weighed) and a check that it agrees with the way sheet's own
weight test, under the article's words quoted from the stored text. There are no Items or Concordance sheets: neither agreement's national lines for
its Party-specific tariff items are stored, so an item is matched on its subheading. The Accumulation switch is live
as under USMCA: column D of each material names the Party it originates in, typed from the list Cumulation_parties
(column N: KR and US under KORUS Article 6.5.1; US, CR, DO, SV, GT, HN and NI under CAFTA-DR Article 4.5.1), which a
list validation holds it to; under CAFTA-DR CA and MX follow as Appendix_4_1_B_countries, counted for a good of
chapter 62 only (Appendix 4.1-B):
    originating = IF(AND(Accumulation=1, party<>"", OR(COUNTIF(Cumulation_parties, party)>0,
                                                       AND(LEFT(Good_code,2)="62",
                                                           COUNTIF(Appendix_4_1_B_countries, party)>0))), 1, 0)
and column M says which article counted it. The Sources sheet quotes the rule, the de minimis article, the
accumulation article (and for chapter 62 Appendix 4.1-B with its footnote's dates) and the exclusions found from
data/fta_origin/texts.jsonl.

A KORUS or CAFTA-DR good whose bought-in yarns were traced to their supplier's fibers (customs/yarn_suppliers.py)
gets a Suppliers sheet: one row per yarn, its fibers below, where each was spun or formed tested against the list of
the Parties (COUNTIF over Supplier_parties), the fibers that fail the yarn's own rule added up and weighed against
Yarn_weight_percent (7% under KORUS Article 4.2.7, 10% under CAFTA-DR Article 3.25.7), and the yarn's origin; the
Origin check counts a yarn as originating when its row there does, so changing a fiber's country changes the good's
verdict. A material marked "originating" with no supplier keeps the mark (Found by: typed). A good whose bought-in
fabrics were traced to their supplier's yarns (customs/fabric_suppliers.py) gets a Fabric suppliers sheet too: one row
per fabric, its yarns below, each yarn's origin read from its own row of the Suppliers sheet (where the yarns of the
fabric follow the good's yarns, each with its fibers or its typed origin), the yarns that fail the fabric's rule added
up and weighed against Fabric_weight_percent, and the fabric's origin, which the Origin check counts:
    Traced origin = IF(Made in a Party = 0, 0, IF(Rule read = 0, "", IF(Yarns that fail = 0, 1,
                    IF(AND(Fabric weight > 0, Unweighed and fail = 0,
                           ROUND(Weight that fails / Fabric weight, 9) <= Fabric_weight_percent), 1, 0))))
so a reviewer who changes where a fiber of a yarn of the fabric was grown sees the yarn, the fabric and the good change.

What the formulas cannot decide stays an input the app filled in, and says so: whether Annex 4-A excludes
a material, whether a condition of the rule no code can settle holds, and a way whose words the program
could not read (0 until a reader decides).
"""
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

from ..sources import usmca
from . import automotive, korus_textiles, tariff_shift
from .workbook import BOLD, INPUT_LEGEND, MONEY, PERCENT, PLAIN, TITLE, _input, _name, _save, _text

KG = "0.000##"

CHECK = "Origin check"
ITEMS = "Items"
CONCORDANCE = "Concordance"
SOURCES = "Sources"
FIRST_MATERIAL_ROW = 16
SECTION_A = ("(a) the tariff items referred to in this Annex, shown generically in this Annex by eight-digit numbers "
             "comprised of six numeric and two alpha characters, refer to the Party-specific tariff items shown in "
             "the table following Section B of this Annex;",
             "(c) a rule applicable to a tariff item shall take precedence over a rule applicable to the heading or "
             "subheading which is parent to that tariff item;")
SHIFT_DIGITS = {"chapter": 2, "heading": 4, "subheading": 6, "tariff item": 8}


def _quoted(value):
    return '"%s"' % str(value).replace('"', '""')


def _formula(cell, text, number_format=None):
    cell.value, cell.font = text, PLAIN
    if number_format:
        cell.number_format = number_format
    return cell


def _range_test(code_cell, low, high, item_names):
    """A formula condition: is the code in the annex's range low-high (digits, or a Party-specific item)?"""
    if not low.isdigit():
        if low in item_names:
            return 'IF(LEN(%s)>=8,COUNTIF(%s,LEFT(%s,8))>0,LEFT(%s,6)=%s)' % (
                code_cell, item_names[low], code_cell, code_cell, _quoted(low[:6]))
        return "LEFT(%s,6)=%s" % (code_cell, _quoted(low[:6]))
    size = len(low)
    if low == high:
        return "LEFT(%s,%d)=%s" % (code_cell, size, _quoted(low))
    return "AND(LEFT(%s,%d)>=%s,LEFT(%s,%d)<=%s)" % (code_cell, size, _quoted(low), code_cell, size, _quoted(high))


def _either(conditions):
    if not conditions:
        return "0"
    return "IF(%s,1,0)" % (conditions[0] if len(conditions) == 1 else "OR(%s)" % ",".join(conditions))


def _shift_test(alternative, rule, code_cell, good_item, item_names):
    shift = alternative.shift
    if shift is None:
        return "0" if (alternative.also_from or alternative.within) else "1"
    if shift == "group":
        size = len(rule.first)
        return "IF(OR(LEFT(%s,%d)<%s,LEFT(%s,%d)>%s),1,0)" % (code_cell, size, _quoted(rule.first), code_cell, size,
                                                              _quoted(rule.last))
    if shift == "tariff item" and good_item is not None:
        return "IF(COUNTIF(%s,LEFT(%s,8))=0,1,0)" % (item_names[good_item.item], code_cell)
    size = SHIFT_DIGITS[shift]
    return "IF(LEFT(%s,%d)<>LEFT(Good_code,%d),1,0)" % (code_cell, size, size)


def _described_test(alternative, code_cell, name_cell):
    """Formula conditions for the codes an amended way lets a material come from only when it is the good described
    (rule_amendments: "cuprammonium rayon yarn of subheading 5403.39"): the code in the range and the word in the
    material's name."""
    return ["AND(%s,ISNUMBER(SEARCH(%s,%s)))" % (_range_test(code_cell, low, high, {}), _quoted(word), name_cell)
            for low, high, word in getattr(alternative, "described_from", ())]


def _within_test(alternative, rule, code_cell):
    if alternative.within == "subheading":
        return ["LEFT(%s,6)=LEFT(Good_code,6)" % code_cell]
    if alternative.within == "heading":
        return ["LEFT(%s,4)=LEFT(Good_code,4)" % code_cell]
    if alternative.within == "group":
        size = len(rule.first)
        return ["AND(LEFT(%s,%d)>=%s,LEFT(%s,%d)<=%s)" % (code_cell, size, _quoted(rule.first), code_cell, size,
                                                         _quoted(rule.last))]
    return []


def _row(sheet, row, label, note=""):
    sheet.cell(row, 1, label).font = PLAIN
    if note:
        _text(sheet.cell(row, 3), note).font = PLAIN
    return sheet.cell(row, 2)


EXCEPTIONS_NAMES = {"USMCA": "Annex_4A_names_good", "KORUS": "Annex_6B_names_good", "CAFTA-DR": "Annex_4_6_names_good"}


def origin_workbook(store, result):
    """Bytes of the .xlsx for one origin check. result: web.origin_pages.assess(...) of a good with its code, under
    USMCA, KORUS or CAFTA-DR."""
    shift = result["shift"]
    agreement = result["code"]
    if shift is None and result.get("set") is not None:
        return _set_workbook(store, result)
    if agreement != "USMCA":
        return _fta_workbook(store, result)
    book = Workbook()
    check = book.active
    check.title = CHECK
    materials = list(result["materials"]) + list(result["accumulated"])
    moved = sum(m.value for m in result["accumulated"])
    costs = result["costs"]
    lines = tariff_shift.item_lookup(store.book)

    # Items the formulas look up: the good's own item and every item a way excepts or allows.
    wanted = []
    if shift.item is not None:
        wanted.append(shift.item.item)
    for rule_result in shift.rules:
        for r in rule_result.results:
            for low, _ in tuple(r.alternative.except_from) + tuple(r.alternative.also_from):
                if not low.isdigit() and low not in wanted and lines(low):
                    wanted.append(low)
    items_sheet = book.create_sheet(ITEMS)
    item_names = _items_sheet(book, items_sheet, store, wanted)
    _concordance_sheet(book, book.create_sheet(CONCORDANCE), store)

    check.column_dimensions["A"].width = 44
    check.column_dimensions["B"].width = 18
    check.column_dimensions["C"].width = 70
    rules = ", ".join(r.rule.printed for r in shift.rules) or "no rule found"
    check["A1"] = "USMCA origin check: %s, rule %s" % (tariff_shift.dotted(shift.good), rules)
    check["A1"].font = TITLE
    check["A2"] = INPUT_LEGEND
    check["A2"].font = PLAIN
    inputs = [
        ("Good_code", "Good's HTS code (digits)", shift.good, None, "the US line the good is classified in"),
        ("Transaction_value", "Transaction value (TV), US dollars", costs.value, MONEY,
         "adjusted to exclude international shipping (Article 4.12.1(a))"),
        ("Total_cost", "Total cost, US dollars (0: not given)", costs.total_cost or 0, MONEY, "for net cost and de minimis"),
        ("Excluded_costs", "Of which excluded from net cost", costs.excluded_costs, MONEY,
         "sales promotion, royalties, shipping and packing, non-allowable interest"),
        ("Originating_other", "Other originating materials (VOM), US dollars", costs.originating - moved, MONEY,
         "originating materials not listed below"),
        ("Unlisted_non_originating", "Non-originating materials without a code", result["unlisted"], MONEY,
         "they cannot be shown to make a change, so they always fail the shift"),
        ("De_minimis_percent", "De minimis (Article 4.12)", tariff_shift.DE_MINIMIS / 100, PERCENT,
         "of the transaction value or the total cost"),
        ("Accumulation", "Accumulation (1 or 0)", 1 if result["accumulate"] else 0, None,
         "1: a material marked CA, MX or US counts as originating (Article 4.11.2)"),
        ("Annex_4A_names_good", "Annex 4-A names goods of this code (1 or 0)",
         1 if store.book.de_minimis_goods(shift.good) else 0, None,
         "filled in by the app; then de minimis cannot save materials without a code"),
    ]
    row = 4
    for name, label, value, number_format, note in inputs:
        cell = _input(_row(check, row, label, note), value, number_format)
        _name(book, name, check, cell.coordinate)
        row += 1
    textile = _formula(_row(check, row, "Textile or apparel good (1 or 0)",
                            "chapters 50 to 63 and heading 96.19: de minimis by weight (Article 4.12.4, Articles "
                            "6.1.2 and 6.1.3), in place of the value test"),
                       '=IF(OR(AND(LEFT(Good_code,2)>="50",LEFT(Good_code,2)<="63"),LEFT(Good_code,4)="9619"),1,0)')
    _name(book, "Textile_good", check, textile.coordinate)

    # De minimis by weight, beside the inputs above: used only when Textile_good is 1.
    check.column_dimensions["E"].width = 44
    check.column_dimensions["F"].width = 14
    check.column_dimensions["G"].width = 60
    check["E3"] = "De minimis by weight (textile and apparel goods)"
    check["E3"].font = BOLD
    paragraph = shift.textile_paragraph
    weights = [
        ("Component_weight", "Weight of the %s, kg" % ("good" if paragraph == 2 else "component that determines "
                                                        "classification"),
         shift.weight or 0, KG, "Article 6.1.%d; 0: not given, then de minimis cannot save a failing material" % paragraph),
        ("Weight_de_minimis_percent", "De minimis by weight", tariff_shift.WEIGHT_DE_MINIMIS / 100, PERCENT,
         "of that weight: the failing materials may weigh no more"),
        ("Elastomeric_limit_percent", "Of which elastomeric content at most", tariff_shift.ELASTOMERIC_LIMIT / 100,
         PERCENT, "of that weight"),
    ]
    for offset, (name, label, value, number_format, note) in enumerate(weights):
        check.cell(4 + offset, 5, label).font = PLAIN
        cell = _input(check.cell(4 + offset, 6), value, number_format)
        _text(check.cell(4 + offset, 7), note).font = PLAIN
        _name(book, name, check, cell.coordinate)

    header = ("Material", "Code (digits)", "Value, US dollars", "Originates in (CA, MX, US)",
              "Counted as originating", "Non-originating value", "Originating value", "Annex 4-A excludes (1 or 0)",
              "Annex 4-A's words", "Weight, kg (textile goods)", "Elastomeric (1 or 0)",
              "Supplier produced it in (CA, MX, US or another country)", "Supplier's non-originating materials, US dollars",
              "Supplier in the region (1 or 0)", "Moved out of VNM (Article 4.11.3)", "Non-originating value after 4.11.3")
    row = FIRST_MATERIAL_ROW - 1
    for col, text in enumerate(header, 1):
        check.cell(row, col, text).font = BOLD
    for col in "LMNOP":
        check.column_dimensions[col].width = 20
    first = FIRST_MATERIAL_ROW
    for index, m in enumerate(materials):
        r = first + index
        _input(check.cell(r, 1), m.name or tariff_shift.dotted(m.code))
        _input(check.cell(r, 2), m.code)
        _input(check.cell(r, 3), m.value, MONEY)
        _input(check.cell(r, 4), m.party)
        _formula(check.cell(r, 5), '=IF(AND(Accumulation=1,D%d<>""),1,0)' % r)
        _formula(check.cell(r, 6), "=C%d*(1-E%d)" % (r, r), MONEY)
        _formula(check.cell(r, 7), "=C%d*E%d" % (r, r), MONEY)
        excluded = store.book.de_minimis_exceptions(m.code, shift.good)
        _input(check.cell(r, 8), 1 if excluded else 0)
        _text(check.cell(r, 9), " ".join("Annex 4-A %s: %s" % (letter, quote) for letter, quote in excluded)
              or "not excluded").font = PLAIN
        _input(check.cell(r, 10), m.weight, KG)
        _input(check.cell(r, 11), 1 if m.elastomeric else 0)
        # Article 4.11.3: a supplier in the region with its own figures leaves only its non-originating materials in VNM.
        _input(check.cell(r, 12), m.supplier)
        _input(check.cell(r, 13), m.supplier_vnm, MONEY)
        _formula(check.cell(r, 14), '=IF(OR(L{0}="CA",L{0}="MX",L{0}="US"),1,0)'.format(r))
        _formula(check.cell(r, 15), "=IF(AND(E{0}=0,N{0}=1,ISNUMBER(M{0})),MAX(C{0}-M{0},0),0)".format(r), MONEY)
        _formula(check.cell(r, 16), "=F%d-O%d" % (r, r), MONEY)
    last = first + max(len(materials), 1) - 1
    row = last + 2
    totals = [
        ("Non_originating_before_4_11_3", "Non-originating materials before Article 4.11.3",
         "=SUM(F%d:F%d)+Unlisted_non_originating" % (first, last), MONEY,
         "every non-originating material at its full value"),
        ("Supplier_production_moved", "Production in the region moved out of VNM (Article 4.11.3)",
         "=SUM(O%d:O%d)" % (first, last), MONEY,
         "a material's value less its supplier's non-originating materials, for a supplier in CA, MX or US"),
        ("Non_originating_total", "Non-originating materials (VNM)",
         "=Non_originating_before_4_11_3-Supplier_production_moved", MONEY,
         "materials counted as originating are left out; the shift test still takes each material at its full value"),
        ("Originating_total", "Originating materials (VOM)", "=Originating_other+SUM(G%d:G%d)" % (first, last), MONEY, ""),
        ("Net_cost", "Net cost (NC)", "=IF(Total_cost>0,Total_cost-Excluded_costs,0)", MONEY, "total cost less excluded costs"),
        ("De_minimis_limit", "De minimis limit, US dollars", "=De_minimis_percent*MAX(Transaction_value,Total_cost)", MONEY,
         "Article 4.12.1: the higher of 10% of TV and 10% of total cost"),
        ("RVC_transaction_value", "Regional value content, transaction value method",
         "=(Transaction_value-Non_originating_total)/Transaction_value", PERCENT, "(TV - VNM) / TV"),
        ("RVC_net_cost", "Regional value content, net cost method",
         "=IF(Net_cost>0,(Net_cost-Non_originating_total)/Net_cost,0)", PERCENT, "(NC - VNM) / NC; 0 when no total cost"),
    ]
    for name, label, text, number_format, note in totals:
        cell = _formula(_row(check, row, label, note), text, number_format)
        _name(book, name, check, cell.coordinate)
        row += 1

    # The rule the good's line takes: a lookup over the Concordance sheet for a line renumbered since Section C.
    row += 1
    check.cell(row, 1, "The rule of the good's line (Annex 4-B, Section A(c))").font = BOLD
    row += 1
    expected, fallback = _rule_words(shift)
    lookup = "MATCH(LEFT(Good_code,8),Concordance_today,0)"
    lookups = [
        ("Concordance_hits", "Section C lines renumbered to the good's line",
         "=COUNTIF(Concordance_today,LEFT(Good_code,8))", "rows of the Concordance sheet whose line of today it is"),
        ("Section_C_line", "Section C line it was",
         '=IF(Concordance_hits>0,INDEX(Concordance_section_c,%s),"none: not a renumbered line")' % lookup, ""),
        ("Renumbering_path", "Renumbering path (USITC change records)",
         '=IF(Concordance_hits>0,INDEX(Concordance_path,%s),"none")' % lookup, "revision, effective date, change"),
        ("Rule_applied", "Rule applied",
         "=IF(Concordance_hits>0,INDEX(Concordance_rule,%s)&IF(Concordance_hits>1,\" (and another item's rule: see "
         "the Concordance sheet)\",\"\"),%s)" % (lookup, _quoted(fallback)),
         "Section A(c): an item's rule takes precedence over its subheading's"),
    ]
    for name, label, text, note in lookups:
        cell = _formula(_row(check, row, label, note), text)
        _name(book, name, check, cell.coordinate)
        row += 1
    _text(_row(check, row, "Rule the way sheets apply"), expected).font = PLAIN
    row += 1
    match = _formula(_row(check, row, "Way sheets fit the rule applied (1 or 0)",
                          "0 when the good's code was changed to a line of another rule: export the check again"),
                     "=IF(Rule_applied=%s,1,0)" % _quoted(expected))
    _name(book, "Way_sheets_fit", check, match.coordinate)
    row += 1

    # One sheet per way, then the verdict of each rule on the first sheet.
    row += 1
    check.cell(row, 1, "Ways to qualify (any one is enough)").font = BOLD
    row += 1
    several = len(shift.rules) > 1
    for rule_number, rule_result in enumerate(shift.rules, 1):
        met_names, unread = [], []
        for r in rule_result.results:
            way = r.alternative.position
            title = ("Rule %d way %d" % (rule_number, way)) if several else "Way %d" % way
            prefix = title.replace(" ", "")
            sheet = book.create_sheet(title)
            met = _way_sheet(book, sheet, prefix, rule_result.rule, r, materials, first, shift, item_names, lines)
            met_names.append(met)
            if r.status == "unread":
                unread.append(way)
            _row(check, row, "%s: %s" % (title, r.alternative.text[:120]))
            _formula(check.cell(row, 2), "=%s" % met)
            _text(check.cell(row, 3), "1: met").font = PLAIN
            row += 1
        fallback = ("cannot be decided here: read way %s by hand" % ", ".join(map(str, unread))) if unread \
            else "does not meet"
        condition = met_names[0] + "=1" if len(met_names) == 1 else "OR(%s)" % ",".join(n + "=1" for n in met_names)
        verdict = _formula(_row(check, row, "Verdict%s" % (" (%s)" % rule_result.rule.scope if rule_result.rule.scope else ""),
                                "the good meets the product-specific rule %s if any way is met" % rule_result.rule.printed),
                           '=IF(%s,"meets",%s)' % (condition, _quoted(fallback)))
        verdict.font = BOLD
        name = "Verdict" if not several else "Verdict_rule_%d" % rule_number
        _name(book, name, check, verdict.coordinate)
        row += 1
    if not shift.rules:
        _row(check, row, "Verdict", "No rule of Annex 4-B was found for this code; only the value content is shown.")
        row += 1

    if result.get("vehicle") is not None:
        automotive_sheet(book, book.create_sheet(AUTOMOTIVE), store, result["vehicle"])
    _sources_sheet(book.create_sheet(SOURCES), store, shift, materials)
    if result.get("vehicle") is not None:
        sources = book[SOURCES]
        row = sources.max_row + 1
        sources.cell(row, 1, "Appendix as stored").font = BOLD
        _text(sources.cell(row, 2), "data/usmca/appendix_automotive.txt (Articles 1, 3, 6 and 7 and Tables A.1 and A.2 "
                                    "of the Appendix to Annex 4-B), from %s; the thresholds are the dbt seed "
                                    "warehouse/seeds/automotive_thresholds.csv" % usmca.PDF_URL).font = PLAIN
    order = {CHECK: 0, AUTOMOTIVE: 0.5, ITEMS: 2, CONCORDANCE: 3, SOURCES: 4}
    book._sheets.sort(key=lambda ws: order.get(ws.title, 1))
    return _save(book)


def _rule_words(shift):
    """(the rule the way sheets apply, in the words of the Concordance sheet's rule column; the rule cell's value for
    a line no Section C line was renumbered to)."""
    def item_rule(item):
        return "rule of tariff item %s" % item.printed
    if shift.applying and shift.paths:
        expected = item_rule(shift.applying[0]) + (
            " (and another item's rule: see the Concordance sheet)" if len(shift.applying) > 1 else "")
    elif shift.applying:
        expected = item_rule(shift.applying[0]) + " (Section C prints the line)"
    elif shift.rules:
        expected = "rule of " + ", ".join(r.rule.printed for r in shift.rules)
    else:
        expected = "no rule of Annex 4-B found"
    if shift.applying and not shift.paths:
        fallback = expected
    elif shift.paths or shift.displaced:
        fallback = "rule of " + ", ".join(r.printed for r in shift.displaced) if shift.displaced else "no rule of Annex 4-B found"
    else:
        fallback = expected
    return expected, fallback


def _concordance_sheet(book, sheet, store):
    """Every Section C line no longer in the schedule with each line of today it ends on; columns D (today's line),
    C (Section C line), F (path) and J (rule applied) are the named ranges the Origin check looks up."""
    header = ("Tariff item", "Description (Section C)", "Section C US line (digits)", "Line of today (digits)",
              "Steps", "Path (revision, effective date, what it did)", "Which goods of the old line",
              "Today's line also holds", "Change records' entries (data/hts/change_records/)", "Rule applied")
    for col, text in enumerate(header, 1):
        sheet.cell(1, col, text).font = BOLD
    for col, width in zip("ABCDEFGHIJ", (12, 40, 14, 14, 6, 60, 30, 40, 80, 40)):
        sheet.column_dimensions[col].width = width
    rows = store.book.concordance_rows()
    for index, (item, printed, description, step, has_rule) in enumerate(rows, 2):
        values = (printed, description, step.section_c_line, step.line, step.steps, step.path, step.share,
                  step.holds_more, step.entries,
                  "rule of tariff item %s" % printed if has_rule else
                  "the subheading's rule (the annex prints no rule for %s itself)" % printed)
        for col, value in enumerate(values, 1):
            cell = sheet.cell(index, col, value) if col == 5 else _text(sheet.cell(index, col), value)
            cell.font = PLAIN
    last = len(rows) + 1
    for name, col in (("Concordance_section_c", "C"), ("Concordance_today", "D"), ("Concordance_path", "F"),
                      ("Concordance_rule", "J")):
        book.defined_names[name] = DefinedName(name, attr_text="'%s'!$%s$2:$%s$%d" % (sheet.title, col, col, last))
    note = sheet.cell(last + 2, 1, "The table of Section C names US lines of an older schedule; these are the 33 no "
                                   "longer in it, followed through the USITC change records "
                                   "(warehouse/seeds/section_c_concordance.csv, one row per step there). A split line "
                                   "has a row per line of today; two items merged into one line have a row each.")
    note.font = PLAIN


def _items_sheet(book, sheet, store, wanted):
    """One block per item: its US lines in column C, each block a named range Item_<digits and letters>."""
    for col, text in enumerate(("Tariff item", "Description (Section C)", "US line (digits)", "As printed",
                                "Still in the stored schedule", "Where the lines come from"), 1):
        sheet.cell(1, col, text).font = BOLD
    sheet.column_dimensions["B"].width = 60
    sheet.column_dimensions["F"].width = 60
    names, row = {}, 2
    for item in wanted:
        found = store.book.origin_items(item=item)
        if not found:
            continue
        entry = found[0]
        start = row
        for line in entry.us_lines:
            _text(sheet.cell(row, 1), entry.printed).font = PLAIN
            if row == start:
                _text(sheet.cell(row, 2), entry.description).font = PLAIN
                sheet.cell(row, 2).alignment = Alignment(wrap_text=True)
                _text(sheet.cell(row, 6), entry.lines_from).font = PLAIN
            _text(sheet.cell(row, 3), line.line).font = PLAIN
            _text(sheet.cell(row, 4), line.printed + (" (ex.: part of the line)" if line.partial else "")).font = PLAIN
            _text(sheet.cell(row, 5), "yes" if line.in_schedule else "no: renumbered, see the rows below").font = PLAIN
            row += 1
            for step in line.today:
                _text(sheet.cell(row, 1), entry.printed).font = PLAIN
                _text(sheet.cell(row, 3), step.line).font = PLAIN
                _text(sheet.cell(row, 4), "%s (today's line of %s)" % (step.printed, line.printed)).font = PLAIN
                _text(sheet.cell(row, 5), "yes: " + step.path).font = PLAIN
                row += 1
        name = "Item_%s" % item
        book.defined_names[name] = DefinedName(name, attr_text="'%s'!$C$%d:$C$%d" % (sheet.title, start, row - 1))
        names[item] = name
        row += 1
    note = sheet.cell(row + 1, 1, "Annex 4-B, Section C (Revised Tariff Items, HS 2012): the US lines each Party-specific "
                                  "tariff item stands for, and below a line no longer in the schedule the lines of "
                                  "today the USITC change records renumbered it to (the Concordance sheet). Three items "
                                  "the rules name are not in the table (8483.50.aa, 8529.90.cc, 8702.90.bb); their lines "
                                  "are those HTSUS General Note 11 prints, quoted on the Sources sheet.")
    note.font = PLAIN
    return names


def _way_sheet(book, sheet, prefix, rule, result, materials, first, shift, item_names, lines, agreement="USMCA",
               layout=None):
    """Write one way's tests; returns the defined name of the cell that says whether it is met (1 or 0). layout, a
    dict, gets the row of the first material ('top'), for the De minimis sheet."""
    terms = tariff_shift.TERMS[agreement]
    alternative = result.alternative
    good_item = shift.item
    sheet.column_dimensions["A"].width = 30
    sheet.column_dimensions["L"].width = 80
    sheet["A1"] = "%s of rule %s%s" % (prefix.replace("Way", "Way ").replace("Rule", "Rule "), rule.printed,
                                        ": " + rule.scope if rule.scope else "")
    sheet["A1"].font = TITLE
    _text(sheet["A2"], "The rule's words: “%s”" % alternative.text).font = PLAIN
    sheet["A2"].alignment = Alignment(wrap_text=True)
    sheet["A3"] = ("Change asked: %s" % (alternative.shift or "none")) + (
        "; within the good's own %s allowed" % alternative.within if alternative.within else "")
    sheet["A3"].font = PLAIN
    names = {}

    def named(label, ref_row, value_or_formula, number_format=None, as_input=False, note=""):
        sheet.cell(ref_row, 1, label).font = PLAIN
        cell = sheet.cell(ref_row, 2)
        if as_input:
            _input(cell, value_or_formula, number_format)
        else:
            _formula(cell, value_or_formula, number_format)
        if note:
            _text(sheet.cell(ref_row, 3), note).font = PLAIN
        name = "%s_%s" % (prefix, label.split(" (")[0].replace(" ", "_").replace(",", "").replace("-", "_"))
        _name(book, name, sheet, cell.coordinate)
        names[label] = name
        return name

    thresholds = [("Threshold transaction value", alternative.rvc_transaction_value),
                  ("Threshold net cost", alternative.rvc_net_cost), ("Threshold build up", alternative.rvc_build_up),
                  ("Threshold build down", alternative.rvc_build_down)]
    row = 4
    for label, level in thresholds:
        if level is not None:
            named(label, row, level / 100, PERCENT, as_input=True, note="the rule's threshold")
            row += 1
    caveats = [c for c in result.caveats] + ["Stated by the user on the page: “%s”." % c
                                             for c in getattr(result, "stated", [])]
    if caveats:
        named("Condition holds (1 or 0)", row, 1, as_input=True, note=" ".join(caveats))
        row += 1

    header = ("Material", "Code", "Non-originating value", "Counted as originating", "Excepted by the rule",
              "Allowed by the rule", "Changes classification", "Passes", "Value that fails", "%s excludes" % terms.exceptions,
              "Fails and excluded", "The app's reading", "Weight that fails, kg", "Elastomeric weight that fails, kg",
              "Fails without a weight")
    row += 1
    for col, text in enumerate(header, 1):
        sheet.cell(row, col, text).font = BOLD
    top = row + 1
    if layout is not None:
        layout["top"] = top
    checks = {id(c.material): c for c in result.checks}
    for index, m in enumerate(materials):
        r, source = top + index, first + index
        code = "B%d" % r
        _formula(sheet.cell(r, 1), "='%s'!A%d" % (CHECK, source))
        _formula(sheet.cell(r, 2), "='%s'!B%d" % (CHECK, source))
        _formula(sheet.cell(r, 3), "='%s'!F%d" % (CHECK, source), MONEY)
        _formula(sheet.cell(r, 4), "='%s'!E%d" % (CHECK, source))
        described = _described_test(alternative, code, "A%d" % r)
        excepted = _either([_range_test(code, lo, hi, item_names) for lo, hi in alternative.except_from])
        if described:               # the described good is allowed though its code is excepted ("any other good")
            excepted = "IF(%s,0,%s)" % (described[0] if len(described) == 1 else "OR(%s)" % ",".join(described),
                                        excepted)
        _formula(sheet.cell(r, 5), "=" + excepted)
        _formula(sheet.cell(r, 6), "=" + _either([_range_test(code, lo, hi, item_names) for lo, hi in alternative.also_from]
                                                   + described + _within_test(alternative, rule, code)))
        _formula(sheet.cell(r, 7), "=" + _shift_test(alternative, rule, code, good_item, item_names))
        _formula(sheet.cell(r, 8), "=IF(D%d=1,1,IF(E%d=1,0,IF(F%d=1,1,G%d)))" % (r, r, r, r))
        _formula(sheet.cell(r, 9), "=IF(H%d=1,0,C%d)" % (r, r), MONEY)
        _formula(sheet.cell(r, 10), "='%s'!H%d" % (CHECK, source))
        _formula(sheet.cell(r, 11), "=IF(AND(H%d=0,J%d=1),1,0)" % (r, r))
        reading = checks.get(id(m))
        if reading is None and alternative.parsed:
            reading = tariff_shift.check_material(alternative, rule, shift.good, m, lines, good_item)
        _text(sheet.cell(r, 12), reading.reason if reading else "").font = PLAIN
        weight = "'%s'!J%d" % (CHECK, source)
        _formula(sheet.cell(r, 13), "=IF(H%d=1,0,%s)" % (r, weight), KG)
        _formula(sheet.cell(r, 14), "=IF(AND(H%d=0,'%s'!K%d=1),%s,0)" % (r, CHECK, source, weight), KG)
        _formula(sheet.cell(r, 15), "=IF(AND(H%d=0,NOT(ISNUMBER(%s))),1,0)" % (r, weight))
    bottom = top + max(len(materials), 1) - 1
    row = bottom + 2
    failing = named("Failing value", row, "=SUM(I%d:I%d)+Unlisted_non_originating" % (top, bottom), MONEY,
                    note="materials that do not make the change, and those without a code")
    row += 1
    excluded = named("Failing and excluded", row, "=SUM(K%d:K%d)" % (top, bottom),
                     note="failing materials %s keeps de minimis from saving" % terms.exceptions)
    row += 1
    failing_weight = named("Failing weight", row, "=SUM(M%d:M%d)" % (top, bottom), KG,
                           note="kg of the materials that do not make the change (textile goods)")
    row += 1
    elastic_weight = named("Failing elastomeric weight", row, "=SUM(N%d:N%d)" % (top, bottom), KG,
                           note="kg of those materials marked elastomeric")
    row += 1
    unweighed = named("Failing without a weight", row, "=SUM(O%d:O%d)" % (top, bottom),
                      note="failing materials given no weight: then they cannot be weighed")
    row += 1
    weight_saves = named("Weight de minimis saves", row,
                         "=IF(AND(Textile_good=1,Unlisted_non_originating=0,Component_weight>0,%s=0,"
                         "ROUND(%s,9)<=ROUND(Weight_de_minimis_percent*Component_weight,9),"
                         "ROUND(%s,9)<=ROUND(Elastomeric_limit_percent*Component_weight,9)),1,0)"
                         % (unweighed, failing_weight, elastic_weight),
                         note=WEIGHT_NOTES[agreement])
    row += 1
    de_minimis = named("De minimis saves", row,
                       "=IF(Textile_good=1,%s,IF(AND(OR(Unlisted_non_originating=0,%s=0),%s=0,"
                       "%s<=De_minimis_limit),1,0))" % (weight_saves, EXCEPTIONS_NAMES[agreement], excluded, failing),
                       note=DE_MINIMIS_NOTES[agreement])
    row += 1
    shift_met = named("Shift met", row, "=IF(OR(%s=0,%s=1),1,0)" % (failing, de_minimis),
                      note="every material makes the change, or de minimis forgives those that do not")
    row += 1
    value_parts = []
    if alternative.asks_value_content:
        if terms.waiver:
            needed = named("Value content needed", row, "=IF(Non_originating_total>De_minimis_limit,1,0)",
                           note="Article 4.12.3: not needed when all non-originating materials are within the limit")
        else:
            needed = named("Value content needed", row, "=1",
                           note="%s waives no value content: a way that asks for it always needs it" % agreement)
        row += 1
        if alternative.rvc_transaction_value is not None:
            value_parts.append(named("Transaction value met", row, "=IF(ROUND(RVC_transaction_value,6)>=%s,1,0)"
                                     % names["Threshold transaction value"]))
            row += 1
        if alternative.rvc_net_cost is not None:
            value_parts.append(named("Net cost met", row, "=IF(AND(Net_cost>0,ROUND(RVC_net_cost,6)>=%s),1,0)"
                                     % names["Threshold net cost"]))
            row += 1
        if alternative.rvc_build_up is not None:
            value_parts.append(named("Build up met", row, "=IF(ROUND(RVC_build_up,6)>=%s,1,0)"
                                     % names["Threshold build up"]))
            row += 1
        if alternative.rvc_build_down is not None:
            value_parts.append(named("Build down met", row, "=IF(ROUND(RVC_build_down,6)>=%s,1,0)"
                                     % names["Threshold build down"]))
            row += 1
        value = named("Value content met", row, "=IF(OR(%s=0,%s),1,0)" % (needed, ",".join(p + "=1" for p in value_parts)))
        row += 1
    else:
        value = None
    if result.status == "unread" or not alternative.parsed:
        met = named("Met (1 or 0)", row, 0, as_input=True,
                    note="The program could not read this way (or a material's code is too short for it); a reader "
                         "decides and types 1 if it is met.")
        return met
    parts = ["%s=1" % shift_met] + (["%s=1" % value] if value else []) + (
        ["%s=1" % names["Condition holds (1 or 0)"]] if caveats else [])
    return named("Met", row, "=IF(AND(%s),1,0)" % ",".join(parts), note="1: this way is met")


WEIGHT_NOTES = {
    "USMCA": "Articles 6.1.2 and 6.1.3: no more than 10% of the weight, of which elastomeric content no more than 7% "
             "(the Sources sheet quotes them)",
    "CAFTA-DR": "Article 3.25.7: no more than 10% of the weight of the component that determines classification; "
                "Article 3.25.8: no non-originating elastomeric yarn in it (the Sources sheet quotes them)",
    "KORUS": "Article 4.2.7: no more than 7% of the weight of the component that determines classification, and no "
             "non-originating elastomeric yarn in it (the De minimis and Sources sheets quote it)",
}
# What de minimis by weight of KORUS and CAFTA-DR is called on the Origin check: (article sending the good there, the
# weight's article, the elastomeric words).
WEIGHT_ARTICLES = {
    "KORUS": ("Article 6.6.2 sends it to Article 4.2.7", "Article 4.2.7",
              "Article 4.2.7: elastomeric yarns in that component must be wholly formed and finished in a Party"),
    "CAFTA-DR": ("Article 4.6.2 sends it to Article 3.25.7", "Article 3.25.7",
                 "Article 3.25.8: elastomeric yarns in that component must be wholly formed in a Party"),
}
DE_MINIMIS = "De minimis"
DE_MINIMIS_NOTES = {
    "USMCA": "Article 4.12.1 by value; a textile good by weight instead (Article 4.12.4)",
    "KORUS": "Article 6.6.1: no more than 10% of the adjusted value, unless Annex 6-B excludes the material",
    "CAFTA-DR": "Article 4.6.1: no more than 10% of the adjusted value, unless Annex 4.6 excludes the material; a "
                "textile good by weight instead (Article 4.6.2)",
}


CUMULATION_COLUMN = 14             # column N of the Origin check: the codes of the Parties, a named range


def _cumulation_parties(book, check, agreement):
    """Write the agreement's Parties (their codes, column N) beside the Origin check's inputs as the named range
    Cumulation_parties and, under CAFTA-DR, Canada and Mexico below them as Appendix_4_1_B_countries; returns the list
    validation every material's column D is added to, so that only those codes (or blank) can be typed there."""
    own = tariff_shift.CUMULATION[agreement]
    column = "N"
    check.column_dimensions[column].width = 12
    check.column_dimensions["O"].width = 50
    check.cell(3, CUMULATION_COLUMN, "Parties").font = BOLD
    _text(check.cell(3, CUMULATION_COLUMN + 1), "the Party, and the article that counts a material originating "
                                               "there").font = BOLD
    rows = [(p, tariff_shift.COUNTRIES[p], own) for p in own.parties]
    if agreement == "CAFTA-DR":
        rows += [(p, tariff_shift.COUNTRIES[p], tariff_shift.APPENDIX_4_1_B) for p in tariff_shift.APPENDIX_4_1_B.parties]
    for offset, (code, name, cumulation) in enumerate(rows):
        _input(check.cell(4 + offset, CUMULATION_COLUMN), code)
        _text(check.cell(4 + offset, CUMULATION_COLUMN + 1), "%s (%s%s)" % (
            name, cumulation.article, ", a good of chapter 62 only" if cumulation.chapters else "")).font = PLAIN
    last_own = 3 + len(own.parties)
    book.defined_names["Cumulation_parties"] = DefinedName(
        "Cumulation_parties", attr_text="'%s'!$N$4:$N$%d" % (check.title, last_own))
    if agreement == "CAFTA-DR":
        book.defined_names["Appendix_4_1_B_countries"] = DefinedName(
            "Appendix_4_1_B_countries", attr_text="'%s'!$N$%d:$N$%d" % (check.title, last_own + 1, 3 + len(rows)))
    rule = DataValidation(type="list", formula1="$N$4:$N$%d" % (3 + len(rows)), allow_blank=True,
                          showErrorMessage=True, errorTitle="Not a Party",
                          error="Type the code of a Party to %s from column N, or leave it blank." % agreement)
    check.add_data_validation(rule)
    return rule


def _cumulation_test(agreement, r):
    """The formula condition: accumulation is on and column D of row r names a Party that counts for this good."""
    test = "COUNTIF(Cumulation_parties,D%d)>0" % r
    if agreement == "CAFTA-DR":
        test = 'OR(%s,AND(LEFT(Good_code,2)="62",COUNTIF(Appendix_4_1_B_countries,D%d)>0))' % (test, r)
    return 'AND(Accumulation=1,D%d<>"",%s)' % (r, test)


def _counted_by(agreement, r):
    """The article that counts the material on row r, by formula: '' when accumulation is off or column D is blank."""
    own = tariff_shift.CUMULATION[agreement].article
    other = _quoted("not counted: not a Party for this good")
    if agreement == "CAFTA-DR":
        other = 'IF(AND(LEFT(Good_code,2)="62",COUNTIF(Appendix_4_1_B_countries,D{0})>0),{1},{2})'.format(
            r, _quoted(tariff_shift.APPENDIX_4_1_B.article), other)
    return '=IF(OR(Accumulation=0,D{0}=""),"",IF(COUNTIF(Cumulation_parties,D{0})>0,{1},{2}))'.format(
        r, _quoted(own), other)


def _fta_workbook(store, result):
    """The origin check of a KORUS or CAFTA-DR good (see the module docstring): the Origin check, a sheet per way and
    the Sources sheet."""
    shift, agreement = result["shift"], result["code"]
    terms = tariff_shift.TERMS[agreement]
    book = Workbook()
    check = book.active
    check.title = CHECK
    bought = result.get("bought_in")
    # The bought-in materials counted as originating (yarn_suppliers) are rows too, so that the Suppliers sheet can
    # turn them back into non-originating materials by formula; the VOM typed on the page is entered without them.
    # The materials accumulated on the page are rows too, so that the Accumulation switch can count them or not.
    accumulated = list(result.get("accumulated") or [])
    materials = list(result["materials"]) + accumulated + (list(bought.originating) if bought else [])
    costs = result["costs"]
    moved = (bought.moved if bought else 0.0) + sum(m.value for m in accumulated)
    lines = tariff_shift.no_items()
    check.column_dimensions["A"].width = 44
    check.column_dimensions["B"].width = 18
    check.column_dimensions["C"].width = 70
    rules = ", ".join(r.rule.printed for r in shift.rules) or "no rule found"
    annex = shift.terms.annex           # Annex 4-A for a KORUS textile good
    check["A1"] = "%s origin check: %s, rule %s (%s)" % (agreement, tariff_shift.dotted(shift.good), rules, annex)
    check["A1"].font = TITLE
    check["A2"] = INPUT_LEGEND
    check["A2"].font = PLAIN
    exceptions = EXCEPTIONS_NAMES[agreement]
    inputs = [
        ("Good_code", "Good's HTS code (digits)", shift.good, None, "the US line the good is classified in"),
        ("Adjusted_value", "Adjusted value (AV), US dollars", costs.value, MONEY,
         "the customs value without international shipping: the base of de minimis (%s) and of both formulas"
         % terms.article),
        ("Total_cost", "Total cost, US dollars (0: not given)", costs.total_cost or 0, MONEY,
         "for net cost, which some KORUS rules allow"),
        ("Excluded_costs", "Of which excluded from net cost", costs.excluded_costs, MONEY,
         "sales promotion, royalties, shipping and packing, non-allowable interest"),
        ("Originating_other", "Originating materials (VOM), US dollars", round(costs.originating - moved, 6), MONEY,
         "for the build-up method" + ("; without the accumulated and bought-in materials listed below" if moved
                                      else "")),
        ("Unlisted_non_originating", "Non-originating materials without a code", result["unlisted"], MONEY,
         "they cannot be shown to make a change, so they always fail the shift"),
        ("De_minimis_percent", "De minimis (%s)" % terms.article, tariff_shift.DE_MINIMIS / 100, PERCENT,
         "of the adjusted value"),
        ("Accumulation", "Accumulation (1 or 0)", 1 if result.get("accumulate") else 0, None,
         "1: a material whose column D names a Party counts as originating (%s %s%s)"
         % (agreement, tariff_shift.CUMULATION[agreement].article,
            "; Canada or Mexico for a good of chapter 62 only, Appendix 4.1-B" if agreement == "CAFTA-DR" else "")),
        (exceptions, "%s names goods of this code (1 or 0)" % terms.exceptions,
         1 if store.book.de_minimis_goods(shift.good, agreement) else 0, None,
         "filled in by the app; then de minimis cannot save materials without a code"),
    ]
    row = 4
    for name, label, value, number_format, note in inputs:
        cell = _input(_row(check, row, label, note), value, number_format)
        _name(book, name, check, cell.coordinate)
        row += 1
    sends, weight_article, elastomeric_words = WEIGHT_ARTICLES[agreement]
    textile = _formula(_row(check, row, "Textile or apparel good (1 or 0)",
                            "chapters 50 to 63: de minimis by weight (%s), in place of the value test" % sends),
                       '=IF(AND(LEFT(Good_code,2)>="50",LEFT(Good_code,2)<="63"),1,0)')
    _name(book, "Textile_good", check, textile.coordinate)

    check.column_dimensions["E"].width = 44
    check.column_dimensions["F"].width = 14
    check.column_dimensions["G"].width = 60
    check["E3"] = "De minimis by weight (textile and apparel goods)"
    check["E3"].font = BOLD
    weights = [
        ("Component_weight", "Weight of the component that determines classification, kg", shift.weight or 0, KG,
         "%s; 0: not given, then de minimis cannot save a failing material" % weight_article),
        ("Weight_de_minimis_percent", "De minimis by weight", terms.weight_percent / 100, PERCENT,
         "of that weight: the failing fibers and yarns may weigh no more (%s)" % weight_article),
        ("Elastomeric_limit_percent", "Of which elastomeric yarn at most", 0, PERCENT, elastomeric_words),
    ]
    for offset, (name, label, value, number_format, note) in enumerate(weights):
        check.cell(4 + offset, 5, label).font = PLAIN
        cell = _input(check.cell(4 + offset, 6), value, number_format)
        _text(check.cell(4 + offset, 7), note).font = PLAIN
        _name(book, name, check, cell.coordinate)

    parties = _cumulation_parties(book, check, agreement)
    header = ("Material", "Code (digits)", "Value, US dollars", "Originates in (a Party's code, column N)",
              "Counted as originating", "Non-originating value", "Originating value",
              "%s excludes (1 or 0)" % terms.exceptions, "%s's words" % terms.exceptions, "Weight, kg (textile goods)",
              "Elastomeric (1 or 0)", "Marked short supply (1 or 0)", "Counted by")
    short_supply = agreement == "KORUS" and shift.textile
    row = FIRST_MATERIAL_ROW - 1
    for col, text in enumerate(header, 1):
        check.cell(row, col, text).font = BOLD
    first = FIRST_MATERIAL_ROW
    traced = [f for f in (bought.found if bought else []) if f.material in materials]
    fabrics = [f for f in (bought.fabrics if bought else []) if f.material in materials]
    for index, m in enumerate(materials):
        r = first + index
        _input(check.cell(r, 1), m.name or tariff_shift.dotted(m.code))
        _input(check.cell(r, 2), m.code)
        _input(check.cell(r, 3), m.value, MONEY)
        _input(check.cell(r, 4), m.party)
        parties.add("D%d" % r)
        counted = [_cumulation_test(agreement, r)]
        if short_supply:            # also counted as originating when the Short supply sheet's row counts it
            counted.append("'%s'!I%d=1" % (SHORT_SUPPLY, SHORT_SUPPLY_FIRST_ROW + index))
        found = bought.of(m) if bought else None
        if found is not None:       # or when its row of the Suppliers sheet finds it originating
            counted.append("'%s'!P%d=1" % (SUPPLIERS, SUPPLIERS_FIRST_ROW + traced.index(found)))
        cloth = bought.fabric_of(m) if bought else None
        if cloth is not None:       # or when its row of the Fabric suppliers sheet does
            counted.append("'%s'!O%d=1" % (FABRIC_SUPPLIERS, FABRICS_FIRST_ROW + fabrics.index(cloth)))
        _formula(check.cell(r, 5), "=IF(%s,1,0)" % (counted[0] if len(counted) == 1 else "OR(%s)" % ",".join(counted)))
        _formula(check.cell(r, 6), "=C%d*(1-E%d)" % (r, r), MONEY)
        _formula(check.cell(r, 7), "=C%d*E%d" % (r, r), MONEY)
        _input(check.cell(r, 12), 1 if m.short_supply else 0)
        _formula(check.cell(r, 13), _counted_by(agreement, r))
        excluded = store.book.de_minimis_exceptions(m.code, shift.good, agreement)
        _input(check.cell(r, 8), 1 if excluded else 0)
        _text(check.cell(r, 9), " ".join("%s %s: %s" % (terms.exceptions, letter, quote) for letter, quote in excluded)
              or "not excluded").font = PLAIN
        _input(check.cell(r, 10), m.weight, KG)
        _input(check.cell(r, 11), 1 if m.elastomeric else 0)
    last = first + max(len(materials), 1) - 1
    row = last + 2
    totals = [
        ("Non_originating_total", "Non-originating materials (VNM)", "=SUM(F%d:F%d)+Unlisted_non_originating" % (first, last),
         MONEY, ""),
        ("Originating_total", "Originating materials (VOM)", "=Originating_other+SUM(G%d:G%d)" % (first, last), MONEY, ""),
        ("Net_cost", "Net cost (NC)", "=IF(Total_cost>0,Total_cost-Excluded_costs,0)", MONEY, "total cost less excluded costs"),
        ("De_minimis_limit", "De minimis limit, US dollars", "=De_minimis_percent*Adjusted_value", MONEY,
         "%s: 10%% of the adjusted value" % terms.article),
        ("RVC_build_down", "Regional value content, build-down method",
         "=(Adjusted_value-Non_originating_total)/Adjusted_value", PERCENT, "(AV - VNM) / AV"),
        ("RVC_build_up", "Regional value content, build-up method", "=Originating_total/Adjusted_value", PERCENT,
         "VOM / AV"),
        ("RVC_net_cost", "Regional value content, net cost method",
         "=IF(Net_cost>0,(Net_cost-Non_originating_total)/Net_cost,0)", PERCENT, "(NC - VNM) / NC; 0 when no total cost"),
    ]
    for name, label, text, number_format, note in totals:
        cell = _formula(_row(check, row, label, note), text, number_format)
        _name(book, name, check, cell.coordinate)
        row += 1

    row += 1
    check.cell(row, 1, "Ways to qualify (any one is enough)").font = BOLD
    row += 1
    several = len(shift.rules) > 1
    ways = []
    for rule_number, rule_result in enumerate(shift.rules, 1):
        met_names, unread = [], []
        for r in rule_result.results:
            way = r.alternative.position
            title = ("Rule %d way %d" % (rule_number, way)) if several else "Way %d" % way
            sheet = book.create_sheet(title)
            layout = {}
            met = _way_sheet(book, sheet, title.replace(" ", ""), rule_result.rule, r, materials, first, shift, {},
                             lines, agreement, layout)
            if r.alternative.parsed and "top" in layout:
                ways.append((title, r, layout["top"]))
            met_names.append(met)
            if r.status == "unread":
                unread.append(way)
            _row(check, row, "%s: %s" % (title, r.alternative.text[:120]))
            _formula(check.cell(row, 2), "=%s" % met)
            _text(check.cell(row, 3), "1: met").font = PLAIN
            row += 1
        fallback = ("cannot be decided here: read way %s by hand" % ", ".join(map(str, unread))) if unread \
            else "does not meet"
        condition = met_names[0] + "=1" if len(met_names) == 1 else "OR(%s)" % ",".join(n + "=1" for n in met_names)
        verdict = _formula(_row(check, row, "Verdict", "the good meets the product-specific rule %s of %s if any way is "
                                                       "met" % (rule_result.rule.printed, annex)),
                           '=IF(%s,"meets",%s)' % (condition, _quoted(fallback)))
        verdict.font = BOLD
        _name(book, "Verdict" if not several else "Verdict_rule_%d" % rule_number, check, verdict.coordinate)
        row += 1
        for choice in rule_result.amendments:
            _row(check, row, "Rule in force on %s" % choice.entered.isoformat(), amendment_words(choice))
            check.cell(row, 2, "amended" if choice.applied else "as printed").font = BOLD
            row += 1
    if not shift.rules:
        _row(check, row, "Verdict", "No rule of %s was found for this code; only the value content is shown." % annex)
    if shift.textile and ways:
        _de_minimis_sheet(book, book.create_sheet(DE_MINIMIS), store, shift, materials, first, ways, agreement)
    if short_supply:
        _short_supply_sheet(book, book.create_sheet(SHORT_SUPPLY), store, shift, materials, first, result)
    if result.get("set") is not None:
        _sets_sheet(book, book.create_sheet(SETS), result["set"])
    if traced or fabrics:
        yarns = [y for f in fabrics for y in f.yarns]
        _suppliers_sheet(book, book.create_sheet(SUPPLIERS), store, traced, agreement, yarns)
        if fabrics:
            _fabric_suppliers_sheet(book, book.create_sheet(FABRIC_SUPPLIERS), fabrics, agreement,
                                    SUPPLIERS_FIRST_ROW + len(traced))
    _fta_sources_sheet(book.create_sheet(SOURCES), store, shift, materials, agreement, result)
    return _save(book)


SUPPLIERS = "Suppliers"
SUPPLIERS_FIRST_ROW = 8
FABRIC_SUPPLIERS = "Fabric suppliers"
FABRICS_FIRST_ROW = 8


def amendment_words(choice):
    """The rule in force on the date of entry, its source and its date, in one line (Origin check sheet)."""
    a = choice.amendment
    proclaimed, dated = a.quote("proclaimed"), a.quote("effective_date")
    return "%s Source of the amended way: Proclamation 10053 (%s, p. %s) and Annex VI of USITC Publication 5060; in " \
           "effect from %s (USTR, %s, p. %s)." % (choice.words, proclaimed.citation if proclaimed else "",
                                                  proclaimed.page if proclaimed else "", a.effective_words,
                                                  dated.citation if dated else "", dated.page if dated else "")


def amendment_rows(choice):
    """Sources sheet rows of one amended way: which way applied on the date of entry, both ways' words and each
    quote behind the amendment with its document and page."""
    a = choice.amendment
    rows = [("Rule in force on %s" % choice.entered.isoformat(), choice.words),
            ("  way %d as USTR prints it" % a.way, a.printed_way_text),
            ("  way %d as amended" % a.way, "%s (from %s)" % (a.amended_way_text, a.effective_words))]
    labels = (("agreement", "KORUS Article 4.2.3"), ("supersedes", "KORUS Article 4.2.5"),
              ("agreed", "Proclamation 10053, paragraph 28"), ("proclaimed", "Proclamation 10053, paragraph (19)"),
              ("proclaimed_date", "Proclamation 10053, paragraph (20)"), ("rule_text", "USITC Pub. 5060, Annex VI"),
              ("effective_when", "Annex VI, when"), ("effective_date", "USTR's notice of the date"),
              ("schedule_today", "HTSUS General Note 33(o) today"))
    for role, label in labels:
        q = a.quote(role)
        if q is not None:
            rows.append(("  " + label, "“%s” (%s, %s%s)" % (q.quote, q.citation, "p. " if q.page.isdigit() else "",
                                                           q.page)))
    rows.append(("  As stored", "data/fta_origin/amendments.jsonl (each document page by page); the dbt seeds "
                                "warehouse/seeds/fta_rule_amendments.csv and fta_rule_amendment_quotes.csv"))
    return rows


def _suppliers_sheet(book, sheet, store, found, agreement, fabric_yarns=()):
    """Each bought-in yarn traced to its supplier's fibers (yarn_suppliers), one row per material of the Origin check
    with a supplier block or an "originating" mark, then one row per yarn of a bought-in fabric (fabric_suppliers: the
    Fabric suppliers sheet reads its origin from here; Supplier given 1 when its fibers were given or it was spun
    outside the Parties, Marked originating its typed origin), and below them one row per fiber, each test a formula:

        Formed in a Party   = IF(COUNTIF(Supplier_parties, Formed in) > 0, 1, 0)
        Fails               = IF(Formed in a Party = 1, 0, 1 - Makes the change)
        Weight that fails   = IF(Weight = "", 0, Weight x Fails)

    and for each yarn, its fibers added up by its number (SUMIF):

        Spun in a Party     = IF(COUNTIF(Supplier_parties, Spun in) > 0, 1, 0)
        Traced origin       = IF(Supplier given = 0, "", IF(Spun in a Party = 0, 0, IF(Rule read = 0, "",
                              IF(Fibers that fail = 0, 1, IF(AND(Yarn weight > 0, Unweighed and fail = 0,
                              ROUND(Weight that fails / Yarn weight, 9) <= Yarn_weight_percent), 1, 0)))))
        Found by            = IF(Traced origin = "", "typed", "traced")
        Originating         = IF(Found by = "traced", Traced origin, Marked originating)

    The Origin check counts a material as originating when its row here does (column E there), so a reviewer who
    changes where a fiber was formed sees the good's rule change. Whether a fiber makes the change of the yarn's rule
    is the app's reading of that rule (quoted in column R), an input."""
    from . import yarn_suppliers
    terms = tariff_shift.TERMS[agreement]
    parties = yarn_suppliers.PARTIES[agreement]
    sheet.column_dimensions["A"].width = 6
    sheet.column_dimensions["B"].width = 36
    for column in "CDEFGHIJKLMNOPQ":
        sheet.column_dimensions[column].width = 13
    sheet.column_dimensions["R"].width = 80
    sheet["A1"] = "Bought-in yarns traced to their supplier's fibers: %s %s" % (agreement, yarn_suppliers.ANNEX[agreement])
    sheet["A1"].font = TITLE
    _text(sheet["A2"], "A yarn is originating only if it meets the rule of its own code; its fibers formed outside the "
                       "Parties are its non-originating materials. A material with no supplier keeps the mark typed on "
                       "the page (Found by: typed).").font = PLAIN
    sheet.cell(4, 2, "De minimis by weight of the yarn").font = PLAIN
    cell = _input(sheet.cell(4, 3), terms.weight_percent / 100, PERCENT)
    _text(sheet.cell(4, 4), "%s: of the yarn's weight" % terms.weight_article).font = PLAIN
    _name(book, "Yarn_weight_percent", sheet, cell.coordinate)
    sheet.cell(5, 2, "The Parties (where a yarn or fiber must be made)").font = PLAIN
    for offset, party in enumerate(parties):
        _input(sheet.cell(4 + offset, 20), party)
    sheet.cell(3, 20, "Parties").font = BOLD
    book.defined_names["Supplier_parties"] = DefinedName(
        "Supplier_parties", attr_text="'%s'!$T$4:$T$%d" % (sheet.title, 3 + len(parties)))
    _text(sheet.cell(5, 3), ", ".join(parties) + " (column T)").font = PLAIN
    header = ("No.", "Yarn (a material of the Origin check, or of a fabric)", "Code", "Supplier given (1 or 0)", "Spun in",
              "Spun in a Party (1 or 0)", "Yarn weight, kg", "Rule of its code", "Rule read (1 or 0)",
              "Fibers that fail", "Weight that fails, kg", "Unweighed and fail", "Traced origin (1, 0 or blank)",
              "Marked originating (1 or 0)", "Found by", "Originating (1 or 0)", "", "The app's reading")
    top = SUPPLIERS_FIRST_ROW
    for col, words in enumerate(header, 1):
        if words:
            sheet.cell(top - 1, col, words).font = BOLD
    own = len(found)
    found = list(found) + list(fabric_yarns)
    fibers_top = top + len(found) + 3
    fibers_bottom = fibers_top + max(sum(len(f.supplier.fibers) for f in found if f.supplier), 1) - 1
    where = "$A$%d:$A$%d" % (fibers_top, fibers_bottom)

    def summed(column, number):
        return "=SUMIF(%s,%d,$%s$%d:$%s$%d)" % (where, number, column, fibers_top, column, fibers_bottom)
    for number, f in enumerate(found, 1):
        r = top + number - 1
        given = f.supplier is not None
        of_fabric = number > own
        rule = f.rule
        item = f.supplier if of_fabric else f.material
        _input(sheet.cell(r, 1), number)
        _input(sheet.cell(r, 2), item.name or tariff_shift.dotted(item.code))
        _input(sheet.cell(r, 3), item.code)
        _input(sheet.cell(r, 4), (1 if f.supplier.fibers or not f.spun_in_party else 0) if of_fabric else
               (1 if given else 0))
        _input(sheet.cell(r, 5), f.supplier.spun_in if given else "")
        _formula(sheet.cell(r, 6), "=IF(COUNTIF(Supplier_parties,E%d)>0,1,0)" % r)
        _input(sheet.cell(r, 7), f.supplier.weight if given else None, KG)
        _input(sheet.cell(r, 8), rule.printed if rule else "")
        _input(sheet.cell(r, 9), 1 if f.basis == yarn_suppliers.TRACED else 0)
        _formula(sheet.cell(r, 10), summed("H", number))
        _formula(sheet.cell(r, 11), summed("I", number), KG)
        _formula(sheet.cell(r, 12), summed("J", number))
        _formula(sheet.cell(r, 13), '=IF(D{r}=0,"",IF(F{r}=0,0,IF(I{r}=0,"",IF(J{r}=0,1,IF(AND(G{r}>0,L{r}=0,'
                                    'ROUND(K{r}/G{r},9)<=Yarn_weight_percent),1,0)))))'.format(r=r))
        _input(sheet.cell(r, 14), 1 if f.ticked else 0)
        _formula(sheet.cell(r, 15), '=IF(M%d="","typed","traced")' % r)
        _formula(sheet.cell(r, 16), '=IF(O%d="traced",M%d,N%d)' % (r, r, r))
        _text(sheet.cell(r, 18), f.why + "".join(" " + c for c in f.conditions)).font = PLAIN
    bottom = top + len(found) - 1
    if fabric_yarns:
        sheet.cell(top + own, 19, "the yarns of the bought-in fabrics from here on (Fabric suppliers sheet)").font = BOLD
    sheet.cell(fibers_top - 2, 2, "The fibers of each yarn").font = BOLD
    for col, words in enumerate(("Yarn no.", "Fiber", "Code", "Formed in", "Weight, kg", "Formed in a Party (1 or 0)",
                                 "Makes the change of the yarn's rule (1 or 0)", "Fails (1 or 0)",
                                 "Weight that fails, kg", "Unweighed and fails"), 1):
        sheet.cell(fibers_top - 1, col, words).font = BOLD
    r = fibers_top
    for number, f in enumerate(found, 1):
        if f.supplier is None:
            continue
        checks = {}
        if f.way is not None and f.way.alternative.parsed and f.rule is not None:
            from .tariff_shift import Material, check_material
            for fiber in f.supplier.fibers:
                checks[fiber] = check_material(f.way.alternative, f.rule, f.supplier.code,
                                               Material(fiber.code, 0.0, fiber.name), tariff_shift.no_items())
        for fiber in f.supplier.fibers:
            _input(sheet.cell(r, 1), number)
            _input(sheet.cell(r, 2), fiber.name or tariff_shift.dotted(fiber.code))
            _input(sheet.cell(r, 3), fiber.code)
            _input(sheet.cell(r, 4), fiber.formed_in)
            _input(sheet.cell(r, 5), fiber.weight, KG)
            _formula(sheet.cell(r, 6), "=IF(COUNTIF(Supplier_parties,D%d)>0,1,0)" % r)
            check = checks.get(fiber)
            _input(sheet.cell(r, 7), 1 if check is not None and check.passes else 0)
            _formula(sheet.cell(r, 8), "=IF(F%d=1,0,1-G%d)" % (r, r))
            _formula(sheet.cell(r, 9), '=IF(E%d="",0,E%d*H%d)' % (r, r, r), KG)
            _formula(sheet.cell(r, 10), '=IF(AND(H%d=1,E%d=""),1,0)' % (r, r))
            _text(sheet.cell(r, 18), check.reason if check is not None else "the rule was not read").font = PLAIN
            r += 1
    sheet.cell(bottom + 1, 2, "Bought-in yarns of the Origin check counted as originating").font = BOLD
    total = _formula(sheet.cell(bottom + 1, 16), "=SUM(P%d:P%d)" % (top, top + own - 1) if own else "=0")
    _name(book, "Suppliers_originating", sheet, total.coordinate)


def _fabric_suppliers_sheet(book, sheet, fabrics, agreement, first_yarn_row):
    """Each bought-in fabric traced to its supplier's yarns (fabric_suppliers), one row per fabric material of the
    Origin check, and below them one row per yarn of each, whose origin is its row of the Suppliers sheet (from row
    first_yarn_row there, in order):

        Originating         = IF(Suppliers!P = 1, 1, 0)
        Fails               = IF(Originating = 1, 0, 1 - Makes the change)
        Weight that fails   = IF(Weight = "", 0, Weight x Fails)

    and for each fabric, its yarns added up by its number (SUMIF):

        Made in a Party     = IF(COUNTIF(Supplier_parties, Woven or knit in) > 0, 1, 0)
        Traced origin       = IF(Made in a Party = 0, 0, IF(Rule read = 0, "", IF(Yarns that fail = 0, 1,
                              IF(AND(Fabric weight > 0, Unweighed and fail = 0,
                              ROUND(Weight that fails / Fabric weight, 9) <= Fabric_weight_percent), 1, 0))))
        Found by            = IF(Traced origin = "", "typed", "traced")
        Originating         = IF(Found by = "traced", Traced origin, Marked originating)

    The Origin check counts a fabric as originating when its row here does (column E there). Whether a yarn makes the
    change of the fabric's rule is the app's reading of that rule (quoted in column Q), an input."""
    from . import yarn_suppliers
    from .tariff_shift import Material, check_material
    terms = tariff_shift.TERMS[agreement]
    sheet.column_dimensions["A"].width = 6
    sheet.column_dimensions["B"].width = 40
    for column in "CDEFGHIJKLMNOP":
        sheet.column_dimensions[column].width = 13
    sheet.column_dimensions["Q"].width = 80
    sheet["A1"] = "Bought-in fabrics traced to their supplier's yarns: %s %s" % (agreement,
                                                                              yarn_suppliers.ANNEX[agreement])
    sheet["A1"].font = TITLE
    _text(sheet["A2"], "A fabric is originating only if it meets the rule of its own code; its yarns found "
                       "non-originating on the Suppliers sheet (each from its fibers, or as typed) are its "
                       "non-originating materials.").font = PLAIN
    sheet.cell(4, 2, "De minimis by weight of the fabric").font = PLAIN
    cell = _input(sheet.cell(4, 3), terms.weight_percent / 100, PERCENT)
    _text(sheet.cell(4, 4), "%s: of the fabric's weight" % terms.weight_article).font = PLAIN
    _name(book, "Fabric_weight_percent", sheet, cell.coordinate)
    sheet.cell(5, 2, "The Parties (where a fabric must be woven or knit)").font = PLAIN
    _text(sheet.cell(5, 3), "Supplier_parties, column T of the Suppliers sheet").font = PLAIN
    header = ("No.", "Fabric (a material of the Origin check)", "Code", "Woven or knit in", "Made in a Party (1 or 0)",
              "Fabric weight, kg", "Rule of its code", "Rule read (1 or 0)", "Yarns that fail",
              "Weight that fails, kg", "Unweighed and fail", "Traced origin (1, 0 or blank)",
              "Marked originating (1 or 0)", "Found by", "Originating (1 or 0)", "", "The app's reading")
    top = FABRICS_FIRST_ROW
    for col, words in enumerate(header, 1):
        if words:
            sheet.cell(top - 1, col, words).font = BOLD
    yarns_top = top + len(fabrics) + 3
    yarns_bottom = yarns_top + max(sum(len(f.yarns) for f in fabrics), 1) - 1
    where = "$A$%d:$A$%d" % (yarns_top, yarns_bottom)

    def summed(column, number):
        return "=SUMIF(%s,%d,$%s$%d:$%s$%d)" % (where, number, column, yarns_top, column, yarns_bottom)
    for number, f in enumerate(fabrics, 1):
        r = top + number - 1
        rule = f.rule
        _input(sheet.cell(r, 1), number)
        _input(sheet.cell(r, 2), f.material.name or tariff_shift.dotted(f.material.code))
        _input(sheet.cell(r, 3), f.material.code)
        _input(sheet.cell(r, 4), f.supplier.made_in)
        _formula(sheet.cell(r, 5), "=IF(COUNTIF(Supplier_parties,D%d)>0,1,0)" % r)
        _input(sheet.cell(r, 6), f.supplier.weight, KG)
        _input(sheet.cell(r, 7), rule.printed if rule else "")
        _input(sheet.cell(r, 8), 1 if f.basis == yarn_suppliers.TRACED and f.trace is not None else 0)
        _formula(sheet.cell(r, 9), summed("H", number))
        _formula(sheet.cell(r, 10), summed("I", number), KG)
        _formula(sheet.cell(r, 11), summed("J", number))
        _formula(sheet.cell(r, 12), '=IF(E{r}=0,0,IF(H{r}=0,"",IF(I{r}=0,1,IF(AND(F{r}>0,K{r}=0,'
                                    'ROUND(J{r}/F{r},9)<=Fabric_weight_percent),1,0))))'.format(r=r))
        _input(sheet.cell(r, 13), 1 if f.ticked else 0)
        _formula(sheet.cell(r, 14), '=IF(L%d="","typed","traced")' % r)
        _formula(sheet.cell(r, 15), '=IF(N%d="traced",L%d,M%d)' % (r, r, r))
        _text(sheet.cell(r, 17), f.why + "".join(" " + c for c in f.conditions)).font = PLAIN
    sheet.cell(yarns_top - 2, 2, "The yarns of each fabric").font = BOLD
    for col, words in enumerate(("Fabric no.", "Yarn", "Code", "Row on the Suppliers sheet", "Originating (1 or 0)",
                                 "Weight, kg", "Makes the change of the fabric's rule (1 or 0)", "Fails (1 or 0)",
                                 "Weight that fails, kg", "Unweighed and fails"), 1):
        sheet.cell(yarns_top - 1, col, words).font = BOLD
    r, source = yarns_top, first_yarn_row
    for number, f in enumerate(fabrics, 1):
        readable = f.way is not None and f.way.alternative.parsed and f.rule is not None
        for y in f.yarns:
            check = check_material(f.way.alternative, f.rule, f.supplier.code,
                                   Material(y.supplier.code, 0.0, y.supplier.name), tariff_shift.no_items()) \
                if readable else None
            _input(sheet.cell(r, 1), number)
            _input(sheet.cell(r, 2), y.supplier.name or tariff_shift.dotted(y.supplier.code))
            _input(sheet.cell(r, 3), y.supplier.code)
            _input(sheet.cell(r, 4), source)
            _formula(sheet.cell(r, 5), "=IF('%s'!P%d=1,1,0)" % (SUPPLIERS, source))
            _formula(sheet.cell(r, 6), "=IF(ISNUMBER('%s'!G%d),'%s'!G%d,\"\")" % (SUPPLIERS, source, SUPPLIERS, source),
                     KG)
            _input(sheet.cell(r, 7), 1 if check is not None and check.passes else 0)
            _formula(sheet.cell(r, 8), "=IF(E%d=1,0,1-G%d)" % (r, r))
            _formula(sheet.cell(r, 9), '=IF(F%d="",0,F%d*H%d)' % (r, r, r), KG)
            _formula(sheet.cell(r, 10), '=IF(AND(H%d=1,F%d=""),1,0)' % (r, r))
            _text(sheet.cell(r, 17), "%s; %s" % (y.why, check.reason if check is not None else
                                                 "the fabric's rule was not read")).font = PLAIN
            r += 1
            source += 1
    total = _formula(sheet.cell(top + len(fabrics), 15), "=SUM(O%d:O%d)" % (top, top + len(fabrics) - 1))
    sheet.cell(top + len(fabrics), 2, "Bought-in fabrics counted as originating").font = BOLD
    _name(book, "Fabrics_originating", sheet, total.coordinate)


SHORT_SUPPLY = "Short supply"
SHORT_SUPPLY_FIRST_ROW = 14
SETS = "Sets"
SETS_FIRST_ROW = 5


def _set_workbook(store, result):
    """A set put up for retail sale with no single good's rule applied to the set (KORUS Article 4.2.8, CAFTA-DR Article
    3.25.9): the Sets sheet, the Set materials sheet when a good was traced, and the Sources sheet."""
    book = Workbook()
    sheet = book.active
    sheet.title = SETS
    kit = result["set"]
    traced = [g for g in kit.goods if g.traced and g.way is not None]
    _sets_sheet(book, sheet, kit, book.create_sheet(SET_MATERIALS) if traced else None)
    sources = book.create_sheet(SOURCES)
    sources.column_dimensions["A"].width = 34
    sources.column_dimensions["B"].width = 110
    sources["A1"] = "Sources"
    sources["A1"].font = TITLE
    agreement = kit.terms.agreement
    record = getattr(store, "fta_texts", {}).get((agreement, kit.terms.passage))
    rows = [("%s %s (Treatment of Sets)" % (agreement, kit.article), kit.quote or "(not stored)")]
    if record:
        rows.append(("  %s from" % kit.article, record["url"]))
    rows.append(("As stored", "data/fta_origin/texts.jsonl; the quote is the seed warehouse/seeds/"
                              "korus_textile_provisions.csv (%s), found in that text by a dbt test" % kit.terms.key))
    rows.append(("Each good's origin", "traced through the rule of its own code where its materials were given (the "
                                       "Set materials sheet), as typed on the page where not: %s turns on whether "
                                       "each good of the set is originating" % kit.article))
    for g in traced:
        rule = g.trace.rules[0].rule
        rows.append(("  %s" % g.label, "%s, rule of %s, way %d: “%s”" % (g.trace.terms.annex, rule.printed,
                                                                         g.way.alternative.position,
                                                                         g.way.alternative.text)))
    for index, (label, words) in enumerate(rows, 3):
        sources.cell(index, 1, label).font = BOLD if not label.startswith("  ") else PLAIN
        cell = _text(sources.cell(index, 2), words)
        cell.font, cell.alignment = PLAIN, Alignment(wrap_text=True, vertical="top")
    return _save(book)


def _short_supply_sheet(book, sheet, store, shift, materials, first, result):
    """KORUS short supply (Section XI's Rules 1 to 3 of Annex 4-A, Annex 4-B, Appendix 4-B-1), each test a formula over
    named inputs, one row per material (the Origin check's rows, in order):

        SS_Rule_chapter = 1 for chapters 51, 52, 54, 55, 58, 60 (Rule 1), 2 for 61 and 62 (Rules 2 and 3), else 0
        Stage named     = the material's stage (fiber, yarn, fabric) is one the Rule names
        Before the end  = SS_Entry_date < SS_Annex_end (dates as yyyymmdd numbers)
        Counts          = IF(AND(marked, stage named, matches an entry, SS_Ticked, before the end, SS_US_entries > 0), 1, 0)

    and the Origin check counts a material as originating when its row here counts (column E there). The number of
    entries on the list of the United States, whether a material's code matches one and its stage are filled in by the
    app from the stored list and the code; the quotes are those of the seed korus_textile_provisions."""
    terms = korus_textiles.provisions(store.book)
    entries, words = korus_textiles.short_supply_list(store.book)
    found = {id(f.material): f for f in shift.short_supply}
    sheet.column_dimensions["A"].width = 40
    for column in "BCDEFGHI":
        sheet.column_dimensions[column].width = 15
    sheet.column_dimensions["J"].width = 70
    sheet["A1"] = "Short supply: KORUS Annex 4-A, Section XI, Rules 1 to 3 and Appendix 4-B-1"
    sheet["A1"].font = TITLE
    rule = "rule_2" if shift.good[:2] in korus_textiles.RULE_2_CHAPTERS else "rule_1"
    quotes = [terms.get(rule, {}).get("quote", ""), words, terms.get("annex_4b_13", {}).get("quote", ""),
              terms.get("ita_ceased", {}).get("quote", "")]
    for row, quote in enumerate(quotes, 2):
        cell = _text(sheet.cell(row, 1), "“%s”" % quote if quote else "(not stored)")
        cell.font, cell.alignment = PLAIN, Alignment(wrap_text=False)
    entered = (result.get("entered") or __import__("datetime").date.today())
    inputs = [
        ("SS_Ticked", "Ticked: the marked materials match an entry by description and HS code (1 or 0)",
         1 if result.get("ticked") else 0, "the user's statement on the page"),
        ("SS_Entry_date", "Date of entry (yyyymmdd)", int(entered.strftime("%Y%m%d")), "for Annex 4-B's end"),
        ("SS_Annex_end", "Annex 4-B ceased to apply on (yyyymmdd)", int(korus_textiles.CEASED.strftime("%Y%m%d")),
         "Annex 4-B paragraph 13; ITA dates it January 1, 2017 (row 5)"),
        ("SS_US_entries", "Entries on the list of the United States", len(entries),
         "Appendix 4-B-1 as stored: “%s”" % words if words else "Appendix 4-B-1 as stored"),
    ]
    row = 7
    for name, label, value, note in inputs:
        sheet.cell(row, 1, label).font = PLAIN
        cell = _input(sheet.cell(row, 2), value)
        _text(sheet.cell(row, 3), note).font = PLAIN
        _name(book, name, sheet, cell.coordinate)
        row += 1
    sheet.cell(row, 1, "Rule of Section XI for the good's chapter (1, 2 or 0)").font = PLAIN
    rule_cell = _formula(sheet.cell(row, 2), '=IF(OR(%s),1,IF(OR(%s),2,0))' % (
        ",".join('LEFT(Good_code,2)="%s"' % c for c in korus_textiles.RULE_1_CHAPTERS),
        ",".join('LEFT(Good_code,2)="%s"' % c for c in korus_textiles.RULE_2_CHAPTERS)))
    _text(sheet.cell(row, 3), "Rule 1: chapters 51, 52, 54, 55, 58, 60 (fibers and yarns); Rule 2: 61 and 62 (fabrics "
                              "and yarns; Rule 3 a visible lining fabric)").font = PLAIN
    _name(book, "SS_Rule_chapter", sheet, rule_cell.coordinate)
    header = ("Material", "Code", "Marked (1 or 0)", "Stage", "Stage the Rule names (1 or 0)",
              "Matches an entry (1 or 0)", "Ticked (1 or 0)", "Entered before the end (1 or 0)", "Counts (1 or 0)",
              "The app's reading")
    top = SHORT_SUPPLY_FIRST_ROW
    for col, text in enumerate(header, 1):
        sheet.cell(top - 1, col, text).font = BOLD
    for index, m in enumerate(materials):
        r, source = top + index, first + index
        f = found.get(id(m))
        _formula(sheet.cell(r, 1), "='%s'!A%d" % (CHECK, source))
        _formula(sheet.cell(r, 2), "='%s'!B%d" % (CHECK, source))
        _formula(sheet.cell(r, 3), "='%s'!L%d" % (CHECK, source))
        _input(sheet.cell(r, 4), korus_textiles.stage(m.code))
        _formula(sheet.cell(r, 5), '=IF(SS_Rule_chapter=1,IF(OR(D%d="fiber",D%d="yarn"),1,0),'
                                   'IF(SS_Rule_chapter=2,IF(OR(D%d="fabric",D%d="yarn"),1,0),0))' % (r, r, r, r))
        _input(sheet.cell(r, 6), 1 if f is not None and f.entry is not None else 0)
        _formula(sheet.cell(r, 7), "=SS_Ticked")
        _formula(sheet.cell(r, 8), "=IF(SS_Entry_date<SS_Annex_end,1,0)")
        _formula(sheet.cell(r, 9), "=IF(AND(C%d=1,E%d=1,F%d=1,G%d=1,H%d=1,SS_US_entries>0),1,0)" % (r, r, r, r, r))
        reading = ("counts as originating" if f.counts else "; ".join(f.reasons)) if f is not None else "not marked"
        _text(sheet.cell(r, 10), reading).font = PLAIN
    bottom = top + max(len(materials), 1) - 1
    sheet.cell(bottom + 2, 1, "Materials counted as originating by short supply").font = BOLD
    total = _formula(sheet.cell(bottom + 2, 2), "=SUM(I%d:I%d)" % (top, bottom))
    _name(book, "SS_Counted", sheet, total.coordinate)


SET_MATERIALS = "Set materials"
SET_MATERIALS_FIRST_ROW = 5


def _rest_met(way):
    """1 when nothing but the materials' change of classification decides whether the way is met (its value content
    and conditions hold, or were never reached because the materials failed first); 0 when the materials pass or are
    saved by de minimis and the way still fails."""
    shift_met = all(c.passes or c.saved for c in way.checks)
    return 0 if way.status == "fails" and shift_met else 1


def _set_materials_sheet(book, sheet, goods):
    """The non-originating materials of each traced good of a set, one row per material, the finding of its own rule
    (does it make the change the way asks) an input the app filled in, the rest formulas:

        Fails             = 1 - Makes the change
        Value that fails  = Value x Fails
        Weight that fails = Weight x Fails
        Unweighed         = IF(AND(Fails=1, Weight=""), 1, 0)
        Elastomeric fails = Elastomeric x Fails
        Excluded fails    = Excluded from de minimis x Fails

    Returns {good number: True} for the goods with rows, and the first and last row."""
    sheet.column_dimensions["B"].width = 40
    for column in "ACDEFGHIJKLMN":
        sheet.column_dimensions[column].width = 13
    sheet["A1"] = "The materials of each good of the set traced through its own rule"
    sheet["A1"].font = TITLE
    _text(sheet["A2"], "Makes the change: whether the material makes the change of tariff classification the way of "
                       "the good's rule asks, without its exceptions (the app's reading of the rule, quoted on the "
                       "Sources sheet); Excluded: named by the agreement's annex of exceptions to de minimis by "
                       "value.").font = PLAIN
    header = ("Good no.", "Material", "Code", "Value, US dollars", "Weight, kg", "Makes the change (1 or 0)",
              "Elastomeric (1 or 0)", "Excluded (1 or 0)", "Fails (1 or 0)", "Value that fails", "Weight that fails",
              "Unweighed and fails", "Elastomeric and fails", "Excluded and fails")
    top = SET_MATERIALS_FIRST_ROW
    for col, words in enumerate(header, 1):
        sheet.cell(top - 1, col, words).font = BOLD
    r = top
    for number, g in goods:
        for c in g.way.checks:
            m = c.material
            _input(sheet.cell(r, 1), number)
            _input(sheet.cell(r, 2), m.name or tariff_shift.dotted(m.code))
            _input(sheet.cell(r, 3), m.code)
            _input(sheet.cell(r, 4), m.value, MONEY)
            _input(sheet.cell(r, 5), m.weight, KG)
            _input(sheet.cell(r, 6), 1 if c.passes else 0)
            _input(sheet.cell(r, 7), 1 if m.elastomeric else 0)
            _input(sheet.cell(r, 8), 1 if c.excluded else 0)
            _formula(sheet.cell(r, 9), "=1-F%d" % r)
            _formula(sheet.cell(r, 10), "=D%d*I%d" % (r, r), MONEY)
            _formula(sheet.cell(r, 11), "=IF(E%d=\"\",0,E%d*I%d)" % (r, r, r), KG)
            _formula(sheet.cell(r, 12), "=IF(AND(I%d=1,E%d=\"\"),1,0)" % (r, r))
            _formula(sheet.cell(r, 13), "=G%d*I%d" % (r, r))
            _formula(sheet.cell(r, 14), "=H%d*I%d" % (r, r))
            r += 1
    return top, r - 1


def _sets_sheet(book, sheet, kit, materials_sheet=None):
    """Goods put up in a set for retail sale (KORUS Article 4.2.8, CAFTA-DR Article 3.25.9), one row per good, each test
    a formula over named inputs. A good traced through its own rule (Found by "traced") adds up its materials on the
    Set materials sheet (SUMIF by its number) and decides its origin:

        Traced origin = IF(Rest of the way met = 0, 0,
                        IF(Materials that fail = 0, 1,
                        IF(Textile = 1, weight de minimis: component weighed, every failing material weighed, none
                                        elastomeric, ROUND(weight that fails / component, 9) <= Set_weight_percent,
                                        value de minimis: none excluded, ROUND(value that fails / value, 9)
                                        <= Set_value_percent)))
        Originating   = IF(Found by = "traced", Traced origin, Typed origin)

    then the set:

        Set_non_originating = SUM of the values of the goods not originating
        Set_share           = Set_non_originating / Set_customs_value
        Set_verdict         = IF(OR(every good originating, ROUND(Set_share, 9) <= Set_limit_percent),
                                 "originates", "does not originate")"""
    agreement = kit.terms.agreement
    sheet.column_dimensions["A"].width = 6
    sheet.column_dimensions["B"].width = 40
    for column in "CDEFGHIJKLMNOPQR":
        sheet.column_dimensions[column].width = 13
    sheet.column_dimensions["S"].width = 70
    sheet["A1"] = "Goods put up in a set for retail sale: %s %s" % (agreement, kit.article)
    sheet["A1"].font = TITLE
    cell = _text(sheet["A2"], "“%s”" % kit.quote if kit.quote else "(not stored)")
    cell.font, cell.alignment = PLAIN, Alignment(wrap_text=False)
    header = ("No.", "Good of the set", "Code", "Value, US dollars", "Found by", "Typed origin (1, 0 or blank)",
              "Component weight, kg", "Rest of the way met (1 or 0)", "Materials that fail", "Value that fails",
              "Weight that fails, kg", "Unweighed and fail", "Elastomeric and fail", "Excluded and fail",
              "Textile (1 or 0)", "Traced origin (1 or 0)", "Originating (1 or 0)", "Non-originating value",
              "The app's reading")
    top = SETS_FIRST_ROW
    for col, words in enumerate(header, 1):
        sheet.cell(top - 1, col, words).font = BOLD
    numbered = [(index + 1, g) for index, g in enumerate(kit.goods)]
    traced = [(n, g) for n, g in numbered if g.traced and g.way is not None]
    if materials_sheet is not None:
        first, last = _set_materials_sheet(book, materials_sheet, traced)
        where = "'%s'!$A$%d:$A$%d" % (SET_MATERIALS, first, last)

        def summed(column, number):
            return "=SUMIF(%s,%d,'%s'!$%s$%d:$%s$%d)" % (where, number, SET_MATERIALS, column, first, column, last)
    for number, g in numbered:
        r = top + number - 1
        _input(sheet.cell(r, 1), number)
        _input(sheet.cell(r, 2), g.name or tariff_shift.dotted(g.code))
        _input(sheet.cell(r, 3), g.code)
        _input(sheet.cell(r, 4), g.value, MONEY)
        _input(sheet.cell(r, 5), g.basis)
        _input(sheet.cell(r, 6), None if g.typed is None else (1 if g.typed else 0))
        _input(sheet.cell(r, 7), g.weight, KG)
        _input(sheet.cell(r, 8), _rest_met(g.way) if g.way is not None else None)
        for col, column in zip(range(9, 15), "IJKLMN"):
            if materials_sheet is not None and g.way is not None:
                _formula(sheet.cell(r, col), summed(column, number), MONEY if column == "J" else
                         KG if column == "K" else None)
            else:
                _formula(sheet.cell(r, col), 0)
        _formula(sheet.cell(r, 15), '=IF(AND(LEFT(C%d,2)>="50",LEFT(C%d,2)<="63"),1,0)' % (r, r))
        _formula(sheet.cell(r, 16), '=IF(E{r}<>"traced","",IF(H{r}=0,0,IF(I{r}=0,1,IF(O{r}=1,'
                                    'IF(AND(G{r}>0,L{r}=0,M{r}=0,ROUND(K{r}/G{r},9)<=Set_weight_percent),1,0),'
                                    'IF(AND(D{r}>0,N{r}=0,ROUND(J{r}/D{r},9)<=Set_value_percent),1,0)))))'
                 .format(r=r))
        _formula(sheet.cell(r, 17), '=IF(E%d="traced",P%d,F%d)' % (r, r, r))
        _formula(sheet.cell(r, 18), "=D%d*(1-Q%d)" % (r, r), MONEY)
        _text(sheet.cell(r, 19), g.why + "".join(" " + c for c in g.conditions)).font = PLAIN
    bottom = top + len(kit.goods) - 1
    row = bottom + 2
    terms = tariff_shift.TERMS[agreement]
    rows = [
        ("Set_goods_value", "The goods' values added", "=SUM(D%d:D%d)" % (top, bottom), MONEY, False, ""),
        ("Set_customs_value", "%s of the set" % kit.terms.value.capitalize(),
         kit.customs_value if kit.given_value else "=Set_goods_value", MONEY, kit.given_value,
         "as given on the page" if kit.given_value else "not given: the goods' values added"),
        ("Set_limit_percent", "Non-originating goods at most", kit.limit / 100, PERCENT, True,
         "%s: “ten percent of the %s of the set”" % (kit.article, kit.terms.value)),
        ("Set_weight_percent", "De minimis by weight of a traced textile good", terms.weight_percent / 100, PERCENT,
         True, "%s: of the weight of the component that determines its classification; no non-originating "
               "elastomeric yarn" % terms.weight_article),
        ("Set_value_percent", "De minimis by value of a traced good of another chapter",
         tariff_shift.DE_MINIMIS / 100, PERCENT, True, "%s: of the good's %s" % (terms.article, terms.value)),
        ("Set_traced_goods", "Goods traced through their own rule", '=COUNTIF(E%d:E%d,"traced")' % (top, bottom),
         None, False, ""),
        ("Set_typed_goods", "Goods whose origin is as typed", '=COUNTIF(E%d:E%d,"typed")' % (top, bottom), None,
         False, "no materials given, or a rule the app could not decide"),
        ("Set_non_originating", "Non-originating goods", "=SUM(R%d:R%d)" % (top, bottom), MONEY, False, ""),
        ("Set_share", "Their share of the %s" % kit.terms.value,
         "=IF(Set_customs_value>0,Set_non_originating/Set_customs_value,0)", PERCENT, False,
         "non-originating goods / %s of the set" % kit.terms.value),
        ("Set_all_originating", "Every good originating (1 or 0)", "=IF(COUNTIF(Q%d:Q%d,0)=0,1,0)" % (top, bottom),
         None, False, ""),
        ("Set_verdict", "Verdict", '=IF(OR(Set_all_originating=1,ROUND(Set_share,9)<=ROUND(Set_limit_percent,9)),'
                                   '"originates","does not originate")', None, False,
         "each good originating, or the non-originating goods no more than the limit"),
    ]
    for name, label, value, number_format, as_input, note in rows:
        sheet.cell(row, 2, label).font = BOLD if name == "Set_verdict" else PLAIN
        cell = (_input if as_input else _formula)(sheet.cell(row, 3), value, number_format)
        if note:
            _text(sheet.cell(row, 4), note).font = PLAIN
        _name(book, name, sheet, cell.coordinate)
        row += 1


def _de_minimis_sheet(book, sheet, store, shift, materials, first, ways, agreement):
    """De minimis by weight of a KORUS or CAFTA-DR textile or apparel good, line by line: for each way read into a test,
    each material's weight that fails it as a share of the component that determines classification, the shares added
    and the test, all formulas over the Origin check's inputs and the way sheet's tests; the article quoted.
    ways: [(sheet title, AlternativeResult, row of the way sheet's first material)]."""
    article, lead, words, elastic_words, whole, _ = tariff_shift.weight_terms(store.book, shift.good, agreement)
    sheet.column_dimensions["A"].width = 40
    for column in "BCDEFG":
        sheet.column_dimensions[column].width = 16
    sheet["A1"] = "De minimis by weight: %s (%s)" % (article, agreement)
    sheet["A1"].font = TITLE
    for row, quote in ((2, words), (3, elastic_words)):
        cell = _text(sheet.cell(row, 1), "“%s”" % quote if quote else "(not stored)")
        cell.font, cell.alignment = PLAIN, Alignment(wrap_text=False)
    sheet.cell(4, 1, "Weight of %s, kg" % whole).font = PLAIN
    _formula(sheet.cell(4, 2), "=Component_weight", KG)
    sheet.cell(5, 1, "Share de minimis forgives").font = PLAIN
    _formula(sheet.cell(5, 2), "=Weight_de_minimis_percent", PERCENT)
    sheet.cell(6, 1, "That share in kg").font = PLAIN
    _formula(sheet.cell(6, 2), "=Component_weight*Weight_de_minimis_percent", KG)
    row = 8
    for title, result, top in ways:
        prefix = title.replace(" ", "")
        sheet.cell(row, 1, "%s: the fibers and yarns that do not make the change" % title).font = BOLD
        row += 1
        header = ("Material", "Code", "Fails the way (1 or 0)", "Weight, kg", "Weight that fails, kg",
                  "Share of the component", "Elastomeric weight that fails, kg")
        for col, text in enumerate(header, 1):
            sheet.cell(row, col, text).font = BOLD
        start = row + 1
        for index in range(max(len(materials), 1)):
            r, source, way_row = start + index, first + index, top + index
            _formula(sheet.cell(r, 1), "='%s'!A%d" % (CHECK, source))
            _formula(sheet.cell(r, 2), "='%s'!B%d" % (CHECK, source))
            _formula(sheet.cell(r, 3), "=1-'%s'!H%d" % (title, way_row))
            _formula(sheet.cell(r, 4), "='%s'!J%d" % (CHECK, source), KG)
            _formula(sheet.cell(r, 5), "='%s'!M%d" % (title, way_row), KG)
            _formula(sheet.cell(r, 6), "=IF(Component_weight>0,E%d/Component_weight,0)" % r, PERCENT)
            _formula(sheet.cell(r, 7), "='%s'!N%d" % (title, way_row), KG)
        end = start + max(len(materials), 1) - 1
        row = end + 2
        totals = [
            ("Failing_weight", "Weight that fails, kg", "=SUM(E%d:E%d)" % (start, end), KG),
            ("Share", "Share of the component", "=SUM(F%d:F%d)" % (start, end), PERCENT),
            ("Elastomeric", "Elastomeric weight that fails, kg", "=SUM(G%d:G%d)" % (start, end), KG),
            ("Saves", "De minimis saves (1 or 0)",
             "=IF(AND(Textile_good=1,Unlisted_non_originating=0,Component_weight>0,%s_Failing_without_a_weight=0,"
             "ROUND(DM_%s_Share,9)<=ROUND(Weight_de_minimis_percent,9),"
             "ROUND(DM_%s_Elastomeric,9)<=ROUND(Elastomeric_limit_percent*Component_weight,9)),1,0)"
             % (prefix, prefix, prefix), None),
            ("Agrees", "Agrees with the way sheet (1 or 0)", "=IF(DM_%s_Saves=%s_Weight_de_minimis_saves,1,0)"
             % (prefix, prefix), None),
        ]
        for key, label, text, number_format in totals:
            sheet.cell(row, 1, label).font = BOLD if key == "Saves" else PLAIN
            cell = _formula(sheet.cell(row, 2), text, number_format)
            _name(book, "DM_%s_%s" % (prefix, key), sheet, cell.coordinate)
            row += 1
        row += 1


def _fta_sources_sheet(sheet, store, shift, materials, agreement, result=None):
    """The rule, the de minimis article, the exclusions found and (CAFTA-DR textile goods) Article 3.25.7 and 3.25.8,
    quoted from data/fta_origin/texts.jsonl."""
    terms = tariff_shift.TERMS[agreement]
    sheet.column_dimensions["A"].width = 34
    sheet.column_dimensions["B"].width = 110
    sheet["A1"] = "Sources"
    sheet["A1"].font = TITLE
    texts = getattr(store, "fta_texts", {})
    rows = []
    for rule_result in shift.rules:
        rule = rule_result.rule
        rows.append(("Rule %s (%s %s)" % (rule.printed, agreement, shift.terms.annex), rule.text))
        for r in rule_result.results:
            rows.append(("  way %d" % r.alternative.position, r.alternative.text))
        if rule.note:
            rows.append(("  note in the annex", rule.note))
        for choice in rule_result.amendments:
            rows += amendment_rows(choice)
    article, exceptions = {"KORUS": ("Article 6.6", "Annex 6-B"), "CAFTA-DR": ("Article 4.6", "Annex 4.6")}[agreement]
    weight_passage = {"KORUS": "Article 4.2.7", "CAFTA-DR": "Article 3.25.7 and 3.25.8"}[agreement]
    for passage in (article,) + ((weight_passage,) if shift.textile else ()):
        record = texts.get((agreement, passage))
        if record:
            rows.append(("%s (De Minimis)" % passage, re.sub(r"\s+", " ", record["text"]).strip()))
    korus_textile = tariff_shift.korus_textile_terms(store.book, shift.good) if agreement == "KORUS" else {}
    if korus_textile.get("component"):
        rows.append(("%s, Annex 4-A" % korus_textile["chapter_rule"], korus_textile["component"]))
    provisions = korus_textiles.provisions(store.book) if agreement == "KORUS" else {}
    wanted = (["rule_1", "rule_2", "rule_3", "annex_4b_5", "annex_4b_13", "appendix_note", "ita_ceased"]
              if korus_textile else []) + (["article_4_2_8"] if (result or {}).get("set") is not None else [])
    for key in wanted:
        if key in provisions:
            rows.append((provisions[key]["provision"], provisions[key]["quote"]))
    if korus_textile:
        rows.append(("Appendix 4-B-1, as stored", " ".join(korus_textiles.short_supply_list(store.book)[1:]) or
                     "(not stored)"))
    for m in materials:
        for letter, quote in store.book.de_minimis_exceptions(m.code, shift.good, agreement):
            rows.append(("%s %s, for %s" % (exceptions, letter, m.label), quote))
    # The articles the Accumulation switch applies (column D of the Origin check names the Party).
    cumulations = [tariff_shift.CUMULATION[agreement]] + (
        [tariff_shift.APPENDIX_4_1_B] if agreement == "CAFTA-DR" and shift.good[:2] == "62" else [])
    for cumulation in cumulations:
        quote = tariff_shift.cumulation_quote(store.book, cumulation)
        if quote:
            rows.append(("%s (%s)" % (cumulation.article, "Cumulation in Chapter 62" if cumulation.chapters
                                      else "Accumulation"), quote))
        if cumulation.chapters:
            for name, words in tariff_shift.appendix_4_1_b_dates(store.book, cumulation.parties).items():
                if words:
                    rows.append(("  footnote 1, %s" % name, words + " (the conditions that follow are in the "
                                 "stored passage; the program holds no record that they are met)"))
    bought = (result or {}).get("bought_in")
    for f in (bought.found if bought else []):
        if f.rule is not None:
            rows.append(("Rule of the yarn %s" % f.material.label, "%s, rule of %s, way %d: “%s”" % (
                f.trace.terms.annex, f.rule.printed, f.way.alternative.position if f.way else 1,
                f.way.alternative.text if f.way else f.rule.text)))
    for f in (bought.fabrics if bought else []):
        for label, t in [("Rule of the fabric %s" % f.material.label, f)] + [
                ("  rule of its yarn %s" % y.supplier.label, y) for y in f.yarns]:
            if t.rule is not None:
                rows.append((label, "%s, rule of %s, way %d: “%s”" % (
                    t.trace.terms.annex, t.rule.printed, t.way.alternative.position if t.way else 1,
                    t.way.alternative.text if t.way else t.rule.text)))
    citation = store.origin_rules_citation(agreement, textile=shift.textile) or {}
    rows.append(("Source", "%s, %s, retrieved %s" % (citation.get("source", agreement), citation.get("url", ""),
                                                     citation.get("retrieved", ""))))
    for passage in (article, exceptions) + ((weight_passage,) if shift.textile else ()) + (
            ("Annex 4-A, Section XI", "Annex 4-B", "Appendix 4-B-1", "ITA, Korea Commercial Availability")
            if korus_textile else ()) + (("Article 4.2.8",) if "article_4_2_8" in wanted else ()) + tuple(
            c.passage for c in cumulations):
        record = texts.get((agreement, passage))
        if record:
            rows.append(("  %s from" % passage, record["url"]))
    rows.append(("As stored", "data/fta_origin/texts.jsonl (Part II of the annex, %s, %s); the rules are the dbt seed "
                              "warehouse/seeds/fta_origin_rules.csv, read from that text" % (article, exceptions)))
    for index, (label, words) in enumerate(rows, 3):
        sheet.cell(index, 1, label).font = BOLD if not label.startswith("  ") else PLAIN
        cell = _text(sheet.cell(index, 2), words)
        cell.font, cell.alignment = PLAIN, Alignment(wrap_text=True, vertical="top")


def _sources_sheet(sheet, store, shift, materials):
    sheet.column_dimensions["A"].width = 34
    sheet.column_dimensions["B"].width = 110
    sheet["A1"] = "Sources"
    sheet["A1"].font = TITLE
    citation = store.origin_rules_citation() or {}
    rows = []
    for rule_result in shift.rules:
        rule = rule_result.rule
        rows.append(("Rule %s%s (Annex 4-B, Section B)" % (rule.printed, ", " + rule.scope if rule.scope else ""), rule.text))
        for r in rule_result.results:
            rows.append(("  way %d" % r.alternative.position, r.alternative.text))
        if rule.note:
            rows.append(("  note in the annex", rule.note))
    if shift.item is not None:
        rows.append(("Annex 4-B, Section A(a)", SECTION_A[0]))
        rows.append(("Annex 4-B, Section A(c)", SECTION_A[1]))
        for party, label in (("canada", "Canada"), ("usa", "United States"), ("mexico", "Mexico")):
            printed = [p + (" (ex.)" if partial else "") for who, line, p, partial in
                       store.book.origin_item_lines(shift.item.item) if who == party]
            rows.append(("Section C, %s, %s lines" % (shift.item.printed, label), ", ".join(printed)))
        rows.append(("Section C, %s, description" % shift.item.printed, shift.item.description))
    for item in shift.named:
        if item.source is not None:
            rows.append(("%s, US lines (%s)" % (item.printed, item.source.lines_source), item.source.lines_quote))
            rows.append(("  named in Chapter 4", item.source.mentioned_in))
            rows.append(("  description (%s)" % item.source.description_source, item.description))
            rows.append(("  note", item.source.note))
    for item, step in shift.paths:
        rows.append(("Renumbering of %s" % tariff_shift.dotted(step.section_c_line), step.path))
        rows.append(("  change records' entries", step.entries))
        if step.holds_more:
            rows.append(("  today's line also holds", step.holds_more))
    if shift.paths:
        rows.append(("Change records as stored", "data/hts/change_records/ (USITC change records of the 2005 Supplement "
                                                 "1, 2007, 2017 Basic and 2022 editions); the steps are the dbt seed "
                                                 "warehouse/seeds/section_c_concordance.csv"))
    articles = getattr(store, "usmca_articles", "")
    if articles:
        for article, number, label in (("4.11", 2, "Article 4.11.2 (Accumulation)"),
                                       ("4.11", 3, "Article 4.11.3 (production in the region on a non-originating "
                                                   "material)"),
                                       ("4.12", 1, "Article 4.12.1 (De Minimis)"),
                                       ("4.12", 3, "Article 4.12.3"), ("4.12", 4, "Article 4.12.4")):
            rows.append((label, usmca.article_paragraph(articles, article, number)))
    chapter6 = getattr(store, "usmca_chapter6", "")
    if chapter6 and shift.textile:
        for number in (2, 3):
            rows.append(("Article 6.1.%d (De Minimis, Chapter 6)%s" % (number, ": applies to this good"
                                                                       if number == shift.textile_paragraph else ""),
                         usmca.chapter6_paragraph(chapter6, number)))
    for m in materials:
        for letter, quote in store.book.de_minimis_exceptions(m.code, shift.good):
            rows.append(("Annex 4-A %s, for %s" % (letter, m.label), quote))
    rows.append(("Source", "%s, %s, retrieved %s" % (citation.get("source", "USMCA Chapter 4"),
                                                     citation.get("url", usmca.PDF_URL), citation.get("retrieved", ""))))
    rows.append(("Section C as stored", "data/usmca/annex_4b_section_c.txt (the pages of the table in pypdf's layout "
                                        "mode); Articles 4.11 and 4.12 in data/usmca/articles_4_11_4_12.txt"))
    if shift.textile:
        rows.append(("Chapter 6 as stored", "data/usmca/chapter6_article_6_1.txt, from %s" % usmca.CHAPTER_6_URL))
    for index, (label, words) in enumerate(rows, 3):
        sheet.cell(index, 1, label).font = BOLD if not label.startswith("  ") else PLAIN
        cell = _text(sheet.cell(index, 2), words)
        cell.font, cell.alignment = PLAIN, Alignment(wrap_text=True, vertical="top")


# -- The automotive Appendix ------------------------------------------------------------------------------------------

AUTOMOTIVE = "Automotive"
AUTOMOTIVE_FIRST_PART_ROW = 30


def _threshold_formula(requirements, measure):
    """A threshold as a fraction: a formula on Vehicle_type when the two vehicles differ, else the one value."""
    passenger, truck = requirements["passenger vehicle"][measure].value, requirements["light truck"][measure].value
    if passenger == truck:
        return None, passenger / 100
    return '=IF(Vehicle_type="light truck",%s,%s)' % (truck / 100, passenger / 100), None


def automotive_sheet(book, sheet, store, vehicle):
    """The four tests of the Appendix to Annex 4-B as formulas over named inputs (see the module docstring of
    customs/automotive.py); returns the defined name of the verdict cell. The vehicle's net cost and regional value
    content are the Origin check's (Net_cost, RVC_net_cost)."""
    requirements = {v: store.book.automotive_requirements(v) for v in automotive.VEHICLES}
    req = vehicle.requirements
    for col, width in zip("ABCDEFGHIJ", (44, 16, 14, 16, 60, 10, 14, 10, 14, 14)):
        sheet.column_dimensions[col].width = width
    sheet["A1"] = "USMCA automotive Appendix: the four tests of a passenger vehicle or light truck"
    sheet["A1"].font = TITLE
    _text(sheet["A2"], INPUT_LEGEND).font = PLAIN

    def put(row, name, label, value, number_format=None, as_input=False, note=""):
        sheet.cell(row, 1, label).font = PLAIN
        cell = sheet.cell(row, 2)
        if as_input:
            _input(cell, value, number_format)
        else:
            _formula(cell, value, number_format)
        if note:
            _text(sheet.cell(row, 3), note).font = PLAIN
        _name(book, name, sheet, cell.coordinate)
        return cell

    row = 4
    sheet.cell(row, 1, "The vehicle and the Appendix's thresholds").font = BOLD
    row += 1
    put(row, "Vehicle_type", "Kind of vehicle (passenger vehicle or light truck)", vehicle.vehicle, as_input=True,
        note="Article 1: a passenger vehicle is of 8703.21 to 8703.90, a light truck of 8704.21 or 8704.31")
    row += 1
    thresholds = [
        ("Vehicle_RVC_threshold", "Regional value content of the vehicle, net cost", "vehicle_rvc_net_cost"),
        ("Core_part_threshold", "Regional value content of a core part, net cost", "core_part_rvc_net_cost"),
        ("Steel_threshold", "Originating steel purchases", "steel_originating"),
        ("Aluminum_threshold", "Originating aluminum purchases", "aluminum_originating"),
        ("LVC_threshold", "Labor value content", "lvc"),
        ("LVC_material_threshold", "Of which material and manufacturing, at least", "lvc_material_manufacturing"),
        ("LVC_technology_cap", "Technology counted, at most", "lvc_technology"),
        ("LVC_assembly_cap", "Assembly credit, at most", "lvc_assembly"),
    ]
    for name, label, measure in thresholds:
        formula, value = _threshold_formula(requirements, measure)
        rule = req[measure]
        note = "%s (%s)" % (rule.provision, "the light truck's and the passenger vehicle's differ" if formula else
                            "the same for both")
        put(row, name, label, formula or value, PERCENT, as_input=formula is None, note=note)
        row += 1
    put(row, "High_wage_rate", "High wage, US dollars an hour, at least", req["high_wage_rate"].value, MONEY,
        as_input=True, note=req["high_wage_rate"].provision)
    row += 2

    sheet.cell(row, 1, "(a) Regional value content of the vehicle (Article 3.1)").font = BOLD
    row += 1
    put(row, "Vehicle_RVC", "(NC - VNM) / NC, from the Origin check", "=RVC_net_cost", PERCENT,
        note="Net_cost and Non_originating_total of the Origin check sheet")
    row += 1
    put(row, "RVC_met", "Met (1 or 0)", "=IF(AND(Net_cost>0,ROUND(Vehicle_RVC,6)>=Vehicle_RVC_threshold),1,0)")
    row += 2

    # (b) Core parts: a table at a fixed row, so that a reviewer can add a part below the last.
    sheet.cell(row, 1, "(b) Core parts of Table A.1 (Articles 3.2, 3.3, 3.7 and 3.9)").font = BOLD
    header_row = max(row + 1, AUTOMOTIVE_FIRST_PART_ROW - 1)
    header = ("Part", "Code (digits)", "Net cost", "Non-originating", "Table A.1 row (as stored)",
              "Battery of 8507.60 (1 or 0)", "Content, net cost", "Passes (1 or 0)", "Net cost counted",
              "Non-originating counted")
    for col, text in enumerate(header, 1):
        sheet.cell(header_row, col, text).font = BOLD
    first = header_row + 1
    parts = vehicle.parts or [None]
    for index, p in enumerate(parts):
        r = first + index
        _input(sheet.cell(r, 1), p.label if p else "")
        _input(sheet.cell(r, 2), p.code if p else "")
        _input(sheet.cell(r, 3), p.net_cost if p else None, MONEY)
        _input(sheet.cell(r, 4), p.non_originating if p else None, MONEY)
        _text(sheet.cell(r, 5), p.core.table_row if p else "").font = PLAIN
        _formula(sheet.cell(r, 6), '=IF(B%d="","",IF(LEFT(B%d,6)="%s",1,0))' % (r, r, automotive.BATTERY))
        _formula(sheet.cell(r, 7), '=IF(F%d=0,(C%d-D%d)/C%d,"")' % (r, r, r, r), PERCENT)
        _formula(sheet.cell(r, 8), '=IF(F%d=0,IF(ROUND(G%d,6)>=Core_part_threshold,1,0),"")' % (r, r))
        _formula(sheet.cell(r, 9), "=IF(F%d=0,C%d,0)" % (r, r), MONEY)
        _formula(sheet.cell(r, 10), "=IF(F%d=0,D%d,0)" % (r, r), MONEY)
    last = first + len(parts) - 1
    row = last + 2
    put(row, "Core_parts_tested", "Core parts tested", "=COUNTIF(F%d:F%d,0)" % (first, last),
        note="a battery of 8507.60 that propels the vehicle is excepted from the 75% (Article 3.3)")
    row += 1
    put(row, "Core_parts_failing", "Core parts below the threshold alone", "=COUNTIF(H%d:H%d,0)" % (first, last))
    row += 1
    put(row, "Super_core_net_cost", "Super-core net cost", "=SUM(I%d:I%d)" % (first, last), MONEY,
        note="Article 3.9: the parts as a single part")
    row += 1
    put(row, "Super_core_non_originating", "Super-core non-originating materials", "=SUM(J%d:J%d)" % (first, last), MONEY)
    row += 1
    put(row, "Super_core_RVC", "Super-core content, net cost",
        "=IF(Super_core_net_cost>0,(Super_core_net_cost-Super_core_non_originating)/Super_core_net_cost,0)", PERCENT)
    row += 1
    put(row, "Core_parts_met", "Met (1 or 0)",
                   "=IF(Core_parts_tested=0,0,IF(OR(Core_parts_failing=0,ROUND(Super_core_RVC,6)>=Core_part_threshold),1,0))",
                   note="every part alone, or the super-core; 0 when no part is listed")
    row += 2

    sheet.cell(row, 1, "(c) Steel and aluminum purchases (Article 6.1)").font = BOLD
    row += 1
    metals = [("Steel_purchases", "Steel purchases in North America, US dollars", vehicle_input(vehicle, "steel_total")),
              ("Steel_originating", "Of which originating", vehicle_input(vehicle, "steel_originating")),
              ("Aluminum_purchases", "Aluminum purchases in North America, US dollars",
               vehicle_input(vehicle, "aluminum_total")),
              ("Aluminum_originating", "Of which originating", vehicle_input(vehicle, "aluminum_originating"))]
    for name, label, value in metals:
        put(row, name, label, value, MONEY, as_input=True,
            note="the producer's purchases over one of the periods of Article 6.2" if name.endswith("purchases") else "")
        row += 1
    put(row, "Steel_share", "Steel originating, share", "=IF(Steel_purchases>0,Steel_originating/Steel_purchases,0)",
        PERCENT)
    row += 1
    put(row, "Aluminum_share", "Aluminum originating, share",
        "=IF(Aluminum_purchases>0,Aluminum_originating/Aluminum_purchases,0)", PERCENT)
    row += 1
    put(row, "Steel_aluminum_met", "Met (1 or 0)",
                     "=IF(AND(Steel_purchases>0,Aluminum_purchases>0,ROUND(Steel_share,6)>=Steel_threshold,"
                     "ROUND(Aluminum_share,6)>=Aluminum_threshold),1,0)", note="both shares at least the threshold")
    row += 2

    sheet.cell(row, 1, "(d) Labor value content (Article 7)").font = BOLD
    row += 1
    for col, text in enumerate(("Purchase", "Annual purchase value", "Wage an hour", "Counted"), 1):
        sheet.cell(row, col, text).font = BOLD
    top = row + 1
    purchases = vehicle.purchases or [None]
    for index, p in enumerate(purchases):
        r = top + index
        _input(sheet.cell(r, 1), (p.name or "purchase") if p else "")
        _input(sheet.cell(r, 2), p.value if p else None, MONEY)
        _input(sheet.cell(r, 3), p.wage if p else None, MONEY)
        _formula(sheet.cell(r, 4), "=IF(C%d>=High_wage_rate,B%d,0)" % (r, r), MONEY)
    bottom = top + len(purchases) - 1
    row = bottom + 2
    put(row, "LVC_base_given", "Base of the purchases, US dollars (0: the vehicle's net cost)",
        vehicle_input(vehicle, "lvc_base") or 0, MONEY, as_input=True,
        note="Article 7.3(a): the vehicle's net cost, or the plant's total assembly purchases (footnote 78)")
    row += 1
    put(row, "LVC_base", "Base used", "=IF(LVC_base_given>0,LVC_base_given,Net_cost)", MONEY)
    row += 1
    put(row, "High_wage_total", "High-wage purchases", "=SUM(D%d:D%d)" % (top, bottom), MONEY,
        note="plants paying at least High_wage_rate an hour")
    row += 1
    put(row, "Material_points", "Material and manufacturing points", "=IF(LVC_base>0,High_wage_total/LVC_base,0)",
        PERCENT)
    row += 1
    put(row, "Technology_wages", "R&D and IT wages in North America, US dollars",
        vehicle_input(vehicle, "technology_wages") or 0, MONEY, as_input=True, note="Article 7.3(b)")
    row += 1
    put(row, "Production_wages", "Production wages in North America, US dollars",
        vehicle_input(vehicle, "production_wages") or 0, MONEY, as_input=True)
    row += 1
    put(row, "Technology_points", "Technology points counted",
        "=IF(Production_wages>0,MIN(Technology_wages/Production_wages,LVC_technology_cap),0)", PERCENT)
    row += 1
    put(row, "Assembly_credit", "Assembly credit claimed (1 or 0)", vehicle_input(vehicle, "assembly"), as_input=True,
        note="Article 7.3(c): an engine, transmission or advanced battery plant paying at least the high wage")
    row += 1
    put(row, "Assembly_points", "Assembly points", "=IF(Assembly_credit=1,LVC_assembly_cap,0)", PERCENT)
    row += 1
    put(row, "Labor_value_content", "Labor value content", "=Material_points+Technology_points+Assembly_points", PERCENT)
    row += 1
    put(row, "LVC_met", "Met (1 or 0)",
                  "=IF(AND(ROUND(Labor_value_content,6)>=LVC_threshold,ROUND(Material_points,6)>=LVC_material_threshold),1,0)",
                  note="the total and the material and manufacturing points")
    row += 2

    verdict = put(row, "Automotive_verdict", "The four tests of the Appendix",
                  '=IF(AND(RVC_met=1,Core_parts_met=1,Steel_aluminum_met=1,LVC_met=1),"meets","does not meet")',
                  note="every test met; a test without figures counts as not met")
    verdict.font = BOLD
    row += 2
    sheet.cell(row, 1, "The rules, as stored (data/usmca/appendix_automotive.txt)").font = BOLD
    row += 1
    quoted = []
    for t in vehicle.tests:
        for rule in t.rules:
            if (rule.provision, rule.quote) not in quoted:
                quoted.append((rule.provision, rule.quote))
    for provision, quote in quoted:
        sheet.cell(row, 1, provision).font = PLAIN
        cell = _text(sheet.cell(row, 2), quote)
        cell.font = PLAIN
        row += 1
    return "Automotive_verdict"


def vehicle_input(vehicle, key):
    """The figure the page was given for one input of the Automotive sheet."""
    return vehicle.inputs.get(key)
