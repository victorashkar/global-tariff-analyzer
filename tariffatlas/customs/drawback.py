"""Drawback: duty paid on imports that is refunded when the goods, or goods made from them, leave the US.

Two kinds are modelled, each refunding 99% of the duty (19 U.S.C. 1313(l)):

    unused          the imported goods are exported or destroyed without being used (1313(j))
    manufacturing   they are used to make goods that are exported (1313(a) and (b))

Ordinary duty can be refunded under both. A chapter 99 duty follows the rule its own
proclamation states, quoted in data/programs.json: all drawback, manufacturing drawback only,
or none. Where the stored text states no rule, the general law applies and the duty is counted
as refundable, with a flag. Antidumping and countervailing duties are never refunded
(19 CFR 191.3(c)). Fees are left out: whether they come back depends on the claim.

Some proclamations allow drawback on their duty only for articles that meet conditions they list
(for example paragraph (8) of document 2026-16979 on unmanned aircraft). Each condition the stored
text states is quoted in data/programs.json beside the rule, with its paragraph, and has a test:

    no order    the article is not of a type of merchandise under any antidumping or countervailing
                duty order, whatever its origin: met when an HTS code was given and no order's scope
                names it, not met when one does (the written scope decides), and left to the user
                when there is no code to look up
    partner     the article is a product of one of the partners the paragraph names: decided from
                the origin; a partner added later by agreement is not in the stored text
    declared    what the app cannot see (a share of content, an annex the HTS data does not hold):
                met only when the user says so on the form

A duty line under such a rule is refunded only when every condition is met, so a refund is never
counted on a condition nobody has checked.
"""
from dataclasses import dataclass, field
from typing import NamedTuple

from ..countries import EU_MEMBERS
from .fees import cents

SHARE = 0.99
KINDS = {"unused": "exported or destroyed unused (19 U.S.C. 1313(j))",
         "manufacturing": "used to make goods that were exported (19 U.S.C. 1313(a), (b))"}
LAW = "https://www.law.cornell.edu/uscode/text/19/1313"
TESTS = ("no order", "partner", "declared")
MET_FIELD = "drawback_met"          # the form's checkboxes: one value per condition the user says is met


class DrawbackError(ValueError):
    """The claim cannot be computed as entered; the message is for the user."""


class Claim(NamedTuple):
    """What the user claims: the share exported (0 to 1), the kind, and the ids of the conditions declared met."""
    share: float
    kind: str
    declared: frozenset = frozenset()


@dataclass(frozen=True)
class Condition:
    """One condition a proclamation sets on drawback of its duty, as quoted in data/programs.json."""
    program: str
    document: str
    paragraph: str
    quote: str
    test: str
    partners: tuple = ()
    note: str = ""          # what the stored text leaves out, e.g. a document cut off before its last condition

    @property
    def id(self):
        return "%s %s" % (self.document, self.paragraph)

    @property
    def name(self):
        """A defined name for the workbook's 1/0 input, e.g. Drawback_2026_16979_8c."""
        return "Drawback_%s_%s" % (self.document.replace("-", "_"),
                                   "".join(c for c in self.paragraph if c.isalnum()))


@dataclass(frozen=True)
class Check:
    condition: Condition
    met: bool
    reason: str


@dataclass(frozen=True)
class Refund:
    label: str
    paid: float
    refunded: float
    why: str
    checks: tuple = field(default=())


def conditions(rule, program=""):
    """[Condition] of one program's drawback rule; [] when it states none."""
    if not rule:
        return []
    return [Condition(program, rule["document"], c["paragraph"], c["quote"], c["test"], tuple(c.get("partners", ())),
                      rule.get("conditions_note", "")) for c in rule.get("conditions", ())]


def is_partner(origin, partners):
    return origin in partners or ("EU" in partners and origin in EU_MEMBERS)


def check(condition, origin, orders, declared):
    """Check of one condition. orders: [Order] whose scope names the goods' code, from any country; None when no
    code was given, so none could be looked up. declared: ids of the conditions the user says are met."""
    said = condition.id in declared
    if condition.test == "no order":
        if orders:
            return Check(condition, False, "the goods may be of a type under order %s (the written scope decides)"
                         % ", ".join(o.case_number for o in orders))
        if orders is not None:
            return Check(condition, True, "no stored order's scope names the goods' HTS code, from any country")
        return Check(condition, said, "no HTS code was given, so orders were not looked up; %s" % (
            "the user says no order covers the goods" if said else "not confirmed"))
    if condition.test == "partner":
        if is_partner(origin, condition.partners):
            return Check(condition, True, "%s is a partner the paragraph names" % origin)
        return Check(condition, False, "%s is not a partner the paragraph names (a partner added later by "
                                       "agreement is not in the stored text)" % origin)
    if condition.test == "declared":
        return Check(condition, said, "the user says it is met" if said else "not confirmed by the user")
    raise ValueError("unknown test %r" % condition.test)


def rule_allows(step, rule, kind):
    """(allowed or not, why) for one duty line by the rule alone, before any condition: step.part is "duty",
    "deposit" or "chapter 99"; rule is the drawback rule of the step's program, None when the stored text states
    none."""
    if step.part == "duty":
        return True, "99% of ordinary duty on the share exported"
    if step.part == "deposit":
        return False, "antidumping and countervailing duties are not refunded (19 CFR 191.3(c))"
    if rule is None:
        return True, "the stored proclamation states no rule, so the general law is assumed; check it"
    source = "document %s %s: “%s”" % (rule["document"], rule.get("paragraph", ""), rule["quote"])
    source = source.replace("  ", " ")
    if rule["rule"] == "none":
        return False, source
    if rule["rule"] == "manufacturing":
        if kind != "manufacturing":
            return False, "only manufacturing drawback, " + source
        return True, source
    return True, source


def allowed(step, rule, kind, origin="", orders=None, declared=()):
    """(refunded or not, why, [Check]) for one duty line: the rule, then each condition it sets."""
    ok, why = rule_allows(step, rule, kind)
    if step.part != "chapter 99" or not ok:
        return ok, why, []
    checks = [check(c, origin, orders, declared) for c in conditions(rule, step.program)]
    if not checks:
        return ok, why, checks
    failed = [c for c in checks if not c.met]
    if failed:
        return False, "%s; refused, since condition %s is not met: %s" % (
            why, ", ".join(c.condition.paragraph for c in failed), "; ".join(c.reason for c in failed)), checks
    return True, "%s; conditions %s met" % (why, ", ".join(c.condition.paragraph for c in checks)), checks


def refunds(result, programs, exported, kind, orders=None, declared=()):
    """[Refund] for each duty line of an assessment. `exported` is the share of the goods, 0 to 1; `orders` the
    antidumping and countervailing orders whose scope names the goods' code from any country (None when there is no
    code); `declared` the ids of the conditions the user says are met."""
    if kind not in KINDS:
        raise DrawbackError("The kind of drawback must be one of %s." % ", ".join(KINDS))
    if not 0 < exported <= 1:
        raise DrawbackError("The share exported must be more than 0% and at most 100%.")
    rules = {p["id"]: p.get("drawback") for p in programs}
    out = []
    for step in result.steps:
        if step.part in ("value", "fee") or not step.amount:
            continue
        refunded, why, checks = allowed(step, rules.get(step.program), kind, result.entry.origin, orders, declared)
        out.append(Refund(step.label, step.amount, cents(step.amount * exported * SHARE) if refunded else 0.0, why,
                          tuple(checks)))
    return out


def orders_of_type(store, result):
    """[Order] whose scope names the goods' HTS code, from any country; None when no code was given."""
    code = result.entry.schedule.code if result.entry.schedule else ""
    return store.orders_of_type(code) if code else None


def applying(result, programs):
    """[(heading number, Condition)] for each chapter 99 line of the assessment whose rule sets conditions."""
    rules = {p["id"]: p.get("drawback") for p in programs}
    return [(s.layer.heading["htsno"], c) for s in result.steps if s.part == "chapter 99"
            for c in conditions(rules.get(s.program), s.program)]


def checks_for(store, result, declared=()):
    """[(heading number, Check)] of every condition on the shipment, as the page, workbook and brief show them."""
    orders = orders_of_type(store, result)
    return [(htsno, check(c, result.entry.origin, orders, declared)) for htsno, c in applying(result, store.programs)]


def read_claim(args):
    """Claim from the form's fields (a MultiDict or dict), or None when no share exported was typed. Raises
    DrawbackError on a share or kind that cannot be read."""
    text = (args.get("exported") or "").strip()
    if not text:
        return None
    try:
        share = float(text)
    except ValueError:
        raise DrawbackError("Enter the share exported, in percent, as a number, for example 25.")
    if not 0 <= share <= 100:                     # also refuses nan and infinity
        raise DrawbackError("Enter the share exported, in percent, between 0 and 100.")
    kind = args.get("drawback") or "unused"
    if kind not in KINDS:
        raise DrawbackError("The kind of drawback must be one of %s." % ", ".join(KINDS))
    declared = args.getlist(MET_FIELD) if hasattr(args, "getlist") else args.get(MET_FIELD, ())
    if isinstance(declared, str):
        declared = [declared]
    return Claim(share / 100, kind, frozenset(declared))


def rule_summary(result, programs):
    """The drawback rule and conditions on each chapter 99 line, in one line for the SharePoint library, so that a
    kept version whose rule has since changed can be found: '' when the shipment has no chapter 99 line."""
    rules = {p["id"]: p.get("drawback") for p in programs}
    parts = []
    for step in result.steps:
        if step.part != "chapter 99":
            continue
        rule = rules.get(step.program)
        htsno = step.layer.heading["htsno"]
        if rule is None:
            parts.append("%s: no rule stated" % htsno)
            continue
        meaning = {"all": "all drawback", "manufacturing": "manufacturing only", "none": "no drawback"}[rule["rule"]]
        text = ("%s: %s (%s %s)" % (htsno, meaning, rule["document"], rule.get("paragraph", ""))).replace(" )", ")")
        found = conditions(rule, step.program)
        if found:
            text += " if %s" % ", ".join(c.paragraph for c in found)
        if text not in parts:
            parts.append(text)
    return "; ".join(parts)
