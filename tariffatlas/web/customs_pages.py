"""Pages that assess one shipment or a file of shipments."""
from urllib.parse import parse_qsl, urlencode

from flask import Blueprint, Response, render_template, request
from werkzeug.datastructures import MultiDict

from .. import charts, history
from ..customs import batch, deck, deposits, drawback, fees, quota, sourcing, stacking, valuation, versions, workbook
from ..customs.reading import COLUMNS, ReadingError
from ..paths import SYNTHETIC_SHIPMENTS
from ..sources import adcvd
from .csvfile import csv_response
from .formatting import dollars

EXAMPLE = {"origin": "CHN", "price": "50000", "terms": "FOB", "freight": "2000", "insurance": "200",
           "rate": "3%", "transport": "ocean"}
COMPARED = ("CHN", "VNM", "MEX", "CAN", "JPN", "DEU", "IND", "BRA")
AMOUNTS = {"freight": "International freight", "insurance": "International insurance",
           "inland_freight": "Factory to export port (EXW)", "packing": "Packing", "assists": "Assists",
           "selling_commission": "Selling commission", "royalties": "Royalties", "proceeds": "Resale proceeds",
           "first_sale": "First sale: what a middleman paid the producer (FOB)"}


def form_fields(source):
    """Text of every column; several chosen product lists become one text."""
    fields = {name: source.get(name, "") for name in COLUMNS}
    fields["product_lists"] = " ".join(source.getlist("product_lists"))
    return fields


def file_response(name, mimetype, content):
    return Response(content, mimetype=mimetype, headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def xlsx_response(name, content):
    return file_response(name, workbook.MIMETYPE, content)


def orders_for(store, fields, result=None):
    """[Order] on the shipment's goods: by the code looked up when it was assessed, else by the code typed."""
    if result is not None:
        code = result.entry.schedule.code if result.entry.schedule else ""
        return store.orders_for(code, result.entry.origin)
    return store.orders_for(fields.get("hts", ""), fields.get("origin", "").upper())


def prefilled(fields, orders):
    """The form's case fields: what was typed, else the case of the only order of that kind found."""
    out = {}
    for kind in ("antidumping", "countervailing"):
        cases = [o.case_number for o in orders if o.kind == kind]
        out[kind] = fields.get(kind + "_case") or (cases[0] if len(cases) == 1 else "")
    return out


def with_cases(store, fields):
    """The fields with each blank case number filled in when the code and origin find exactly one order of
    that kind, so that its producers and exporters can be offered and their rates used."""
    filled = dict(fields)
    for kind, case in prefilled(fields, orders_for(store, fields)).items():
        filled[kind + "_case"] = case
    return filled


def deposit_choices(store, fields, result=None):
    """{kind: {case, rates, others, chosen, labels}} for the form and the table of rates. A company typed
    in another spelling is shown as the row it was found as."""
    out = {}
    for kind in deposits.KINDS:
        case = (fields.get(kind + "_case") or "").upper()
        rates, others = deposits.choices(store.book, case)
        chosen = fields.get(kind + "_company", "")
        pick = getattr(result.entry, kind + "_pick") if result is not None else None
        if pick is not None and not pick.fallback:
            chosen = pick.found_as
        out[kind] = {"case": case, "rates": rates, "others": others, "chosen": chosen,
                     "labels": [r.label for r in rates]}
    return out


def drawback_claim(args, store, result):
    """(refunds, problem) for the share exported typed on the form; ([], None) when it is blank. Each condition a
    proclamation sets on its own duty is checked against the orders of the goods' type from any country and the
    conditions ticked on the form."""
    try:
        claim = drawback.read_claim(args)
        if claim is None or result is None:
            return [], None
        return drawback.refunds(result, store.programs, claim.share, claim.kind,
                                drawback.orders_of_type(store, result), claim.declared), None
    except drawback.DrawbackError as exc:
        return [], str(exc)


def drawback_conditions(args, store, result):
    """[(heading, Check)] of the conditions on the shipment's chapter 99 lines, with what the form ticks."""
    if result is None:
        return []
    return drawback.checks_for(store, result, frozenset(args.getlist(drawback.MET_FIELD)))


def kept_version(store, query, fields, result):
    """Changes from a version the user kept, carried in the page's own link: (inputs, lines, problem)."""
    if not query or result is None:
        return [], [], None
    kept_fields = form_fields(MultiDict(parse_qsl(query)))
    try:
        kept = batch.assess_text(store, kept_fields)
    except ReadingError as exc:
        return [], [], "The kept version cannot be assessed any more: %s" % " ".join(exc.problems)
    return versions.changed_inputs(kept_fields, fields), versions.compare(kept, result), None


def schedule_changes(store, kept_on, result):
    """(date kept, [history.Change], problem): changes recorded in the stored schedule since the version was
    kept that can move this shipment's duty. Both versions are assessed on today's data, so a change in the
    data shows only here, not in the line-by-line comparison."""
    if not kept_on or result is None:
        return None, [], None
    try:
        since = history.read_date(kept_on, "date the version was kept")
    except history.DateError as exc:
        return None, [], str(exc)
    return since, versions.schedule_changes(store.history, since, result), None


def nearby_lines(store, result):
    """(prefix, lines) under the same 6-digit subheading as the code given, for the form."""
    if result is None or result.entry.schedule is None:
        return "", []
    prefix = result.entry.schedule.code[:7]
    return prefix, store.book.starting_with(prefix, limit=20)


def cost_chart(result):
    rows = [("Goods, freight, insurance", result.goods_cost), ("Ordinary duty", result.part("duty")),
            ("Chapter 99 duty", result.part("chapter 99")), ("AD/CVD deposits", result.part("deposit")),
            ("Fees", result.part("fee"))]
    return charts.bars("Landed cost by part", rows, dollars)


def origin_chart(store, rows):
    return charts.bars("Duty paid by origin", [(store.name(r["origin"]), r["duty"]) for r in rows], dollars)


def customs_pages(store, library=None):
    """library: the address of the team's SharePoint library of kept versions, shown beside "Keep this version";
    None keeps versions in the link only."""
    pages = Blueprint("customs", __name__)

    @pages.context_processor
    def form_choices():
        return {"terms": valuation.TERMS, "transport": fees.TRANSPORT, "entry_types": fees.ENTRY_TYPES,
                "filings": fees.FILING, "conveyances": fees.CONVEYANCES, "carrier_fees": fees.CARRIER_FEES,
                "exemptions": fees.EXEMPTIONS,
                "kinds": drawback.KINDS, "drawback_law": drawback.LAW, "adcvd_search": adcvd.SEARCH_PAGE, "amounts": AMOUNTS, "schedule": fees.FISCAL_2027,
                "store": store, "library": library}

    def headings_for(origin):
        """Product lists, exceptions and the two-headings choice offered for one origin."""
        if origin not in store.countries or origin == "USA":
            return {"lists": [], "exceptions": [], "two_headings": False}
        return {"lists": stacking.product_list_choices(store, origin),
                "exceptions": stacking.exception_choices(store, origin),
                "two_headings": len(store.country_wide(origin)) > 1}

    def other_origins(result):
        """[(origin, assessment, reason, break-even price)] for the comparison table."""
        own = result.entry.origin
        return [(origin, other, why, other and origin != own and sourcing.break_even_price(
                    store, result.entry, origin, result.landed_cost))
                for origin, other, why in sourcing.compare(store, result.entry, (own, *COMPARED))]

    @pages.get("/shipment")
    def shipment():
        return show_shipment()

    def show_shipment(export=None):
        """The page for the query. export: the name of an export that could not be made from it; the page then
        assesses what was typed, even if nothing was, so that its message says which field is missing."""
        typed = request.args or export
        fields = with_cases(store, form_fields(request.args) if typed else dict(EXAMPLE))
        result, problems = None, []
        try:
            result = batch.assess_text(store, fields)
        except ReadingError as exc:
            problems = exc.problems
        orders = orders_for(store, fields, result)
        refunds, refund_problem = drawback_claim(request.args, store, result)
        current = urlencode([(k, v) for k, v in request.args.items(multi=True) if k not in ("kept", "kept_on")]
                            if typed else EXAMPLE)
        changed, changes, kept_problem = kept_version(store, request.args.get("kept"), fields, result)
        kept_on, data_changes, data_problem = schedule_changes(store, request.args.get("kept_on"), result)
        recorded = store.history.dates()
        nearby_prefix, nearby = nearby_lines(store, result)
        return render_template(
            "shipment.html", fields=fields, chosen=fields.get("product_lists", "").split(), problems=problems,
            result=result, chart=cost_chart(result) if result else "",
            compared=other_origins(result) if result else [],
            cif_value=result and valuation.total(valuation.customs_value(result.entry.sale, "CIF")),
            places=sorted((c for c in store.countries.values() if c["iso3"] != "USA"), key=lambda c: c["name"]),
            refunds=refunds, refund_problem=refund_problem, conditions=drawback_conditions(request.args, store, result),
            met_field=drawback.MET_FIELD, current=current, changed=changed, changes=changes,
            kept_problem=kept_problem, kept=request.args.get("kept", ""), example=not typed, export=export,
            kept_on=kept_on, data_changes=data_changes, data_problem=data_problem,
            latest_record=recorded[-1] if recorded else None,
            nearby=nearby, nearby_prefix=nearby_prefix, orders=orders, cases=prefilled(fields, orders),
            choices=deposit_choices(store, fields, result), deposits_source=store.deposits_citation(),
            order_gaps=store.order_gaps_for(result.entry.origin) if result else [], orders_source=store.orders_citation(),
            nearby_query=urlencode([(k, v) for k, v in request.args.items(multi=True) if k not in ("kept", "kept_on", "hts")]),
            **headings_for(fields.get("origin", "").upper()))

    @pages.get("/export/shipment.csv")
    def export_shipment():
        try:
            result = batch.assess_text(store, with_cases(store, form_fields(request.args)))
        except ReadingError as exc:
            return Response("\n".join(exc.problems), status=400, mimetype="text/plain")
        rows = [[s.part, s.label, s.rule, "%.2f" % s.amount, s.url] for s in result.steps]
        rows += [["total", "Entered value", "whole dollars", result.entered_value, ""],
                 ["total", "Duty and fees owed", "", "%.2f" % result.owed, ""],
                 ["total", "Landed cost", "", "%.2f" % result.landed_cost, ""]]
        orders = orders_for(store, {}, result)
        refunds, problem = drawback_claim(request.args, store, result)
        if problem:
            return Response(problem, status=400, mimetype="text/plain")
        rows += [["drawback", r.label, r.why, "%.2f" % r.refunded, drawback.LAW] for r in refunds]
        rows += [["drawback condition", "%s, document %s: %s" % (htsno, c.condition.id, c.condition.quote),
                  "%s: %s" % ("met" if c.met else "not met", c.reason), "",
                  store.documents.get(c.condition.document, {}).get("html_url", "")]
                 for htsno, c in drawback_conditions(request.args, store, result)]
        rows += [["order", "%s %s duty order: %s" % (o.case_number, o.kind, o.product),
                  "scope names HTS %s; the written scope decides" % o.listed, "", o.url] for o in orders]
        return csv_response("shipment.csv", ["part", "item", "rule", "usd", "source_url"], rows)

    @pages.get("/export/shipment.xlsx")
    def export_shipment_workbook():
        try:
            result = batch.assess_text(store, with_cases(store, form_fields(request.args)))
            claim = drawback.read_claim(request.args)
        except ReadingError as exc:
            return Response("\n".join(exc.problems), status=400, mimetype="text/plain")
        except drawback.DrawbackError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        return xlsx_response("shipment.xlsx", workbook.shipment_workbook(store, result, claim,
                                                                         orders_for(store, {}, result)))

    @pages.get("/export/shipment.pptx")
    def export_shipment_deck():
        """The brief as a .pptx; input that cannot be assessed gives the page with its message, not a file."""
        try:
            result = batch.assess_text(store, with_cases(store, form_fields(request.args)))
            claim = drawback.read_claim(request.args)
        except (ReadingError, drawback.DrawbackError):
            return show_shipment(export="PowerPoint brief"), 400
        return file_response("shipment_brief.pptx", deck.MIMETYPE,
                             deck.shipment_deck(store, result, orders_for(store, {}, result), claim=claim))

    def uploaded():
        """(raw file, is the synthetic sample). A pasted table counts when no file is chosen."""
        if request.method == "GET":
            return (SYNTHETIC_SHIPMENTS.read_bytes(), True) if "sample" in request.args else (None, False)
        file = request.files.get("file")
        raw = file.read() if file and file.filename else request.form.get("table", "")
        return raw, request.form.get("synthetic") == "yes"

    @pages.route("/shipments", methods=["GET", "POST"])
    def shipments():
        raw, synthetic = uploaded()
        return show_shipments(raw, synthetic, *assessed_file(raw))

    def assessed_file(raw):
        """(assessed, rejected, problems) of the file; nothing is assessed when there is no file."""
        if raw is None:
            return [], [], []
        try:
            return batch.assess_file(store, raw) + ([],)
        except ReadingError as exc:
            return [], [], exc.problems

    def show_shipments(raw, synthetic, assessed, rejected, problems, export=None):
        origins = batch.by_origin(assessed)
        text = raw.decode("utf-8-sig", "replace") if isinstance(raw, bytes) else raw or ""
        return render_template("shipments.html", shown=raw is not None, synthetic=synthetic, problems=problems,
                               assessed=assessed, rejected=rejected, origins=origins, table=text,
                               chart=origin_chart(store, origins), columns=("reference",) + COLUMNS,
                               owed=sum(a.result.owed for a in assessed), export=export,
                               quota_rows=quota.in_entry_order(assessed, lambda a: a.result.quota),
                               value=sum(a.result.entered_value for a in assessed))

    @pages.post("/export/shipments.pptx")
    def export_shipments_deck():
        """The brief of the file as a .pptx; a file with no row that can be assessed gives the page and why."""
        raw, synthetic = uploaded()
        assessed, rejected, problems = assessed_file(raw or "")
        if problems or not assessed:
            problems = problems or ["No row of the table could be assessed, so there is nothing to put in the "
                                    "brief."] + ["Line %d (%s): %s" % (r.line, r.reference, " ".join(r.problems))
                                                 for r in rejected]
            return show_shipments(raw or "", synthetic, assessed, rejected, problems, "PowerPoint brief"), 400
        return file_response("shipments_brief.pptx", deck.MIMETYPE,
                             deck.batch_deck(store, assessed, rejected, synthetic))

    @pages.post("/export/shipments.csv")
    def export_shipments():
        try:
            assessed, rejected = batch.assess_file(store, uploaded()[0])
        except ReadingError as exc:
            return Response("\n".join(exc.problems), status=400, mimetype="text/plain")
        rows = [[a.line, a.reference, a.result.entry.origin, a.result.entered_value,
                 "%.2f" % a.result.part("duty"), "%.2f" % a.result.part("chapter 99"),
                 "%.2f" % a.result.part("deposit"), "%.2f" % a.result.part("fee"), "%.2f" % a.result.landed_cost,
                 "assessed"] for a in assessed]
        rows += [[r.line, r.reference, "", "", "", "", "", "", "", " ".join(r.problems)] for r in rejected]
        return csv_response("shipments_assessed.csv", [
            "line", "reference", "origin", "entered_value_usd", "ordinary_duty_usd", "chapter_99_usd", "deposits_usd", "fees_usd",
            "landed_cost_usd", "result"], sorted(rows, key=lambda r: r[0]))

    @pages.post("/export/shipments.xlsx")
    def export_shipments_workbook():
        raw, synthetic = uploaded()
        try:
            assessed, rejected = batch.assess_file(store, raw)
        except ReadingError as exc:
            return Response("\n".join(exc.problems), status=400, mimetype="text/plain")
        return xlsx_response("shipments_assessed.xlsx", workbook.batch_workbook(store, assessed, rejected, synthetic))

    @pages.get("/export/shipments-template.csv")
    def template():
        return csv_response("shipments_template.csv", ("reference",) + COLUMNS, [])

    return pages
