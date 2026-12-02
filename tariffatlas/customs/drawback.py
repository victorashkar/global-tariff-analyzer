"""Drawback: duty paid on imports that is refunded when the goods, or goods made from them, leave the US.

Two kinds are modelled, each refunding 99% of the duty (19 U.S.C. 1313(l)):

    unused          the imported goods are exported or destroyed without being used (1313(j))
    manufacturing   they are used to make goods that are exported (1313(a) and (b))

Ordinary duty can be refunded under both. A chapter 99 duty follows the rule its own
proclamation states, quoted in data/programs.json: all drawback, manufacturing drawback only,
or none. Where the stored text states no rule, the general law applies and the duty is counted
as refundable, with a flag. Antidumping and countervailing duties are never refunded
(19 CFR 191.3(c)). Fees are left out: whether they come back depends on the claim.
"""
from dataclasses import dataclass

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


def refunds(result, programs, exported, kind):
    """[Refund] for each duty line of an assessment. `exported` is the share of the goods, 0 to 1."""
    if kind not in KINDS:
        raise DrawbackError("The kind of drawback must be one of %s." % ", ".join(KINDS))
    if not 0 < exported <= 1:
        raise DrawbackError("The share exported must be more than 0% and at most 100%.")
    rules = {p["id"]: p.get("drawback") for p in programs}
    out = []
    for step in result.steps:
        if step.part in ("value", "fee") or not step.amount:
            continue
        allowed, why = _allowed(step, rules.get(step.program), kind)
        out.append(Refund(step.label, step.amount, round(step.amount * exported * SHARE, 2) if allowed else 0.0, why))
    return out


def _allowed(step, rule, kind):
    if step.part == "duty":
        return True, "99% of ordinary duty on the share exported"
    if step.part == "deposit":
        return False, "antidumping and countervailing duties are not refunded"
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
