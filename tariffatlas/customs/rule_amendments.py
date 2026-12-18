"""The rule of origin in force on the date of entry: the way USTR's annex prints, or the way an amendment put in its
place from a date.

An origin decision follows the law in force when the good is entered. KORUS Article 4.2.3 lets the Parties revise a
textile rule when a fiber, yarn or fabric is not available in their territories, and Article 4.2.5 says the revision
supersedes the old rule once both approve it. The United States wrote the revision of heading 54.08's rule into
HTSUS General Note 33 by Proclamation 10053 (paragraph (19): "general note 33 to the HTS is modified as set forth in
Annex VI of Publication 5060"), effective the first day of the month after USTR's notice that Korea had done the
same; the notice (89 FR 54950) gives August 1, 2024. USTR's annex still prints the old words, so the stored rules
(fta_origin_rules, read from it) are the printed rule, and the seed fta_rule_amendments says what changed and when
(sources/fta_amendments.py).

`in_force` takes the rules of a good's code as the book reads them and, for each way an amendment changed, gives the
printed way to a good entered before the amendment's date and the amended way to one entered on or after it, with a
`Choice` saying which applied and why. No date of entry means today.

The amended way of 54.08 lets a material come from "cuprammonium rayon yarn of subheading 5403.39" and excepts "any
other good of subheading 5403.39": a code cannot tell the two apart, so a material of 5403.39 passes only when its
name says cuprammonium (`described_from`), and the page says so.
"""
import csv
from dataclasses import dataclass, field, replace
from datetime import date

from ..sources import fta_rules


@dataclass(frozen=True)
class Quote:
    role: str
    source: str
    document_number: str
    citation: str
    page: str
    quote: str


@dataclass(frozen=True)
class Amendment:
    key: str
    agreement: str
    passage: str
    rule: int                   # the rule's number in fta_origin_rules
    way: int
    first: str
    last: str
    printed_way_text: str
    amended_way_text: str
    shift: str
    except_from: tuple
    also_from: tuple
    described_from: tuple       # ((low, high, word), ...): codes a material may come from only when its name has word
    described_as: str
    effective_on: date
    applies_to_entries: str
    quotes: dict = field(default_factory=dict, compare=False, hash=False)     # role -> Quote

    def quote(self, role):
        return self.quotes.get(role)

    @property
    def effective_words(self):
        return long_date(self.effective_on)


@dataclass(frozen=True)
class Choice:
    """Which way applied to a good entered on `entered`: the amended one when `applied`, else the printed one."""
    amendment: Amendment
    entered: date
    applied: bool
    dated: bool                 # False when no date of entry was given and today was taken

    @property
    def words(self):
        """One sentence: which rule applied, and why."""
        a = self.amendment
        day = long_date(a.effective_on)
        when = "entered on %s" % self.entered.isoformat() if self.dated else \
            "no date of entry given, so today, %s, is taken" % self.entered.isoformat()
        if self.applied:
            return ("The amended rule applies (%s, on or after %s, when the amendment took effect): way %d of the rule "
                    "of %s is read as Annex VI of USITC Publication 5060 prints it, not as USTR's %s prints it." % (
                        when, day, a.way, dotted_range(a), a.passage))
        return ("The printed rule applies (%s, before %s, when the amendment took effect): way %d of the rule of %s is "
                "read as USTR's %s prints it. A good entered on or after %s takes the amended way." % (
                    when, day, a.way, dotted_range(a), a.passage, day))


def long_date(day):
    """date(2024, 8, 1) -> 'August 1, 2024', as the Federal Register writes it."""
    return "%s %d, %d" % (day.strftime("%B"), day.day, day.year)


def dotted_range(amendment):
    def dotted(code):
        return code[:2] + "." + code[2:] if len(code) == 4 else code[:4] + "." + code[4:]
    first, last = dotted(amendment.first), dotted(amendment.last)
    return first if first == last else "%s-%s" % (first, last)


def _described(text, word):
    return tuple((low, high, word) for low, high in fta_rules.read_ranges(text))


def load(amendment_rows, quote_rows):
    """[Amendment] from the rows of the seeds fta_rule_amendments and fta_rule_amendment_quotes."""
    quotes = {}
    for q in quote_rows:
        quotes.setdefault(q["amendment"], {})[q["role"]] = Quote(q["role"], q["source"], q["document_number"],
                                                                 q["citation"], q["page"], q["quote"])
    return [Amendment(r["amendment"], r["agreement"], r["passage"], int(r["rule"]), int(r["way"]), r["first"],
                      r["last"], r["printed_way_text"], r["amended_way_text"], r["shift"] or None,
                      tuple(fta_rules.read_ranges(r["except_from"])), tuple(fta_rules.read_ranges(r["also_from"])),
                      _described(r["described_from"], r["described_word"]), r["described_as"],
                      date.fromisoformat(r["effective_on"]), r["applies_to_entries"], quotes.get(r["amendment"], {}))
            for r in amendment_rows]


def read(amendments_path, quotes_path):
    """[Amendment] from the two seed files; [] when either is missing."""
    if not amendments_path.exists() or not quotes_path.exists():
        return []
    with amendments_path.open(encoding="utf-8") as a, quotes_path.open(encoding="utf-8") as q:
        return load(list(csv.DictReader(a)), list(csv.DictReader(q)))


def amended(alternative, amendment):
    """The way as amended: its words and codes replaced, everything else (value content, conditions) kept."""
    return replace(alternative, text=amendment.amended_way_text, shift=amendment.shift,
                   except_from=amendment.except_from, also_from=amendment.also_from,
                   described_from=amendment.described_from, parsed=True)


def _of(amendment, rule, agreement):
    return (amendment.agreement == agreement and amendment.first == rule.first and amendment.last == rule.last
            and any(a.position == amendment.way and a.text == amendment.printed_way_text for a in rule.alternatives))


def in_force(amendments, rules, agreement, entered=None, today=None):
    """([OriginRule] in force on the date of entry, {id(rule): [Choice]}) for the rules of a good's code. A rule no
    amendment changed is returned as it is; an amendment is matched to its rule by agreement, printed range and the
    printed words of its way, so a stored annex that no longer prints those words is left alone."""
    dated = entered is not None
    day = entered or today or date.today()
    out, chosen = [], {}
    for rule in rules:
        mine = [a for a in amendments if _of(a, rule, agreement)]
        if not mine:
            out.append(rule)
            continue
        choices = [Choice(a, day, day >= a.effective_on, dated) for a in mine]
        ways = {c.amendment.way: c.amendment for c in choices if c.applied}
        rule = replace(rule, alternatives=tuple(amended(a, ways[a.position]) if a.position in ways else a
                                                for a in rule.alternatives))
        chosen[id(rule)] = choices
        out.append(rule)
    return out, chosen


def described_match(alternative, code, name, matches):
    """(low, high, word) of the way's described codes the material is, or None: its code is in the range and its name
    has the word (matches: tariff_shift.matches)."""
    for low, high, word in getattr(alternative, "described_from", ()):
        if matches(code, low, high) and word.lower() in (name or "").lower():
            return low, high, word
    return None
