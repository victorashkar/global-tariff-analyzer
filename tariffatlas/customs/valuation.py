"""Customs value: the amount a duty percentage is applied to.

The usual method is transaction value (19 CFR 152.103; WTO Customs Valuation
Agreement, article 1): the price paid, plus five additions when the price does not
already include them. Freight and insurance from the country of export are left out
in the United States (FOB basis) and left in by the European Union, India, Japan and
most other members (CIF basis), so one sale has two customs values.

When goods pass through a middleman, the US also accepts the price of the first sale, from
the producer to the middleman, if that sale was at arm's length and the goods were already
meant for the US (Nissho Iwai v. United States, 1992). The middleman's margin then pays no
duty. The European Union has used only the last sale since 2017, so the CIF basis ignores it.
"""
from dataclasses import dataclass, replace

ADDITIONS = {
    "packing": "packing costs paid by the buyer",
    "selling_commission": "commission the buyer pays to the seller's agent",
    "assists": "materials, tools or design work the buyer gave the producer",
    "royalties": "royalties the buyer must pay as a condition of the sale",
    "proceeds": "later resale proceeds that go back to the seller"}
TERMS = {
    "EXW": "price at the factory; the buyer pays everything after that",
    "FOB": "price with the goods loaded at the port of export",
    "CFR": "price that includes international freight",
    "CIF": "price that includes international freight and insurance",
    "DDP": "price that includes freight, insurance, duty and fees"}
BASES = ("FOB", "CIF")


class ValuationError(ValueError):
    """The sale cannot be valued from what was entered; the message is for the user."""


@dataclass(frozen=True)
class Sale:
    """Amounts in US dollars. Freight and insurance are international, from the export port."""
    price: float
    terms: str = "FOB"
    freight: float = 0.0
    insurance: float = 0.0
    inland_freight: float = 0.0          # factory to export port, when the terms are EXW
    packing: float = 0.0
    selling_commission: float = 0.0
    assists: float = 0.0
    royalties: float = 0.0
    proceeds: float = 0.0
    first_sale: float = None              # price the middleman paid the producer, goods at the export port

    def __post_init__(self):
        if self.terms not in TERMS:
            raise ValuationError("Unknown sale terms %r. Use one of %s." % (self.terms, ", ".join(TERMS)))
        if self.terms == "DDP":
            raise ValuationError("A DDP price contains the duty itself. Enter the price without duty and "
                                 "fees, with terms CIF.")
        if not self.price > 0:
            raise ValuationError("The price must be more than zero.")
        if self.first_sale is not None and not self.first_sale > 0:
            raise ValuationError("The first-sale price must be more than zero.")
        negative = [name for name in ("freight", "insurance", "inland_freight", *ADDITIONS)
                    if getattr(self, name) < 0]
        if negative:
            raise ValuationError("%s cannot be negative." % negative[0].replace("_", " ").capitalize())


def customs_value(sale, basis="FOB"):
    """[(reason, amount)] whose sum is the customs value on that basis.

    Inland freight of an EXW sale: the US leaves it out when it is shown separately on a
    through bill of lading (19 CFR 152.103(a)(5)); a CIF country counts it.
    """
    if basis not in BASES:
        raise ValuationError("The basis must be FOB or CIF.")
    if sale.first_sale is not None:
        last = customs_value(replace(sale, first_sale=None), basis)
        if basis == "CIF":
            return last
        lines = [("First sale: price the middleman paid the producer (FOB)", sale.first_sale)] + additions(sale)
        if total(lines) >= total(last):
            raise ValuationError("The first sale would not lower the customs value below the price you paid; "
                                 "leave it blank.")
        return lines
    lines = [("Price paid (%s)" % sale.terms, sale.price)] + additions(sale)
    freight_inside = sale.terms in ("CFR", "CIF")
    insurance_inside = sale.terms == "CIF"
    if basis == "FOB":
        if freight_inside and sale.freight:
            lines.append(("Take out international freight inside the price", -sale.freight))
        if insurance_inside and sale.insurance:
            lines.append(("Take out international insurance inside the price", -sale.insurance))
    else:
        if sale.terms == "EXW" and sale.inland_freight:
            lines.append(("Add freight from the factory to the export port", sale.inland_freight))
        if not freight_inside and sale.freight:
            lines.append(("Add international freight", sale.freight))
        if not insurance_inside and sale.insurance:
            lines.append(("Add international insurance", sale.insurance))
    if total(lines) <= 0:
        raise ValuationError("The freight and insurance inside the price are larger than the price.")
    return lines


def additions(sale):
    return [("Add %s" % reason, getattr(sale, field)) for field, reason in ADDITIONS.items() if getattr(sale, field)]


def total(lines):
    return sum(amount for _, amount in lines)


def delivered_cost_before_duty(sale):
    """What the buyer pays for the goods at the port of arrival, whatever the terms."""
    paid = sale.price + sum(getattr(sale, name) for name in ADDITIONS)
    if sale.terms == "EXW":
        paid += sale.inland_freight
    if sale.terms in ("EXW", "FOB"):
        paid += sale.freight
    if sale.terms != "CIF":
        paid += sale.insurance
    return paid
