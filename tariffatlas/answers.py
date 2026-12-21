"""The lines of a chatbot answer, each built from one stored source and carrying its citation.

Every function takes the store and what the question named, and returns lines of the form
{"text", "citation", "stage", "document"}. Which of them a question gets is decided in chat.py.
"""
from . import corpus
from .store import US, WORLD

DRAWBACK_LAW = {"source": "19 U.S.C. 1313 (drawback)", "url": "https://www.law.cornell.edu/uscode/text/19/1313",
                "period": "current", "retrieved": ""}
DRAWBACK_MEANING = {"all": "Drawback is available", "manufacturing": "Only manufacturing drawback is available",
                    "none": "No drawback is available"}
PROPOSED_STAGE = "proposed or under review"
HEADING_TEXT_LIMIT = 260    # characters of a heading's description quoted before "..."
MOST_HEADINGS = 4           # rated headings listed for one tariff action
MOST_PROPOSALS = 4


def line(text, citation, stage, document):
    return {"text": text, "citation": citation, "stage": stage, "document": document}


def fedreg_citation(store, document, part=None):
    return corpus.document_citation(document, store.manifest["fedreg"]["retrieved"], part)


def program_lines(store, program, iso=None):
    """Status with its evidence, then the headings that set a rate (for one country if given).

    For one country the status line is left out: the country's rate lines come first.
    """
    lines = []
    if iso is None:
        proof = program["evidence"][0]
        lines.append(line("%s (%s): %s. Scope: %s. The document says%s: \"%s\". %s"
                          % (program["name"], program["authority"], program["status"], program["scope"],
                             corpus.where(proof), proof["quote"], program["note"]),
                          fedreg_citation(store, store.documents[proof["document"]], proof.get("part")),
                          program["status"], program["id"]))
        for quote in program["evidence"][1:]:
            if corpus.where(quote):     # a second quote is shown when it comes from an annex
                lines.append(line("The document says%s: \"%s\"." % (corpus.where(quote), quote["quote"]),
                                  fedreg_citation(store, store.documents[quote["document"]], quote["part"]),
                                  program["status"], program["id"]))
    rated = [h for h in store.headings if h["program"]["id"] == program["id"]
             and h["kind"] in ("additive", "total") and h["program"]["status"] == "in force"
             and (iso is None or store.applies_to(h, iso) or h["countries"] in ([], ["*"]))]
    for h in rated[:MOST_HEADINGS]:
        text = h["description"]
        if len(text) >= HEADING_TEXT_LIMIT:
            text = text[:HEADING_TEXT_LIMIT] + "..."
        lines.append(line("Heading %s: %s. Rate: %s." % (h["htsno"], text.rstrip("."), h["general"].rstrip(".")),
                          store.heading_citation(h), h["program"]["status"], h["htsno"]))
    return lines


def drawback_line(store, program):
    """Whether the action's duties can be refunded on export, in the words of its document."""
    rule = program.get("drawback")
    if rule is None:
        return line("The stored documents of %s state no drawback rule. The general drawback law then "
                    "applies: 99%% of duty on goods exported again can be refunded." % program["name"],
                    DRAWBACK_LAW, program["status"], program["id"])
    return line("%s for the duties of %s. The document says: \"%s\"."
                % (DRAWBACK_MEANING[rule["rule"]], program["name"], rule["quote"]),
                fedreg_citation(store, store.documents[rule["document"]]), program["status"], rule["document"])


def us_rates(store, iso, group):
    """US duty on one country's goods: country-wide chapter 99 headings, the WITS average, other listed headings."""
    lines = []
    wide = store.country_wide(iso)
    for h in wide:
        rule = ("%g points on top of the ordinary rate" % h["points"] if h["kind"] == "additive"
                else "%g%% in total, absorbing the ordinary rate" % h["points"])
        lines.append(line("US duty on goods of %s: %s under heading %s, %s (%s). Exemption lists apply."
                          % (store.name(iso), rule, h["htsno"], h["program"]["name"], h["program"]["status"]),
                          store.heading_citation(h), h["program"]["status"], h["htsno"]))
    if not wide:
        schedule = {"source": "USITC HTS chapter 99, %s" % store.release["title"],
                    "url": "https://hts.usitc.gov/", "period": store.release["title"],
                    "retrieved": store.manifest["hts"]["retrieved"]}
        lines.append(line("No live country-wide chapter 99 heading in the stored schedule names %s. "
                          "Product-list duties can still apply." % store.name(iso), schedule, "in force", "hts"))
    lines.append(wits_line(store, US, iso, group))
    others = [h for h in store.headings_for(iso) if h not in wide and h["program"]["status"] == "in force"]
    if others:
        first = others[0]
        lines.append(line("%d more live headings name %s for listed products, for example %s (%s: %s)."
                          % (len(others), store.name(iso), first["htsno"], first["program"]["name"], first["general"]),
                          store.heading_citation(first), "in force", first["htsno"]))
    return lines


def their_rates(store, iso, group):
    """One country's tariff on US goods, then on goods from the whole world, from WITS."""
    return [wits_line(store, iso, US, group), wits_line(store, iso, WORLD, group)]


def wits_line(store, reporter, partner, group):
    """The WITS trade-weighted averages for one product group, or the reason there is no figure."""
    table = store.table(reporter, partner)
    who = "%s tariff on goods from %s" % (store.name(reporter), store.name(partner))
    wanted = group or "All Products"
    row = table.rows.get(wanted) if table else None
    if row is None or (row["ahs_weighted"] is None and row["mfn_weighted"] is None):
        reason = store.gap(reporter, partner) or "no average is published for %s" % wanted
        wits = {"source": "World Bank WITS", "url": "https://wits.worldbank.org",
                "period": "", "retrieved": store.manifest["wits"]["retrieved"]}
        return line("%s, %s: no figure. %s." % (who, wanted, reason[:1].upper() + reason[1:]), wits, "gap", "wits")
    parts = ["%s %.2f%%" % (label, row[f]) for label, f in
             (("applied (trade-weighted)", "ahs_weighted"), ("MFN (trade-weighted)", "mfn_weighted"))
             if row[f] is not None]
    tail = (" Ordinary rates only; chapter 99 duties are extra." if reporter == US else
            " Duties announced after %d, including retaliation, are not in it." % table.year)
    return line("%s, %s, %d: %s.%s" % (who, wanted, table.year, ", ".join(parts), tail),
                store.citation(table), "statistics", "wits")


def proposals(store, pattern):
    """The newest proposed or under-review documents whose title matches the country pattern."""
    lines = []
    for document in sorted(store.documents.values(), key=lambda d: d["publication_date"], reverse=True):
        if corpus.stage(document) != PROPOSED_STAGE or not pattern.search(document["title"]):
            continue
        closes = document.get("comments_close_on")
        lines.append(line("%s: %s%s" % (document["publication_date"], document["title"],
                                        " Comments close %s." % closes if closes else ""),
                          fedreg_citation(store, document), PROPOSED_STAGE, document["document_number"]))
    return lines[:MOST_PROPOSALS]


# -- two countries side by side ---------------------------------------------
def cell(text, citation, value=None, kind=None):
    """One country's figure on one row of a comparison: its words, its citation, and the number compared (if any)."""
    return {"text": text, "citation": citation, "value": value, "kind": kind}


def higher(store, isos, cells):
    """The name of the country with the higher figure, "same", or None when the two are not one measure."""
    first, second = cells
    if first["value"] is None or second["value"] is None or first["kind"] != second["kind"]:
        return None
    if first["value"] == second["value"]:
        return "same"
    return store.name(isos[0] if first["value"] > second["value"] else isos[1])


def wide_cell(store, iso):
    """The live country-wide chapter 99 heading on one country's goods (the first, as us_rates gives it)."""
    wide = store.country_wide(iso)
    if not wide:
        line_ = us_rates(store, iso, None)[0]
        return cell("None in the stored schedule", line_["citation"], 0.0, "additive")
    h = wide[0]
    text = ("+%g points (%s)" % (h["points"], h["htsno"]) if h["kind"] == "additive"
            else "%g%% in total (%s)" % (h["points"], h["htsno"]))
    return cell(text, store.heading_citation(h), h["points"], h["kind"])


def program_cell(store, program, iso):
    """The live rated headings of one tariff action that name the country; else those for any origin."""
    rated = [h for h in store.headings if h["program"]["id"] == program["id"] and h["kind"] in ("additive", "total")
             and h["program"]["status"] == "in force"]
    own = [h for h in rated if store.applies_to(h, iso)]
    chosen = own or [h for h in rated if h["countries"] in ([], ["*"])]
    if not chosen:
        return cell("No live rated heading", fedreg_citation(
            store, store.documents[program["evidence"][0]["document"]]), None, None)
    shown = ", ".join("%s %s" % (h["htsno"], "+%g" % h["points"] if h["kind"] == "additive" else "%g%%" % h["points"])
                      for h in chosen[:MOST_HEADINGS])
    more = " and %d more" % (len(chosen) - MOST_HEADINGS) if len(chosen) > MOST_HEADINGS else ""
    text = ("%s%s (headings naming %s)" % (shown, more, store.name(iso)) if own
            else "%s%s (headings for any origin; none names %s)" % (shown, more, store.name(iso)))
    # Two countries under the same headings for any origin pay the same; headings of their own are not one number.
    return cell(text, store.heading_citation(chosen[0]), None if own else shown, None if own else "any origin")


def wits_cells(store, reporter, partner, group):
    """The applied and MFN trade-weighted averages from the WITS line, or the line's reason for no figure."""
    line_ = wits_line(store, reporter, partner, group)
    if line_["stage"] == "gap":
        reason = line_["text"].split(": no figure. ", 1)[1]
        return [cell("No figure: " + reason, line_["citation"])] * 2, line_
    row = store.table(reporter, partner).rows[group or "All Products"]
    out = []
    for field in ("ahs_weighted", "mfn_weighted"):
        value = row[field]
        out.append(cell("%.2f%%" % value, line_["citation"], value, "percent") if value is not None
                   else cell("No figure: WITS gives no %s average" % field.split("_")[0].upper(), line_["citation"]))
    return out, line_


def comparison(store, pair, group, program=None, theirs=False):
    """Two countries side by side, in the order the question named them, from the same stored figures and lines
    the one-country answer uses.

    Returns (lines, table): the answer lines of each country in turn (every one cited), and a table of rows
    {"measure", "cells": [first, second], "higher"} with "missing", the names of the countries with no stored
    figure on a row. Nothing is filled in for a missing figure; the cell says why it is missing.
    """
    isos = [iso for iso, _ in pair]
    wanted = group or "All Products"
    rows, lines = [], []
    if theirs:
        for iso in isos:
            lines += their_rates(store, iso, group)
        specs = [("Tariff on US goods, %s, applied (trade-weighted)" % wanted, US, 0),
                 ("Tariff on US goods, %s, MFN (trade-weighted)" % wanted, US, 1),
                 ("Tariff on goods from the world, %s, applied (trade-weighted)" % wanted, WORLD, 0)]
        for measure, partner, which in specs:
            cells = [wits_cells(store, iso, partner, group)[0][which] for iso in isos]
            rows.append({"measure": measure, "cells": cells})
    else:
        for iso in isos:
            lines += us_rates(store, iso, group)
            if program:
                lines += program_lines(store, program, iso)
        rows.append({"measure": "US country-wide chapter 99 duty", "cells": [wide_cell(store, iso) for iso in isos]})
        if program:
            rows.append({"measure": "US %s" % program["name"],
                         "cells": [program_cell(store, program, iso) for iso in isos]})
        for which, label in ((0, "applied"), (1, "MFN")):
            rows.append({"measure": "US ordinary rate, %s, %s (trade-weighted)" % (wanted, label),
                         "cells": [wits_cells(store, US, iso, group)[0][which] for iso in isos]})
    for row in rows:
        row["higher"] = higher(store, isos, row["cells"])
        row["missing"] = [store.name(iso) for iso, c in zip(isos, row["cells"]) if c["text"].startswith("No figure")]
    table = {"countries": [{"iso": iso, "name": store.name(iso), "words": words} for iso, words in pair],
             "direction": "theirs" if theirs else "us", "group": wanted, "rows": rows,
             "missing": sorted({name for row in rows for name in row["missing"]}, key=[store.name(i) for i in isos].index)}
    return lines, table
