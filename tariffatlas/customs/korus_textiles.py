"""KORUS textile and apparel goods: short supply (Section XI's Rules 1 to 3 of Annex 4-A, with Annex 4-B and the lists
of its Appendix 4-B-1) and goods put up in sets for retail sale (Article 4.2.8).

Short supply. Rule 1 treats a textile good of chapter 51, 52, 54, 55, 58 or 60 as originating when it is formed from
fibers and yarns "on its list in Appendix 4-B-1"; Rule 2 treats an apparel good of chapter 61 or 62 so when the fabric
of its outer shell is wholly of fabrics on that list (a), or of fabrics formed in the Parties from yarns on it (b), or of
those and originating fabrics (c); Rule 3 forgives a visible lining fabric on the list. The importing Party's list is
the one that counts: for a good entering the United States, "List of the United States". The Rules apply to the good of
chapters 51 to 60 as a whole, and for apparel to the fabric of the outer shell, which this page takes to be the
component that determines the good's classification whose weight is given (for a T-shirt, its body).

A non-originating material the user marks "short supply" counts as originating, in place of the change of
classification it would have to make, only when all of these hold (`short_supply`):

    the good is of a chapter Rules 1 to 3 cover (51, 52, 54, 55, 58, 60 for Rule 1; 61, 62 for Rules 2 and 3);
    the material is at a stage the Rule names: a fiber or yarn (Rule 1), a fabric or yarn (Rule 2);
    the user ticks that it matches an entry of the list by its description and HS code;
    the stored list of the United States has an entry whose code the material's code starts with;
    the good entered before Annex 4-B ceased to apply (paragraph 13: January 1 of the sixth calendar year the Agreement
    is in force, which ITA's Office of Textiles and Apparel dates January 1, 2017).

As stored, both lists print "No items.", so the fourth condition never holds: no material is saved by short supply, and
the page says why, quoting the list and ITA. Rules 1 and 2 are applied as the annex states them all the same, so that
a list read later (`korus_short_supply` seed, one row per entry) would be applied without new code. Paragraphs 5(b) and
6(b) of Annex 4-B capped the treatment at 100 million square meter equivalents a year, which no single entry can show;
the page quotes the cap when a material does count.

Sets. Article 4.2.8: textile or apparel goods classifiable under General Rule of Interpretation 3 as goods put up in sets
for retail sale "shall not be regarded as originating goods unless each of the goods in the set is an originating good
or the total value of the non-originating goods in the set does not exceed ten percent of the customs value of the
set." CAFTA-DR says the same in Article 3.25.9 of Chapter 3, on "the adjusted value of the set". The user gives each
good of the set with its value, and the set's customs (or adjusted) value (blank: the sum of the goods' values).

Each good's origin is traced where it can be: a good given with its own non-originating materials (and, for de minimis
by weight, the weight of the component that determines its classification) is run through the rule of its own code
(`tariff_shift.assess`: the change of classification of KORUS Annex 4-A or Annex 6-A, or CAFTA-DR Annex 4.1, de minimis
by weight or by value, short supply where KORUS allows it), and the rule's verdict is its origin:

    meets                       originating
    meets, if the conditions    originating, with the conditions the rule leaves to the reader listed
    the page shows hold
    does not meet               non-originating
    cannot be decided here      the origin typed for it, marked typed (a good with no typed origin is refused)

A material of a good may carry its supplier's block on lines starting with ">" under the good, written as on the
suppliers field (customs/yarn_suppliers.py for a yarn, customs/fabric_suppliers.py for a fabric): the material is
then counted as its supplier's yarns and fibers find it, in place of any "originating" mark, before the good's own
rule is applied, so the set's share rests on goods traced down to where their yarn was spun and their cotton grown:

    6116.92.64, 1.40, knitted cotton gloves, 0.05 kg
    - 6006.21.90, 0.70, knitted cotton fabric from a Guatemalan mill, 0.045 kg
    > 6006.21.90, Guatemala, knitted cotton fabric, 0.045 kg
    > - 5205.12.10, Guatemala, cotton yarn, 0.045 kg
    > -- 5201.00.18, United States, raw cotton, 0.045 kg

A good given with no materials cannot be traced (nothing says what it is made of) and keeps the origin typed for it,
marked typed. A typed origin given beside materials is shown, but the rule's finding is the one counted. Then
`assess_set` adds the non-originating goods' values and compares their share with 10%:

    share = non-originating value / customs (or adjusted) value of the set
    the set originates  if every good originates, or ROUND(share, 9) <= 10%

The articles say customs value (KORUS) and adjusted value (CAFTA-DR); the share is taken on the figure the user gives
as such. A traced good's value is its value for de minimis by value too (the adjusted value of the good).
"""
import re
from dataclasses import dataclass, field
from datetime import date

from ..sources import fta_rules

RULE_1_CHAPTERS = ("51", "52", "54", "55", "58", "60")
RULE_2_CHAPTERS = ("61", "62")
IMPORTING_PARTY = "United States"
CEASED = date(2017, 1, 1)       # ITA: "ceased to apply beginning on January 1, 2017" (provision ita_ceased)
SET_PERCENT = 10.0              # Article 4.2.8: "ten percent of the customs value of the set"; 3.25.9 the same
ORIGINS = {"originating": True, "non-originating": False, "nonoriginating": False, "not originating": False}


class SetError(ValueError):
    """The goods of a set cannot be read; the message is for the user."""


def provisions(book):
    """key -> {provision, quote, value, passage} of the seed korus_textile_provisions, as the store loads it; the typed
    TEXTILE_PROVISIONS (which the seed is written from) when no store has loaded it."""
    loaded = getattr(book, "korus_provisions", None)
    if loaded:
        return loaded
    return {row["key"]: row for row in fta_rules.textile_provision_rows()}


def short_supply_list(book, party=IMPORTING_PARTY):
    """(entries, the list's own words) of a Party's list in Appendix 4-B-1 from the seed korus_short_supply: entries are
    the rows with entry > 0; the words are the quote of its entry-0 row ("List of the United States: No items.")."""
    rows = [r for r in (getattr(book, "korus_short_supply", None) or []) if r["party"] == party]
    entries = [r for r in rows if int(r["entry"]) > 0]
    words = next((r["quote"] for r in rows if int(r["entry"]) == 0), "")
    return entries, words


def stage(code):
    """'fiber', 'yarn' or 'fabric' for a material of the headings fta_rules.STAGES gives each stage; '' otherwise."""
    heading = code[:4]
    for name, spans in fta_rules.STAGES:
        if any(low <= heading <= high for low, high in (span.split("-") for span in spans)):
            return name
    return ""


@dataclass
class ShortSupply:
    """What the page found for one material marked "short supply"."""
    material: object                # tariff_shift.Material
    ticked: bool
    rule: str = ""                  # 'rule_1' or 'rule_2', the Rule of Section XI for the good's chapter; '' if none
    stage: str = ""
    entry: dict = None              # the row of korus_short_supply matched, or None
    counts: bool = False            # counted as originating
    reasons: list = field(default_factory=list)     # why it does not count, in words
    quotes: list = field(default_factory=list)      # [(provision, quote)] the reasons rest on
    caveats: list = field(default_factory=list)     # what still has to hold when it counts

    @property
    def rule_name(self):
        return {"rule_1": "Rule 1", "rule_2": "Rule 2 (or Rule 3 for a visible lining)"}.get(self.rule, "none")


def short_supply(book, good, material, ticked, entered=None, agreement="KORUS"):
    """ShortSupply of one material marked "short supply", for a good of code `good` entered on `entered` (a date;
    None: today). See the module docstring for the conditions."""
    found = ShortSupply(material, ticked, stage=stage(material.code))
    terms = provisions(book)

    def cite(key):
        row = terms.get(key)
        if row and (row["provision"], row["quote"]) not in found.quotes:
            found.quotes.append((row["provision"], row["quote"]))

    if agreement != "KORUS":
        found.reasons.append("short supply here is KORUS Appendix 4-B-1; under %s it is not applied" % agreement)
        return found
    chapter = good[:2]
    if chapter in RULE_1_CHAPTERS:
        found.rule = "rule_1"
    elif chapter in RULE_2_CHAPTERS:
        found.rule = "rule_2"
    if not found.rule:
        found.reasons.append("Section XI's Rules 1 to 3 cover textile goods of chapters 51, 52, 54, 55, 58 and 60 "
                             "(Rule 1) and apparel of chapters 61 and 62 (Rules 2 and 3), not chapter %d" % int(chapter))
        cite("rule_1")
        cite("rule_2")
        return found
    cite(found.rule)
    wanted = ("fiber", "yarn") if found.rule == "rule_1" else ("fabric", "yarn")
    if found.stage not in wanted:
        found.reasons.append("%s names %s on the list, and %s is %s" % (
            "Rule 1" if found.rule == "rule_1" else "Rule 2", " and ".join(w + "s" for w in wanted),
            material.label, "a " + found.stage if found.stage else "none of fiber, yarn or fabric"))
    if not ticked:
        found.reasons.append("the box confirming that it matches an entry of Appendix 4-B-1 by its description and HS "
                             "code is not ticked")
    entries, words = short_supply_list(book)
    match = next((e for e in entries if any(material.code.startswith(c) for c in e["hs_codes"].split())), None)
    if match is None:
        found.reasons.append("no entry of the list of the United States has its code: the list as printed says “%s”"
                             % words if words else "no entry of the list of the United States has its code")
        cite("appendix_note")
    found.entry = match
    if (entered or date.today()) >= CEASED:
        found.reasons.append("it entered on %s, and Annex 4-B ceased to apply on %s" % (
            (entered or date.today()).isoformat(), CEASED.isoformat()))
        cite("annex_4b_13")
        cite("ita_ceased")
    found.counts = not found.reasons
    if found.counts:
        found.quotes.insert(0, ("Appendix 4-B-1, list of the United States, entry %s" % match["entry"], match["quote"]))
        found.caveats.append("Annex 4-B capped the treatment at 100 million square meter equivalents a year, which "
                             "one entry cannot show.")
        cite("annex_4b_5")
        if found.rule == "rule_2" and found.stage == "yarn":
            found.caveats.append("Rule 2(b): the fabric must be formed in the territory of one or both of the Parties "
                                 "from that yarn.")
    return found


def counted_words(found):
    """The reason a material marked short supply passes, for the way's table."""
    return ("it is on the list of the United States in Appendix 4-B-1 (%s, entry %s: “%s”), so %s treats it as "
            "originating" % (found.entry["party"], found.entry["entry"], found.entry["description"], found.rule_name))


def refused_words(found):
    """Why a material marked short supply still has to make the change, for the way's lines."""
    return "Short supply does not save %s: %s." % (found.material.label, "; ".join(found.reasons))


# -- Sets (KORUS Article 4.2.8, CAFTA-DR Article 3.25.9) -----------------------------------------------------------

@dataclass(frozen=True)
class SetTerms:
    agreement: str
    article: str                # where the agreement treats sets
    value: str                  # the value of the set the share is of
    key: str                    # the provision's key in the seed korus_textile_provisions
    passage: str                # the stored passage (data/fta_origin/texts.jsonl)
    pattern: str                # the article's words, from the stored passage


SET_TERMS = {
    "KORUS": SetTerms("KORUS", "Article 4.2.8", "customs value", "article_4_2_8", "Article 4.2.8",
                      r"Notwithstanding .*? customs value of the set\."),
    "CAFTA-DR": SetTerms("CAFTA-DR", "Article 3.25.9", "adjusted value", "cafta_3_25_9", "Article 3.25.9",
                         r"Notwithstanding .*? adjusted value of the set\."),
}
TRACED, TYPED = "traced", "typed"
TRACE_VERDICTS = {"meets": True, "unchecked": True, "fails": False}
VERDICTS_WORDS = {"meets": "meets", "unchecked": "meets", "fails": "does not meet",
                  "unread": "the program could not read the words of the rule of",
                  "depends": "the rule depends on which goods of the code it is, for"}


@dataclass
class SetGood:
    code: str
    value: float
    name: str
    typed: object = None        # True or False as typed on the page; None when no origin was typed
    materials: tuple = ()       # tariff_shift.Material, its non-originating materials, when given
    weight: float = None        # kg of the component that determines its classification, for de minimis by weight
    line: int = 0               # its line in the text it was read from
    originating: object = None  # what the set counts: the traced origin, else the typed one (assess_set)
    basis: str = TYPED          # traced or typed
    trace: object = None        # tariff_shift.Assessment of its own rule, when traced (or tried)
    way: object = None          # tariff_shift.AlternativeResult the verdict rests on, when traced
    why: str = ""               # one line: how its origin was found
    conditions: list = field(default_factory=list)  # what the rule leaves to the reader, when counted as meeting it
    suppliers: tuple = ()       # yarn_suppliers.Supplier or fabric_suppliers.Fabric of its bought-in materials
    bought: object = None       # yarn_suppliers.BoughtIn once its materials were traced to their suppliers

    def __post_init__(self):
        if self.originating is None and self.typed is not None:
            self.originating = self.typed

    @property
    def label(self):
        from .tariff_shift import dotted
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)

    @property
    def traced(self):
        return self.basis == TRACED

    @property
    def origin_words(self):
        return "originating" if self.originating else "non-originating"


@dataclass
class SetResult:
    goods: list                     # [SetGood]
    customs_value: float
    given_value: bool               # the customs value was typed, not the goods' sum
    non_originating: float
    share: float                    # percent
    limit: float                    # percent
    all_originating: bool
    originates: bool
    quote: str
    lines: list
    terms: SetTerms = SET_TERMS["KORUS"]

    @property
    def article(self):
        return self.terms.article

    @property
    def traced_goods(self):
        return [g for g in self.goods if g.traced]

    @property
    def typed_goods(self):
        return [g for g in self.goods if not g.traced]

    @property
    def basis(self):
        """'every good traced', 'some goods typed' or 'every good typed': how the goods' origins were found."""
        if not self.typed_goods:
            return "every good traced"
        return "every good typed" if not self.traced_goods else "some goods typed"

    @property
    def basis_words(self):
        """One sentence naming the goods traced by their own rule and those whose origin is as typed."""
        traced = [g.label for g in self.traced_goods]
        typed = [g.label for g in self.typed_goods]
        parts = []
        if traced:
            parts.append("Traced by its own rule: %s." % "; ".join(traced))
        if typed:
            parts.append("Origin as typed: %s." % "; ".join(typed))
        return " ".join(parts)


def _set_fields(fields):
    """(name, typed origin or None, weight in kg or None) of a good line's fields after its value."""
    from .tariff_shift import WEIGHT
    typed, weight = None, None
    while fields:
        last = fields[-1].lower()
        measured = WEIGHT.match(fields[-1])
        if last in ORIGINS and typed is None:
            typed = ORIGINS[last]
        elif measured and weight is None:
            weight = float(measured.group(1)) / (1000 if measured.group(2).lower() == "g" else 1)
        else:
            break
        fields.pop()
    return ", ".join(fields), typed, weight


def read_set(text):
    """[SetGood] from lines "code, value, name, originating" (or "non-originating"), each good optionally followed by
    its non-originating materials on lines starting with "-", written as on the materials field ("- 5205.12.10, 0.60,
    cotton yarn from China, 0.045 kg"); a good line may give the weight of its component that determines
    classification ("0.05 kg") before the origin. A good with materials needs no origin typed (its rule decides); a
    good without them must end with one. Lines starting with ">" under a good are the supplier blocks of its bought-in
    materials (yarn_suppliers.read_suppliers). SetError names the first bad line."""
    from .tariff_shift import ShiftError, read_code, read_materials
    from .yarn_suppliers import SupplierError, read_suppliers
    goods, blocks = [], {}
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        if line.strip().startswith(">"):
            if not goods:
                raise SetError("Set line %d: a supplier line (starting with >) must follow the good whose material it "
                               "traces." % number)
            blocks.setdefault(len(goods) - 1, []).append((number, line.strip()[1:]))
            continue
        if line.strip().startswith("-"):
            if not goods:
                raise SetError("Set line %d: a material (a line starting with -) must follow the good it is of."
                               % number)
            try:
                (material,) = read_materials(line.strip()[1:].strip())
            except ShiftError as exc:
                raise SetError("Set line %d: %s" % (number, str(exc).replace("Material line 1: ", "")))
            goods[-1].materials += (material,)
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            raise SetError("Set line %d: write the code, the value, a name (optional) and originating or "
                           "non-originating last, such as 6117.10, 18.20, knitted scarf, originating." % number)
        try:
            code = read_code(parts[0], "the code of set line %d" % number)
        except ShiftError as exc:
            raise SetError(str(exc))
        try:
            value = float(parts[1].replace("$", "").replace(" ", ""))
        except ValueError:
            raise SetError("Set line %d: the value %r is not a number." % (number, parts[1]))
        if not 0 <= value < 1e12:
            raise SetError("Set line %d: the value must be zero or more." % number)
        name, typed, weight = _set_fields(parts[2:])
        goods.append(SetGood(code, value, name, typed, weight=weight, line=number))
    for index, lines in blocks.items():
        g = goods[index]
        if not g.materials:
            raise SetError("Set line %d: the supplier lines under %s trace a bought-in material of it; list that "
                           "material under the good on a line starting with - too." % (lines[0][0], g.label))
        try:
            g.suppliers = tuple(read_suppliers("\n".join(t for _, t in lines), [n for n, _ in lines], "Set line"))
        except SupplierError as exc:
            raise SetError(str(exc))
    for g in goods:
        if g.typed is None and not g.materials:
            raise SetError("Set line %d: write the code, the value, a name (optional) and originating or "
                           "non-originating last, such as 6117.10, 18.20, knitted scarf, originating; or list the "
                           "good's non-originating materials under it on lines starting with -, so that its own rule "
                           "decides its origin." % g.line)
    return goods


def set_words(book, agreement="KORUS"):
    """The words of the agreement's article on sets from its stored passage (book.fta_texts), on one line; '' when not
    stored."""
    terms = SET_TERMS[agreement]
    text = (getattr(book, "fta_texts", {}) or {}).get((agreement, terms.passage), "")
    found = re.search(terms.pattern, re.sub(r"\s+", " ", text))
    return found.group(0) if found else ""


def article_4_2_8_words(book):
    """The words of KORUS Article 4.2.8 (set_words)."""
    return set_words(book, "KORUS")


def _deciding_way(rule_result):
    """The AlternativeResult a rule's verdict rests on: the first way with that status, else the first way read."""
    verdict = rule_result.verdict
    return next((r for r in rule_result.results if r.status == verdict),
                next((r for r in rule_result.results if r.status != "unread"), None))


def trace(book, good, agreement="KORUS", assembled=False, ticked=False, entered=None):
    """Fill in good.originating, basis, trace, way, why and conditions: by its own rule when it has materials and the
    rule decides; else as typed. SetError when it has materials, the rule cannot decide and no origin was typed."""
    from .regional_value import Costs
    from .tariff_shift import assess, dotted, figure
    if not good.materials:
        good.originating, good.basis = good.typed, TYPED
        good.why = "%s as typed: no materials were given, so its rule cannot be applied" % good.origin_words
        return good
    listed = sum(m.value for m in good.materials)
    if listed > good.value + 0.005:
        raise SetError("Set line %d: the materials of %s add up to $%s, more than its value of $%s." % (
            good.line, good.label, figure(listed), figure(good.value)))
    if good.suppliers:
        # Its bought-in materials counted as their supplier blocks find them (yarn_suppliers.apply), a material
        # marked "originating" with no supplier block as marked.
        from .yarn_suppliers import SupplierError, apply
        try:
            good.bought = apply(book, list(good.materials), list(good.suppliers), agreement)
        except SupplierError as exc:
            raise SetError(str(exc))
        if good.bought.unmatched:
            raise SetError("Set line %d: no material of %s has the code of %s; give the material's code on its line "
                           "under the good too." % (good.suppliers[0].line, good.label,
                                                    "; ".join(s.label for s in good.bought.unmatched)))
        tested = good.bought.tested
    else:
        # A material marked "originating" is taken as marked.
        tested = [m for m in good.materials if not m.ticked_originating]
    marked = listed - sum(m.value for m in tested)
    costs = Costs(good.value, listed - marked, marked, None, 0.0)
    found = assess(book, good.code, tested, costs, 0.0, (), good.weight, agreement=agreement,
                   assembled=assembled, ticked=ticked, entered=entered)
    good.trace = found
    verdict = found.verdict
    if verdict not in TRACE_VERDICTS:
        why = ("its rule cannot be decided here (%s %s)" % (
            "no rule of %s was found for" % found.terms.annex if verdict == "no rule" else VERDICTS_WORDS.get(
                verdict, verdict), dotted(good.code)))
        if good.typed is None:
            raise SetError("Set line %d: %s; write originating or non-originating at the end of its line." % (
                good.line, why[0].upper() + why[1:]))
        good.originating, good.basis = good.typed, TYPED
        good.why = "%s as typed: %s" % (good.origin_words, why)
        return good
    good.originating, good.basis = TRACE_VERDICTS[verdict], TRACED
    good.way = _deciding_way(found.rules[0])
    rule = found.rules[0].rule
    good.why = "%s: it %s the rule of %s (%s)%s" % (good.origin_words, VERDICTS_WORDS[verdict], rule.printed,
                                                    found.terms.annex,
                                                    ", if the conditions shown hold" if verdict == "unchecked" else "")
    if verdict == "unchecked" and good.way is not None:
        good.conditions = list(good.way.caveats)
    if good.bought is not None:
        good.why += "".join("; its fabric %s found %s by its supplier's yarns" % (f.material.label, f.origin_words)
                            for f in good.bought.fabrics if f.traced)
        good.why += "".join("; its yarn %s found %s by its supplier's fibers" % (f.material.label, f.origin_words)
                            for f in good.bought.found if f.traced)
    if good.typed is not None and good.typed != good.originating:
        good.why += "; typed %s, which its rule does not bear out" % ("originating" if good.typed else
                                                                      "non-originating")
    return good


def assess_set(book, goods, customs_value=None, agreement="KORUS", assembled=False, ticked=False, entered=None):
    """SetResult of goods put up in a set for retail sale under KORUS Article 4.2.8 or CAFTA-DR Article 3.25.9, each
    good traced by its own rule where it can be (see the module docstring)."""
    from .tariff_shift import figure
    if not goods:
        raise SetError("List the goods of the set, one per line.")
    terms = SET_TERMS[agreement]
    for g in goods:
        trace(book, g, agreement, assembled, ticked, entered)
    total = sum(g.value for g in goods)
    given = customs_value is not None
    value = customs_value if given else total
    if value <= 0:
        raise SetError("The %s of the set must be more than zero." % terms.value)
    limit = float(provisions(book).get(terms.key, {}).get("value") or SET_PERCENT)
    non_originating = sum(g.value for g in goods if not g.originating)
    share = 100 * non_originating / value
    every = all(g.originating for g in goods)
    within = round(share, 9) <= limit
    lines = ["%s, $%s: %s (%s)." % (g.label, figure(g.value), g.origin_words, g.basis) for g in goods]
    base = "the %s of the set, $%s%s" % (terms.value, figure(value), "" if given else " (the goods' values added)")
    if every:
        lines.append("Every good of the set is originating, so the set is.")
    else:
        lines.append("The non-originating goods are worth $%s, %.2f%% of %s: %s %g%%, so the set %s." % (
            figure(non_originating), share, base, "no more than" if within else "more than", limit,
            "originates" if within else "does not originate"))
    return SetResult(goods, value, given, non_originating, share, limit, every, every or within,
                     set_words(book, agreement), lines, terms)
