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
set." The user gives each good of the set with its value and whether it originates (its own rule, checked one good at
a time), and the set's customs value (blank: the sum of the goods' values); `assess_set` adds the non-originating
goods' values and compares their share with 10%:

    share = non-originating value / customs value of the set
    the set originates  if every good originates, or ROUND(share, 9) <= 10%

The article says customs value; the share is taken on the figure the user gives as such.
"""
import re
from dataclasses import dataclass, field
from datetime import date

from ..sources import fta_rules

RULE_1_CHAPTERS = ("51", "52", "54", "55", "58", "60")
RULE_2_CHAPTERS = ("61", "62")
IMPORTING_PARTY = "United States"
CEASED = date(2017, 1, 1)       # ITA: "ceased to apply beginning on January 1, 2017" (provision ita_ceased)
SET_PERCENT = 10.0              # Article 4.2.8: "ten percent of the customs value of the set"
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


# -- Sets (Article 4.2.8) ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SetGood:
    code: str
    value: float
    name: str
    originating: bool

    @property
    def label(self):
        from .tariff_shift import dotted
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)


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


def read_set(text):
    """[SetGood] from lines "code, value, name, originating" (or "non-originating"); the origin comes last and is
    required: Article 4.2.8 turns on each good's own origin. SetError names the first bad line."""
    from .tariff_shift import ShiftError, read_code
    goods = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3 or parts[-1].lower() not in ORIGINS:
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
        goods.append(SetGood(code, value, ", ".join(parts[2:-1]), ORIGINS[parts[-1].lower()]))
    return goods


def article_4_2_8_words(book):
    """The words of Article 4.2.8 from its stored passage (book.fta_texts), on one line; '' when not stored."""
    text = (getattr(book, "fta_texts", {}) or {}).get(("KORUS", "Article 4.2.8"), "")
    found = re.search(r"Notwithstanding .*? customs value of the set\.", re.sub(r"\s+", " ", text))
    return found.group(0) if found else ""


def assess_set(book, goods, customs_value=None):
    """SetResult of goods put up in a set for retail sale under Article 4.2.8 (see the module docstring)."""
    from .tariff_shift import figure
    if not goods:
        raise SetError("List the goods of the set, one per line.")
    total = sum(g.value for g in goods)
    given = customs_value is not None
    value = customs_value if given else total
    if value <= 0:
        raise SetError("The customs value of the set must be more than zero.")
    limit = float(provisions(book).get("article_4_2_8", {}).get("value") or SET_PERCENT)
    non_originating = sum(g.value for g in goods if not g.originating)
    share = 100 * non_originating / value
    every = all(g.originating for g in goods)
    within = round(share, 9) <= limit
    lines = ["%s, $%s: %s." % (g.label, figure(g.value), "originating" if g.originating else "non-originating")
             for g in goods]
    base = "the customs value of the set, $%s%s" % (figure(value), "" if given else " (the goods' values added)")
    if every:
        lines.append("Every good of the set is originating, so the set is.")
    else:
        lines.append("The non-originating goods are worth $%s, %.2f%% of %s: %s %g%%, so the set %s." % (
            figure(non_originating), share, base, "no more than" if within else "more than", limit,
            "originates" if within else "does not originate"))
    return SetResult(goods, value, given, non_originating, share, limit, every, every or within,
                     article_4_2_8_words(book), lines)
