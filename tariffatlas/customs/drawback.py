"""Drawback: duty paid on imports that is refunded when the goods, or goods made from them, leave the US.

Two kinds are modelled, each refunding 99% of the duty (19 U.S.C. 1313(l)):

    unused          the imported goods are exported or destroyed without being used (1313(j))
    manufacturing   they are used to make goods that are exported (1313(a) and (b))

Ordinary duty can be refunded under both. A chapter 99 duty follows the rule its own
proclamation states, quoted in data/programs.json: all drawback, manufacturing drawback only,
or none. Where the stored text states no rule, the general law applies and the duty is counted
as refundable, with a flag. Antidumping and countervailing duties are never refunded
(19 CFR 191.3(c)). Fees are left out: whether they come back depends on the claim.

A proclamation can also refuse drawback on goods under an antidumping or countervailing duty
order. Such a rule is written in data/programs.json as "under_order" next to the drawback rule,
with its quote; the orders come from the same lookup as the shipment worksheet (the HTS numbers
of each order's scope, matched by prefix), so a goods' order is found only when its scope names
the code.
"""
from dataclasses import dataclass

from .fees import cents

SHARE = 0.99
KINDS = {"unused": "exported or destroyed unused (19 U.S.C. 1313(j))",
         "manufacturing": "used to make goods that were exported (19 U.S.C. 1313(a), (b))"}
LAW = "https://www.law.cornell.edu/uscode/text/19/1313"


class DrawbackError(ValueError):
    """The claim cannot be computed as entered; the message is for the user."""


@dataclass(frozen=True)
class Refund:
    label: str
    paid: float
    refunded: float
    why: str


def refunds(result, programs, exported, kind, orders=()):
    """[Refund] for each duty line of an assessment. `exported` is the share of the goods, 0 to 1;
    `orders` the antidumping and countervailing orders found for the goods (tariff_book.Order)."""
    if kind not in KINDS:
        raise DrawbackError("The kind of drawback must be one of %s." % ", ".join(KINDS))
    if not 0 < exported <= 1:
        raise DrawbackError("The share exported must be more than 0% and at most 100%.")
    rules = {p["id"]: p.get("drawback") for p in programs}
    out = []
    for step in result.steps:
        if step.part in ("value", "fee") or not step.amount:
            continue
        refunded, why = allowed(step, rules.get(step.program), kind, orders)
        out.append(Refund(step.label, step.amount, cents(step.amount * exported * SHARE) if refunded else 0.0, why))
    return out


def _cases(orders):
    return ", ".join(o.case_number for o in orders)


def allowed(step, rule, kind, orders=()):
    """(refunded or not, why) for one duty line: step.part is "duty", "deposit" or "chapter 99"; rule is the
    drawback rule of the step's program, None when the stored text states none."""
    if step.part == "duty":
        return True, "99% of ordinary duty on the share exported"
    if step.part == "deposit":
        return False, "antidumping and countervailing duties are not refunded (19 CFR 191.3(c))"
    if rule is not None and rule.get("under_order") and orders:
        condition = rule["under_order"]
        return False, "the goods may be under order %s, and document %s says: “%s”" % (
            _cases(orders), condition["document"], condition["quote"])
    if rule is None:
        return True, "the stored proclamation states no rule, so the general law is assumed; check it"
    source = "document %s: “%s”" % (rule["document"], rule["quote"])
    if rule["rule"] == "none":
        return False, source
    if rule["rule"] == "manufacturing":
        if kind != "manufacturing":
            return False, "only manufacturing drawback, " + source
        return True, "on conditions in the proclamation that are not checked here, " + source
    return True, source
