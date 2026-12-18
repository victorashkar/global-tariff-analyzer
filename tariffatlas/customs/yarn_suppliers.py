"""Is a bought-in yarn itself originating? KORUS Annex 4-A and CAFTA-DR Annex 4.1 are yarn forward for most apparel: the
rule of a T-shirt of 61.09 excepts the yarns of 52.04 through 52.12, so a non-originating cotton yarn fails it. A yarn
bought from a spinner in Korea or Honduras is not originating because it was spun there: it is originating only if it
meets its own rule, and the rules of the yarn headings of chapters 50 to 55 are mostly fiber forward (KORUS Annex 4-A
and CAFTA-DR Annex 4.1 print "A change to heading 52.01 through 52.07 from any other chapter, except from ..."): raw
cotton of 52.01 is in the yarn's own chapter, so a yarn spun from non-originating cotton fails.

The user gives a supplier block for each bought-in yarn: its code, where it was spun, and under it each of its fibers
with where the fiber was formed (grown, or extruded for a man-made fiber), optionally with weights:

    5205.12.10, Korea, cotton yarn from a Korean spinner, 0.19 kg
    - 5201.00.18, India, raw cotton, 0.19 kg

`trace` decides the yarn's origin:

    spun outside the Parties    non-originating: it was not produced in the territory of a Party, so no rule can make
                                it originating
    spun in a Party             its fibers formed outside the Parties are its non-originating materials, and the rule of
                                the yarn's code (read from the stored fta_origin_rules by SQL, tariff_book.origin_rules)
                                is applied to them by tariff_shift.assess, with de minimis by weight (KORUS Article
                                4.2.7, 7% of the yarn's weight; CAFTA-DR Article 3.25.7, 10%) when the weights are given:
        meets                   originating (a fiber formed in a Party is taken as originating, as grown or extruded
        meets, if ...           there; its own rule is not traced in turn)
        does not meet           non-originating
        cannot be decided       the user's mark decides, as if no supplier were given

`apply` uses the finding in the good's rule. A material of the good whose code is a supplier's yarn (the same code, or
one the other starts with) is counted as the supplier says: originating, it leaves the materials the good's rule tests
and its value moves from VNM to VOM; non-originating, it is tested like any other, whatever the user marked. A material
with no supplier keeps the user's mark: a line ending "originating" is counted as originating on the user's word, and
the page says so; any other line is non-originating, as before.
"""
import re
from dataclasses import dataclass, field

from .regional_value import Costs

PARTIES = {
    "KORUS": ("Korea", "United States"),
    "CAFTA-DR": ("United States", "Costa Rica", "Dominican Republic", "El Salvador", "Guatemala", "Honduras",
                 "Nicaragua"),
}
COUNTRY_WORDS = {
    "korea": "Korea", "south korea": "Korea", "republic of korea": "Korea", "kr": "Korea",
    "us": "United States", "usa": "United States", "u.s.": "United States", "united states": "United States",
    "united states of america": "United States",
    "costa rica": "Costa Rica", "cr": "Costa Rica", "dominican republic": "Dominican Republic",
    "do": "Dominican Republic", "el salvador": "El Salvador", "sv": "El Salvador", "guatemala": "Guatemala",
    "gt": "Guatemala", "honduras": "Honduras", "hn": "Honduras", "nicaragua": "Nicaragua", "ni": "Nicaragua",
}
ANNEX = {"KORUS": "Annex 4-A", "CAFTA-DR": "Annex 4.1"}
TRACED, TYPED, NOT_GIVEN = "traced", "typed", "not given"


class SupplierError(ValueError):
    """The supplier block cannot be read; the message is for the user."""


def country(text):
    """The country's name as the agreements print it for a Party (Korea, United States, Honduras, ...); any other
    country as typed."""
    words = " ".join(text.split())
    return COUNTRY_WORDS.get(words.lower(), words)


@dataclass(frozen=True)
class Fiber:
    code: str
    formed_in: str
    name: str = ""
    weight: float = None        # kg in the yarn given above it, for de minimis by weight
    line: int = 0

    @property
    def label(self):
        from .tariff_shift import dotted
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)


@dataclass
class Supplier:
    code: str
    spun_in: str
    name: str = ""
    weight: float = None        # kg of the yarn, for de minimis by weight
    fibers: tuple = ()
    line: int = 0

    @property
    def label(self):
        from .tariff_shift import dotted
        return "%s (%s)" % (self.name, dotted(self.code)) if self.name else dotted(self.code)

    def matches(self, code):
        """Is a material of this code this yarn? The same code, or one the other starts with (5205.12 and 5205.12.10)."""
        return code.startswith(self.code) or self.code.startswith(code)


@dataclass
class YarnTrace:
    """What the page found for one bought-in yarn, from its supplier block (or, with none, the user's mark)."""
    material: object                # tariff_shift.Material of the good, or None for a supplier no material matches
    supplier: object = None         # Supplier, or None when none was given for the material
    ticked: bool = False            # the material's line ends "originating"
    originating: bool = False       # what the good's rule counts
    basis: str = NOT_GIVEN          # traced (its supplier decided), typed (the user's mark) or not given
    spun_in_party: bool = False
    outside: list = field(default_factory=list)     # [Fiber] formed outside the Parties: the yarn's non-originating
    trace: object = None            # tariff_shift.Assessment of the yarn's own rule
    way: object = None              # its AlternativeResult the verdict rests on
    lines: list = field(default_factory=list)       # the way's findings, in words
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
        """The yarn's own rule (tariff_book.OriginRule), when one was found."""
        return self.trace.rules[0].rule if self.trace is not None and self.trace.rules else None


def _weight(fields):
    from .tariff_shift import WEIGHT
    if fields:
        measured = WEIGHT.match(fields[-1])
        if measured:
            fields.pop()
            return float(measured.group(1)) / (1000 if measured.group(2).lower() == "g" else 1)
    return None


def read_suppliers(text):
    """[Supplier] from lines "code, where spun, name (optional), weight (optional)", each followed by its fibers on
    lines "- code, where formed, name (optional), weight (optional)". SupplierError names the first bad line."""
    from .korus_textiles import stage
    from .tariff_shift import ShiftError, dotted, read_code
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        fiber = line.strip().startswith("-")
        parts = [p.strip() for p in (line.strip()[1:] if fiber else line).split(",")]
        if len(parts) < 2 or not parts[1]:
            raise SupplierError("Supplier line %d: write the code and the country, such as %s" % (
                number, "- 5201.00.18, United States, raw cotton, 0.19 kg." if fiber else
                "5205.12.10, Korea, cotton yarn, 0.19 kg."))
        try:
            code = read_code(parts[0], "the code of supplier line %d" % number)
        except ShiftError as exc:
            raise SupplierError(str(exc))
        if re.fullmatch(r"[\d.\s$]+", parts[1]):
            raise SupplierError("Supplier line %d: the second field is the country %s, not a number (got %r)." % (
                number, "where the fiber was formed" if fiber else "where the yarn was spun", parts[1]))
        fields = parts[2:]
        weight = _weight(fields)
        name = ", ".join(fields)
        if fiber:
            if not out:
                raise SupplierError("Supplier line %d: a fiber (a line starting with -) must follow the yarn it is of."
                                    % number)
            out[-1].fibers += (Fiber(code, country(parts[1]), name, weight, number),)
            continue
        if stage(code) != "yarn":
            raise SupplierError("Supplier line %d: %s is %s, not a yarn; the supplier block is for yarns (headings "
                                "50.04-50.06, 51.06-51.10, 52.04-52.07, 53.06-53.08, 54.01-54.06, 55.08-55.11)." % (
                                    number, dotted(code), "a " + stage(code) if stage(code) else "not a textile stage"))
        out.append(Supplier(code, country(parts[1]), name, weight, (), number))
    return out


def _deciding_way(rule_result):
    verdict = rule_result.verdict
    return next((r for r in rule_result.results if r.status == verdict),
                next((r for r in rule_result.results if r.status != "unread"), None))


def trace(book, supplier, agreement, value=1.0, material=None, ticked=False):
    """YarnTrace of one bought-in yarn from its supplier block (see the module docstring). value: the yarn's value, in
    US dollars, as the good's materials give it (de minimis of a yarn is by weight, so it only has to be positive)."""
    from .korus_textiles import VERDICTS_WORDS
    from .tariff_shift import Material, assess, dotted
    parties = PARTIES[agreement]
    found = YarnTrace(material, supplier, ticked, basis=TRACED, spun_in_party=supplier.spun_in in parties)
    found.outside = [f for f in supplier.fibers if f.formed_in not in parties]
    if not found.spun_in_party:
        found.originating = False
        found.why = ("non-originating: spun in %s, outside the territory of the Parties (%s), so no rule can make it "
                     "originating" % (supplier.spun_in, ", ".join(parties)))
        return _ticked_words(found)
    if not supplier.fibers:
        raise SupplierError("Supplier line %d: list the fibers of %s under it, each with where it was formed, so that "
                            "its own rule can be applied." % (supplier.line, supplier.label))
    # The fibers' prices are not asked: a fiber outside the Parties gets a share of the yarn's value (by weight when
    # every fiber is weighed), only so that a fiber that fails the rule counts as failing. De minimis of a yarn is by
    # weight, so the shares decide nothing else.
    value = value if value and value > 0 else 1.0
    weights = [f.weight for f in supplier.fibers]
    whole = sum(weights) if all(w for w in weights) else 0
    materials = [Material(f.code, value * (f.weight / whole if whole else 1 / len(supplier.fibers)), f.name,
                          weight=f.weight) for f in found.outside]
    by_id = {id(m): f for m, f in zip(materials, found.outside)}
    costs = Costs(value, sum(m.value for m in materials))
    found.trace = assess(book, supplier.code, materials, costs, 0.0, (), supplier.weight, agreement=agreement)
    verdict = found.trace.verdict
    if verdict not in ("meets", "unchecked", "fails"):
        found.basis = TYPED if ticked else NOT_GIVEN
        found.originating = ticked
        found.why = "%s as marked: its rule cannot be decided here (%s %s)" % (
            found.origin_words, "no rule of %s was found for" % ANNEX[agreement] if verdict == "no rule" else
            VERDICTS_WORDS.get(verdict, verdict), dotted(supplier.code))
        if verdict != "no rule":
            found.way = _deciding_way(found.trace.rules[0])
            found.lines = list(found.way.lines) if found.way else []
        return found
    found.originating = verdict != "fails"
    found.way = _deciding_way(found.trace.rules[0])
    found.lines = []
    for line in found.way.lines:
        for m in materials:         # say where the fiber was formed in place of its notional value
            if line.startswith(m.label + ", $"):
                line = "%s, formed in %s:%s" % (m.label, by_id[id(m)].formed_in, line.split(":", 1)[1])
        found.lines.append(line)
    rule = found.rule
    outside = ("its fibers formed outside the Parties: %s" % "; ".join(
        "%s from %s" % (f.label, f.formed_in) for f in found.outside)) if found.outside else \
        "every fiber was formed in the Parties"
    found.why = "%s: spun in %s; %s; it %s the rule of %s (%s)%s" % (
        found.origin_words, supplier.spun_in, outside, VERDICTS_WORDS[verdict], rule.printed, ANNEX[agreement],
        ", if the conditions shown hold" if verdict == "unchecked" else "")
    if verdict == "unchecked":
        found.conditions = list(found.way.caveats)
    return _ticked_words(found)


def _ticked_words(found):
    if found.ticked and not found.originating:
        found.why += "; marked originating, which its supplier's fibers do not bear out"
    return found


@dataclass
class BoughtIn:
    """The good's materials after its bought-in yarns were traced."""
    tested: list                    # [Material] the good's rule tests: the non-originating ones
    originating: list               # [Material] counted as originating (by their supplier, or as marked)
    found: list                     # [YarnTrace], one per material with a supplier or a mark, in the materials' order
    unmatched: list                 # [Supplier] no material of the good matches
    agreement: str = ""

    @property
    def moved(self):
        return sum(m.value for m in self.originating)

    @property
    def typed(self):
        return [f for f in self.found if f.basis == TYPED]

    @property
    def traced(self):
        return [f for f in self.found if f.traced]

    def of(self, material):
        return next((f for f in self.found if f.material is material), None)


def apply(book, materials, suppliers, agreement):
    """BoughtIn of the good's materials (see the module docstring). Suppliers are traced under KORUS and CAFTA-DR only
    (PARTIES); book None (no store) leaves every material as marked."""
    tested, originating, found = [], [], []
    tracing = book is not None and agreement in PARTIES
    for m in materials:
        supplier = next((s for s in suppliers if s.matches(m.code)), None) if tracing else None
        if supplier is not None:
            f = trace(book, supplier, agreement, m.value, m, m.ticked_originating)
        elif m.ticked_originating:
            f = YarnTrace(m, None, True, True, TYPED, why="originating as marked: no supplier was given, so nothing "
                                                         "here checks it")
        else:
            tested.append(m)
            continue
        found.append(f)
        (originating if f.originating else tested).append(m)
    unmatched = [s for s in suppliers if not any(s.matches(m.code) for m in materials)] if tracing else list(suppliers)
    return BoughtIn(tested, originating, found, unmatched, agreement)


# -- The yarn rules used, for the dbt seed yarn_supplier_traces --------------------------------------------------------

SEED_FIELDS = ["trace_case", "agreement", "yarn_code", "spun_in", "fibers_outside", "rule", "rule_first", "rule_last",
               "way", "rule_text", "way_text", "forward", "found_by", "originating"]


def seed_rows(book, cases, stored):
    """Rows of the dbt seed yarn_supplier_traces: one per yarn the worked cases trace through a rule. cases: [(name,
    the origin page's arguments)]; stored: the rows of the seed fta_origin_rules, to number each rule as stored (the
    SQLite store keeps no rule number). A yarn spun outside the Parties uses no rule and has no row."""
    from .tariff_shift import read_materials
    numbers = {(r["agreement"], r["first"], r["last"], r["rule_text"]): r["rule"] for r in stored}
    out = []
    for name, args in cases:
        agreement = args["agreement"]
        materials = read_materials(args.get("materials", ""))
        for f in apply(book, materials, read_suppliers(args.get("suppliers", "")), agreement).found:
            if f.trace is None or f.rule is None:
                continue
            rule = f.rule
            out.append({"trace_case": name, "agreement": agreement, "yarn_code": f.supplier.code,
                        "spun_in": f.supplier.spun_in,
                        "fibers_outside": " ".join("%s:%s" % (x.code, x.formed_in) for x in f.outside),
                        "rule": numbers[(agreement, rule.first, rule.last, rule.text)], "rule_first": rule.first,
                        "rule_last": rule.last, "way": f.way.alternative.position, "rule_text": rule.text,
                        "way_text": f.way.alternative.text, "forward": f.way.forward, "found_by": f.basis,
                        "originating": int(f.originating)})
    return out
