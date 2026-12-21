"""Product-specific rules of origin of USMCA, KORUS and CAFTA-DR: does each non-originating material make the change
of tariff classification the rule of the good's code asks for, and does the good then originate?

The rules are those of USMCA Annex 4-B, KORUS Annex 6-A and CAFTA-DR Annex 4.1, stored in SQLite (see
sources/usmca.py, sources/fta_rules.py and tariff_book.py). Below, the USMCA articles; KORUS and CAFTA-DR differ as
the paragraph after the list says. For each way the rule offers (its alternatives, joined by "or"):

1. Each non-originating material is checked against the shift. A material of a code the rule excepts
   fails even if it changes chapter; a material of a code the rule names ("from subheading 8401.40")
   passes even if it does not.
2. Materials that fail may be ignored under de minimis (Article 4.12.1) when together they are worth no
   more than 10 percent of the good's transaction value (adjusted to leave out international shipping)
   or of its total cost, unless Annex 4-A excludes them. A textile or apparel good (chapters 50 to 63 and
   heading 96.19) is counted by weight instead (Article 4.12.4, which sends it to Articles 6.1.2 and 6.1.3
   of Chapter 6): the materials that fail may weigh no more than 10 percent of the good (chapters 50 to 60,
   heading 96.19) or of the component that determines its classification (chapters 61 to 63), "of which
   the total weight of elastomeric content may not exceed 7 percent". Each failing material needs its
   weight; one marked elastomeric (or of 5402.44 or 5404.11, the schedule's elastomeric yarns) counts
   whole as elastomeric content.
3. If the alternative also asks for regional value content, the good must score at least the rule's
   thresholds by one of the two methods (regional_value.qualify). Under Article 4.12.3 a good whose
   non-originating materials are all worth 10 percent or less need not meet it.

KORUS and CAFTA-DR (TERMS below). De minimis is KORUS Article 6.6.1 and CAFTA-DR Article 4.6.1: the failing materials
may be worth no more than 10 percent of the good's adjusted value (no total cost base), unless KORUS Annex 6-B or
CAFTA-DR Annex 4.6 excludes them (fta_de_minimis.sql). Neither has USMCA's Article 4.12.3: a way that asks for
regional value content asks it whatever the non-originating materials are worth, and the content is by the build-up
(VOM / AV) and build-down ((AV - VNM) / AV) methods (some KORUS engines and parts: net cost too). A CAFTA-DR textile or
apparel good (chapters 50 to 63) is counted by weight under Article 3.25.7, to which Article 4.6.2 sends it: the
failing fibers and yarns of the component that determines its classification may weigh no more than 10 percent of
that component, and Article 3.25.8 lets no non-originating elastomeric yarn into it. KORUS prints its textile rules in
Annex 4-A (Section XI, stored and read into the same seed), and Article 6.6.2 sends a textile or apparel good to Article
4.2.7: the failing fibers and yarns of the component that determines its classification may weigh no more than 7
percent of that component, and elastomeric yarns in it must be wholly formed and finished in a Party, so no
non-originating elastomeric yarn is forgiven. Chapters 61 to 63 of Annex 4-A say the rule applies to that component
only (Chapter Rule 2, 3 and 1). Each failing material's weight is shown as its own share of the component, and the
shares are added. Neither agreement has
Party-specific tariff items with stored national lines: an item a rule names is matched on its whole subheading.

Production in the region on a bought material (USMCA Article 4.11.3, through_suppliers). A material bought from a
supplier who produced it in Canada, Mexico or the United States, whose supplier's block lists the supplier's own
non-originating materials with their codes, is replaced by those materials in the test: they, not the material as a
whole, take the change of classification and de minimis, and their lines say so. A supplier elsewhere, or a block
with the supplier's figure only, leaves the material tested whole.

The good originates when any alternative is met. An alternative whose words the reader could not turn
into data, or that carries a condition no code can settle (weights, processes, "of a kind for use in a
motor vehicle"), is quoted and left to the reader.

Party-specific tariff items. Some rules are printed for a tariff item with letters, such as 8427.10.aa;
Section C of the annex lists the 8-digit lines of each Party's schedule each one stands for (for the
United States, 8427.10.aa is 8427.10.40). When the good's US line is one of them, the item's rule is the
good's rule, in place of its subheading's (Section A(c)). A material checked against an item named in a
rule ("except from tariff item 7321.90.aa") is matched on those US lines;
the rules name three items the table leaves out (8483.50.aa, 8529.90.cc, 8702.90.bb), whose US lines are read from
HTSUS General Note 11 instead (warehouse/seeds/section_c_supplement.csv) and matched the same way; a material given with 6 digits
only is matched on the whole subheading, which is stricter, and the result says so. A change "from any
other tariff item" asks that the material's line is not one of the good's item.

Renumbered lines. Section C is printed in an old schedule: 33 of its US lines are no longer lines today. The seed
warehouse/seeds/section_c_concordance.csv follows each through the USITC change records to the lines of today
(split, merged or renumbered), and a good or material on one of those lines is on the item, as if Section C printed
it: an item's lines are those it prints and those they became.

Accumulation and cumulation (CUMULATION below). A material marked as originating in a Party counts as originating
when accumulation is applied: it takes no shift test and leaves the value of non-originating materials. The page moves
its value from VNM to VOM before scoring; `assess` is told which materials those were, so the result can list them,
each with the article that counts it. The Parties are each agreement's own: USMCA Article 4.11.2 (Canada, Mexico, the
United States), KORUS Article 6.5.1 (Korea, the United States) and CAFTA-DR Article 4.5.1 (the United States, Costa
Rica, the Dominican Republic, El Salvador, Guatemala, Honduras, Nicaragua). CAFTA-DR also counts materials produced in
Canada or Mexico, but only for a good of chapter 62 (Appendix 4.1-B, paragraph 1, which Chapter Rule 5 of chapter 62
points to), and only from the dates its footnote 1 sets, which no stored record says have come: a good that meets its
rule with such a material is left "met, if the condition holds". A material marked with any other country is refused
(`check_parties`), with the Parties named.
"""
import re
from dataclasses import dataclass, field, replace

from ..sources import fta_rules, usmca
from ..tariff_book import digits
from . import korus_textiles, rule_amendments
from .regional_value import qualify

DE_MINIMIS = 10.0               # percent, Article 4.12.1 and 4.12.3
# The countries a material may be marked as originating in, by the code the page and the workbook use.
COUNTRIES = {"CA": "Canada", "MX": "Mexico", "US": "the United States", "KR": "Korea", "CR": "Costa Rica",
             "DO": "the Dominican Republic", "SV": "El Salvador", "GT": "Guatemala", "HN": "Honduras",
             "NI": "Nicaragua"}
PARTY_WORDS = {"ca": "CA", "canada": "CA", "mx": "MX", "mexico": "MX", "us": "US", "usa": "US",
               "united states": "US", "kr": "KR", "korea": "KR", "south korea": "KR", "republic of korea": "KR",
               "cr": "CR", "costa rica": "CR", "do": "DO", "dominican republic": "DO", "sv": "SV",
               "el salvador": "SV", "gt": "GT", "guatemala": "GT", "hn": "HN", "honduras": "HN", "ni": "NI",
               "nicaragua": "NI"}


@dataclass(frozen=True)
class Cumulation:
    """An article that counts a material originating in one of its countries as originating in the good's Party."""
    agreement: str
    article: str                # quoted on the row of each material it counts
    passage: str                # the stored passage it is quoted from
    parties: tuple              # country codes, as in COUNTRIES
    paragraph: int = 1          # the paragraph quoted
    chapters: tuple = ()        # the chapters of the good it reaches; () for every good

    def names(self):
        """'Korea and the United States'; 'the United States, Costa Rica, ... and Nicaragua'."""
        names = [COUNTRIES[p] for p in self.parties]
        return names[0] if len(names) == 1 else "%s and %s" % (", ".join(names[:-1]), names[-1])


CUMULATION = {
    "USMCA": Cumulation("USMCA", "Article 4.11.2", "Article 4.11", ("CA", "MX", "US"), 2),
    "KORUS": Cumulation("KORUS", "Article 6.5.1", "Article 6.5", ("KR", "US")),
    "CAFTA-DR": Cumulation("CAFTA-DR", "Article 4.5.1", "Article 4.5", ("US", "CR", "DO", "SV", "GT", "HN", "NI")),
}
# CAFTA-DR Appendix 4.1-B: materials produced in Canada or Mexico, for a good of chapter 62 only.
APPENDIX_4_1_B = Cumulation("CAFTA-DR", "Appendix 4.1-B, paragraph 1", "Appendix 4.1-B", ("CA", "MX"), 1, ("62",))
PARTIES = {p: COUNTRIES[p] for p in CUMULATION["USMCA"].parties}
# "originating in China": a mark of any country, so that one that is not a Party can be refused by name.
ORIGINATING_IN = re.compile(r"^originating in\s+(.+)$", re.IGNORECASE)
TEXTILE_CHAPTERS = ("50", "63")
TEXTILE_HEADINGS = ("9619",)    # sanitary towels, tampons, napkins and the like: Article 6.1.2 names it
WEIGHT_DE_MINIMIS = 10.0        # percent of the weight of the good or component, Articles 6.1.2 and 6.1.3
ELASTOMERIC_LIMIT = 7.0         # percent of the same weight, for the elastomeric content of those materials
ELASTOMERIC_CODES = ("540244", "540411")    # the schedule's own "Elastomeric" yarn and monofilament
UNLISTED = "materials without a code"
# The condition of the textile rules no code can settle, when it is the only one: "provided that the good is both cut
# (or knit to shape) and sewn or otherwise assembled in the territory of one or both of the Parties" (KORUS Annex
# 4-A), "... cut or knit to shape, or both, and sewn ... of one or more of the Parties" (CAFTA-DR Annex 4.1).
CUT_AND_SEWN = re.compile(r"^provided that the good is (?:both )?cut(?: \(or knit to shape\))?(?: or knit to shape)?"
                          r"(?:, or both,)? and sewn or otherwise assembled in the territory of one or (?:both|more) of "
                          r"the Parties$")
FORWARD_WORDS = {
    "fiber": "Fiber forward: this way refuses some non-originating fibers, so even the fibers of the component must be "
             "formed in the territory of the Parties.",
    "yarn": "Yarn forward: fibers may come from anywhere, but this way excepts the yarns (and the fabrics made of "
            "them), so the yarns of the component must be spun or extruded in the territory of the Parties.",
    "fabric": "Fabric forward: yarns may come from anywhere, but the fabric must be formed in the territory of the "
              "Parties.",
}
WEIGHT = re.compile(r"^(\d+(?:\.\d+)?)\s*(kg|g)$", re.IGNORECASE)
# "supplier Mexico 1500": the country where the supplier produced the material and the dollars of non-originating
# materials it used in it (USMCA Article 4.11.3).
SUPPLIER = re.compile(r"^supplier\s+(.+?)\s+\$?(\d+(?:\.\d+)?)$", re.IGNORECASE)


@dataclass(frozen=True)
class Terms:
    """What an agreement's own articles say about the parts of the check that differ between agreements."""
    annex: str                  # where the rules are printed
    article: str                # de minimis by value
    exceptions: str             # the annex of materials de minimis cannot save
    value: str                  # the value de minimis and the content are counted on
    total_cost: bool            # de minimis on the higher of the value and the total cost (USMCA Article 4.12.1)
    waiver: str                 # the article that waives value content when all VNM is within de minimis, or ''
    weight_article: str         # de minimis by weight of a textile or apparel good, or '' when not stored
    textile_headings: tuple     # headings outside chapters 50 to 63 counted as textile goods
    weight_percent: float = WEIGHT_DE_MINIMIS   # the share of the weight de minimis forgives
    textile_annex: str = ""     # where the rules of chapters 50 to 63 are printed, when not in `annex`


TERMS = {
    "USMCA": Terms("Annex 4-B", "Article 4.12.1", "Annex 4-A", "transaction value", True, "Article 4.12.3", "Article 6.1",
                   ("9619",)),
    "KORUS": Terms("Annex 6-A", "Article 6.6.1", "Annex 6-B", "adjusted value", False, "", "Article 4.2.7", (), 7.0,
                   "Annex 4-A"),
    "CAFTA-DR": Terms("Annex 4.1", "Article 4.6.1", "Annex 4.6", "adjusted value", False, "", "Article 3.25.7", ()),
}


class ShiftError(ValueError):
    """The codes or the materials cannot be checked; the message is for the user."""


@dataclass(frozen=True)
class Material:
    code: str                   # digits, 6 to 10
    value: float
    name: str = ""
    party: str = ""             # the code of the Party it originates in (COUNTRIES), or the country as typed; '' if not
    weight: float = None        # kg, for de minimis by weight (textile goods); None when not given
    marked_elastomeric: bool = False
    short_supply: bool = False  # marked by the user as on KORUS Appendix 4-B-1 (korus_textiles.short_supply)
    ticked_originating: bool = False    # a bought-in material the user marks originating (yarn_suppliers.apply: its
                                        # supplier's block, when given, decides instead)
    supplier: str = ""          # where the supplier produced it: CA, MX, US, or another country as typed
    supplier_vnm: float = None  # dollars of non-originating materials the supplier used in it (USMCA Article 4.11.3,
                                # customs/supplier_costs.py); None when not given
    inputs: tuple = ()          # (Material,) those non-originating materials with their codes, when the supplier's
                                # block lists them on lines "- 7208.51, 2400, steel plate" under the material's line
    bought: str = ""            # on one of those inputs: the label of the material its supplier used it in

    @property
    def elastomeric(self):
        """Counted as elastomeric content (Articles 6.1.2 and 6.1.3): marked so, or of the schedule's elastomeric
        yarn (5402.44) or monofilament (5404.11)."""
        return self.marked_elastomeric or self.code.startswith(ELASTOMERIC_CODES)

    @property
    def label(self):
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)


@dataclass
class MaterialCheck:
    material: Material
    passes: object              # True, False, or None when the codes cannot decide
    reason: str
    excluded: list = field(default_factory=list)    # [(letter, quote)] of Annex 4-A
    saved: bool = False         # ignored under de minimis


@dataclass
class AlternativeResult:
    alternative: object         # tariff_book.Alternative
    status: str                 # meets, fails, unchecked (met, but a condition is left to the reader) or unread
    checks: list
    lines: list                 # what was found, in order, in words
    failing_value: float = 0.0
    de_minimis_limit: float = 0.0
    tests: list = field(default_factory=list)       # regional_value.Test of the rule's thresholds
    caveats: list = field(default_factory=list)
    forward: str = ""           # textile rules: fiber, yarn or fabric, the stage the way makes the good start from
    shares: list = field(default_factory=list)      # [(Material, kg, percent of the component)] of de minimis by weight
    weight_limit: float = 0.0   # kg de minimis by weight forgives, when applied
    stated: list = field(default_factory=list)      # conditions the user stated hold, quoted


@dataclass
class RuleResult:
    rule: object                # tariff_book.OriginRule, with any way an amendment changed by the date of entry
    results: list               # [AlternativeResult]
    amendments: list = field(default_factory=list)  # [rule_amendments.Choice]: which of the printed and the amended
                                                    # way applied, for each way an amendment changed

    @property
    def verdict(self):
        statuses = [r.status for r in self.results]
        for status in ("meets", "unchecked", "unread"):
            if status in statuses:
                return status
        return "fails"


@dataclass
class Assessment:
    good: str
    rules: list                 # [RuleResult], one per scope of the narrowest rule (or of the good's item)
    item_rules: list            # [OriginRule] printed for Party-specific items of the subheading, not applied
    materials: list             # [Material] tested: the non-originating ones
    unlisted: float
    item: object = None         # tariff_book.PartyItem whose rule applies, when the good's US line is one of its
    items: list = field(default_factory=list)          # [PartyItem] of the good's subheading
    accumulated: list = field(default_factory=list)    # [Material] counted as originating by accumulation (CUMULATION)
    partial: bool = False       # the good's line is marked "ex." under its item, or holds goods that were never the
                                # item's since a renumbering: only part of it is the item
    applying: list = field(default_factory=list)       # [PartyItem] whose rule applies (two where a merge joined them)
    paths: list = field(default_factory=list)          # [(item, tariff_book.Successor)]: the good's line of today
                                                       # reached from a Section C line through the change records
    displaced: list = field(default_factory=list)      # [OriginRule] of the code's subheading an item's rule displaces
    named: list = field(default_factory=list)          # [PartyItem] the applied rules' words name, with their lines
    weight: float = None        # kg of the good or of the component that determines classification (textile goods)
    agreement: str = "USMCA"
    assembled: bool = False     # the user states the good was cut (or knit to shape) and sewn in the Parties
    short_supply: list = field(default_factory=list)   # [korus_textiles.ShortSupply] of the materials marked so
    swapped: list = field(default_factory=list)        # [Material] bought from a supplier in a Party whose own
                                                       # non-originating materials were tested in its place (4.11.3)

    @property
    def terms(self):
        """The agreement's terms; for a KORUS textile good with the annex its rules are printed in (Annex 4-A)."""
        terms = TERMS[self.agreement]
        if terms.textile_annex and self.textile:
            return replace(terms, annex=terms.textile_annex)
        return terms

    @property
    def textile(self):
        return is_textile(self.good, self.agreement)

    def counted_by(self, material):
        """The Cumulation that counted an accumulated material as originating."""
        return cumulation_for(self.agreement, self.good, material.party)

    @property
    def textile_paragraph(self):
        return textile_paragraph(self.good)

    @property
    def weighed_whole(self):
        """What the weight given is the weight of: the good, or the component that determines its classification."""
        if self.agreement == "USMCA" and self.textile_paragraph == 2:
            return "the good"
        return "the component that determines its classification"

    @property
    def renumbered(self):
        """US lines Section C gives the subheading's items that are no longer in the stored schedule."""
        return [l for i in self.items for l in i.us_lines if l.line and not l.in_schedule]

    def path_of(self, item):
        """[Successor] by which the good's line became a line of `item` (digits and letters); [] when Section C
        prints the line itself."""
        return [s for key, s in self.paths if key == item]

    @property
    def verdict(self):
        verdicts = {r.verdict for r in self.rules}
        if not self.rules:
            return "no rule"
        if len(verdicts) == 1:
            return verdicts.pop()
        return "depends"


def dotted(code):
    """'840290' -> '8402.90'; '8402901000' -> '8402.90.10.00'; '0405' -> '04.05'; '190190aa' -> '1901.90.aa'."""
    if len(code) <= 2:
        return "chapter %d" % int(code)
    if len(code) == 4:
        return code[:2] + "." + code[2:]
    return ".".join([code[:4]] + [code[i:i + 2] for i in range(4, len(code), 2)])


def printed_range(low, high):
    if len(low) == 2:
        return "chapter %d" % int(low) if low == high else "chapters %d to %d" % (int(low), int(high))
    return dotted(low) if low == high else "%s to %s" % (dotted(low), dotted(high))


def matches(code, low, high, item_lines=None):
    """Is the code inside the range, compared on the range's own length? A Party-specific tariff item
    (1901.90.aa) is matched on the US lines Section C gives it when the code has 8 digits or more and the
    lines are known (item_lines: item -> frozenset of lines); otherwise on its subheading, which reaches
    further than the item."""
    if not low.isdigit():
        lines = item_lines(low) if item_lines and len(code) >= 8 else None
        if lines:
            return code[:8] in lines
        return code[:6] == low[:6]
    return low <= code[:len(low)] <= high


def item_match_is_exact(code, low, item_lines):
    """True when matches() decided a Party-specific item on its US lines, not on the whole subheading."""
    return bool(item_lines and len(code) >= 8 and item_lines(low))


def read_code(text, what):
    code = digits(text)
    if not code.isdigit() or not 6 <= len(code) <= 10 or len(code) % 2:
        raise ShiftError("Enter %s as an HTS code of 6, 8 or 10 digits, such as 8402.90 (got %r)." % (what, text))
    return code


def cumulation_for(agreement, good, party):
    """The Cumulation that counts a material originating in `party` for a good of code `good` under the agreement, or
    None when nothing does: the agreement's own Parties, and under CAFTA-DR Canada and Mexico for a good of chapter 62
    (Appendix 4.1-B)."""
    own = CUMULATION[agreement]
    if party in own.parties:
        return own
    if agreement == "CAFTA-DR" and party in APPENDIX_4_1_B.parties and (good or "")[:2] in APPENDIX_4_1_B.chapters:
        return APPENDIX_4_1_B
    return None


def check_parties(agreement, good, materials):
    """Raise ShiftError, naming the material and the agreement's Parties, for the first material marked as originating
    in a country no article of the agreement counts for this good."""
    for number, m in enumerate(materials, 1):
        if not m.party or cumulation_for(agreement, good, m.party) is not None:
            continue
        own = CUMULATION[agreement]
        where = COUNTRIES.get(m.party, m.party)
        words = ("%s is marked as originating in %s, which is not a Party to %s; the Parties are %s (%s). List it without "
                 "the mark, as a non-originating material." % (m.label, where, agreement, own.names(),
                                                                own.article))
        if agreement == "CAFTA-DR" and m.party in APPENDIX_4_1_B.parties:
            words += (" Appendix 4.1-B counts materials produced in Canada or Mexico only for a good of chapter 62%s."
                      % (", and %s is of chapter %d" % (dotted(good), int(good[:2])) if good else
                         "; give the good's code"))
        raise ShiftError(words)


def cumulation_quote(book, cumulation, articles=""):
    """The words of the article that counts the material, quoted from the stored text: USMCA Article 4.11.2 from
    `articles` (the stored Articles 4.11 and 4.12), the others from book.fta_texts; '' when not stored."""
    if cumulation.agreement == "USMCA":
        return usmca.article_paragraph(articles, "4.11", cumulation.paragraph) if articles else ""
    text = re.sub(r"\s+", " ", (getattr(book, "fta_texts", {}) or {}).get((cumulation.agreement, cumulation.passage), ""))
    found = re.search(r"\b%d\. (.*?)(?= \d \(a\)| \d\. |$)" % cumulation.paragraph, text)
    return found.group(1).strip() if found else ""


def appendix_4_1_b_dates(book, parties):
    """{country name: the words of Appendix 4.1-B's footnote 1 that set when paragraph 1 enters into force for materials
    produced there}, quoted from the stored passage, for the countries given (CA, MX)."""
    text = re.sub(r"\s+", " ", (getattr(book, "fta_texts", {}) or {}).get(("CAFTA-DR", APPENDIX_4_1_B.passage), ""))
    out = {}
    for party in parties:
        name = COUNTRIES[party]
        found = re.search(r"This Rule shall enter into force for materials described in paragraph 1 produced in %s on "
                          r"the date on which:" % name, text)
        out[name] = found.group(0) if found else ""
    return out


def is_textile(good, agreement="USMCA"):
    """A textile or apparel good: chapters 50 to 63, and under USMCA heading 96.19 (Article 4.12.4)."""
    return TEXTILE_CHAPTERS[0] <= good[:2] <= TEXTILE_CHAPTERS[1] or good[:4] in TERMS[agreement].textile_headings


def textile_paragraph(good):
    """The paragraph of Article 6.1 that counts a textile good's de minimis: 2 (the weight of the good, chapters 50
    to 60 and heading 96.19) or 3 (the weight of the component that determines classification, chapters 61 to 63)."""
    return 3 if "61" <= good[:2] <= "63" else 2


def read_materials(text):
    """[Material] from lines "code, value", "code, value, name" or "code, value, name, party", where a last field
    naming a Party (CA, MX, US, KR, CR, DO, SV, GT, HN, NI or the country's name, see PARTY_WORDS), or "originating in"
    and any country, marks a material originating there (check_parties refuses a country that is not a Party). For a textile good,
    a field "0.016 kg" (or "16 g") gives the material's weight, a field "elastomeric" marks it as elastomeric
    content and a field "short supply" marks it as a fiber, yarn or fabric the user says is on KORUS Appendix 4-B-1;
    a field "originating" marks a bought-in material the user says is originating (yarn_suppliers.apply); a field
    "supplier Mexico 1500" gives the country where its supplier produced it and the dollars of non-originating
    materials the supplier used (USMCA Article 4.11.3, supplier_costs.py); those fields may come in any order after
    the name. Under a line with a supplier field, lines starting "-" list the supplier's own non-originating
    materials, "code, value, name (optional)" and a weight for a textile good (the supplier's block): they must add
    up to the supplier's figure, and through_suppliers tests them in place of the material. ShiftError names the
    first bad line."""
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        if line.strip().startswith("-"):
            out.append(_supplier_input(out, number, line.strip()[1:].strip()))
            continue
        parts = [p.strip() for p in line.split(",", 2)]
        if len(parts) < 2:
            raise ShiftError("Material line %d: write the code and the value, such as 7308.90, 400." % number)
        code = read_code(parts[0], "the code of material line %d" % number)
        try:
            value = float(parts[1].replace("$", "").replace(" ", ""))
        except ValueError:
            raise ShiftError("Material line %d: the value %r is not a number." % (number, parts[1]))
        if not 0 <= value < 1e12:
            raise ShiftError("Material line %d: the value must be zero or more." % number)
        fields = [f.strip() for f in parts[2].split(",")] if len(parts) > 2 else []
        party, weight, elastomeric, short, ticked = "", None, False, False, False
        supplier, supplier_vnm = "", None
        while fields:
            last = fields[-1]
            measured = WEIGHT.match(last)
            bought = SUPPLIER.match(last)
            if bought and supplier_vnm is None:
                where = bought.group(1).strip()
                supplier = PARTY_WORDS.get(where.lower(), where)
                supplier_vnm = float(bought.group(2))
                if supplier_vnm > value:
                    raise ShiftError("Material line %d: the supplier's non-originating materials ($%s) cannot be worth "
                                     "more than the material ($%s)." % (number, figure(supplier_vnm), figure(value)))
            elif last.lower() in PARTY_WORDS and not party:
                party = PARTY_WORDS[last.lower()]
            elif ORIGINATING_IN.match(last) and not party:
                where = ORIGINATING_IN.match(last).group(1).strip()
                party = PARTY_WORDS.get(where.lower(), where)
            elif last.lower() == "elastomeric":
                elastomeric = True
            elif last.lower() == "short supply":
                short = True
            elif last.lower() == "originating":
                ticked = True
            elif measured and weight is None:
                weight = float(measured.group(1)) / (1000 if measured.group(2).lower() == "g" else 1)
            else:
                break
            fields.pop()
        out.append(Material(code, value, ", ".join(fields), party, weight, elastomeric, short, ticked, supplier,
                            supplier_vnm))
    for m, number in zip(out, _numbers(text)):
        if m.inputs and abs(sum(i.value for i in m.inputs) - m.supplier_vnm) > 0.005:
            raise ShiftError("Material line %d: the supplier's materials listed under it add up to $%s, not the "
                             "$%s of non-originating materials its supplier field gives." % (
                                 number, figure(sum(i.value for i in m.inputs)), figure(m.supplier_vnm)))
    return out


def _numbers(text):
    """The line number of each material line (not the "-" lines of a supplier's block) of the materials text."""
    return [n for n, line in enumerate((text or "").splitlines(), 1) if line.strip() and not line.strip().startswith("-")]


def _supplier_input(out, number, line):
    """Add one of the supplier's own non-originating materials, given on a "-" line, to the material above it, and
    return that material with it."""
    if not out or out[-1].supplier_vnm is None:
        raise ShiftError("Material line %d: a line starting with - lists a supplier's own non-originating material, so "
                         "it must follow a material whose line ends with a supplier field, such as "
                         "supplier Mexico 3000." % number)
    try:
        found, = read_materials(line)
    except ShiftError as exc:
        raise ShiftError(re.sub(r"([Mm]aterial line) 1\b", r"\g<1> %d" % number, str(exc)))
    if found.party or found.ticked_originating or found.supplier or found.short_supply:
        raise ShiftError("Material line %d: a supplier's material listed under a material is one of its "
                         "non-originating materials: give its code, value, name and weight only." % number)
    material = out.pop()
    return replace(material, inputs=material.inputs + (replace(found, bought=material.label),))


def _item_note(code, low, item_lines):
    if low.isdigit():
        return ""
    if item_match_is_exact(code, low, item_lines):
        origin = getattr(item_lines, "origin", None)
        found = origin(low, code[:8]) if origin else None
        entry = item_lines.item(low) if hasattr(item_lines, "item") else None
        printed_in = "Section C's" if entry is None or entry.source is None else "General Note 11's"
        if found:
            return (" (a Party-specific tariff item: %s is one of its US lines, %s %s as renumbered: %s)"
                    % (dotted(code[:8]), printed_in, dotted(found.section_c_line), found.path))
        if entry is not None and entry.source is not None:
            return (" (a Party-specific tariff item Section C leaves out: %s is one of its US lines in %s)"
                    % (dotted(code[:8]), entry.source.lines_source))
        return " (a Party-specific tariff item: %s is one of its US lines in Section C)" % dotted(code[:8])
    return " (a Party-specific tariff item; the whole subheading is taken, which is stricter than the item)"


def check_material(alternative, rule, good, material, item_lines=None, good_item=None):
    """MaterialCheck of one material against one alternative's shift and exceptions. item_lines: item ->
    frozenset of its US lines (Section C); good_item: the PartyItem the good is classified in, if any."""
    m = material.code
    described = rule_amendments.described_match(alternative, m, material.name, matches)
    if described:               # an amended way's "cuprammonium rayon yarn of subheading 5403.39": by name and code
        return MaterialCheck(material, True, "the amended rule lets a material come from %s, and its name says %s" % (
            printed_range(described[0], described[1]) if described[0] != described[1] else dotted(described[0]),
            described[2]))
    for low, high in alternative.except_from:
        if matches(m, low, high, item_lines):
            other = [w for lo, hi, w in getattr(alternative, "described_from", ()) if matches(m, lo, hi)]
            return MaterialCheck(material, False, "the rule excepts %s%s%s" % (
                printed_range(low, high), _item_note(m, low, item_lines),
                " (any good of it but one whose name says %s)" % other[0] if other else ""))
    for low, high in alternative.also_from:
        if matches(m, low, high, item_lines):
            return MaterialCheck(material, True, "the rule lets a material come from %s%s" % (
                printed_range(low, high), _item_note(m, low, item_lines)))
    within = {"subheading": m[:6] == good[:6], "heading": m[:4] == good[:4],
              "group": matches(m, rule.first, rule.last)}
    if alternative.within and within[alternative.within]:
        return MaterialCheck(material, True, "the rule lets a material come from within the good's own %s"
                             % alternative.within)
    shift = alternative.shift
    if shift is None:
        if alternative.also_from or alternative.within:
            return MaterialCheck(material, False, "it is not of a code the rule lets a material come from")
        return MaterialCheck(material, True, "this way asks for regional value content instead")
    if shift == "group":
        inside = matches(m, rule.first, rule.last)
        return MaterialCheck(material, not inside, "%s %s the group %s" % (
            dotted(m[:len(rule.first)]), "is inside" if inside else "is outside", rule.printed))
    if shift == "tariff item" and (len(m) < 8 or len(good) < 8):
        return MaterialCheck(material, None, "a change of tariff item needs 8-digit codes for the good and the material")
    if shift == "tariff item" and good_item is not None:
        same = m[:8] in good_item.lines
        return MaterialCheck(material, not same, "%s %s one of the US lines of tariff item %s in Section C" % (
            dotted(m[:8]), "is" if same else "is not", good_item.printed))
    size = {"chapter": 2, "heading": 4, "subheading": 6, "tariff item": 8}[shift]
    same = m[:size] == good[:size]
    if same:
        return MaterialCheck(material, False, "%s is the good's own %s" % (dotted(m[:size]), shift))
    return MaterialCheck(material, True, "%s is another %s than %s" % (dotted(m[:size]), shift, dotted(good[:size])))


def _codes_only(words):
    """True when a way's target is only codes ("subheading 8413.92"), so the good's code says if the way is for it."""
    return bool(re.fullmatch(r"(?:sub)?headings? [\d.]+(?:(?:,| through|,? or) [\d.]+)*", words))


def assess_alternative(book, rule, alternative, good, materials, unlisted, costs, item_lines=None, good_item=None,
                       weight=None, agreement="USMCA", assembled=False, short_supply=None):
    """AlternativeResult of one way to meet the rule. costs: regional_value.Costs of the good; weight: kg of the good
    or of the component that determines its classification, for de minimis by weight (textile goods); assembled: the
    user states the good was cut (or knit to shape) and sewn or otherwise assembled in the territory of the Parties,
    which settles a textile rule's condition that says only that (CUT_AND_SEWN); short_supply: id(material) ->
    korus_textiles.ShortSupply, for the materials marked short supply (one that counts passes in place of the
    change it would have to make; one that does not is checked as usual, and the lines say why)."""
    terms = TERMS[agreement]
    if not alternative.parsed:
        return AlternativeResult(alternative, "unread", [], [
            "The program could not turn the words of this way into a test; read it by hand."])
    short_supply = short_supply or {}
    checks = [MaterialCheck(m, True, korus_textiles.counted_words(short_supply[id(m)]))
              if id(m) in short_supply and short_supply[id(m)].counts
              else check_material(alternative, rule, good, m, item_lines, good_item) for m in materials]
    lines, caveats = [], []
    for c in checks:
        verb = ("needs no change" if alternative.shift is None and c.passes else "makes the change" if c.passes
                else "undecided" if c.passes is None else "does not make the change")
        lines.append("%s, $%s: %s; %s.%s" % (c.material.label, figure(c.material.value), verb, c.reason,
                                             supplier_words(c.material)))
        found = short_supply.get(id(c.material))
        if found is not None and not found.counts and c.passes is False:
            lines.append(korus_textiles.refused_words(found))
        elif found is not None and found.counts:
            caveats.extend(found.caveats)
    failing = [c for c in checks if c.passes is False]
    failing_value = sum(c.material.value for c in failing) + unlisted
    if unlisted:
        lines.append("$%s of non-originating materials has no code, so it cannot be shown to make the change."
                     % figure(unlisted))
    bases = [costs.value] + ([costs.total_cost] if costs.total_cost and terms.total_cost else [])
    limit = max(bases) * DE_MINIMIS / 100
    result = AlternativeResult(alternative, "fails", checks, lines, failing_value, limit, caveats=caveats,
                               forward=fta_rules.forward(rule.first, rule.last, rule.chapter, alternative.shift,
                                                         alternative.within, alternative.except_from,
                                                         alternative.also_from))
    if result.forward:
        lines.insert(0, FORWARD_WORDS[result.forward])
    if any(c.passes is None for c in checks):
        result.status = "unread"
        return result
    shift_met = not failing_value
    if not shift_met:
        shift_met = _de_minimis(book, good, failing, unlisted, failing_value, limit, costs, lines, weight, agreement,
                                result)
        if shift_met:
            for c in failing:
                c.saved = True
    if not shift_met:
        return result
    if alternative.asks_value_content:
        if terms.waiver and costs.non_originating <= limit:
            lines.append("Regional value content is not needed: all non-originating materials, $%s, are no more than "
                         "%g%% of $%s (%s)." % (figure(costs.non_originating), DE_MINIMIS, figure(max(bases)),
                                               terms.waiver))
        else:
            result.tests, skipped = qualify(costs, alternative.thresholds)
            for test in result.tests:
                lines.append("Regional value content by %s: %s = %.2f%%, the rule asks %g%%: %s." % (
                    test.score.method, test.score.formula, test.score.content, test.threshold,
                    "met" if test.passes else "not met"))
            lines += ["Regional value content by %s: not scored (%s)" % (method, reason.rstrip(".")) for method, reason in skipped]
            if not any(t.passes for t in result.tests):
                return result
    if alternative.condition and assembled and CUT_AND_SEWN.match(alternative.condition):
        result.stated.append(alternative.condition)
        lines.append("Stated by the user: the good was cut (or knit to shape) and sewn or otherwise assembled in the "
                     "territory of the Parties, as the rule asks: “%s”." % alternative.condition)
    elif alternative.condition:
        caveats.append("The rule also says: “%s”. That is not checked here." % alternative.condition)
    if alternative.applies_to and _codes_only(alternative.applies_to):
        if not any(low <= good[:len(low)] <= high for low, high in usmca.code_ranges(alternative.applies_to)):
            result.status = "fails"
            lines.append("This way is only for %s, and the good is %s." % (alternative.applies_to, good))
            return result
    elif alternative.applies_to:
        caveats.append("This way is for: “%s”. The code alone cannot say whether the good is that." %
                       alternative.applies_to)
    result.status = "unchecked" if caveats else "meets"
    return result


def _de_minimis(book, good, failing, unlisted, failing_value, limit, costs, lines, weight=None, agreement="USMCA",
                result=None):
    """Can de minimis ignore the materials that fail? Adds the reasoning to lines."""
    terms = TERMS[agreement]
    if is_textile(good, agreement):
        return _weight_de_minimis(book, good, failing, unlisted, lines, weight, agreement, result)
    for c in failing:
        c.excluded = book.de_minimis_exceptions(c.material.code, good, agreement)
    excluded = [c for c in failing if c.excluded]
    for c in excluded:
        letter, quote = c.excluded[0]
        lines.append("De minimis cannot save %s: %s %s excludes it: “%s”" % (c.material.label, terms.exceptions, letter,
                                                                            quote))
    if unlisted and book.de_minimis_goods(good, agreement):
        lines.append("De minimis cannot save the materials without a code: %s names goods of %s, so each "
                     "material's code must be known." % (terms.exceptions, dotted(good[:6])))
        return False
    if excluded:
        return False
    share = 100 * failing_value / costs.value
    base = "of the %s $%s" % (terms.value, figure(costs.value))
    if terms.total_cost and costs.total_cost and costs.total_cost > costs.value:
        share, base = 100 * failing_value / costs.total_cost, "of the total cost $%s" % figure(costs.total_cost)
    if failing_value <= limit + 1e-9:
        lines.append("De minimis: the materials that do not make the change are worth $%s, %.2f%% %s, no more "
                     "than %g%%, so they are ignored (%s)." % (figure(failing_value), share, base, DE_MINIMIS,
                                                               terms.article))
        return True
    lines.append("De minimis: the materials that do not make the change are worth $%s, %.2f%% %s, more than "
                 "%g%% ($%s), so they cannot be ignored." % (figure(failing_value), share, base, DE_MINIMIS, figure(limit)))
    return False


def article_6_1_words(book, good):
    """(paragraph number, the paragraph's 10 percent words, its elastomeric words) of Article 6.1 for the good, quoted
    from the stored Chapter 6 text the store gives the book (book.chapter6); ('', '') when none is stored."""
    number = textile_paragraph(good)
    text = getattr(book, "chapter6", "")
    if not text:
        return number, "", ""
    from ..sources.usmca import chapter6_paragraph
    words = chapter6_paragraph(text, number)
    weight = re.search(r"if the total weight of all those .*? is not more than 10 percent of the total weight of "
                       r"(?:the good|that component)", words)
    elastomeric = re.search(r"of which the total weight of elastomeric content may not exceed 7 percent\s+of the total "
                            r"weight of the (?:good|component)", words)
    return number, weight.group(0) if weight else "", re.sub(r"\s+", " ", elastomeric.group(0)) if elastomeric else ""


def article_3_25_words(book):
    """(the 10 percent words of CAFTA-DR Article 3.25.7, the words of 3.25.8 on elastomeric yarns), quoted from the
    stored passage the store gives the book (book.fta_texts); ('', '') when none is stored."""
    text = (getattr(book, "fta_texts", {}) or {}).get(("CAFTA-DR", "Article 3.25.7 and 3.25.8"), "")
    words = re.sub(r"\s+", " ", text)
    ten = re.search(r"shall nonetheless be considered to be an originating good if the total weight of all such fibers "
                    r"or yarns in that component is not more than ten percent of the total weight of that component", words)
    elastic = re.search(r"a good containing elastomeric yarns in the component of the good that determines the tariff "
                        r"classification of the good shall originate only if such yarns are wholly formed in the "
                        r"territory of a Party", words)
    return ten.group(0) if ten else "", elastic.group(0) if elastic else ""


def article_4_2_7_words(book):
    """(the 7 percent words of KORUS Article 4.2.7, its words on elastomeric yarns), quoted from the stored passage the
    store gives the book (book.fta_texts); ('', '') when none is stored."""
    text = (getattr(book, "fta_texts", {}) or {}).get(("KORUS", "Article 4.2.7"), "")
    words = re.sub(r"\s+", " ", text)
    seven = re.search(r"shall nonetheless be considered to be an originating good if the total weight of all such "
                      r"fibers or yarns in that component is not more than seven percent of the total weight of that "
                      r"component", words)
    elastic = re.search(r"a good containing elastomeric yarns in the component of the good that determines the tariff "
                        r"classification of the good shall be considered to be an originating good only if such yarns "
                        r"are wholly formed and finished in the territory of a Party", words)
    return seven.group(0) if seven else "", elastic.group(0) if elastic else ""


def korus_textile_terms(book, good):
    """What the page, workbook and brief quote for a KORUS textile or apparel good, from the stored passages: Article
    4.2.7's 7 percent words and its words on elastomeric yarns, and for chapters 61 to 63 the chapter rule of Annex 4-A
    that applies the rule to the component that determines the good's classification only. {} for another good."""
    if not is_textile(good, "KORUS"):
        return {}
    seven, elastic = article_4_2_7_words(book)
    excerpt = (getattr(book, "fta_texts", {}) or {}).get(("KORUS", fta_rules.TEXTILE_PASSAGE), "")
    number, words = fta_rules.component_rule(excerpt, good[:2]) if excerpt else (0, "")
    return {"article": "Article 4.2.7", "seven": seven, "elastomeric": elastic, "percent": TERMS["KORUS"].weight_percent,
            "chapter_rule": "Chapter Rule %d of Chapter %d" % (number, int(good[:2])) if number else "",
            "component": fta_rules.COMPONENT_RULE.search(words).group(0) if number else ""}


def weight_terms(book, good, agreement="USMCA"):
    """(article, lead words, the 10 percent words, the elastomeric words, what is weighed, elastomeric limit percent) of
    de minimis by weight: USMCA Articles 6.1.2 and 6.1.3 (7 percent elastomeric content), CAFTA-DR Article 3.25.7 and
    3.25.8 (no non-originating elastomeric yarn at all), KORUS Article 4.2.7 (7 percent of the component's weight, no
    non-originating elastomeric yarn: the share is TERMS' weight_percent)."""
    if agreement == "KORUS":
        seven, elastic = article_4_2_7_words(book)
        return ("Article 4.2.7", "De minimis by weight (Article 6.6.2 sends a textile or apparel good to Article 4.2.7)",
                seven, elastic, "the component that determines its classification", 0.0)
    if agreement == "CAFTA-DR":
        ten, elastic = article_3_25_words(book)
        return ("Article 3.25.7", "De minimis by weight (Article 4.6.2 sends a textile or apparel good to Article 3.25.7)",
                ten, elastic, "the component that determines its classification", 0.0)
    number, ten, seven = article_6_1_words(book, good)
    article = "Article 6.1.%d" % number
    whole = "the good" if number == 2 else "the component that determines its classification"
    return (article, "De minimis by weight (Article 4.12.4 sends a textile or apparel good to %s)" % article, ten, seven,
            whole, ELASTOMERIC_LIMIT)


def _weight_de_minimis(book, good, failing, unlisted, lines, weight, agreement="USMCA", result=None):
    """De minimis by weight for a textile or apparel good (USMCA Article 4.12.4, Articles 6.1.2 and 6.1.3; CAFTA-DR
    Article 4.6.2, Article 3.25.7 and 3.25.8): the materials that fail may weigh no more than 10 percent of the good or
    of the component, and their elastomeric content no more than 7 percent (USMCA) or nothing (CAFTA-DR). Adds the
    reasoning, quoting the article, to lines."""
    article, lead, ten, seven, whole, elastomeric_limit = weight_terms(book, good, agreement)
    limit_percent = TERMS[agreement].weight_percent
    if not weight:
        lines.append("%s: give the weight of %s and of each material that does not make the change; without them "
                     "de minimis cannot be applied. %s: “%s”." % (lead, whole, article, ten))
        return False
    if unlisted:
        lines.append("%s cannot save the materials without a code: they cannot be shown to make the change, nor "
                     "weighed. %s: “%s”." % (lead, article, ten))
        return False
    unweighed = [c for c in failing if c.material.weight is None]
    if unweighed:
        lines.append("%s: no weight was given for %s, so the materials that do not make the change cannot be weighed. "
                     "%s: “%s”." % (lead, ", ".join(c.material.label for c in unweighed), article, ten))
        return False
    total = sum(c.material.weight for c in failing)
    elastic = [c for c in failing if c.material.elastomeric]
    elastic_weight = sum(c.material.weight for c in elastic)
    share, elastic_share = 100 * total / weight, 100 * elastic_weight / weight
    if result is not None:
        result.shares = [(c.material, c.material.weight, 100 * c.material.weight / weight) for c in failing]
        result.weight_limit = weight * limit_percent / 100
    if len(failing) > 1:
        lines.append("%s, line by line: %s; together %s kg, %.2f%%." % (
            lead, "; ".join("%s %s kg / %s kg = %.2f%%" % (c.material.label, kilos(c.material.weight), kilos(weight),
                                                          100 * c.material.weight / weight) for c in failing),
            kilos(total), share))
    if elastic and not elastomeric_limit:
        lines.append("%s cannot save %s: it is elastomeric yarn, and %s says “%s”." % (
            lead, ", ".join(c.material.label for c in elastic),
            "Article 3.25.8" if agreement == "CAFTA-DR" else article, seven))
        return False
    if elastic and round(elastic_share, 9) > elastomeric_limit:
        lines.append("%s cannot save %s: the elastomeric content weighs %s kg, %.2f%% of the %s kg of %s, and %s says "
                     "“%s” (%g%% is %s kg)." % (lead, ", ".join(c.material.label for c in elastic), kilos(elastic_weight),
                                               elastic_share, kilos(weight), whole, article, seven, ELASTOMERIC_LIMIT,
                                               kilos(weight * ELASTOMERIC_LIMIT / 100)))
        return False
    if round(share, 9) <= limit_percent:
        elastic_words = (" (elastomeric content %s kg, %.2f%%, within %g%%)" % (kilos(elastic_weight), elastic_share,
                                                                            elastomeric_limit)) if elastic else ""
        lines.append("%s: the materials that do not make the change weigh %s kg, %.2f%% of the %s kg of %s%s, no more "
                     "than %g%%, so they are ignored. %s: “%s”." % (lead, kilos(total), share, kilos(weight), whole,
                                                               elastic_words, limit_percent, article, ten))
        return True
    lines.append("%s: the materials that do not make the change weigh %s kg, %.2f%% of the %s kg of %s, more than %g%% "
                 "(%s kg), so they cannot be ignored. %s: “%s”." % (lead, kilos(total), share, kilos(weight), whole,
                                                                   limit_percent, kilos(weight * limit_percent / 100),
                                                                   article, ten))
    return False


def kilos(amount):
    """0.016 -> '0.016'; 0.2 -> '0.2'; up to 4 decimals, trailing zeros cut."""
    return ("%.4f" % amount).rstrip("0").rstrip(".")


def item_lookup(book):
    """item -> frozenset of its US lines (those Section C prints and those they were renumbered to), read once per
    item. lines.origin(item, line) is the Successor by which a line of today became one of the item's, or None."""
    cache, found_items = {}, {}

    def lines(item):
        if item not in cache:
            found = book.origin_items(item=item)
            found_items[item] = found[0] if found else None
            cache[item] = found[0].lines if found else frozenset()
        return cache[item]

    def origin(item, line):
        lines(item)
        entry = found_items.get(item)
        return next((s for l in (entry.us_lines if entry else []) for s in l.today if s.line == line), None)

    def item(key):
        lines(key)
        return found_items.get(key)
    lines.origin = origin
    lines.item = item
    return lines


ITEM_CODE = re.compile(r"\b\d{4}\.\d{2}\.[a-z]{2}\b")


def named_items(rules, lines):
    """[PartyItem] the rules' words and notes name, in the order first named, each with its US lines: so the page can
    say which US lines an item named in an exception or in a way's words is, and where those lines were read."""
    out, seen = [], set()
    for rule in rules:
        for code in ITEM_CODE.findall(" ".join([rule.text, rule.note or ""])):
            key = digits(code)
            if key in seen:
                continue
            seen.add(key)
            entry = lines.item(key)
            if entry is not None:
                out.append(entry)
    return out


def no_items():
    """An item lookup that knows no Party-specific tariff item: KORUS and CAFTA-DR store no national lines, so an item a
    rule names is matched on its whole subheading."""
    def lines(item):
        return frozenset()
    lines.origin = lambda item, line: None
    lines.item = lambda key: None
    return lines


def through_suppliers(agreement, materials):
    """(the materials the good's rule tests, [Material] replaced) under USMCA Article 4.11.3: a material bought from a
    supplier who produced it in Canada, Mexico or the United States, with the supplier's own non-originating materials
    listed under it, is replaced by those materials, so they, not the material as a whole, take the change of
    classification and de minimis. Production in the region "may contribute toward the originating status of a good,
    regardless of whether that production was sufficient to confer originating status to the material itself". A
    supplier anywhere else, a material whose supplier lists nothing, and any other agreement change nothing."""
    if agreement != "USMCA":
        return list(materials), []
    tested, swapped = [], []
    for m in materials:
        if m.inputs and m.supplier in PARTIES:
            tested.extend(m.inputs)
            swapped.append(m)
        else:
            tested.append(m)
    return tested, swapped


def supplier_words(material):
    """' Article 4.11.3: ...' on the line of a supplier's own material tested in place of the material bought; ''."""
    if not material.bought:
        return ""
    return (" It is one of the non-originating materials the supplier used in %s, tested in its place (Article "
            "4.11.3)." % material.bought)


def assess(book, good_text, materials, costs, unlisted=0.0, accumulated=(), weight=None, agreement="USMCA",
           assembled=False, ticked=False, entered=None, suppliers=True):
    """Assessment of a good under the rule of its code of one agreement (USMCA, KORUS or CAFTA-DR; only USMCA has
    Party-specific tariff items with national lines and renumbering, below). materials: [Material], non-originating;
    unlisted: dollars of non-originating materials given no code; accumulated: [Material] the caller counted
    as originating by accumulation or cumulation (left out of materials and of the costs' VNM already; check_parties
    has refused any of a country that is not a Party); a CAFTA-DR way met with one counted under Appendix 4.1-B is left
    to the reader's check of its footnote 1; weight: kg of the good, or
    of the component that determines its classification, for de minimis by weight of a textile good (Article 6.1);
    ticked: the user confirms that the materials marked short supply match an entry of KORUS Appendix 4-B-1 by
    description and HS code; entered: the date of entry (None: today), for Annex 4-B's end (korus_textiles) and for
    the KORUS and CAFTA-DR rules an amendment changed from a date (rule_amendments.in_force); suppliers: under USMCA,
    test a material bought from a supplier in the region through its supplier's own materials where they are listed
    (through_suppliers, Article 4.11.3); False tests every material whole, as before the article.

    When Section C lists the good's US line under a Party-specific tariff item that has a rule, that rule is
    applied instead of the subheading's (Annex 4-B, Section A(c)). So it is when the line Section C lists was
    renumbered to the good's line of today (the concordance of the change records, tariff_book.renumbered_to): the
    rules are written in HS 2012, and a good on 2202.99.10, the chocolate milk drink of 2202.90.10 until 2017, has
    no subheading rule of its own to fall back on. Where a merge joined the lines of two items into one line of
    today (8473.40.41), both items' rules are applied, each with its own item, and the verdict can depend on which
    goods of the line it is."""
    good = read_code(good_text, "the good's code")
    materials, swapped = through_suppliers(agreement, materials) if suppliers else (list(materials), [])
    found = [korus_textiles.short_supply(book, good, m, ticked, entered, agreement)
             for m in materials if m.short_supply]
    by_material = {id(f.material): f for f in found}
    if agreement != "USMCA":
        # The rule in force on the date of entry: a way an amendment changed is the printed way before its date and
        # the amended way on or after it (rule_amendments; USTR's annex prints only the old words).
        rules, chosen = rule_amendments.in_force(getattr(book, "rule_amendments", []),
                                                 book.origin_rules(good, agreement), agreement, entered)
        results = [RuleResult(rule, [assess_alternative(book, rule, a, good, materials, unlisted, costs, no_items(), None,
                                                        weight, agreement, assembled, by_material)
                                     for a in rule.alternatives], chosen.get(id(rule), [])) for rule in rules]
        _appendix_4_1_b_caveat(book, results, [m for m in accumulated if cumulation_for(agreement, good, m.party)
                                               is APPENDIX_4_1_B])
        return Assessment(good, results, [], materials, unlisted, weight=weight, agreement=agreement,
                          assembled=assembled, short_supply=found, accumulated=list(accumulated))
    item_rows = book.origin_item_rules(good)
    applying = [(rule, partial) for rule, applies, partial in item_rows if applies]
    item, partial, items = None, False, []
    if applying:
        rules = [rule for rule, _ in applying]
        partial = any(p for _, p in applying)
        items = [found[0] for found in (book.origin_items(item=rule.first) for rule in rules) if found]
        item = items[0] if items else None
    else:
        rules = book.origin_rules(good)
    by_item = {i.item: i for i in items}
    lines = item_lookup(book)
    results = [RuleResult(rule, [assess_alternative(book, rule, a, good, materials, unlisted, costs, lines,
                                                    by_item.get(rule.first, item), weight, assembled=assembled)
                                 for a in rule.alternatives]) for rule in rules]
    quoted = [rule for rule, applies, _ in item_rows if not applies]
    return Assessment(good, results, quoted, materials, unlisted, item=item, items=book.origin_items(code=good),
                      accumulated=list(accumulated), partial=partial, applying=items, paths=book.renumbered_to(good),
                      displaced=book.origin_rules(good) if applying else [], named=named_items(rules, lines),
                      weight=weight, assembled=assembled, short_supply=found, swapped=swapped)


def _appendix_4_1_b_caveat(book, results, counted):
    """A way met with a material of Canada or Mexico counted under CAFTA-DR Appendix 4.1-B is met only if the Appendix
    is in force for that country's materials (its footnote 1), which no stored record shows: the way becomes "met, if
    the condition holds", the footnote quoted."""
    if not counted:
        return
    dates = appendix_4_1_b_dates(book, sorted({m.party for m in counted}, key=APPENDIX_4_1_B.parties.index))
    words = ("Counted under Appendix 4.1-B (Cumulation in Chapter 62): %s. That holds only from the date its footnote 1 "
             "sets for materials of %s: %s The program holds no record that those dates have come, nor of the limits in "
             "square meter equivalents of its paragraphs 2 and 3, so check both before claiming." % (
                 "; ".join("%s, originating in %s" % (m.label, COUNTRIES[m.party]) for m in counted),
                 " and ".join(dates), " ".join("“%s”" % w for w in dates.values() if w)))
    for rule_result in results:
        for r in rule_result.results:
            if r.status in ("meets", "unchecked"):
                r.caveats.append(words)
                r.status = "unchecked"


def figure(amount):
    """1000 -> 1,000; 12.5 -> 12.50."""
    text = "{:,.2f}".format(amount)
    return text[:-3] if text.endswith(".00") else text
