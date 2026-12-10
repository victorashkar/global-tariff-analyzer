"""USMCA product-specific rules of origin: does each non-originating material make the change of tariff
classification the rule of the good's code asks for, and does the good then originate?

The rules are those of Annex 4-B, stored in SQLite (see sources/usmca.py and tariff_book.py). For each
way the rule offers (its alternatives, joined by "or"):

1. Each non-originating material is checked against the shift. A material of a code the rule excepts
   fails even if it changes chapter; a material of a code the rule names ("from subheading 8401.40")
   passes even if it does not.
2. Materials that fail may be ignored under de minimis (Article 4.12.1) when together they are worth no
   more than 10 percent of the good's transaction value (adjusted to leave out international shipping)
   or of its total cost, unless Annex 4-A excludes them. Goods of chapters 50 to 63 use a rule by weight
   instead (Article 4.12.4, Chapter 6), which is not applied here.
3. If the alternative also asks for regional value content, the good must score at least the rule's
   thresholds by one of the two methods (regional_value.qualify). Under Article 4.12.3 a good whose
   non-originating materials are all worth 10 percent or less need not meet it.

The good originates when any alternative is met. An alternative whose words the reader could not turn
into data, or that carries a condition no code can settle (weights, processes, "of a kind for use in a
motor vehicle"), is quoted and left to the reader.
"""
from dataclasses import dataclass, field

from ..tariff_book import digits
from .regional_value import qualify

DE_MINIMIS = 10.0               # percent, Article 4.12.1 and 4.12.3
TEXTILE_CHAPTERS = ("50", "63")
UNLISTED = "materials without a code"


class ShiftError(ValueError):
    """The codes or the materials cannot be checked; the message is for the user."""


@dataclass(frozen=True)
class Material:
    code: str                   # digits, 6 to 10
    value: float
    name: str = ""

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


@dataclass
class RuleResult:
    rule: object                # tariff_book.OriginRule
    results: list               # [AlternativeResult]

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
    rules: list                 # [RuleResult], one per scope of the narrowest rule
    item_rules: list            # [OriginRule] printed for Party-specific tariff items of the subheading
    materials: list
    unlisted: float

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


def matches(code, low, high):
    """Is the code inside the range, compared on the range's own length? A Party-specific tariff item
    (1901.90.aa) is matched on its subheading, which reaches further than the item."""
    if not low.isdigit():
        return code[:6] == low[:6]
    return low <= code[:len(low)] <= high


def read_code(text, what):
    code = digits(text)
    if not code.isdigit() or not 6 <= len(code) <= 10 or len(code) % 2:
        raise ShiftError("Enter %s as an HTS code of 6, 8 or 10 digits, such as 8402.90 (got %r)." % (what, text))
    return code


def read_materials(text):
    """[Material] from lines "code, value" or "code, value, name". ShiftError names the first bad line."""
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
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
        out.append(Material(code, value, parts[2] if len(parts) > 2 else ""))
    return out


def check_material(alternative, rule, good, material):
    """MaterialCheck of one material against one alternative's shift and exceptions."""
    m = material.code
    for low, high in alternative.except_from:
        if matches(m, low, high):
            note = (" (a Party-specific tariff item; the whole subheading is taken, which is stricter than the item)"
                    if not low.isdigit() else "")
            return MaterialCheck(material, False, "the rule excepts %s%s" % (printed_range(low, high), note))
    for low, high in alternative.also_from:
        if matches(m, low, high):
            return MaterialCheck(material, True, "the rule lets a material come from %s" % printed_range(low, high))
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
    size = {"chapter": 2, "heading": 4, "subheading": 6, "tariff item": 8}[shift]
    same = m[:size] == good[:size]
    if same:
        return MaterialCheck(material, False, "%s is the good's own %s" % (dotted(m[:size]), shift))
    return MaterialCheck(material, True, "%s is another %s than %s" % (dotted(m[:size]), shift, dotted(good[:size])))


def assess_alternative(book, rule, alternative, good, materials, unlisted, costs):
    """AlternativeResult of one way to meet the rule. costs: regional_value.Costs of the good."""
    if not alternative.parsed:
        return AlternativeResult(alternative, "unread", [], [
            "The program could not turn the words of this way into a test; read it by hand."])
    checks = [check_material(alternative, rule, good, m) for m in materials]
    lines, caveats = [], []
    for c in checks:
        verb = ("needs no change" if alternative.shift is None and c.passes else "makes the change" if c.passes
                else "undecided" if c.passes is None else "does not make the change")
        lines.append("%s, $%s: %s; %s." % (c.material.label, figure(c.material.value), verb, c.reason))
    failing = [c for c in checks if c.passes is False]
    failing_value = sum(c.material.value for c in failing) + unlisted
    if unlisted:
        lines.append("$%s of non-originating materials has no code, so it cannot be shown to make the change."
                     % figure(unlisted))
    bases = [costs.value] + ([costs.total_cost] if costs.total_cost else [])
    limit = max(bases) * DE_MINIMIS / 100
    result = AlternativeResult(alternative, "fails", checks, lines, failing_value, limit, caveats=caveats)
    if any(c.passes is None for c in checks):
        result.status = "unread"
        return result
    shift_met = not failing_value
    if not shift_met:
        shift_met = _de_minimis(book, good, failing, unlisted, failing_value, limit, costs, lines)
        if shift_met:
            for c in failing:
                c.saved = True
    if not shift_met:
        return result
    if alternative.asks_value_content:
        if costs.non_originating <= limit:
            lines.append("Regional value content is not needed: all non-originating materials, $%s, are no more than "
                         "%g%% of $%s (Article 4.12.3)." % (figure(costs.non_originating), DE_MINIMIS, figure(max(bases))))
        else:
            thresholds = {method: level for method, level in (("transaction value", alternative.rvc_transaction_value),
                                                               ("net cost", alternative.rvc_net_cost)) if level is not None}
            result.tests, skipped = qualify(costs, thresholds)
            for test in result.tests:
                lines.append("Regional value content by %s: %s = %.2f%%, the rule asks %g%%: %s." % (
                    test.score.method, test.score.formula, test.score.content, test.threshold,
                    "met" if test.passes else "not met"))
            lines += ["Regional value content by %s: not scored (%s)" % (method, reason.rstrip(".")) for method, reason in skipped]
            if not any(t.passes for t in result.tests):
                return result
    if alternative.condition:
        caveats.append("The rule also says: “%s”. That is not checked here." % alternative.condition)
    if alternative.applies_to:
        caveats.append("This way is for: “%s”. The code alone cannot say whether the good is that." %
                       alternative.applies_to)
    result.status = "unchecked" if caveats else "meets"
    return result


def _de_minimis(book, good, failing, unlisted, failing_value, limit, costs, lines):
    """Can de minimis ignore the materials that fail? Adds the reasoning to lines."""
    if TEXTILE_CHAPTERS[0] <= good[:2] <= TEXTILE_CHAPTERS[1]:
        lines.append("De minimis: for a textile or apparel good it is counted by weight (Article 4.12.4 and "
                     "Chapter 6), which is not applied here.")
        return False
    for c in failing:
        c.excluded = book.de_minimis_exceptions(c.material.code, good)
    excluded = [c for c in failing if c.excluded]
    for c in excluded:
        letter, quote = c.excluded[0]
        lines.append("De minimis cannot save %s: Annex 4-A %s excludes it: “%s”" % (c.material.label, letter, quote))
    if unlisted and book.de_minimis_goods(good):
        lines.append("De minimis cannot save the materials without a code: Annex 4-A names goods of %s, so each "
                     "material's code must be known." % dotted(good[:6]))
        return False
    if excluded:
        return False
    share = 100 * failing_value / costs.value
    base = "of the transaction value $%s" % figure(costs.value)
    if costs.total_cost and costs.total_cost > costs.value:
        share, base = 100 * failing_value / costs.total_cost, "of the total cost $%s" % figure(costs.total_cost)
    if failing_value <= limit + 1e-9:
        lines.append("De minimis: the materials that do not make the change are worth $%s, %.2f%% %s, no more "
                     "than %g%%, so they are ignored (Article 4.12.1)." % (figure(failing_value), share, base, DE_MINIMIS))
        return True
    lines.append("De minimis: the materials that do not make the change are worth $%s, %.2f%% %s, more than "
                 "%g%% ($%s), so they cannot be ignored." % (figure(failing_value), share, base, DE_MINIMIS, figure(limit)))
    return False


def assess(book, good_text, materials, costs, unlisted=0.0):
    """Assessment of a good under the USMCA rule of its code. materials: [Material], non-originating;
    unlisted: dollars of non-originating materials given no code."""
    good = read_code(good_text, "the good's code")
    rules = book.origin_rules(good)
    results = [RuleResult(rule, [assess_alternative(book, rule, a, good, materials, unlisted, costs)
                                 for a in rule.alternatives]) for rule in rules]
    return Assessment(good, results, book.origin_item_rules(good), materials, unlisted)


def figure(amount):
    """1000 -> 1,000; 12.5 -> 12.50."""
    text = "{:,.2f}".format(amount)
    return text[:-3] if text.endswith(".00") else text
