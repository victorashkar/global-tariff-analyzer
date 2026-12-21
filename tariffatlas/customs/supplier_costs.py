"""USMCA Article 4.11.3: production done in the region on a non-originating material counts toward the good's origin.

    "Each Party shall provide that production undertaken on a non-originating material in the territory of one or
    more of the Parties may contribute toward the originating status of a good, regardless of whether that production
    was sufficient to confer originating status to the material itself."  (data/usmca/articles_4_11_4_12.txt)

A producer in Mexico buys a machined part from a Mexican supplier for $4,500. The part is non-originating: the
supplier made it from imported steel and the machining did not make it change classification. Without 4.11.3 the
whole $4,500 is VNM. With the supplier's own figures (its non-originating materials in the part were worth $1,500),
the $3,000 of work done in Mexico counts toward the good's regional value content, and only the $1,500 stays in VNM:

    in VNM after = the supplier's non-originating materials      (supplier in Canada, Mexico or the United States)
    in VNM after = the material's value                           (supplier anywhere else: nothing changes)
    moved out    = the material's value - in VNM after

Here only VNM changes, so the value content moves: (TV - VNM) / TV and (NC - VNM) / NC. The material is still
non-originating. When the supplier's block lists only the figure, the material takes the change of tariff
classification whole and counts at its full value in de minimis (Article 4.12.1), the cautious reading. When the block
also lists the supplier's own non-originating materials with their codes, tariff_shift.through_suppliers tests those
materials in its place for the change of classification and de minimis: the same article, read for the shift as for
the value content, since the production in the region "may contribute toward the originating status of a good". The
figures are the supplier's, as typed: a broker keeps the
supplier's statement of them (the page cannot check it). The article is USMCA's; KORUS and CAFTA-DR have no such
paragraph, so there the figures are not used.
"""
from dataclasses import dataclass

from .tariff_shift import PARTIES

AGREEMENT = "USMCA"


@dataclass(frozen=True)
class SupplierWork:
    material: object            # tariff_shift.Material with supplier figures

    @property
    def in_region(self):
        return self.material.supplier in PARTIES

    @property
    def before(self):
        """Dollars of the material counted in VNM without the article: its whole value."""
        return self.material.value

    @property
    def after(self):
        """Dollars counted in VNM with the article: the supplier's own non-originating materials, in the region."""
        return self.material.supplier_vnm if self.in_region else self.material.value

    @property
    def moved(self):
        return round(self.before - self.after, 6)

    @property
    def supplier_words(self):
        return PARTIES.get(self.material.supplier, self.material.supplier)

    @property
    def why(self):
        if self.in_region:
            return ("Made by a supplier in %s: the %s of production there counts toward regional value content, "
                    "only the supplier's own non-originating materials stay in VNM." % (
                        self.supplier_words, _dollars(self.moved)))
        return ("Made by a supplier in %s, outside Canada, Mexico and the United States: Article 4.11.3 does not "
                "reach it, so the whole value stays in VNM%s." % (
                    self.supplier_words, ", and the material is tested whole for the change of classification: the "
                    "supplier's materials listed under it are not used" if self.material.inputs else ""))


def works(agreement, materials):
    """[SupplierWork] of the materials given supplier figures, in order; [] outside USMCA. `materials` are those still
    counted as non-originating (a material accumulated under Article 4.11.2 is originating and not passed here)."""
    if agreement != AGREEMENT:
        return []
    return [SupplierWork(m) for m in materials if m.supplier_vnm is not None]


def moved(found):
    """Dollars Article 4.11.3 takes out of VNM."""
    return round(sum(w.moved for w in found), 6)


def _dollars(amount):
    text = "${:,.2f}".format(amount)
    return text[:-3] if text.endswith(".00") else text
