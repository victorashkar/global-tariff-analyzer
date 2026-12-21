"""Is a bought-in fabric itself originating? The rules of KORUS Annex 4-A and CAFTA-DR Annex 4.1 for most apparel are
yarn forward: the rule of a men's cotton shirt of 62.05 excepts the fabrics of 52.08 through 52.12 (and the yarns of
52.04 through 52.12), so a non-originating cotton fabric fails it. A garment maker who buys fabric from a mill in Korea
or Guatemala cannot count it as originating because it was woven there: it is originating only if it meets its own rule.
The rules of the fabric headings of chapters 50 to 60 are themselves yarn forward (KORUS Annex 4-A, 52.08 through
52.12: "A change to heading 52.08 through 52.12 from any heading outside that group, except from heading ... 52.05
through 52.06 ...") or fiber forward (60.01 through 60.06 except all of chapter 52, raw cotton too), so the fabric's
yarns decide, and a yarn is originating only if it meets its own rule in turn (yarn_suppliers).

The user gives a supplier block for each bought-in fabric, in the same field as the yarns' blocks: its code, where it
was woven or knit, and under it each of its yarns, either typed with its origin or traced to its fibers on lines
starting with "--":

    5208.21.40, Korea, bleached cotton shirting from a Korean mill, 0.25 kg
    - 5205.26.00, Korea, combed cotton yarn, 0.25 kg
    -- 5201.00.18, India, raw cotton, 0.25 kg

`trace` decides the fabric's origin:

    woven or knit outside the Parties   non-originating: it was not produced in the territory of a Party
    woven or knit in a Party            each yarn's origin is found first:
        a yarn with its fibers              traced through its own rule (yarn_suppliers.trace); a yarn spun outside
        or spun outside the Parties         the Parties is non-originating whatever its fibers
        a yarn typed with its origin        as typed, and marked typed: nothing here checks it
                                        then the non-originating yarns are the fabric's non-originating materials, and
                                        the rule of the fabric's code (read from the stored fta_origin_rules by SQL,
                                        tariff_book.origin_rules) is applied to them by tariff_shift.assess, with de
                                        minimis by weight (KORUS Article 4.2.7, 7%; CAFTA-DR Article 3.25.7, 10%) when
                                        the weights are given:
        meets (or meets, if ...)            originating
        does not meet                       non-originating
        cannot be decided                   the user's mark on the material decides, as if no supplier were given

The good's rule then counts the fabric as found, as yarn_suppliers.apply does a yarn: originating, it leaves the
materials tested and its value moves from VNM to VOM; non-originating, it is tested like any other material.
"""
from dataclasses import dataclass, field

from .regional_value import Costs
from .yarn_suppliers import (ANNEX, NOT_GIVEN, PARTIES, TRACED, TYPED, SupplierError, YarnTrace, _deciding_way,
                             trace as trace_yarn)


@dataclass
class Fabric:
    code: str
    made_in: str                # where it was woven or knit
    name: str = ""
    weight: float = None        # kg of the fabric in the good, for de minimis by weight
    yarns: tuple = ()           # yarn_suppliers.Supplier, each with its fibers or a typed origin
    line: int = 0

    @property
    def label(self):
        from .tariff_shift import dotted
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)

    @property
    def made_word(self):
        """'knit' for a fabric of chapter 60, 'woven' for the others (most of chapters 50 to 55, 58.01 and 58.02)."""
        return "knit" if self.code.startswith("60") else "woven"

    def matches(self, code):
        """Is a material of this code this fabric? The same code, or one the other starts with."""
        return code.startswith(self.code) or self.code.startswith(code)


@dataclass
class FabricTrace:
    """What the page found for one bought-in fabric, from its supplier block."""
    material: object                # tariff_shift.Material of the good
    supplier: Fabric
    ticked: bool = False            # the material's line ends "originating"
    originating: bool = False
    basis: str = TRACED             # traced (its supplier decided) or typed / not given (its rule could not decide)
    made_in_party: bool = False
    yarns: list = field(default_factory=list)       # [YarnTrace] of each of its yarns, in the block's order
    outside: list = field(default_factory=list)     # [YarnTrace] of the yarns found non-originating
    trace: object = None            # tariff_shift.Assessment of the fabric's own rule
    way: object = None              # its AlternativeResult the verdict rests on
    lines: list = field(default_factory=list)
    why: str = ""
    conditions: list = field(default_factory=list)

    @property
    def traced(self):
        return self.basis == TRACED

    @property
    def origin_words(self):
        return "originating" if self.originating else "non-originating"

    @property
    def rule(self):
        return self.trace.rules[0].rule if self.trace is not None and self.trace.rules else None

    @property
    def typed_yarns(self):
        return [y for y in self.yarns if y.basis == TYPED]


def trace_yarn_of(book, yarn, agreement, value, parties):
    """YarnTrace of one yarn of a fabric: traced from its fibers (or where it was spun), else as typed."""
    if yarn.fibers or yarn.spun_in not in parties:
        return trace_yarn(book, yarn, agreement, value, None, bool(yarn.typed))
    if yarn.typed is None:
        raise SupplierError("Supplier line %d: write originating or non-originating at the end of the line of %s, or "
                            "list its fibers under it on lines starting with --, so that its own rule decides."
                            % (yarn.line, yarn.label))
    found = YarnTrace(None, yarn, bool(yarn.typed), bool(yarn.typed), TYPED, spun_in_party=True)
    found.why = "%s as typed: spun in %s; no fibers were given, so its own rule is not applied" % (
        found.origin_words, yarn.spun_in)
    return found


def trace(book, fabric, agreement, value=1.0, material=None, ticked=False):
    """FabricTrace of one bought-in fabric from its supplier block (see the module docstring). value: the fabric's
    value as the good's materials give it (de minimis of a fabric is by weight, so it only has to be positive)."""
    from .korus_textiles import VERDICTS_WORDS
    from .tariff_shift import Material, assess, dotted
    parties = PARTIES[agreement]
    found = FabricTrace(material, fabric, ticked, made_in_party=fabric.made_in in parties)
    if not found.made_in_party:
        found.why = ("non-originating: %s in %s, outside the territory of the Parties (%s), so no rule can make it "
                     "originating" % (fabric.made_word, fabric.made_in, ", ".join(parties)))
        return _marked(found)
    if not fabric.yarns:
        raise SupplierError("Supplier line %d: list the yarns of %s under it on lines starting with -, each typed "
                            "originating or non-originating or with its fibers under it, so that its own rule can be "
                            "applied." % (fabric.line, fabric.label))
    value = value if value and value > 0 else 1.0
    # As for a yarn's fibers, the yarns' prices are not asked: a share of the fabric's value (by weight when every yarn
    # is weighed) only lets a yarn that fails count as failing. De minimis of a fabric is by weight.
    weights = [y.weight for y in fabric.yarns]
    whole = sum(weights) if all(w for w in weights) else 0
    shares = [value * (y.weight / whole if whole else 1 / len(fabric.yarns)) for y in fabric.yarns]
    found.yarns = [trace_yarn_of(book, y, agreement, share, parties) for y, share in zip(fabric.yarns, shares)]
    found.outside = [y for y in found.yarns if not y.originating]
    materials = [Material(y.supplier.code, share, y.supplier.name, weight=y.supplier.weight)
                 for y, share in zip(found.yarns, shares) if not y.originating]
    costs = Costs(value, sum(m.value for m in materials))
    found.trace = assess(book, fabric.code, materials, costs, 0.0, (), fabric.weight, agreement=agreement)
    verdict = found.trace.verdict
    if verdict not in ("meets", "unchecked", "fails"):
        found.basis = TYPED if ticked else NOT_GIVEN
        found.originating = ticked
        found.why = "%s as marked: its rule cannot be decided here (%s %s)" % (
            found.origin_words, "no rule of %s was found for" % ANNEX[agreement] if verdict == "no rule" else
            VERDICTS_WORDS.get(verdict, verdict), dotted(fabric.code))
        if verdict != "no rule":
            found.way = _deciding_way(found.trace.rules[0])
            found.lines = list(found.way.lines) if found.way else []
        return found
    found.originating = verdict != "fails"
    found.way = _deciding_way(found.trace.rules[0])
    by_label = {m.label: y for m, y in zip(materials, found.outside)}
    for line in found.way.lines:
        for label, y in by_label.items():   # say where the yarn was spun and how its origin was found
            if line.startswith(label + ", $"):
                line = "%s, spun in %s, non-originating (%s):%s" % (
                    label, y.supplier.spun_in, "its fibers" if y.traced else "typed", line.split(":", 1)[1])
        found.lines.append(line)
    rule = found.rule
    outside = ("its non-originating yarns: %s" % "; ".join(
        "%s spun in %s" % (y.supplier.label, y.supplier.spun_in) for y in found.outside)) if found.outside else \
        "every yarn is originating"
    found.why = "%s: %s in %s; %s; it %s the rule of %s (%s)%s" % (
        found.origin_words, fabric.made_word, fabric.made_in, outside, VERDICTS_WORDS[verdict], rule.printed, ANNEX[agreement],
        ", if the conditions shown hold" if verdict == "unchecked" else "")
    if verdict == "unchecked":
        found.conditions = list(found.way.caveats)
    if found.typed_yarns:
        found.why += "; %s typed, not traced" % "; ".join(y.supplier.label for y in found.typed_yarns)
    return _marked(found)


def _marked(found):
    if found.ticked and not found.originating:
        found.why += "; marked originating, which its supplier's yarns do not bear out"
    return found
