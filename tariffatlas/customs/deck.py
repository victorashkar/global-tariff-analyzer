"""A short PowerPoint brief of a shipment's duty, or of a file of shipments, for a client who will not read a
worksheet.

The deck is drawn from the same Assessment as the page and the Excel workbook, so its figures cannot disagree
with them. It has four kinds of slide:

    title               the shipment (or the file), its origin, and the dates of the schedule the figures use
    duty stack          a native bar chart (ordinary duty, each chapter 99 heading, AD/CVD deposits, each fee,
                        APHIS's and CBP's arrival fees when the carrier passes them on) that PowerPoint can
                        edit, and a table of the same amounts with the totals; its notes say who normally
                        pays each arrival fee, and quote the rule behind an exempt arrival's line of zero
    sources             each rule and Federal Register document behind a line, with its link
    orders and deposits the antidumping and countervailing orders found, the deposit rate chosen and why, and
                        in a file the rows that could not be read
    UK car quota        when the UK's car quota reaches a shipment: the quarter, the fill used before it and where
                        that count came from, and the vehicles and dollars within (9903.94.31) and beyond (9903.94.01);
                        in a file, one row per car shipment in order of entry date, the one that crosses the line
                        named
    drawback            when a share exported is given: each duty line's refund, and each condition a
                        proclamation sets on drawback of its duty, met or not; the notes quote the conditions

Every slide's speaker notes say what its figures assume.
"""
import io
from collections import OrderedDict

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt

from . import deposits, drawback, fees, quota, rates, stacking
from .entry import CBP_FEE_NAMES, deposit_basis
from .workbook import VALUATION_RULE, source_rows
from ..sources import adcvd

MIMETYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
APP = "Global Tariff Analyzer"
INK, MUTED, BLUE = RGBColor(0x1D, 0x27, 0x33), RGBColor(0x5B, 0x66, 0x73), RGBColor(0x2A, 0x6F, 0xBB)
WIDE, TALL = Inches(13.333), Inches(7.5)
CHARTED = ("duty", "chapter 99", "deposit", "fee")      # parts drawn as bars; a filing step has no fee
PAGE_TEXT = 2000                                         # characters of a table's text that fit on one slide
NOT_A_RULING = ("A learning tool, not a customs ruling. The HTS code or the ordinary rate and the product lists were "
                "chosen by the user; the program does not classify goods.")


def dollars(amount):
    return "%s$%s" % ("-" if amount < 0 else "", format(abs(amount), ",.2f"))


def line_label(step):
    """The short name of a line on the chart and in the table, the same in every deck."""
    if step.part == "duty":
        return "Ordinary duty"
    if step.part == "chapter 99":
        if step.layer.cap is not None:
            return "Heading %s, cap of %g%% with column 1" % (step.layer.heading["htsno"], step.layer.cap)
        return "Heading %s" % step.layer.heading["htsno"]
    if step.part == "deposit":
        return "%s deposit" % step.label.split(" ")[0]
    return step.label.split(",")[0]


def schedule_dates(store, schedule=fees.FISCAL_2027):
    """One sentence on the editions and retrieval dates every figure rests on."""
    chapters, headings = store.manifest["chapters"], store.manifest["hts"]
    return ("Ordinary rates: USITC HTS %s, retrieved %s. Chapter 99 headings: %s, retrieved %s. Fees: %s." % (
        chapters["release"]["description"], chapters["retrieved"], store.release["title"], headings["retrieved"],
        schedule.year))


# -- drawing ---------------------------------------------------------------

def _new_deck():
    deck = Presentation()
    deck.slide_width, deck.slide_height = WIDE, TALL
    return deck


def _title_slide(deck, title, lines, notes):
    """The first slide: a title, then lines of text. The default layouts are drawn for a 4:3 slide, so the
    placeholders are moved to fit the 16:9 one."""
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    heading, body = slide.shapes.title, slide.placeholders[1]
    heading.text = title
    heading.left, heading.top, heading.width, heading.height = Inches(0.8), Inches(1.6), WIDE - Inches(1.6), Inches(1.3)
    body.left, body.top, body.width, body.height = Inches(0.8), Inches(3.1), WIDE - Inches(1.6), Inches(3.6)
    frame = body.text_frame
    for i, text in enumerate(lines):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text = text
        for run in paragraph.runs:
            run.font.size = Pt(18 if i == 0 else 15)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def _blank(deck, title, notes):
    slide = deck.slides.add_slide(deck.slide_layouts[5])          # title only
    slide.shapes.title.text = title
    frame = slide.shapes.title.text_frame
    frame.paragraphs[0].runs[0].font.size = Pt(28)
    slide.shapes.title.left, slide.shapes.title.top = Inches(0.5), Inches(0.3)
    slide.shapes.title.width, slide.shapes.title.height = WIDE - Inches(1), Inches(0.9)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def _text_box(slide, left, top, width, height, paragraphs, size=14):
    frame = slide.shapes.add_textbox(left, top, width, height).text_frame
    frame.word_wrap = True
    for i, text in enumerate(paragraphs):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        run = paragraph.add_run()
        run.text = text
        run.font.size, run.font.color.rgb = Pt(size), INK
        paragraph.space_after = Pt(6)
    return frame


def _table(slide, left, top, width, header, rows, widths, size=11, numeric=()):
    """A native table; a cell given as (text, url) is a link. numeric: columns aligned right."""
    shape = slide.shapes.add_table(len(rows) + 1, len(header), left, top, width, Inches(0.3) * (len(rows) + 1))
    table = shape.table
    for col, inches in enumerate(widths):
        table.columns[col].width = Inches(inches)
    for r, row in enumerate([header] + list(rows)):
        for c, value in enumerate(row):
            text, url = value if isinstance(value, tuple) else (value, "")
            cell = table.cell(r, c)
            cell.text = ""
            paragraph = cell.text_frame.paragraphs[0]
            run = paragraph.add_run()
            run.text = str(text)
            run.font.size, run.font.bold = Pt(size), r == 0
            if url:
                run.hyperlink.address = url
            if c in numeric:
                paragraph.alignment = 3                          # right
            cell.margin_top = cell.margin_bottom = Inches(0.03)
    return table


def _pages(rows, budget=PAGE_TEXT, most=9):
    """Rows split so that each slide's table holds about as much text as fits."""
    pages, page, used = [], [], 0
    for row in rows:
        sizes = [len(str(v[0] if isinstance(v, tuple) else v)) for v in row]
        size = sum(sizes[:-1]) + sizes[-1] // 2                   # the last column wraps a link, not prose
        if page and (used + size > budget or len(page) >= most):
            pages.append(page)
            page, used = [], 0
        page.append(row)
        used += size
    return pages + [page] if page else pages


def _table_slides(deck, title, header, rows, widths, notes, empty, size=9):
    """One slide or more for a long table; `empty` is said when there are no rows."""
    pages = _pages(rows) or [[]]
    for i, page in enumerate(pages):
        slide = _blank(deck, title if i == 0 else "%s (continued)" % title, notes)
        if page:
            _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), header, page, widths, size)
        else:
            _text_box(slide, Inches(0.5), Inches(1.4), WIDE - Inches(1), Inches(1), [empty])


def _duty_slide(deck, title, bars, totals, notes, listed=(), choices=()):
    """bars: [(label, amount)] drawn and listed; listed: lines with no fee, in the table only; totals: the first
    above the lines and the others below them, in bold; choices: [(label, text)] of the inputs the lines were worked
    out with (choice_rows), in the table after the totals."""
    slide = _blank(deck, title, notes)
    data = CategoryChartData(number_format="#,##0.00")
    data.categories = [label for label, _ in bars]
    data.add_series("US dollars", [round(amount, 2) for _, amount in bars])
    chart = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.4), Inches(1.3), Inches(7.4),
                                   Inches(5.8), data).chart
    chart.has_legend = False
    chart.has_title = True
    chart.chart_title.text_frame.text = "Duty and fees by line, US dollars"
    chart.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
    chart.category_axis.reverse_order = True                     # the first line on top, as in the table
    chart.category_axis.tick_labels.font.size = Pt(11)
    chart.value_axis.tick_labels.font.size = Pt(10)
    chart.value_axis.tick_labels.number_format = "#,##0"
    chart.value_axis.tick_labels.number_format_is_linked = False
    plot = chart.plots[0]
    plot.gap_width = 60
    plot.has_data_labels = True
    plot.data_labels.number_format, plot.data_labels.number_format_is_linked = "#,##0.00", False
    plot.data_labels.font.size = Pt(10)
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = BLUE
    rows = [(label, dollars(amount)) for label, amount in totals[:1] + bars + list(listed) + totals[1:]]
    rows += list(choices)
    size = 11 if len(rows) <= 14 else 9
    table = _table(slide, Inches(8.0), Inches(1.4), Inches(4.9), ("Line", "US dollars"), rows, (3.2, 1.7), size,
                   numeric=(1,))
    for r, (label, _) in enumerate(rows, 1):
        if label in dict(totals):
            for c in range(2):
                table.cell(r, c).text_frame.paragraphs[0].runs[0].font.bold = True
    return slide


def _save(deck):
    deck.core_properties.author = APP
    out = io.BytesIO()
    deck.save(out)
    return out.getvalue()


# -- one shipment ----------------------------------------------------------

def describe(store, entry):
    """What the shipment is, in one line for the title slide."""
    sale = entry.sale
    parts = ["Goods of %s" % store.name(entry.origin)]
    if entry.schedule is not None:
        parts.append("HTS %s" % entry.schedule.code)
    parts.append("%s price %s" % (sale.terms, dollars(sale.price)))
    if entry.quantity:
        parts.append("%s %s" % (format(entry.quantity, ",g"), entry.rate.unit or "units"))
    parts.append("by %s, %s entry" % (entry.transport, entry.entry_type))
    return ", ".join(parts)


def choice_rows(store, result):
    """[(label, text)] of the two choices a chapter 99 line may rest on, for the duty table: the share of the value
    stated to meet a stated condition, where a heading of one is chosen, and the heading claimed of a pair a
    proclamation makes 'one of the two', where both are chosen (stacking.layers)."""
    entry, rows = result.entry, []
    layers = [s.layer for s in result.steps if s.part == "chapter 99"]
    conditioned = [layer.heading["htsno"] for layer in layers if stacking.stated(store, layer.heading)]
    if conditioned:
        rows.append(("Share meeting the condition (heading %s)" % ", ".join(conditioned),
                     "%g%%" % round(entry.condition_share * 100, 4)))
    rules = stacking.one_of_the_two_rules(store)
    chosen = [layer.heading["htsno"] for layer in layers]
    for pair, rule in rules.items():
        if pair <= set(chosen):
            kept = next((layer.heading["htsno"] for layer in layers
                         if layer.heading["htsno"] in pair and layer.counted), None)
            if kept is None:
                continue
            how = "named" if entry.claim == kept else "the %s of the two" % entry.claim
            rows.append(("Heading claimed, one of %s (%s)" % (" and ".join(sorted(pair)), rule["clause"]),
                         "%s, %s" % (kept, how)))
    return rows


def shipment_sources(store, result, orders=()):
    """[(item, rule or document, link)]: the workbook's sources without the notes (they go in the speaker notes),
    each notice the deposit rates of the order were read from, and ITA's search when no deposit is counted."""
    rows = [r for r in source_rows(store, result, orders) if r[0] != "Note"]
    entry = result.entry
    for kind in deposits.KINDS:
        case = getattr(entry, kind + "_case")
        rates, others = deposits.choices(store.book, case)
        notices = OrderedDict()
        for rate in rates:
            notices.setdefault((rate.url, rate.document_number, rate.document_date, rate.segment), []).append(rate)
        for (url, number, date, segment), named in notices.items():
            rows.append(("%s rates, %s" % (kind.capitalize(), case), "Federal Register %s, %s published %s: the "
                         "newest stored rate of %d compan%s" % (number, "review results" if segment == "review"
                                                              else "order or determination", date, len(named),
                                                              "y" if len(named) == 1 else "ies"), url))
        if others is not None:
            rows.append(("%s all others, %s" % (kind.capitalize(), case), "Federal Register %s, published %s: the "
                         "%s" % (others.document_number, others.document_date, others.basis), others.url))
    if entry.schedule is not None and not result.part("deposit"):
        rows.append(("Finding a deposit rate", "ITA's AD/CVD case search, for an order or rate not stored here",
                     adcvd.SEARCH_PAGE))
    return rows


def deposit_lines(entry):
    """[(kind, case, rate, basis)] of the deposit chosen under each kind of order; basis ends with the row or
    sentence of the notice that prints the rate."""
    out = []
    for kind in deposits.KINDS:
        case, rate = getattr(entry, kind + "_case"), getattr(entry, kind)
        pick = getattr(entry, kind + "_pick")
        if not (case or rate or pick):
            continue
        if rate:
            basis = deposit_basis(entry, kind)
            if pick is not None and pick.quote and pick.usable and not getattr(entry, kind + "_typed"):
                basis = basis.rstrip(".") + ". " + deposits.printed(pick)
        elif pick is not None:
            basis = pick.why
        else:
            basis = "no producer or exporter chosen and no rate typed, so no deposit is counted"
        out.append((kind.capitalize(), case or "not given", "%g%%" % round(rate * 100, 4), basis))
    return out


def arrival_fee_notes(entry):
    """Who normally pays each arrival fee on the brief, for the speaker notes."""
    if entry.conveyance == "carrier":
        return ["Arrival fees: none is charged on this shipment. APHIS's inspection fee and CBP's user fee on the "
                "arrival of the vessel, aircraft, truck or railroad car are owed by the carrier; check the freight "
                "invoice for them."]
    out = ["Arrival fees: the carrier normally pays these, not the importer. They are on this brief because the "
           "carrier passes them on in the freight invoice; one arrival owes each once, however many entries it "
           "carries."]
    for step in fees_of_arrival(entry):
        out.append("%s: paid by %s (%s)." % step)
    if entry.conveyance in ("barge", "lakes barge"):
        out.append("A barge or bulk carrier from Canada or Mexico pays CBP a lower fee than a ship, up to a lower "
                   "yearly limit, because 19 U.S.C. 58c sets a separate fee for it; the arrival number decides "
                   "when the limit is reached.")
    if entry.conveyance in fees.PRIVATE:
        out.append("A private vessel or aircraft pays CBP once a calendar year, on its first arrival (or ahead, for "
                   "a decal); later arrivals that year owe nothing, and APHIS charges private craft no fee.")
    return out


def fees_of_arrival(entry):
    """[(fee, who pays, rule)] of the arrival fees an entry bears; a fee the arrival is exempt from says why it is
    zero, quoting the rule, in place of who pays it."""
    out = []
    if entry.carrier_fees in ("aphis", "both"):
        fee = fees.AQI_FISCAL_2027[entry.conveyance]
        out.append(("APHIS agricultural inspection fee", fee.payer, fee.cited))
    if entry.carrier_fees in ("cbp", "both"):
        fee = fees.CBP_FISCAL_2027[entry.conveyance]
        out.append((CBP_FEE_NAMES.get(entry.conveyance, "CBP user fee"), fee.payer, fee.cited))
    exemption = fees.EXEMPTIONS.get(entry.exempt)
    for i, (name, payer, cited) in enumerate(out):
        waived = fees.waived(exemption, "aphis" if name.startswith("APHIS") else "cbp")
        if waived:
            out[i] = (name, "nobody: it is zero because the arrival is %s, and %s says \u201c%s\u201d" % (
                exemption.label, waived[0], waived[1]), waived[0])
    return out


def assumptions(store, schedule=fees.FISCAL_2027):
    return [
        "Customs value is the US transaction value (19 CFR 152.103): freight and insurance from the export port are "
        "left out, assists and other additions put in, rounded to whole dollars.",
        schedule_dates(store, schedule),
        "Each chapter 99 heading is counted only while a stored Federal Register document says it runs; statuses are "
        "as of the retrieval date above.",
        "Antidumping and countervailing amounts are cash deposits at the rate shown; the final duty is set when "
        "Commerce reviews the entries and may differ. Orders are found by the HTS numbers their scopes name; the "
        "written scope decides.",
        "Agreement rates are not applied: they need proof of origin.",
        NOT_A_RULING]


def shipment_deck(store, result, orders=(), schedule=fees.FISCAL_2027, claim=None):
    """Bytes of a .pptx brief of one Assessment. orders: the [Order] the page lists for its code and origin;
    claim: a drawback.Claim, which adds the drawback slide, or None."""
    entry, deck = result.entry, _new_deck()
    _title_slide(deck, "Duty brief: goods of %s" % store.name(entry.origin), [
        describe(store, entry),
        "Entered value %s. Duty and fees owed %s. Landed cost %s." % (
            dollars(result.entered_value), dollars(result.owed), dollars(result.landed_cost)),
        schedule_dates(store, schedule)], "What the figures assume:\n" + "\n".join(assumptions(store, schedule)))

    bars = [(line_label(s), s.amount) for s in result.steps if s.part in CHARTED]
    listed = [(line_label(s), s.amount) for s in result.steps if s.part == "filing"]
    totals = [("Entered value", result.entered_value), ("Duty and fees owed", result.owed),
              ("Goods, freight, insurance and additions", result.goods_cost), ("Landed cost", result.landed_cost)]
    notes = ["How each line is worked out:"] + ["%s: %s" % (line_label(s), s.rule) for s in result.steps
                                                if s.part != "value"]
    notes += [""] + arrival_fee_notes(entry) + [""] + result.notes
    slide = _duty_slide(deck, "Duty and fees on this shipment", bars, totals, "\n".join(notes), listed,
                        choice_rows(store, result))
    slide.notes_slide.notes_text_frame.text += "\nDuty alone is %.2f%% of the entered value." % (
        100 * result.effective_rate)

    rows = [(item, text, (link, link) if link else "") for item, text, link in shipment_sources(store, result, orders)]
    _table_slides(deck, "The rule and document behind each line", ("Line", "Rule or document", "Link"), rows,
                  (2.3, 6.4, 3.6), "Each chapter 99 status quotes the stored Federal Register document that keeps the "
                  "heading running, word for word. Links open the document itself.", "No sources.")

    if result.quota is not None:
        _quota_slide(deck, "The UK's car quota on this entry", [(None, result)])
    _orders_slide(deck, store, result, orders)
    if claim is not None and claim.share > 0:
        _drawback_slide(deck, store, result, claim)
    return _save(deck)


QUOTA_TABLE = ("Reference", "Entered", "Vehicles", "Used this quarter", "Used this year", "Room left", "Within",
               "Beyond", "At 7.5 points", "At 25 points")


def quota_duty(result, part):
    return sum(s.amount for s in result.steps if s.part == "chapter 99" and s.layer.quota_part == part)


def quota_rows(items):
    """[row of QUOTA_TABLE] of (reference, Assessment) pairs the quota reaches, in the order given."""
    out = []
    for reference, result in items:
        split = result.quota
        out.append((reference or "this shipment", split.date.isoformat(), format(split.vehicles, ","),
                    format(split.fill.quarter_total, ","), format(split.fill.year_total, ","),
                    format(split.room, ","), format(split.within, ","), format(split.beyond, ","),
                    dollars(quota_duty(result, "within")), dollars(quota_duty(result, "beyond"))))
    return out


def quota_lines(items):
    """The slide's sentences: the rule, where each fill came from, and each shipment that crosses the line."""
    split = items[0][1].quota
    lines = ["Heading %s charges the UK's cars 7.5 points on at most %s vehicles a quarter (plus unused vehicles "
             "carried in) and %s a year (US note %s); the cars beyond pay the passenger-vehicle list's 25 points "
             "(%s). The quota is filled in order of entry." % (
                 split.heading, format(split.quarter_limit, ","), format(split.annual_limit, ","), split.note,
                 quota.LIST_HEADING)]
    for reference, result in items:
        found = result.quota
        if found.within and found.beyond:
            lines.append("%s crosses the line: %s used before it leaves %s, so %s of its %s vehicles pay 7.5 points "
                         "and %s pay 25, the value split at its own value per car." % (
                             reference or "This shipment", format(found.fill.quarter_total, ","),
                             format(found.room, ","), format(found.within, ","), format(found.vehicles, ","),
                             format(found.beyond, ",")))
    sources = sorted({quota.SOURCES[r.quota.fill.source] for _, r in items})
    lines.append("Fill used: %s." % " and ".join(sources))
    return lines


def _quota_slide(deck, title, items):
    """One slide of the UK's car quota: the rule and the split in sentences, and a table of each shipment it
    reaches. items: [(reference or None, Assessment)] in order of entry."""
    notes = ["How each fill was counted:"] + ["%s: %s" % (reference or "This shipment", r.quota.fill.basis)
                                               for reference, r in items]
    notes += ["", "Room left = MAX(0, MIN(quarter limit + carried in - used this quarter, yearly limit - used this "
                  "year)); within = MIN(vehicles, room left). The used counts include the file's earlier cars within "
                  "the quota, in order of entry date."]
    slide = _blank(deck, title, "\n".join(notes))
    lines = quota_lines(items)
    _text_box(slide, Inches(0.5), Inches(1.2), WIDE - Inches(1), Inches(2.0), lines, size=13)
    rows = quota_rows(items)
    _table(slide, Inches(0.5), Inches(3.6), WIDE - Inches(1), QUOTA_TABLE, rows[:9],
           (1.4, 1.1, 0.9, 1.2, 1.1, 1.0, 0.9, 0.9, 1.45, 1.45), size=10, numeric=range(2, 10))
    if len(rows) > 9:
        _table_slides(deck, title + " (more shipments)", QUOTA_TABLE, rows[9:],
                      (1.4, 1.1, 0.9, 1.2, 1.1, 1.0, 0.9, 0.9, 1.45, 1.45), "\n".join(notes), "")
    return slide


def short_reason(refund):
    """Why a line is or is not refunded, short enough for a table cell; the notes give the whole sentence."""
    failed = [c.condition.paragraph for c in refund.checks if not c.met]
    if failed:
        return "refused: condition %s not met" % ", ".join(failed)
    if refund.checks:
        return "conditions %s met" % ", ".join(c.condition.paragraph for c in refund.checks)
    return refund.why if len(refund.why) <= 90 else refund.why[:87] + "..."


def drawback_rows(store, result, claim):
    """(refunds, [(label, paid, refunded, reason)], [(heading, condition, met, why)]) for the drawback slide."""
    refunds = drawback.refunds(result, store.programs, claim.share, claim.kind,
                               drawback.orders_of_type(store, result), claim.declared)
    lines = [(r.label.split(",")[0], dollars(r.paid), dollars(r.refunded), short_reason(r)) for r in refunds]
    checks = [(htsno, "%s of %s" % (c.condition.paragraph, c.condition.document), "met" if c.met else "not met",
               c.reason) for htsno, c in drawback.checks_for(store, result, claim.declared)]
    return refunds, lines, checks


def _drawback_slide(deck, store, result, claim):
    refunds, lines, checks = drawback_rows(store, result, claim)
    back = sum(r.refunded for r in refunds)
    notes = ["Drawback refunds 99% of the duty on the share of the goods exported (19 U.S.C. 1313). Deposits and fees "
             "are not refunded here. A claim is filed within five years of import, with proof of export."]
    for htsno, check in drawback.checks_for(store, result, claim.declared):
        condition = check.condition
        notes.append("Heading %s, condition %s of Federal Register %s (%s): \u201c%s\u201d" % (
            htsno, condition.paragraph, condition.document, "met" if check.met else "not met", condition.quote))
        notes.append("  Why: %s." % check.reason)
    notes += sorted({c.condition.note for _, c in drawback.checks_for(store, result, claim.declared)
                     if c.condition.note})
    slide = _blank(deck, "Drawback on the share exported", "\n".join(notes))
    _text_box(slide, Inches(0.5), Inches(1.2), WIDE - Inches(1), Inches(0.6), [
        "%s%% of the goods %s. Refunded %s; duty and fees owed after drawback %s." % (
            format(100 * claim.share, "g"), drawback.KINDS[claim.kind], dollars(back), dollars(result.owed - back))],
        13)
    top = Inches(1.9)
    _table(slide, Inches(0.5), top, WIDE - Inches(1), ("Duty", "Paid", "Refunded", "Why"),
           lines + [("Refunded", "", dollars(back), "99% at most")], (3.0, 1.5, 1.5, 6.3), 10, numeric=(1, 2))
    top += Inches(0.35) * (len(lines) + 2) + Inches(0.3)
    if checks:
        _table(slide, Inches(0.5), top, WIDE - Inches(1), ("Heading", "Condition", "Met?", "Why"), checks,
               (1.4, 2.4, 1.0, 7.5), 10)


def _orders_slide(deck, store, result, orders):
    entry = result.entry
    slide = _blank(deck, "Antidumping and countervailing orders and the deposit chosen",
                   "Orders are matched by the HTS numbers printed in their scope, which only guide: the written "
                   "description of the goods decides. The deposit rate depends on who made and who sold the goods.")
    origin = store.name(entry.origin)
    if entry.schedule is None:
        lines = ["No HTS code was given, so no order was looked for."]
    elif orders:
        lines = ["%d order%s on goods of %s name an HTS number matching %s:" % (
            len(orders), "s" if len(orders) != 1 else "", origin, entry.schedule.code)]
    else:
        lines = ["No stored order on goods of %s names an HTS number matching %s." % (origin, entry.schedule.code)]
    gaps = store.order_gaps_for(entry.origin) if entry.schedule is not None else []
    if gaps:
        lines.append("%d open case%s on %s could not be read (no stored notice prints HTS numbers in the scope), so "
                     "the lookup cannot find %s." % (len(gaps), "s" if len(gaps) != 1 else "", origin,
                                                     "them" if len(gaps) != 1 else "it"))
    _text_box(slide, Inches(0.5), Inches(1.2), WIDE - Inches(1), Inches(0.9), lines, 13)
    top = Inches(2.2)
    if orders:
        rows = [(o.case_number, o.kind, o.product, o.listed, ("%s, %s" % (o.document_number, o.document_date), o.url))
                for o in orders[:6]]
        if len(orders) > 6:
            rows.append(("and %d more" % (len(orders) - 6), "", "", "", ""))
        header = ("Case", "Kind", "Product", "HTS in scope", "Scope read from")
        _table(slide, Inches(0.5), top, WIDE - Inches(1), header, rows, (1.4, 1.5, 4.6, 2.4, 2.4), 10)
        top += Inches(0.35) * (len(rows) + 1) + Inches(0.3)
    chosen = deposit_lines(entry)
    if chosen:
        _table(slide, Inches(0.5), top, WIDE - Inches(1), ("Deposit", "Case", "Rate", "Why this rate"), chosen,
               (1.6, 1.4, 1.0, 8.3), 10, numeric=(2,))
    else:
        _text_box(slide, Inches(0.5), top, WIDE - Inches(1), Inches(0.6),
                  ["No deposit is counted: no case was given or found, and no rate was typed."], 13)


# -- a file of shipments ---------------------------------------------------

def batch_stack(assessed):
    """[(label, amount)] summed over the file: ordinary duty, the chapter 99 headings in order of their number,
    deposits, then each fee in the order it first appears."""
    out = []
    for part in CHARTED:
        sums = OrderedDict()
        for item in assessed:
            for step in item.result.steps:
                if step.part == part:
                    sums[line_label(step)] = sums.get(line_label(step), 0.0) + step.amount
        out += sorted(sums.items()) if part == "chapter 99" else list(sums.items())
    return out


def batch_arrival_notes(assessed):
    """Who normally pays the arrival fees charged in a file, each fee once."""
    seen = OrderedDict()
    for item in assessed:
        entry = item.result.entry
        if entry.conveyance != "carrier":
            for name, payer, cited in fees_of_arrival(entry):
                seen.setdefault("%s on %s arrivals%s: paid by %s (%s)." % (
                    name, entry.conveyance, " (%s)" % entry.exempt if entry.exempt else "", payer, cited), None)
    if not seen:
        return ["No arrival fee is charged in this file: the carrier owes APHIS's and CBP's fees on each arrival."]
    return ["Arrival fees: the carrier normally pays these and passes them on in the freight invoice; each arrival "
            "named in the file is charged once."] + list(seen)


# Rows of one shipment's sources that say something about that shipment alone; the file's brief states the rule
# once instead, and lists each shipment's orders and deposit on their own slides.
OWN_ROWS = ("Customs value", "First sale", "Ordinary duty", "Antidumping rate", "Countervailing rate", "Order ",
            "Finding a deposit rate")


def batch_sources(store, assessed):
    """[(item, rule or document, link)] behind the lines of a file, each once however many shipments use it."""
    rows = [("Customs value", "Transaction value, 19 CFR 152.103 (FOB basis); the first sale replaces the price when "
             "given", VALUATION_RULE),
            ("Ordinary duty", "The rate printed for each row's HTS code in the stored schedule (a 10-digit line takes "
             "its 8-digit line's rate), or the rate typed in the file", rates.PUBLIC_URL)]
    seen = set(rows)
    for item in assessed:
        programs = {"Heading " + s.layer.heading["htsno"]: s.layer.heading["program"]["name"]
                    for s in item.result.steps if s.part == "chapter 99"}
        for row in shipment_sources(store, item.result):
            if row[0] in programs:                  # the action, not how it applied to this one shipment
                row = (row[0], programs[row[0]], row[2])
            if row not in seen and not row[0].startswith(OWN_ROWS):
                seen.add(row)
                rows.append(row)
    return merged_statuses(rows)


def merged_statuses(rows):
    """One row for a document that keeps several headings running, naming them all."""
    status = "  status of "
    headings = OrderedDict()
    for label, text, link in rows:
        if label.startswith(status):
            headings.setdefault((text, link), []).append(label[len(status):])
    out, done = [], set()
    for label, text, link in rows:
        if not label.startswith(status):
            out.append((label, text, link))
        elif (text, link) not in done:
            done.add((text, link))
            out.append((status + ", ".join(headings[text, link]), text, link))
    return out


def batch_deck(store, assessed, rejected, synthetic=False, schedule=fees.FISCAL_2027):
    """Bytes of a .pptx brief of a file of shipments: totals by line, sources, deposits and the rows not read."""
    deck = _new_deck()
    value = sum(a.result.entered_value for a in assessed)
    owed = sum(a.result.owed for a in assessed)
    landed = sum(a.result.landed_cost for a in assessed)
    origins = sorted({store.name(a.result.entry.origin) for a in assessed})
    lines = ["Origins: %s." % ", ".join(origins)]
    if synthetic:
        lines.append("SYNTHETIC data, no real shipment.")
    lines += ["Entered value %s. Duty and fees owed %s. Landed cost %s." % (dollars(value), dollars(owed),
                                                                           dollars(landed)),
              "%d row%s not read." % (len(rejected), "s" if len(rejected) != 1 else ""),
              schedule_dates(store, schedule)]
    _title_slide(deck, "Duty brief: %d shipment%s" % (len(assessed), "s" if len(assessed) != 1 else ""), lines,
                 "What the figures assume:\n" + "\n".join(assumptions(store, schedule) + [
                     "One vessel, aircraft, truck or railroad car arrival named on several rows pays its APHIS and "
                     "CBP fees once, on the first of them."]))

    totals = [("Entered value", value), ("Duty and fees owed", owed), ("Landed cost", landed)]
    _duty_slide(deck, "Duty and fees on the file, summed over the shipments", batch_stack(assessed), totals,
                "\n".join(["Each bar is the sum of that line over every shipment assessed; the rows not read count "
                           "nothing. Each shipment is worked out as on the one-shipment page."] + batch_arrival_notes(
                               assessed)))

    rows = [(label, text, (link, link) if link else "") for label, text, link in batch_sources(store, assessed)]
    _table_slides(deck, "The rules and documents behind the lines", ("Line", "Rule or document", "Link"), rows,
                  (2.3, 6.4, 3.6), "Each source is listed once, however many shipments use it.", "No sources.")

    reached = [item for item, _, _ in quota.in_entry_order(assessed, lambda a: a.result.quota)]
    if reached:
        _quota_slide(deck, "The UK's car quota, in order of entry", [(i.reference, i.result) for i in reached])

    deposit_rows = [(item.reference,) + line for item in assessed for line in deposit_lines(item.result.entry)]
    order_rows = []
    for item in assessed:
        entry = item.result.entry
        if entry.schedule is not None:
            for o in store.orders_for(entry.schedule.code, entry.origin):
                order_rows.append((item.reference, o.case_number, o.kind, o.product, (o.document_number, o.url)))
    _table_slides(deck, "Orders found on the shipments", ("Reference", "Case", "Kind", "Product", "Scope read from"),
                  order_rows, (1.8, 1.5, 1.6, 5.4, 2.0), "Orders are matched by the HTS numbers printed in their "
                  "scope; the written scope decides.", "No stored order names the HTS code of any shipment.")
    _table_slides(deck, "Deposit rate chosen on each shipment", ("Reference", "Deposit", "Case", "Rate", "Why"),
                  deposit_rows, (1.6, 1.5, 1.3, 0.9, 7.0), "A deposit is counted only where a producer or exporter "
                  "was chosen or a rate typed.", "No shipment names an antidumping or countervailing case.")
    _table_slides(deck, "Rows not read", ("Line", "Reference", "Why it could not be assessed"),
                  [(r.line, r.reference, " ".join(r.problems)) for r in rejected], (0.8, 2.0, 9.5),
                  "These rows count nothing in the totals; fix them in the file and assess it again.",
                  "Every row of the file was read.")
    return _save(deck)
