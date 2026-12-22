"""The lines of a chatbot answer, each built from one stored source and carrying its citation.

Every function takes the store and what the question named, and returns lines of the form
{"text", "citation", "stage", "document"}. Which of them a question gets is decided in chat.py.
"""
from . import comparison, corpus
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
    wide = store.country_wide(iso)
    lines = country_wide_lines(store, iso, wide)
    lines.append(wits_line(store, US, iso, group))
    others = [h for h in store.headings_for(iso) if h not in wide and h["program"]["status"] == "in force"]
    if others:
        first = others[0]
        lines.append(line("%d more live headings name %s for listed products, for example %s (%s: %s)."
                          % (len(others), store.name(iso), first["htsno"], first["program"]["name"], first["general"]),
                          store.heading_citation(first), "in force", first["htsno"]))
    return lines


def country_wide_lines(store, iso, wide):
    """A line per live country-wide chapter 99 heading naming the country, or one line saying there is none."""
    lines = []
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


# -- two countries: one column each, from the figures of the Two countries page (comparison.py) ------------------
def compared_rate(store, reporter, partner, group):
    """One rate of the Two countries page as an answer line, with its WITS table and year, or the reason it is
    missing. Returns (line, the rate) so that the two columns can be set against each other."""
    found = comparison.rate(store, reporter, partner, group)
    who = ("Ordinary US rate on goods of %s" % store.name(partner) if reporter == US else
           "%s tariff on goods from %s" % (store.name(reporter), store.name(partner)))
    if found["value"] is None:
        reason = found["why"] or "no average is published for %s" % found["group"]
        wits = {"source": "World Bank WITS", "url": "https://wits.worldbank.org",
                "period": "", "retrieved": store.manifest["wits"]["retrieved"]}
        return line("%s, %s: no figure. %s." % (who, found["group"], reason[:1].upper() + reason[1:]),
                    wits, "gap", "wits"), found
    tail = (" Chapter 99 duties are extra." if reporter == US else
            " Duties announced after %d, including retaliation, are not in it." % found["period"])
    return line("%s, %s, %d: %.2f%% (%s).%s" % (who, found["group"], found["period"], found["value"],
                                                comparison.MEASURES[found["measure"]], tail),
                store.citation(found["table"]), "statistics", "wits"), found


def compared_column(store, iso, group, theirs, program=None):
    """(lines, the rate compared) of one country: its tariff on US goods and on the world when `theirs`,
    else the US duty on its goods: country-wide headings, the ordinary rate and the named action's headings."""
    if theirs:
        first, found = compared_rate(store, iso, US, group)
        return [first, compared_rate(store, iso, WORLD, group)[0]], found
    ordinary, found = compared_rate(store, US, iso, group)
    lines = country_wide_lines(store, iso, store.country_wide(iso)) + [ordinary]
    return lines + (program_lines(store, program, iso) if program else []), found


def comparison_summary(store, codes, found, theirs):
    """One sentence setting the two compared rates side by side; it repeats figures of the cited lines below it."""
    names = [store.name(code) for code in codes]
    what = ("tariff on US goods" if theirs else "ordinary US rate") + ", " + found[0]["group"]
    if any(f["value"] is None for f in found):
        have = [n for n, f in zip(names, found) if f["value"] is not None]
        return "%s: %s. The two cannot be set against each other." % (
            what[:1].upper() + what[1:], "only %s has a figure" % have[0] if have else "neither has a figure")
    (a, b), (va, vb) = names, [round(f["value"], 2) for f in found]
    figures = "%s %.2f%% (%d), %s %.2f%% (%d)" % (a, va, found[0]["period"], b, vb, found[1]["period"])
    if va == vb:
        verdict = "the same"
    else:
        verdict = "%s's is %.2f points higher" % ((a, va - vb) if va > vb else (b, vb - va))
    extra = ("" if theirs else " The chapter 99 duties listed under each country come on top of these rates, or "
                               "replace them where a heading sets a total.")
    return "%s: %s; %s.%s" % (what[:1].upper() + what[1:], figures, verdict, extra)
