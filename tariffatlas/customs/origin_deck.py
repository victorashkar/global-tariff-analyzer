"""A short PowerPoint brief of an origin check under USMCA, KORUS or CAFTA-DR, for a client who will not read the
workbook.

Drawn from the same result as the origin page (web.origin_pages.assess), so its figures cannot disagree with it:

    title               the good, its code, and what the check found
    automotive tests    for a passenger vehicle or light truck: the four tests of the Appendix to Annex 4-B as a
                        native clustered bar chart PowerPoint can edit (the vehicle's figure beside the figure asked,
                        steel and aluminum each a bar), and a table of the same figures with the result and the
                        provision behind each; the notes quote each provision as stored
    core parts          each core part's regional value content by net cost and the super-core of Article 3.9
    labor value content the purchases counted at US$16 an hour or more, and the three parts of the content
    rule in force       KORUS and CAFTA-DR, where an amendment changed a way of the good's rule after USTR printed
                        its annex (customs/rule_amendments.py): a table of the way as printed and as amended, the
                        source and date of each, and which applied on the date of entry; the notes quote KORUS
                        Article 4.2.3 and 4.2.5, Proclamation 10053, Annex VI of USITC Publication 5060, USTR's
                        notice of the date and the rule as HTSUS General Note 33 prints it today
    rule of the code    KORUS and CAFTA-DR, when a code was given: the product-specific rule (KORUS Annex 6-A,
                        CAFTA-DR Annex 4.1), a table of each material against each way (the change it makes or
                        misses, de minimis, the value content the way asks for) and the verdict; the notes quote
                        the rule's words and the de minimis article the check applied
    de minimis by weight
                        KORUS and CAFTA-DR textile or apparel goods: the rule (KORUS Annex 4-A's yarn-forward rule, say),
                        a table of each fiber or yarn that does not make the change with its weight and its share of
                        the component that determines classification, the shares added against the limit (7% under
                        KORUS Article 4.2.7, 10% under CAFTA-DR Article 3.25.7) and the result; the notes quote the
                        article and, for KORUS chapters 61 to 63, the chapter rule that weighs that component only
    short supply        KORUS textile or apparel goods with a material marked short supply: a table of each such
                        material against Section XI's Rules 1 to 3 (the Rule for the good's chapter, its stage, the
                        tick, the entry of Appendix 4-B-1 matched, whether it counts) and why; the notes quote the
                        Rule, the list as stored, Annex 4-B's end and ITA's statement
    sets                KORUS goods put up in a set for retail sale: a table of each good's value, origin and share of
                        the set's customs value, the non-originating share against Article 4.2.8's 10% and the
                        verdict; the notes quote the article
    bought-in yarns     KORUS and CAFTA-DR goods with a supplier block or a material marked originating: a table of
                        each bought-in yarn, where it was spun, its fibers formed outside the Parties, the rule of its
                        own code, how its origin was found (its supplier, or the user's mark) and the origin counted;
                        the notes quote each yarn's rule
    supplier costs      USMCA goods with a material bought from a supplier with the supplier's figures (Article
                        4.11.3): a table of each such material, where its supplier produced it, its value, the
                        supplier's non-originating materials and what VNM counts of it before and after, then VNM and
                        the regional value content by transaction value and by net cost before and after; the notes
                        quote the article
    supplier inputs     the same, where the supplier's block lists its own non-originating materials and the supplier
                        is in the region: a table of the materials tested for the change of classification before (the
                        material bought, whole) and after (its supplier's materials), each way's result both ways and
                        the rule's verdict in the title; the notes quote the article and each way's findings
    cumulation          a good with materials counted as originating by accumulation or cumulation (USMCA Article
                        4.11.2, KORUS Article 6.5.1, CAFTA-DR Article 4.5.1 or Appendix 4.1-B): a table of each such
                        material, its value, the Party it originates in and the article that counts it, then VNM and
                        each method's regional value content without and with them and the rule's verdict; the notes
                        quote each article, and for Appendix 4.1-B the dates of its footnote 1
    value content       the regional value content by each method at the agreement's usual thresholds, and the
                        product-specific rule's verdict when the code has one

Every slide's speaker notes say what its figures assume.
"""
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.util import Inches, Pt

from . import automotive, korus_textiles, tariff_shift
from .deck import MIMETYPE, WIDE, BLUE, _blank, _new_deck, _save, _table, _text_box, _title_slide

GREY = RGBColor(0xA0, 0xA8, 0xB2)
__all__ = ["MIMETYPE", "origin_deck"]
VERDICTS = {"meets": "meets", "fails": "does not meet", "unchecked": "meets, if its conditions hold,",
            "unread": "cannot be decided here for", "depends": "may or may not meet"}
NOT_A_RULING = ("A learning tool, not a ruling or a certification of origin. The figures are the producer's own as "
                "typed into the page, and a supplier's figures are the supplier's; the program does not trace suppliers' "
                "certificates.")


def _chart_rows(vehicle):
    """[(label, the vehicle's percent, the percent asked)] of the four tests; a test not given is left out."""
    req = vehicle.requirements
    out = []
    for label, value, measure in (("Regional value content", vehicle.rvc, "vehicle_rvc_net_cost"),
                                  ("Core parts (%s)" % ("each" if vehicle.each_part_passes else "super-core"),
                                   vehicle.core_content, "core_part_rvc_net_cost"),
                                  ("Steel originating", vehicle.steel_share, "steel_originating"),
                                  ("Aluminum originating", vehicle.aluminum_share, "aluminum_originating"),
                                  ("Labor value content", vehicle.lvc, "lvc")):
        if value is not None:
            out.append((label, round(value, 2), req[measure].value))
    return out


def _tests_slide(deck, vehicle):
    rules = {"rvc": [vehicle.requirements["vehicle_rvc_net_cost"]], "core": [vehicle.requirements["core_part_rvc_net_cost"]],
             "steel": [vehicle.requirements["steel_originating"], vehicle.requirements["aluminum_originating"]],
             "lvc": [vehicle.requirements["lvc"]]}
    notes = ["The rule behind each test, as stored from the Appendix to Annex 4-B:"]
    for t in vehicle.tests:
        notes += ["%s (%s): %s" % (t.name, t.status, line) for line in t.lines]
        notes += ["  %s: “%s”" % (r.provision, r.quote) for r in t.rules]
    slide = _blank(deck, "The Appendix's four tests: %s" % vehicle.vehicle, "\n".join(notes))
    bars = _chart_rows(vehicle)
    if bars:
        data = CategoryChartData(number_format='0.00"%"')
        data.categories = [label for label, _, _ in bars]
        data.add_series("The vehicle", [value for _, value, _ in bars])
        data.add_series("Asked (at least)", [asked for _, _, asked in bars])
        chart = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.4), Inches(1.3), Inches(6.4),
                                       Inches(5.8), data).chart
        chart.has_title = True
        chart.chart_title.text_frame.text = "Percent: the vehicle and the Appendix's threshold"
        chart.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
        chart.has_legend = True
        chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
        chart.category_axis.reverse_order = True
        chart.category_axis.tick_labels.font.size = Pt(11)
        chart.value_axis.minimum_scale, chart.value_axis.maximum_scale = 0, 100
        chart.value_axis.tick_labels.font.size = Pt(10)
        plot = chart.plots[0]
        plot.gap_width = 60
        plot.has_data_labels = True
        plot.data_labels.number_format, plot.data_labels.number_format_is_linked = '0.00"%"', False
        plot.data_labels.font.size = Pt(9)
        for series, color in zip(plot.series, (BLUE, GREY)):
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = color
    rows = []
    for (test, figure, asked, status), key in zip(automotive.rows(vehicle), ("rvc", "core", "steel", "steel", "lvc")):
        rule = rules[key][1] if test.startswith("Aluminum") else rules[key][0]
        rows.append((test, figure or "not given", asked, status, rule.provision))
    table = _table(slide, Inches(7.0), Inches(1.4), Inches(6.0), ("Test", "Vehicle", "Asked", "Result", "Rule"), rows,
                   (1.9, 0.9, 1.5, 0.8, 0.9), 10, numeric=(1,))
    _text_box(slide, Inches(7.0), Inches(5.6), Inches(6.0), Inches(1.4), [
        "Verdict: the %s %s." % (vehicle.vehicle, {"meets": "meets all four tests", "fails": "does not meet the Appendix",
                                                   "incomplete": "is not shown to meet the Appendix"}[vehicle.verdict])],
              size=14)
    return table


def _core_slide(deck, vehicle):
    level = vehicle.requirements["core_part_rvc_net_cost"]
    rows = []
    for p in vehicle.parts:
        rows.append((p.label, "%s%s" % ("Ex " if p.core.ex else "", p.core.printed), tariff_shift.figure(p.net_cost),
                     tariff_shift.figure(p.non_originating),
                     "excepted (Article 3.3)" if p.battery else "%.2f%%" % p.content))
    if vehicle.super_core:
        nc, vnm, content = vehicle.super_core
        rows.append(("Super-core (Article 3.9)", "all above", tariff_shift.figure(nc), tariff_shift.figure(vnm),
                     "%.2f%%" % content))
    notes = ["%s: “%s”" % (level.provision, level.quote),
             "Each part's figures are the producer's. A part marked Ex in Table A.1 is a core part only for the goods "
             "its description names."]
    slide = _blank(deck, "Core parts of Table A.1: %s" % vehicle.test("core").status, "\n".join(notes))
    if rows:
        _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Part", "Table A.1", "Net cost", "Non-originating",
                                                                   "Content (net cost)"), rows,
               (4.0, 1.6, 2.0, 2.0, 2.73), 11, numeric=(2, 3, 4))
    _text_box(slide, Inches(0.5), Inches(1.5) + Inches(0.32) * (len(rows) + 1), WIDE - Inches(1), Inches(1.4),
              vehicle.test("core").lines[-1:] + ["Asked: at least %s%% by net cost (%s)." % (
                  tariff_shift.figure(level.value), level.provision)], size=13)


def _lvc_slide(deck, vehicle):
    req = vehicle.requirements
    wage = req["high_wage_rate"].value
    rows = [(p.name or "purchase", tariff_shift.figure(p.value), "US$%s" % tariff_shift.figure(p.wage),
             "yes" if p.wage >= wage else "no") for p in vehicle.purchases]
    notes = ["%s: “%s”" % (r.provision, r.quote) for r in (req["lvc"], req["high_wage_rate"])]
    slide = _blank(deck, "Labor value content: %s" % vehicle.test("lvc").status, "\n".join(notes))
    if rows:
        _table(slide, Inches(0.5), Inches(1.3), Inches(7.0), ("Purchase", "Value", "Wage an hour", "Counted"), rows,
               (3.4, 1.4, 1.2, 1.0), 11, numeric=(1, 2))
    if vehicle.lvc is not None:
        parts = [("Material and manufacturing", vehicle.material_points, "at least %s" % tariff_shift.figure(
                     req["lvc_material_manufacturing"].value)),
                 ("Technology", vehicle.technology_points, "at most %s" % tariff_shift.figure(req["lvc_technology"].value)),
                 ("Assembly credit", vehicle.assembly_points, "at most %s" % tariff_shift.figure(req["lvc_assembly"].value)),
                 ("Labor value content", vehicle.lvc, "at least %s" % tariff_shift.figure(req["lvc"].value))]
        _table(slide, Inches(7.9), Inches(1.3), Inches(5.0), ("Part", "Points", "Asked"),
               [(label, "%.2f" % value, asked) for label, value, asked in parts], (2.4, 1.0, 1.6), 11, numeric=(1,))
    _text_box(slide, Inches(7.9), Inches(3.4), Inches(5.0), Inches(3.5), vehicle.test("lvc").lines[-3:], size=12)


WAY_STATUS = {"meets": "met", "fails": "not met", "unchecked": "met, if the condition holds", "unread": "read by hand"}


def _rule_slides(deck, store, result):
    """The product-specific rule of the good's code: one slide per rule (a code with scopes has several)."""
    shift = result["shift"]
    terms = shift.terms
    for rule_result in shift.rules:
        rule = rule_result.rule
        notes = ["The rule as printed in %s %s (%s): “%s”" % (result["code"], terms.annex, rule.printed, rule.text)]
        notes += ["Way %d, %s: %s" % (r.alternative.position, WAY_STATUS[r.status], " ".join(r.lines + r.caveats))
                  for r in rule_result.results]
        if shift.textile:
            notes.append("De minimis is by weight, %s; materials, codes and weights are the producer's, as typed." %
                         terms.weight_article)
        else:
            notes.append("De minimis is %s%s; materials and their codes are the producer's, as typed." % (
                terms.article, ", with the exclusions of %s" % terms.exceptions))
        slide = _blank(deck, "Rule of %s (%s %s): %s" % (rule.printed, result["code"], terms.annex,
                                                          WAY_STATUS[rule_result.verdict] if rule_result.verdict in
                                                          WAY_STATUS else rule_result.verdict), "\n".join(notes))
        header = ("Material", "Value") + tuple("Way %d" % r.alternative.position for r in rule_result.results)
        rows = []
        for index, m in enumerate(shift.materials):
            cells = [m.label, tariff_shift.figure(m.value)]
            for r in rule_result.results:
                check = r.checks[index] if index < len(r.checks) else None
                cells.append("not read" if check is None else "saved by de minimis" if check.saved else
                             "changes" if check.passes else "undecided" if check.passes is None else "fails: " + check.reason)
            rows.append(tuple(cells))
        ways = len(rule_result.results)
        width = 12.33 - 4.5
        if rows:
            _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), header, rows,
                   (3.3, 1.2) + (width / ways,) * ways, 10, numeric=(1,))
        lines = []
        for r in rule_result.results:
            last = [l for l in r.lines if l.startswith(("De minimis", "Regional value content", "Stated by the user"))]
            lines.append("Way %d (%s%s): “%s”%s" % (r.alternative.position, WAY_STATUS[r.status],
                                                     ", %s" % FORWARD_TITLES[r.forward] if r.forward else "",
                                                   r.alternative.text[:160] + ("…" if len(r.alternative.text) > 160 else ""),
                                                   (" " + " ".join(last)) if last else ""))
        lines.append("The good %s the rule of %s." % (VERDICTS.get(rule_result.verdict, rule_result.verdict),
                                                      tariff_shift.dotted(shift.good)))
        _text_box(slide, Inches(0.5), Inches(1.6) + Inches(0.32) * (len(rows) + 1), WIDE - Inches(1), Inches(3.2),
                  lines, size=11)


FORWARD_TITLES = {"fiber": "fiber forward", "yarn": "yarn forward", "fabric": "fabric forward"}


def _amendment_slides(deck, result):
    """The rule in force on the date of entry, for each way of the good's rule an amendment changed."""
    shift = result["shift"]
    for rule_result in shift.rules:
        for choice in rule_result.amendments:
            a = choice.amendment
            q = a.quote
            notes = ["%s: “%s”" % (label, q(role).quote) + (" (%s, %s%s)" % (q(role).citation, "p. " if
                                                                              q(role).page.isdigit() else "",
                                                                              q(role).page))
                     for role, label in (("agreement", "KORUS Article 4.2.3"), ("supersedes", "KORUS Article 4.2.5"),
                                         ("agreed", "Proclamation 10053, paragraph 28"),
                                         ("proclaimed", "Proclamation 10053, paragraph (19)"),
                                         ("proclaimed_date", "Proclamation 10053, paragraph (20)"),
                                         ("rule_text", "Annex VI of USITC Publication 5060"),
                                         ("effective_when", "Annex VI, when it takes effect"),
                                         ("effective_date", "USTR's notice"),
                                         ("schedule_today", "HTSUS General Note 33(o) today")) if q(role) is not None]
            notes.append("The date of entry is %s." % ("as typed on the page" if choice.dated else
                                                       "not given, so the day the brief was made"))
            slide = _blank(deck, "Rule of %s in force on %s: %s" % (
                rule_result.rule.printed, choice.entered.isoformat(),
                "as amended by Proclamation 10053" if choice.applied else "as USTR's annex prints it"), "\n".join(notes))
            proclaimed, dated = q("proclaimed"), q("effective_date")
            rows = [("As USTR's %s prints it" % a.passage, a.printed_way_text, "USTR, as stored",
                     "before %s" % a.effective_words, "" if choice.applied else "applied"),
                    ("As amended", a.amended_way_text,
                     "Proclamation 10053 (%s, p. %s), Annex VI of USITC Pub. 5060" % (
                         proclaimed.citation if proclaimed else "", proclaimed.page if proclaimed else ""),
                     "from %s (USTR, %s)" % (a.effective_words, dated.citation if dated else ""),
                     "applied" if choice.applied else "")]
            _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Way %d" % a.way, "Words", "Source", "In force",
                                                                       "On %s" % choice.entered.isoformat()),
                   rows, (1.9, 5.2, 2.4, 1.6, 1.23), 10)
            _text_box(slide, Inches(0.5), Inches(4.6), WIDE - Inches(1), Inches(2.4), [
                choice.words,
                "KORUS Article 4.2.3 lets the Parties revise a textile rule when a fiber, yarn or fabric is short; the "
                "United States applies the rules because a proclamation wrote them into its tariff schedule (General "
                "Note 33), so a revision reaches the border by proclamation too, and USTR's annex keeps the old words.",
                "The good %s the rule of %s." % (VERDICTS.get(rule_result.verdict, rule_result.verdict),
                                                  tariff_shift.dotted(shift.good))], size=12)


def _weight_slides(deck, store, result):
    """De minimis by weight of a KORUS or CAFTA-DR textile good: one slide per way that weighed failing materials."""
    shift = result["shift"]
    article, lead, words, elastic_words, whole, _ = tariff_shift.weight_terms(store.book, shift.good, result["code"])
    korus = result.get("textile_terms") or {}
    for rule_result in shift.rules:
        rule = rule_result.rule
        for r in rule_result.results:
            if not r.shares:
                continue
            percent = shift.terms.weight_percent
            total_kg = sum(kg for _, kg, _ in r.shares)
            total = sum(share for _, _, share in r.shares)
            saved = any(c.saved for c in r.checks)
            notes = ["%s: “%s”" % (article, words)]
            if elastic_words:
                notes.append("%s on elastomeric yarns: “%s”" % (article, elastic_words))
            if korus.get("component"):
                notes.append("%s of KORUS Annex 4-A: “%s”" % (korus["chapter_rule"], korus["component"]))
            notes.append("Weights are the producer's, as typed; each share is the material's weight over the %s kg of "
                         "%s." % (tariff_shift.kilos(shift.weight), whole))
            stage = " (%s)" % FORWARD_TITLES[r.forward] if r.forward else ""
            slide = _blank(deck, "De minimis by weight, %s: %s" % (article, "saves the good" if saved else
                                                                   "does not save the good"), "\n".join(notes))
            rows = [(m.label, tariff_shift.kilos(kg), "%.2f%%" % share) for m, kg, share in r.shares]
            rows.append(("Together", tariff_shift.kilos(total_kg), "%.2f%%" % total))
            _table(slide, Inches(0.5), Inches(1.3), Inches(8.0), ("Fiber or yarn that does not make the change",
                                                                  "Weight, kg", "Share of the component"),
                   rows, (5.0, 1.4, 1.6), 12, numeric=(1, 2))
            _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.36) * (len(rows) + 1), WIDE - Inches(1), Inches(3), [
                "Rule of %s (%s %s)%s: “%s”" % (rule.printed, result["code"], shift.terms.annex, stage,
                                                 r.alternative.text[:200] + ("…" if len(r.alternative.text) > 200 else "")),
                "%.2f%% of the %s kg component against a limit of %g%% (%s kg): %s." % (
                    total, tariff_shift.kilos(shift.weight), percent, tariff_shift.kilos(r.weight_limit),
                    "within the limit, so de minimis saves the good" if saved else "de minimis does not save the good"),
                "The good %s the rule of %s." % (VERDICTS.get(rule_result.verdict, rule_result.verdict),
                                                 tariff_shift.dotted(shift.good))], size=13)


def _short_supply_slide(deck, store, result):
    """KORUS short supply: the materials marked short supply against Section XI's Rules 1 to 3 and Appendix 4-B-1."""
    shift = result["shift"]
    found = shift.short_supply
    counted = [f for f in found if f.counts]
    notes = []
    for f in found:
        notes += ["%s: “%s”" % (provision, quote) for provision, quote in f.quotes
                  if "%s: “%s”" % (provision, quote) not in notes]
    notes.append("Each material's code, stage and the tick are as typed on the page; the list is Appendix 4-B-1 as "
                 "stored from USTR (data/fta_origin/texts.jsonl, the seed korus_short_supply).")
    slide = _blank(deck, "Short supply, KORUS Annex 4-A Section XI: %s" % (
        "%d of %d marked materials counted as originating" % (len(counted), len(found)) if counted else
        "no marked material counted as originating"), "\n".join(notes))
    rows = [(f.material.label, f.rule_name, f.stage or "none", "yes" if f.ticked else "no",
             "entry %s" % f.entry["entry"] if f.entry else "none", "yes" if f.counts else "no") for f in found]
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Material marked short supply", "Rule", "Stage",
                                                               "Ticked", "Entry of the US list", "Counted"),
           rows, (3.6, 3.0, 1.1, 1.0, 2.0, 1.63), 11)
    _, words = korus_textiles.short_supply_list(store.book)
    lines = ["%s: %s." % (f.material.label, "on the list, so it takes no change of classification" if f.counts else
                          "; ".join(f.reasons)) for f in found]
    lines.append("Appendix 4-B-1 as stored: “%s”" % words if words else "Appendix 4-B-1 is not stored.")
    lines.append("The good %s the rule of %s." % (VERDICTS.get(shift.verdict, shift.verdict),
                                                  tariff_shift.dotted(shift.good)))
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.36) * (len(rows) + 1), WIDE - Inches(1), Inches(3.5), lines,
              size=12)


def _set_slide(deck, result):
    """KORUS Article 4.2.8 or CAFTA-DR Article 3.25.9: a set for retail sale, each good's value and origin, whether its
    own rule found that origin (traced) or it is as typed, and the non-originating share."""
    kit = result["set"]
    notes = ["%s: “%s”" % (kit.article, kit.quote) if kit.quote else "%s is not stored." % kit.article,
             "A good listed with its non-originating materials is traced through the rule of its own code; a good "
             "without them keeps the origin typed on the page. The %s of the set is %s." % (
                 kit.terms.value, "as typed" if kit.given_value else "the goods' values added")]
    notes += ["%s: %s.%s" % (g.label, g.why, "".join(" " + c for c in g.conditions)) for g in kit.goods]
    slide = _blank(deck, "Goods put up in a set, %s: the set %s" % (
        kit.article, "originates" if kit.originates else "does not originate"), "\n".join(notes))
    rows = [(g.label, tariff_shift.figure(g.value), g.origin_words, "its own rule" if g.traced else "typed",
             "%.2f%%" % (100 * g.value / kit.customs_value)) for g in kit.goods]
    rows.append(("Non-originating goods", tariff_shift.figure(kit.non_originating), "", "", "%.2f%%" % kit.share))
    _table(slide, Inches(0.5), Inches(1.3), Inches(10.4), ("Good of the set", "Value", "Origin", "Found by",
                                                           "Share of the %s" % kit.terms.value),
           rows, (4.2, 1.2, 1.6, 1.5, 1.9), 12, numeric=(1, 4))
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.36) * (len(rows) + 1), WIDE - Inches(1), Inches(3), [
        kit.basis_words,
        "%s of the set: %s%s." % (kit.terms.value.capitalize(), tariff_shift.figure(kit.customs_value),
                                  "" if kit.given_value else " (the goods' values added)"),
        kit.lines[-1],
        "Limit: %g%% of the %s of the set, unless every good originates." % (kit.limit, kit.terms.value)], size=13)


def _yarn_slide(deck, result):
    """Bought-in yarns traced to their supplier's fibers (yarn_suppliers): each yarn's origin, and how it was found."""
    bought = result["bought_in"]
    found = bought.found
    counted = [f for f in found if f.originating]
    notes = ["A yarn is originating only if it meets the rule of its own code; its fibers formed outside the Parties "
             "are its non-originating materials. Where each yarn was spun and each fiber formed are the supplier's, as "
             "typed; a fiber formed in a Party is taken as originating."]
    for f in found:
        if f.rule is not None:
            notes.append("%s: rule of %s (%s %s): “%s”" % (f.material.label, f.rule.printed, result["code"],
                                                           f.trace.terms.annex, f.rule.text))
    slide = _blank(deck, "Bought-in yarns: %d of %d counted as originating" % (len(counted), len(found)),
                   "\n".join(notes))
    rows = [(f.material.label, f.supplier.spun_in if f.supplier else "not given",
             "; ".join("%s from %s" % (x.label, x.formed_in) for x in f.outside) or ("none" if f.supplier else ""),
             f.rule.printed if f.rule else "", "its supplier" if f.traced else "the mark" if f.basis == "typed" else
             "nothing", f.origin_words) for f in found]
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Bought-in yarn", "Spun in", "Fibers formed outside "
                                                               "the Parties", "Its rule", "Found by", "Counted as"),
           rows, (3.2, 1.3, 3.0, 1.3, 1.3, 2.23), 11)
    lines = ["%s: %s." % (f.material.label, f.why) for f in found]
    if bought.typed:
        lines.append("Taken on the user's word, with no supplier given: %s." % "; ".join(
            f.material.label for f in bought.typed))
    shift = result["shift"]
    lines.append("With these yarns, the good %s the rule of %s." % (VERDICTS.get(shift.verdict, shift.verdict),
                                                                    tariff_shift.dotted(shift.good)))
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.4) * (len(rows) + 1), WIDE - Inches(1), Inches(3.5), lines,
              size=12)


def _supplier_slide(deck, result):
    """USMCA Article 4.11.3: VNM before and after the supplier's figures, and the value content both ways."""
    found, before, after = result["supplier_work"], result["costs_before_4_11_3"], result["costs"]
    rows = [(w.material.label, w.supplier_words, tariff_shift.figure(w.before),
             tariff_shift.figure(w.material.supplier_vnm), tariff_shift.figure(w.before), tariff_shift.figure(w.after))
            for w in found]
    rows.append(("VNM of the good", "", "", "", tariff_shift.figure(before.non_originating),
                 tariff_shift.figure(after.non_originating)))
    notes = []
    if result.get("article_4_11_3"):
        notes.append("Article 4.11.3: “%s”" % result["article_4_11_3"])
    notes += [w.why for w in found]
    notes.append("The supplier's figures are as typed on the page; keep the supplier's statement of them with the claim. "
                 "The material is still non-originating: the change of tariff classification and de minimis take it at "
                 "its full value, unless the supplier's own non-originating materials are listed under it (next slide).")
    moved = before.non_originating - after.non_originating
    slide = _blank(deck, "Production in the region, Article 4.11.3: VNM %s to %s" % (
        tariff_shift.figure(before.non_originating), tariff_shift.figure(after.non_originating)), "\n".join(notes))
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1),
           ("Material", "Supplier produced it in", "Value", "Supplier's non-originating", "In VNM before",
            "In VNM after"), rows, (3.73, 2.2, 1.6, 2.1, 1.6, 1.6), 11, numeric=(2, 3, 4, 5))
    lines = []
    for b, a in zip(result["tests_before_4_11_3"], result["tests"]):
        lines.append("%s: %s before, %s after (threshold %g%%)" % (
            a.score.method.capitalize(), "%.2f%%" % b.score.content, "%.2f%%" % a.score.content, a.threshold))
    lines.append("%s of production in the region moved out of VNM." % ("$" + tariff_shift.figure(moved)) if moved
                 else "No supplier produced in Canada, Mexico or the United States: nothing moves.")
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.4) * (len(rows) + 1), WIDE - Inches(1), Inches(2.5), lines,
              size=14)


def _supplier_inputs_slide(deck, result):
    """USMCA Article 4.11.3 for the change of classification: each material bought from a supplier in the region,
    tested whole before, and its supplier's own non-originating materials tested in its place after, with each way's
    result both ways."""
    shift, before = result["shift"], result["shift_before_4_11_3"]
    rows = []
    for m in shift.swapped:
        rows.append((m.label, tariff_shift.PARTIES[m.supplier], "%s, %s" % (m.label, tariff_shift.figure(m.value)),
                     "; ".join("%s, %s" % (i.label, tariff_shift.figure(i.value)) for i in m.inputs)))
    notes = []
    if result.get("article_4_11_3"):
        notes.append("Article 4.11.3: “%s”" % result["article_4_11_3"])
    notes.append("The supplier's materials are as typed on the page, from the supplier's own figures; keep its statement "
                 "of them, with their codes, with the claim. A supplier outside Canada, Mexico and the United States "
                 "changes nothing: its material is tested whole.")
    for rule_result in shift.rules:
        for r in rule_result.results:
            notes.append("Way %d, through the suppliers' materials: %s" % (r.alternative.position, " ".join(r.lines)))
    slide = _blank(deck, "Article 4.11.3 and the tariff shift: the good %s its rule, %s taken whole" % (
        VERDICT_WORDS[shift.verdict], VERDICT_WORDS[before.verdict]), "\n".join(notes))
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1),
           ("Material bought", "Supplier produced it in", "Tested before", "Tested after"), rows,
           (2.8, 2.0, 2.8, 5.23), 11)
    statuses = {"meets": "met", "fails": "not met", "unchecked": "met, if the condition holds", "unread": "read by hand"}
    lines = ["Way %d of %s: %s taken whole, %s through the suppliers' materials" % (
        way, rule, statuses[b], statuses[a]) for rule, way, b, a in result["ways_before_after"]]
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.5) * (len(rows) + 1), WIDE - Inches(1), Inches(2.5), lines,
              size=14)


VERDICT_WORDS = {"meets": "meets", "fails": "does not meet", "unchecked": "meets, if a condition holds,",
                 "unread": "is not decided for", "depends": "may meet"}


def _cumulation_slide(deck, store, result):
    """The materials counted as originating by accumulation or cumulation, the article that counts each, and VNM and
    the value content without and with them."""
    rows_in = result["cumulated"]
    without, after = result["costs_without_cumulation"], result["costs"]
    rows = [(c["material"].label, tariff_shift.figure(c["material"].value), c["country"],
             "%s %s" % (result["code"], c["cumulation"].article)) for c in rows_in]
    notes, quoted = [], set()
    for c in rows_in:
        if c["cumulation"].article not in quoted and c["quote"]:
            quoted.add(c["cumulation"].article)
            notes.append("%s %s: “%s”" % (result["code"], c["cumulation"].article, c["quote"]))
    appendix = sorted({c["material"].party for c in rows_in if c["cumulation"] is tariff_shift.APPENDIX_4_1_B})
    for name, words in tariff_shift.appendix_4_1_b_dates(store.book, appendix).items():
        notes.append("Appendix 4.1-B, footnote 1, for materials of %s: “%s” The program holds no record that those "
                     "conditions are met, nor of the limits in square meter equivalents of paragraphs 2 and 3." % (
                         name, words))
    notes.append("The Party each material originates in is the user's, from its producer's certification, as typed on "
                 "the page; the material is not tested for the change of classification.")
    slide = _blank(deck, "Counted by cumulation: %d material%s, VNM %s to %s" % (
        len(rows), "" if len(rows) == 1 else "s", tariff_shift.figure(without.non_originating),
        tariff_shift.figure(after.non_originating)), "\n".join(notes))
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Material", "Value", "Originating in", "Counted by"),
           rows, (5.33, 1.6, 2.2, 3.2), 11, numeric=(1,))
    lines = ["%s: %.2f%% without, %.2f%% with (threshold %g%%)" % (a.score.method.capitalize(), b.score.content,
                                                                   a.score.content, a.threshold)
             for b, a in zip(result["tests_without_cumulation"], result["tests"])]
    shift = result["shift"]
    if shift is not None and shift.rules:
        lines.append("With them counted, the good %s the rule of %s." % (VERDICTS.get(shift.verdict, shift.verdict),
                                                                        tariff_shift.dotted(shift.good)))
    _text_box(slide, Inches(0.5), Inches(1.7) + Inches(0.4) * (len(rows) + 1), WIDE - Inches(1), Inches(2.5), lines,
              size=14)


def _value_slide(deck, result):
    shift = result["shift"]
    rows = [(t.score.method, t.score.formula, "%.2f%%" % t.score.content, "%g%%" % t.threshold,
             "yes" if t.passes else "no") for t in result["tests"]]
    rows += [(method, "not scored: " + reason, "", "", "") for method, reason in result["skipped"]]
    lines = []
    if shift is not None:
        if shift.rules and result["code"] != "USMCA":
            lines.append("The good %s the product-specific rule of %s (%s)." % (
                VERDICTS.get(shift.verdict, shift.verdict), tariff_shift.dotted(shift.good), shift.terms.annex))
        elif shift.agreement == "USMCA" and "8701" <= shift.good[:4] <= "8708":
            lines.append("Section B of Annex 4-B prints no rule for %s: the Appendix gives the rules of headings "
                         "87.01 to 87.08." % tariff_shift.dotted(shift.good))
        else:
            lines.append("No rule of %s was found for %s." % (shift.terms.annex, tariff_shift.dotted(shift.good)))
    slide = _blank(deck, "Regional value content at the agreement's usual thresholds",
                   "These are the usual pair of thresholds of %s; a product-specific rule, or the automotive Appendix, "
                   "can set others." % result["code"])
    _table(slide, Inches(0.5), Inches(1.3), WIDE - Inches(1), ("Method", "Formula", "Content", "Threshold", "Passes"),
           rows, (2.0, 6.33, 1.4, 1.4, 1.2), 11, numeric=(2, 3))
    if lines:
        _text_box(slide, Inches(0.5), Inches(1.6) + Inches(0.35) * (len(rows) + 1), WIDE - Inches(1), Inches(1), lines)


def origin_deck(store, result):
    """Bytes of a .pptx brief of one origin check (web.origin_pages.assess without a problem)."""
    deck = _new_deck()
    vehicle, shift = result.get("vehicle"), result["shift"]
    what = "USMCA origin brief" if result["code"] == "USMCA" else "%s origin brief" % result["code"]
    lines = []
    if shift is not None:
        lines.append("HTS %s" % tariff_shift.dotted(shift.good))
        if shift.rules and result["code"] != "USMCA":
            lines.append("The good %s the product-specific rule of %s %s." % (
                VERDICTS.get(shift.verdict, shift.verdict), result["code"], shift.terms.annex))
    if result.get("set") is not None:
        kit = result["set"]
        lines.append("A set for retail sale under %s: %s (non-originating goods %.2f%% of its %s; %s)." % (
            kit.article, "originates" if kit.originates else "does not originate", kit.share, kit.terms.value,
            kit.basis))
    lines.append("Value %s, non-originating materials %s." % (tariff_shift.figure(result["costs"].value),
                                                              tariff_shift.figure(result["costs"].non_originating)))
    if vehicle is not None:
        lines.append("A %s under the Appendix to Annex 4-B: %s." % (vehicle.vehicle, {
            "meets": "meets all four tests", "fails": "does not meet the Appendix",
            "incomplete": "not shown to meet the Appendix"}[vehicle.verdict]))
    citation = store.appendix_citation() if vehicle is not None else store.origin_rules_citation(
        result["code"], textile=bool(shift is not None and shift.textile))
    if citation:
        lines.append("Rules from %s, retrieved %s." % (citation["source"], citation["retrieved"]))
    for choice in [c for r in (shift.rules if shift is not None else []) for c in r.amendments]:
        a, proclaimed = choice.amendment, choice.amendment.quote("proclaimed")
        lines.append("Way %d of the rule of %s %s on %s: %s." % (
            a.way, tariff_shift.dotted(a.first), "as amended" if choice.applied else "as printed",
            choice.entered.isoformat(),
            "Proclamation 10053 (%s), in effect from %s" % (proclaimed.citation if proclaimed else "", a.effective_words)
            if choice.applied else "USTR's %s; the amended way applies from %s" % (a.passage, a.effective_words)))
    _title_slide(deck, what, lines, NOT_A_RULING)
    if vehicle is not None:
        _tests_slide(deck, vehicle)
        _core_slide(deck, vehicle)
        _lvc_slide(deck, vehicle)
    if shift is not None and shift.rules and result["code"] != "USMCA":
        _amendment_slides(deck, result)
        _rule_slides(deck, store, result)
        if shift.textile:
            _weight_slides(deck, store, result)
    if shift is not None and shift.short_supply and result["code"] == "KORUS":
        _short_supply_slide(deck, store, result)
    if shift is not None and result.get("bought_in") is not None and result["bought_in"].found:
        _yarn_slide(deck, result)
    if result.get("set") is not None:
        _set_slide(deck, result)
    if result.get("supplier_work"):
        _supplier_slide(deck, result)
    if result.get("shift_before_4_11_3") is not None:
        _supplier_inputs_slide(deck, result)
    if result.get("cumulated"):
        _cumulation_slide(deck, store, result)
    _value_slide(deck, result)
    return _save(deck)
