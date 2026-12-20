"""KORUS Annex 6-A and CAFTA-DR Annex 4.1: the product-specific rules of origin by code, and the de minimis articles
that forgive the materials that miss them.

Both annexes are written in the grammar of USMCA Annex 4-B (they come from the same NAFTA model), so the rules are
read by `usmca.parse_rules`: each chapter, heading or subheading with its alternatives, each alternative with the
change of tariff classification it asks for, the codes it excepts or lets a material come from, and any regional
value content test. Two things differ:

* the value test is by the build-up and build-down methods (and, for some KORUS engines and vehicle parts, net
  cost): "provided there is a regional value content of not less than: (a) 35 percent under the build-up method, or
  (b) 45 percent under the build-down method";
* the PDF's layout: page numbers "6-26" and "Annex 4.1-46", footnote marks glued to a word ("method2"), and a
  section's number and title on lines of their own.

KORUS prints no rule for chapters 50 to 63 in Annex 6-A: they are in Annex 4-A (Specific Rules of Origin for Textile
or Apparel Goods), whose Section XI is stored and read by the same parser once its layout is made Annex 6-A's
(`textile_layout`: the code is printed on the rule's first line without its dot, "5208-5212 A change to heading 52.08
through 52.12 ...", and a chapter's title follows a dash). CAFTA-DR prints them in Annex 4.1 itself, after the notes
for chapters 50 to 63.

Each way of a textile rule also gets the stage of production it makes the good start from (`forward`): the first of
fiber, yarn and fabric at which some non-originating material of chapters 50 to 55 and 58 to 60 would fail the way.
"yarn" is the yarn-forward rule of apparel: fibers may come from anywhere, but the yarns (and so the fabrics made of
them) must be formed in the territory of the Parties, because the way excepts them.

What is stored, in data/fta_origin/texts.jsonl, one record per passage: Part II of each annex (the rules, cleaned
of page furniture, `excerpt`), the de minimis article of each agreement (KORUS Article 6.6, CAFTA-DR Article 4.6),
the exceptions to it (KORUS Annex 6-B, CAFTA-DR Annex 4.6), and CAFTA-DR Article 3.25.7 and 3.25.8, the de minimis
by weight of a textile or apparel good that Article 4.6.2 sends it to, with 3.25.9 on goods put up in sets; and for KORUS Section XI of Annex 4-A (the rules
of chapters 50 to 63 and the chapter rules) and Article 4.2.7, the de minimis by weight Article 6.6.2 sends a textile
or apparel good to. The rules read from the excerpts are the dbt
seed warehouse/seeds/fta_origin_rules.csv, one row per way to qualify (`seed_rows`); a dbt test finds every row's
words in the stored text, and a Python test holds the seed to what `parse` reads.
"""
import re
from dataclasses import dataclass

from . import http, usmca

AGREEMENTS = ("KORUS", "CAFTA-DR")
SECTION = re.compile(r"^Section [IVXL]+\b")
FOOTNOTE = re.compile(r"^\d{1,2}\s+(?:“|[A-Z])")
# A code's own words that are not a rule: "See Annex 4-A (Specific Rules of Origin for Textile or Apparel Goods) for goods
# with an outer surface of textile materials." (KORUS 42.02, 70.19, 94.04) and "Heading Rule 1: ..." (KORUS 96.19).
NOTES = ("Note", "See Annex", "Heading Rule")
# A paragraph that heads the rules of some goods of a code (CAFTA-DR 22.07: "Within quota:"); KORUS's "For subheading
# 8413.92, no change in tariff classification is required, provided that there is a regional value content of not less
# than:" is a way of the rule, not a scope.
SCOPE = r"(?:For (?!.*\bno change\b).*|Within quota|Outside quota):"
CONTINUED = (" or", " and", ",", " through", " from")
TITLE = re.compile(r"^(?:Chapter \d{1,2}|Section [IVXL]+)$")
GLUED_MARK = re.compile(r"(?<=[a-z]{2})\d{1,2}\b|(?<=[a-z]{2}\.)\d{1,2}$")
# Words the CAFTA-DR PDF's text layer splits in two, each seen in the stored text (KORUS's splits none).
SPLIT_WORDS = {"ch ange": "change", "ch apter": "chapter", "chapte r": "chapter", "or igin": "origin", "ru les": "rules",
               "de fined": "defined", "de scribed": "described", "bot h": "both", "bo th": "both",
               "terr itory": "territory", "territo ry": "territory", "th e": "the", "Di stillation": "Distillation",
               "anal ytical": "analytical", "cont rolled": "controlled", "im ported": "imported", "pe rformed": "performed",
               "separa tion": "separation", "elimin ation": "elimination", "eliminati on": "elimination",
               "notchi ng": "notching", "at tachments": "attachments", "Unite d": "United", "ag reement": "agreement",
               "Mexi co": "Mexico", "Cana da": "Canada"}


@dataclass(frozen=True)
class Annex:
    agreement: str
    name: str                   # "Annex 6-A (Specific Rules of Origin)"
    url: str
    start: str                  # the line Part II starts on
    end: str                    # the line after the last rule, or '' for the end of the file
    page: str                   # pattern of a page number line


ANNEXES = {
    "KORUS": Annex("KORUS", "Annex 6-A (Specific Rules of Origin)",
                   "https://ustr.gov/sites/default/files/Annex_6-A_SPECIFIC_RULES_OF_ORIGIN.pdf",
                   "Part II -- Specific Rules of Origin", "", r"^6-\d+$"),
    "CAFTA-DR": Annex("CAFTA-DR", "Annex 4.1 (Specific Rules of Origin)",
                      "https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file23_3943.pdf",
                      "Part II – Specific Rules of Origin", "Appendix 4.1-A", r"^Annex 4\.1-\d+$"),
}

# KORUS Annex 4-A: the rules of chapters 50 to 63 are its Section XI, which ends where Chapter 70's rule starts.
TEXTILE_ANNEX = Annex("KORUS", "Annex 4-A (Specific Rules of Origin for Textile or Apparel Goods)",
                      "https://ustr.gov/sites/default/files/Annex_4-A_SPECIFIC_RULES_OF_ORIGIN_FOR_TEXTILES_AND_APPAREL_GOODS.pdf",
                      "Section XI", "Chapter 70", r"^4-\d+$")
TEXTILE_PASSAGE = "Annex 4-A, Section XI"
ANNEX_PASSAGES = {"KORUS": "Annex 6-A, Part II", "CAFTA-DR": "Annex 4.1, Part II"}

# The articles: (agreement, passage, URL of the chapter's PDF, the line the passage starts on, the line after it).
CHAPTER_URLS = {
    "KORUS": "https://ustr.gov/sites/default/files/KORUS%20-CHAPTER%20SIX-%20RULES%20OF%20ORIGIN%20AND%20ORIGIN%20PROCEDURES.pdf",
    "KORUS Annex 6-B": "https://ustr.gov/sites/default/files/Annex_6-B_EXCEPTIONS_TO_ARTICLE%206.6.pdf",
    "CAFTA-DR": "https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file240_3921.pdf",
    "CAFTA-DR Chapter 3": "https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file721_3920.pdf",
    "KORUS Chapter 4": "https://ustr.gov/sites/default/files/KORUS-CH4-TEXTILES_AND-APPAREL%20-%20seperate.pdf",
    "KORUS Annex 4-B": "https://ustr.gov/sites/default/files/"
                       "Annex_4-B_Fibers_Yarns_and_Fabrics_Not_Available_in_Commercial_Quantities.pdf",
    "KORUS Appendix 4-B-1": "https://ustr.gov/sites/default/files/"
                            "Annex_4-B-1_Fibers_Yarns_and_Fabrics_Not_Available_in_Commercial_Quantities.pdf",
    "CAFTA-DR Annex 4.1": "https://ustr.gov/sites/default/files/uploads/agreements/cafta/asset_upload_file23_3943.pdf",
}
PASSAGES = (
    ("KORUS", "Article 6.6", "KORUS", "ARTICLE 6.6: DE MINIMIS", "ARTICLE 6.7"),
    ("KORUS", "Annex 6-B", "KORUS Annex 6-B", "Article 6.6 shall not apply to:", ""),
    ("CAFTA-DR", "Article 4.6", "CAFTA-DR", "Article 4.6: De Minimis", "Article 4.7"),
    ("CAFTA-DR", "Annex 4.6", "CAFTA-DR", "Article 4.6 shall not apply to:", "Annex 4.7"),
    ("CAFTA-DR", "Article 3.25.7 and 3.25.8", "CAFTA-DR Chapter 3", "De Minimis", "Treatment of Sets"),
    ("CAFTA-DR", "Article 3.25.9", "CAFTA-DR Chapter 3", "Treatment of Sets", "Treatment of Nylon Filament Yarn"),
    ("KORUS", "Article 4.2.7", "KORUS Chapter 4", "De Minimis", "Treatment of Sets"),
    ("KORUS", "Article 4.2.8", "KORUS Chapter 4", "Treatment of Sets", "ARTICLE 4.3"),
    ("KORUS", "Annex 4-B", "KORUS Annex 4-B", "Annex 4-B", ""),
    ("KORUS", "Appendix 4-B-1", "KORUS Appendix 4-B-1", "Appendix 4-B-1", "1 For greater certainty"),
    # Accumulation and cumulation: KORUS Article 6.5, CAFTA-DR Article 4.5, and CAFTA-DR Appendix 4.1-B (Cumulation in
    # Chapter 62, which Chapter Rule 5 of chapter 62 sends to), its paragraph 1 with footnote 1(a) and (b), the dates
    # on which it enters into force for materials produced in Mexico and in Canada.
    ("KORUS", "Article 6.5", "KORUS", "ARTICLE 6.5: ACCUMULATION", "ARTICLE 6.6"),
    ("CAFTA-DR", "Article 4.5", "CAFTA-DR", "Article 4.5: Accumulation", "Article 4.6"),
    ("CAFTA-DR", "Appendix 4.1-B", "CAFTA-DR Annex 4.1", "Appendix 4.1-B", "(c) For purposes of this Rule"),
)

# The Office of Textiles and Apparel (ITA) on what became of Annex 4-B: its page for Korea says when it ceased to apply.
ITA_KOREA = ("KORUS", "ITA, Korea Commercial Availability", "https://www.trade.gov/fta-commercial-availability-korea")
ITA_START, ITA_END = "Annex 4-B, the commercial availability provision", "in the territories of the Parties."


def pdf_text(data):
    return usmca.pdf_text(data)


def fetch(url, **kwargs):
    return http.get(url, timeout=120, **kwargs)


def _clean(line, page):
    line = re.sub(r"\s+", " ", line).strip()
    if re.match(page, line) or FOOTNOTE.match(line):
        return None
    for split, whole in SPLIT_WORDS.items():
        line = re.sub(r"\b%s\b" % split, whole, line)
    line = GLUED_MARK.sub("", line)
    return re.sub(r"\b(\d{4}\.) (\d{2})\b", r"\1\2", line.replace(" ,", ","))


def _lines(text, start, end, page):
    """The cleaned lines from the line that starts with `start` to the one before the line that starts with `end`,
    runs of blank lines kept as one."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    first = next(i for i, line in enumerate(lines) if line.startswith(start))
    last = next((i for i, line in enumerate(lines) if i > first and end and line.startswith(end)), len(lines))
    out = []
    for line in text.splitlines()[first:last]:
        line = _clean(line, page)
        if line is None:
            continue
        if out and out[-1].endswith(CONTINUED) and usmca.HEADER.fullmatch(line) and not usmca.HEADER.match(line).group("rest"):
            out[-1] += " " + line   # a code alone on a line that ends a sentence ("except from 7011.20 or" / "8540.91"),
            continue                # not the heading of the next rule
        if (TITLE.match(line) or re.fullmatch(SCOPE, line)) and out and out[-1]:
            out.append("")      # the PDF does not always leave a blank line before a chapter's or section's title
        if line or (out and out[-1]):
            out.append(line)
        if re.fullmatch(SCOPE, line):
            out.append("")      # CAFTA-DR 22.07: "Within quota:" and "Outside quota:" each head their own rule
    return "\n".join(out).strip() + "\n"


def excerpt(text, agreement):
    """Part II of the annex (the rules), one line as printed per line, without page numbers and footnotes."""
    annex = ANNEXES[agreement]
    return _lines(text, annex.start, annex.end, annex.page)


def passage(text, start, end):
    """A passage of a chapter's or annex's text, from its first line to the line before `end`, without page
    numbers ("6-5", "4-19", "3-21", "Annex 4.1-138") and footnotes. A line the PDF breaks after the hyphen of "non-" (CAFTA-DR Article
    3.25.9: "the non-" / "originating goods") is joined to the next, so the word reads as printed."""
    return _lines(text, start, end, r"^(?:\d-\d+|Annex 4\.1-\d+)$").replace(" non-\n", " non-")


def ita_paragraph(html):
    """The paragraph of ITA's Korea Commercial Availability page that says Annex 4-B ceased to apply, as plain text on
    one line (the page's tags and entities removed)."""
    import html as entities
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    text = re.sub(r"\s+", " ", entities.unescape(re.sub(r"<[^>]+>", " ", text)))
    start = text.index(ITA_START)
    return text[start:text.index(ITA_END, start) + len(ITA_END)].strip() + "\n"


# Appendix 4-B-1 prints one list per Party, each headed "List of <Party>:", then the Note.
SHORT_SUPPLY_PARTIES = (("Korea", "List of Korea:"), ("United States", "List of the United States:"))


def short_supply_lists(text):
    """{party: [entry]} of Appendix 4-B-1 as stored: the lines under each Party's heading, up to the next heading or
    the Note. A list printed as "No items." has no entry. Any other line is an entry the program has no reader for
    (a replacement list would print descriptions and codes in a layout not yet seen), so it raises ValueError rather
    than guess at one."""
    lines = [l.strip() for l in text.splitlines()]
    out = {}
    heads = [h for _, h in SHORT_SUPPLY_PARTIES]
    for party, heading in SHORT_SUPPLY_PARTIES:
        start = lines.index(heading) + 1
        end = next(i for i in range(start, len(lines)) if lines[i] in heads or lines[i].startswith("Note:"))
        printed = [l for l in lines[start:end] if l]
        if printed == ["No items."]:
            out[party] = []
        else:
            raise ValueError("Appendix 4-B-1, %s prints %r: read the entries by hand" % (heading, printed))
    return out


SHORT_SUPPLY_FIELDS = ("party", "list_heading", "entry", "description", "hs_codes", "quote", "passage")


def short_supply_rows(text):
    """Rows of the seed korus_short_supply: one per entry of each Party's list in Appendix 4-B-1 (entry 1, 2, ...)
    with its description and codes; a list with no entry has one row, entry 0, quoting the words it prints instead."""
    rows = []
    for party, heading in SHORT_SUPPLY_PARTIES:
        entries = short_supply_lists(text)[party]
        if not entries:
            rows.append({"party": party, "list_heading": heading, "entry": 0, "description": "", "hs_codes": "",
                         "quote": "%s No items." % heading, "passage": "Appendix 4-B-1"})
    return rows


# What the origin page, the workbook and the brief quote of Section XI's Rules 1 to 3, Annex 4-B (the lists' terms and
# end) and Article 4.2.8 (sets), and of CAFTA-DR Article 3.25.9 (its sets), as printed (typed from USTR's PDFs; the test korus_textile_provisions_quote_the_text
# finds each in the stored passage). value: the figure the provision sets, where it sets one.
TEXTILE_PROVISIONS = (
    ("rule_1", "Annex 4-A, Section XI", "Section XI, Rule 1",
     "Rule 1: An importing Party shall consider a textile good of Chapter 51, 52, 54, 55, 58, or 60 to be originating "
     "if it is wholly formed and finished in the territory of one or both of the Parties from: (a) one or more fibers "
     "and yarns on its list in Appendix 4-B-1; or (b) a combination of the fibers and yarns referred to in "
     "subparagraph (a) and one or more fibers and yarns originating under this Annex.", ""),
    ("rule_2", "Annex 4-A, Section XI", "Section XI, Rule 2",
     "Rule 2: An importing Party shall consider an apparel good of Chapter 61 or 62 to be originating if it is cut or "
     "knit to shape, or both, and sewn or otherwise assembled in the territory of one or both of the Parties, and if "
     "the fabric of the outer shell, exclusive of collars and cuffs, where applicable, is wholly of: (a) one or more "
     "fabrics on its list in Appendix 4-B-1; or (b) one or more fabrics or knit to shape components formed in the "
     "territory of one or both of the Parties from one or more of the yarns on its list in Appendix 4-B-1; or (c) any "
     "combination of the fabrics referred to in subparagraph (a), the fabrics or knit to shape components referred to "
     "in subparagraph (b), or one or more fabrics or knit to shape components originating under this Annex.", ""),
    ("rule_3", "Annex 4-A, Section XI", "Section XI, Rule 3",
     "Rule 3: An importing Party shall consider an apparel good of Chapter 61 or 62 to be originating regardless of "
     "the origin of any visible lining fabric described in Chapter Rule 1 for Chapter 61 or Chapter 62, as the case "
     "may be, if such material is included in its list in Appendix 4-B-1 and the good meets all other applicable "
     "requirements for preferential tariff treatment under this Agreement.", ""),
    ("annex_4b_1", "Annex 4-B", "Annex 4-B, paragraph 1",
     "an importing Party shall add a fiber, yarn, or fabric to its list in Appendix 4-B-1, if it determines, based on "
     "information supplied by interested entities, that the fiber, yarn, or fabric is not available in commercial "
     "quantities in a timely manner in its territory", ""),
    ("annex_4b_5", "Annex 4-B", "Annex 4-B, paragraph 5(b)",
     "An importing Party shall apply the treatment provided for in subparagraph (a) to goods imported into its "
     "territory up to a quantity of 100 million square meter equivalents in each of the first five calendar years in "
     "which this Agreement is in force.", "100000000"),
    ("annex_4b_13", "Annex 4-B", "Annex 4-B, paragraph 13",
     "Unless the Parties otherwise agree, this Annex shall cease to apply beginning on January 1 of the sixth calendar "
     "year in which this Agreement is in force.", ""),
    ("appendix_note", "Appendix 4-B-1", "Appendix 4-B-1, Note",
     "A Party’s list in this Appendix shall remain in effect until the Party publishes a replacement list that, in "
     "accordance with Annex 4-B, makes changes in its list.", ""),
    ("ita_ceased", "ITA, Korea Commercial Availability", "ITA, Office of Textiles and Apparel",
     "Annex 4-B, the commercial availability provision of the U.S.-Korea FTA, ceased to apply beginning on January 1, "
     "2017. As a result, after that date articles that had been included in Appendix 4-B-1 are no longer treated as "
     "originating goods for purposes of the specific rules of origin in Annex-4-A of the Agreement.", "20170101"),
    ("article_4_2_8", "Article 4.2.8", "Article 4.2.8",
     "Notwithstanding the specific rules of origin set out in Annex 4-A, textile or apparel goods classifiable under "
     "General Rule of Interpretation 3 of the Harmonized System as goods put up in sets for retail sale shall not be "
     "regarded as originating goods unless each of the goods in the set is an originating good or the total value of "
     "the non-originating goods in the set does not exceed ten percent of the customs value of the set.", "10"),
    ("cafta_3_25_9", "Article 3.25.9", "CAFTA-DR Article 3.25.9",
     "Notwithstanding the specific rules of origin in Annex 4.1 (Specific Rules of Origin), textile or apparel goods "
     "classifiable as goods put up in sets for retail sale as provided for in General Rule of Interpretation 3 of the "
     "Harmonized System, shall not be regarded as originating goods unless each of the products in the set is an "
     "originating good or the total value of the non-originating goods in the set does not exceed ten percent of the "
     "adjusted value of the set.", "10"),
)
TEXTILE_PROVISION_FIELDS = ("key", "agreement", "passage", "provision", "quote", "value")


def textile_provision_rows():
    """Rows of the seed korus_textile_provisions (a key starting cafta_ is CAFTA-DR's)."""
    return [{"key": key, "agreement": "CAFTA-DR" if key.startswith("cafta_") else "KORUS", "passage": passage,
             "provision": provision, "quote": quote, "value": value} for key, passage, provision, quote, value in TEXTILE_PROVISIONS]


def textile_excerpt(text):
    """Section XI of KORUS Annex 4-A: Rules 1 to 3 of the section, and for each of chapters 50 to 63 its chapter rules
    and its rules by code, one line as printed per line, without page numbers ("4-13")."""
    return _lines(text, TEXTILE_ANNEX.start, TEXTILE_ANNEX.end, TEXTILE_ANNEX.page)


TEXTILE_CODE = re.compile(r"^(\d{2})(\d{2})(?:-(\d{2})(\d{2}))?(?=\s)")
TEXTILE_TITLE = re.compile(r"^(Chapter \d{1,2}) [-–] ")


def textile_layout(excerpt):
    """Annex 4-A's lines in Annex 6-A's layout, for `parse`: a heading printed without its dot at the start of a line
    gets it ("5208-5212 A change" -> "52.08-52.12 A change"; "5111 through 5112," in a chapter rule's list too, which
    is no rule and stays outside any), and "Chapter 52 - Cotton" loses its dash. The rule's own words are untouched,
    so they are still found in the stored text."""
    out = []
    for line in excerpt.splitlines():
        line = TEXTILE_CODE.sub(lambda m: "%s.%s" % m.group(1, 2) + ("-%s.%s" % m.group(3, 4) if m.group(3) else ""),
                                line)
        out.append(TEXTILE_TITLE.sub(r"\1 ", line))
    return "\n".join(out) + "\n"


def parse_textile(excerpt):
    """[rule] of Section XI of KORUS Annex 4-A, as `parse` reads Annex 6-A. Section XI's Rules 1 to 3 and each chapter's
    chapter rules come before any code, so they head no rule; `chapter_rule` quotes them."""
    return parse(textile_layout(excerpt))


def chapter_rule(excerpt, chapter, number):
    """The words of "Chapter Rule <number>:" of a chapter of Annex 4-A's Section XI, on one line; '' when not printed."""
    words = flat(excerpt)
    start = re.search(r"Chapter %d - (?:(?!Chapter \d{2} - ).)*?Chapter Rule %d: " % (int(chapter), number), words)
    if not start:
        return ""
    rest = words[start.end():]
    end = re.search(r" (?:Chapter Rule \d+:|\d{4}(?:\.\d{2})?(?:-\d{4}(?:\.\d{2})?)? A change|Chapter \d{2} - )", rest)
    return rest[:end.start() if end else len(rest)].strip()


COMPONENT_RULE = re.compile(r"the rule applicable to that good shall only apply to the component that determines the "
                            r"tariff classification of the good and such component must satisfy the tariff change "
                            r"requirements set out in the rule for that good")


def component_rule(excerpt, chapter):
    """(Chapter Rule number, its words) of chapters 61 to 63 that apply the rule to the component that determines the
    good's classification only (61: Rule 2, 62: Rule 3, 63: Rule 1); (0, '') for another chapter."""
    for number in (1, 2, 3):
        words = chapter_rule(excerpt, chapter, number)
        if COMPONENT_RULE.search(words):
            return number, words
    return 0, ""


# The stages of textile production, by HS heading (chapters 50 to 55: fibers, yarns, woven fabrics; 58.01 and 58.02,
# woven pile and terry fabrics; chapter 60, knitted fabrics). A way is "yarn forward" when no fiber but some yarn would
# fail it as a non-originating material.
STAGES = (
    ("fiber", ("5001-5003", "5101-5105", "5201-5203", "5301-5305", "5501-5507")),
    ("yarn", ("5004-5006", "5106-5110", "5204-5207", "5306-5308", "5401-5406", "5508-5511")),
    ("fabric", ("5007-5007", "5111-5113", "5208-5212", "5309-5311", "5407-5408", "5512-5516", "5801-5802",
                "6001-6006")),
)


def _headings(spans):
    for span in spans:
        low, high = span.split("-")
        for heading in range(int(low), int(high) + 1):
            yield "%04d" % heading


def _inside(code, low, high):
    return low <= code[:len(low)] <= high


def _fails(heading, first, last, shift, within, except_from, also_from):
    """Would a non-originating material of this heading (its whole heading, as 6 digits ending 00) fail the way?"""
    code = heading + "00"
    if any(_inside(code, low, high) for low, high in except_from if low.isdigit()):
        return True
    if any(_inside(code, low, high) for low, high in also_from if low.isdigit()):
        return False
    good = first
    if within and {"heading": heading == good[:4], "subheading": False, "group": _inside(code, first, last)}[within]:
        return False
    if shift == "group":
        return _inside(code, first, last)
    if shift in ("chapter", "heading"):
        size = {"chapter": 2, "heading": 4}[shift]
        return code[:size] == good[:size]
    return False


def forward(first, last, chapter, shift, within, except_from, also_from, parsed=True):
    """'fiber', 'yarn' or 'fabric': the first stage of production at which a non-originating material would fail this
    way of a rule of chapters 50 to 63 (see STAGES); '' for a way of another chapter, a way not read, or one no
    material of those stages fails."""
    if not parsed or not "50" <= chapter <= "63":
        return ""
    for stage, spans in STAGES:
        if any(_fails(h, first, last, shift, within, except_from, also_from) for h in _headings(spans)):
            return stage
    return ""


def parse(text):
    """[rule] of an excerpt, as usmca.parse_rules reads them (see its docstring); the rules of a code are those
    of the narrowest printed code or range that holds it. A code whose only words send it elsewhere ("See Annex 4-A
    (Specific Rules of Origin for Textile or Apparel Goods).") keeps them as its rule, a way the page quotes and
    leaves to the reader; where they come before a rule ("for goods with an outer surface of textile materials"),
    they are the rule's note."""
    return usmca.parse_rules(text, SECTION, NOTES, "^%s$" % SCOPE, keep_noted=True)


def flat(text):
    """The words of a stored text on one line, as the rules quote them: a line end is a space."""
    return text.replace("\n", " ").replace("  ", " ")


SEED_FIELDS = ("agreement", "rule", "first", "last", "level", "chapter", "chapter_title", "scope", "note", "rvc_role",
               "rule_text", "way", "ways", "way_text", "shift", "within", "except_from", "also_from", "rvc_build_up",
               "rvc_build_down", "rvc_net_cost", "condition_text", "applies_to", "parsed", "passage", "forward")


def _ranges(ranges):
    return " ".join(low if low == high else "%s-%s" % (low, high) for low, high in ranges)


def read_ranges(text):
    """'0401-0406 190190' -> [('0401', '0406'), ('190190', '190190')]."""
    return [tuple(part.split("-")) if "-" in part else (part, part) for part in (text or "").split()]


def seed_rows(agreement, rules, passage=None, start=1):
    """Rows of the seed fta_origin_rules for one agreement's rules: one per way to qualify, each with the passage the
    rule is printed in (Part II of the agreement's annex, or KORUS Annex 4-A's Section XI) and, for chapters 50 to 63,
    the stage its way makes the good start from (`forward`). start: the number of the first rule (Annex 4-A's rules
    follow Annex 6-A's)."""
    rows = []
    passage = passage or ANNEX_PASSAGES[agreement]
    for number, rule in enumerate(rules, start):
        for position, a in enumerate(rule["alternatives"], 1):
            rows.append({"agreement": agreement, "rule": number, "first": rule["first"], "last": rule["last"],
                         "level": rule["level"], "chapter": rule["chapter"], "chapter_title": rule["chapter_title"],
                         "scope": rule["scope"], "note": rule["note"], "rvc_role": rule["rvc_role"],
                         "rule_text": rule["text"], "way": position,
                         "ways": len(rule["alternatives"]), "way_text": a["text"], "shift": a["shift"] or "",
                         "within": a["within"] or "", "except_from": _ranges(a["except_from"]),
                         "also_from": _ranges(a["also_from"]),
                         "rvc_build_up": _number(a["rvc_build_up"]), "rvc_build_down": _number(a["rvc_build_down"]),
                         "rvc_net_cost": _number(a["rvc_net_cost"]), "condition_text": a["condition"],
                         "applies_to": a["applies_to"], "parsed": int(a["parsed"]), "passage": passage,
                         "forward": forward(rule["first"], rule["last"], rule["chapter"], a["shift"], a["within"],
                                            a["except_from"], a["also_from"], a["parsed"])})
    return rows


def _number(value):
    return "" if value is None else str(value)


def rules_from_seed(rows, agreement):
    """[rule] as usmca.parse gives them, from the seed's rows of one agreement, in order (for TariffBook.add_origin_rules)."""
    rules = {}
    for row in rows:
        if row["agreement"] != agreement:
            continue
        rule = rules.setdefault(int(row["rule"]), {
            "first": row["first"], "last": row["last"], "level": row["level"], "chapter": row["chapter"],
            "chapter_title": row["chapter_title"], "scope": row["scope"], "note": row["note"], "vehicle_note": False,
            "rvc_role": row["rvc_role"], "text": row["rule_text"], "alternatives": []})
        rule["alternatives"].append({
            "text": row["way_text"], "shift": row["shift"] or None, "within": row["within"] or None,
            "except_from": read_ranges(row["except_from"]), "also_from": read_ranges(row["also_from"]),
            "rvc_transaction_value": None, "rvc_net_cost": _int(row["rvc_net_cost"]),
            "rvc_build_up": _int(row["rvc_build_up"]), "rvc_build_down": _int(row["rvc_build_down"]),
            "condition": row["condition_text"], "applies_to": row["applies_to"], "parsed": row["parsed"] in ("1", 1)})
    return [rules[number] for number in sorted(rules)]


def _int(text):
    return int(text) if str(text).strip() else None
