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
    typed: object = None        # a yarn of a bought-in fabric: True or False as typed, None when not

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


def _origin_and_weight(fields):
    """(typed origin or None, weight in kg or None) taken off the end of a line's fields, in either order."""
    from .korus_textiles import ORIGINS
    from .tariff_shift import WEIGHT
    typed, weight = None, None
    while fields:
        last = fields[-1].lower()
        measured = WEIGHT.match(fields[-1])
        if last in ORIGINS and typed is None:
            typed = ORIGINS[last]
        elif measured and weight is None:
            weight = float(measured.group(1)) / (1000 if measured.group(2).lower() == "g" else 1)
        else:
            break
        fields.pop()
    return typed, weight


EXAMPLES = {0: "5205.12.10, Korea, cotton yarn, 0.19 kg.", 1: "- 5201.00.18, United States, raw cotton, 0.19 kg.",
            2: "-- 5201.00.18, United States, raw cotton, 0.25 kg."}
FABRIC_EXAMPLES = {0: "5208.21.40, Korea, woven cotton fabric, 0.25 kg.",
                   1: "- 5205.26.00, Korea, combed cotton yarn, 0.25 kg (and originating or non-originating last, or "
                      "its fibers under it on lines starting with --)."}


def read_suppliers(text, numbers=None, where="Supplier line"):
    """[Supplier or fabric_suppliers.Fabric] from supplier blocks. A block of a bought-in yarn is a line "code, where
    spun, name (optional), weight (optional)" followed by its fibers on lines "- code, where formed, name (optional),
    weight (optional)". A block of a bought-in fabric (fabric_suppliers) is a line "code, where woven or knit, name
    (optional), weight (optional)" followed by its yarns on lines starting with "-", each ending with originating or
    non-originating (typed) or followed by its fibers on lines starting with "--" (traced). numbers: the line number of
    each line of the text in the text the user typed (the goods of a set), and `where` how its lines are named there;
    SupplierError names the first bad line."""
    from .fabric_suppliers import Fabric
    from .korus_textiles import stage
    from .tariff_shift import ShiftError, dotted, read_code
    out = []
    for index, line in enumerate((text or "").splitlines()):
        number = numbers[index] if numbers else index + 1
        if not line.strip():
            continue
        body = line.strip()
        depth = len(body) - len(body.lstrip("-"))
        parts = [p.strip() for p in body[depth:].split(",")]
        head = out[-1] if out else None
        fabric = isinstance(head, Fabric)
        if depth > 2:
            raise SupplierError("%s %d: start a fiber of a fabric's yarn with --, a yarn of a fabric (or a fiber of a "
                                "yarn) with -." % (where, number))
        if len(parts) < 2 or not parts[1]:
            raise SupplierError("%s %d: write the code and the country, such as %s" % (
                where, number, (FABRIC_EXAMPLES if fabric and depth < 2 else EXAMPLES)[depth]))
        try:
            code = read_code(parts[0], "the code of %s %d" % (where.lower(), number))
        except ShiftError as exc:
            raise SupplierError(str(exc))
        if re.fullmatch(r"[\d.\s$]+", parts[1]):
            raise SupplierError("%s %d: the second field is the country %s, not a number (got %r)." % (
                where, number, "where the fiber was formed" if depth == 2 or (depth == 1 and not fabric) else
                "where the yarn was spun" if depth == 1 or stage(code) == "yarn" else "where the fabric was woven or knit",
                parts[1]))
        fields = parts[2:]
        if depth == 1 and fabric:       # a yarn of the fabric above it
            typed, weight = _origin_and_weight(fields)
            if stage(code) != "yarn":
                raise SupplierError("%s %d: %s is %s, not a yarn; the lines under a fabric are its yarns." % (
                    where, number, dotted(code), "a " + stage(code) if stage(code) else "not a textile stage"))
            yarn = Supplier(code, country(parts[1]), ", ".join(fields), weight, (), number, typed)
            head.yarns += (yarn,)
            continue
        weight = _weight(fields)
        name = ", ".join(fields)
        if depth == 2:                  # a fiber of the last yarn of the fabric above it
            if not fabric or not head.yarns:
                raise SupplierError("%s %d: a fiber of a fabric's yarn (a line starting with --) must follow that "
                                    "yarn, under its fabric." % (where, number))
            yarn = head.yarns[-1]
            yarn.fibers += (Fiber(code, country(parts[1]), name, weight, number),)
            continue
        if depth == 1:                  # a fiber of the yarn above it
            if head is None:
                raise SupplierError("%s %d: a fiber (a line starting with -) must follow the yarn it is of."
                                    % (where, number))
            head.fibers += (Fiber(code, country(parts[1]), name, weight, number),)
            continue
        if stage(code) == "fabric":
            out.append(Fabric(code, country(parts[1]), name, weight, (), number))
            continue
        if stage(code) != "yarn":
            raise SupplierError("%s %d: %s is %s, not a yarn or a fabric; a supplier block is for yarns (headings "
                                "50.04-50.06, 51.06-51.10, 52.04-52.07, 53.06-53.08, 54.01-54.06, 55.08-55.11) and "
                                "fabrics (50.07, 51.11-51.13, 52.08-52.12, 53.09-53.11, 54.07-54.08, 55.12-55.16, "
                                "58.01-58.02, 60.01-60.06)." % (
                                    where, number, dotted(code), "a " + stage(code) if stage(code) else
                                    "not a textile stage"))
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
    """The good's materials after its bought-in yarns and fabrics were traced."""
    tested: list                    # [Material] the good's rule tests: the non-originating ones
    originating: list               # [Material] counted as originating (by their supplier, or as marked)
    found: list                     # [YarnTrace], one per yarn material with a supplier or a mark, in the materials' order
    unmatched: list                 # [Supplier or Fabric] no material of the good matches
    agreement: str = ""
    fabrics: list = field(default_factory=list)     # [fabric_suppliers.FabricTrace], one per fabric with a supplier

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

    def fabric_of(self, material):
        return next((f for f in self.fabrics if f.material is material), None)


def apply(book, materials, suppliers, agreement):
    """BoughtIn of the good's materials (see the module docstring). A material whose code is a bought-in fabric's
    (fabric_suppliers) is traced through the fabric's rule from its yarns. Suppliers are traced under KORUS and CAFTA-DR
    only (PARTIES); book None (no store) leaves every material as marked."""
    from .fabric_suppliers import Fabric, trace as trace_fabric
    tested, originating, found, fabrics = [], [], [], []
    tracing = book is not None and agreement in PARTIES
    for m in materials:
        supplier = next((s for s in suppliers if s.matches(m.code)), None) if tracing else None
        if isinstance(supplier, Fabric):
            f = trace_fabric(book, supplier, agreement, m.value, m, m.ticked_originating)
            fabrics.append(f)
            (originating if f.originating else tested).append(m)
            continue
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
    return BoughtIn(tested, originating, found, unmatched, agreement, fabrics)


# -- The yarn and fabric rules used, for the dbt seed yarn_supplier_traces ---------------------------------------------

SEED_FIELDS = ["trace_case", "agreement", "stage", "code", "of_fabric", "made_in", "materials_outside", "rule",
               "rule_first", "rule_last", "way", "rule_text", "way_text", "forward", "found_by", "originating"]


def _seed_row(name, agreement, stage, f, made_in, outside, numbers, of_fabric=""):
    rule = f.rule
    return {"trace_case": name, "agreement": agreement, "stage": stage, "code": f.supplier.code,
            "of_fabric": of_fabric, "made_in": made_in, "materials_outside": outside,
            "rule": numbers[(agreement, rule.first, rule.last, rule.text)], "rule_first": rule.first,
            "rule_last": rule.last, "way": f.way.alternative.position, "rule_text": rule.text,
            "way_text": f.way.alternative.text, "forward": f.way.forward, "found_by": f.basis,
            "originating": int(f.originating)}


def _yarn_rows(name, agreement, found, numbers, of_fabric=""):
    return [_seed_row(name, agreement, "yarn", f, f.supplier.spun_in,
                      " ".join("%s:%s" % (x.code, x.formed_in) for x in f.outside), numbers, of_fabric)
            for f in found if f.trace is not None and f.rule is not None]


def bought_rows(name, agreement, bought, numbers):
    """The seed rows of one good's BoughtIn: each yarn traced through its rule, each fabric traced through its rule
    followed by the yarns of it traced through theirs."""
    out = _yarn_rows(name, agreement, bought.found, numbers)
    for f in bought.fabrics:
        if f.trace is not None and f.rule is not None:
            out.append(_seed_row(name, agreement, "fabric", f, f.supplier.made_in,
                                 " ".join("%s:%s" % (y.supplier.code, y.supplier.spun_in) for y in f.outside),
                                 numbers))
        out += _yarn_rows(name, agreement, f.yarns, numbers, f.supplier.code)
    return out


def seed_rows(book, cases, stored):
    """Rows of the dbt seed yarn_supplier_traces: one per yarn or fabric the worked cases trace through a rule, the
    bought-in materials of the good and those of each good of a set. cases: [(name, the origin page's arguments)];
    stored: the rows of the seed fta_origin_rules, to number each rule as stored (the SQLite store keeps no rule
    number). A yarn or fabric made outside the Parties, or a yarn of a fabric typed with its origin, uses no rule and
    has no row."""
    from .korus_textiles import assess_set, read_set
    from .tariff_shift import read_materials
    numbers = {(r["agreement"], r["first"], r["last"], r["rule_text"]): r["rule"] for r in stored}
    out = []
    for name, args in cases:
        agreement = args["agreement"]
        materials = read_materials(args.get("materials", ""))
        if materials:
            bought = apply(book, materials, read_suppliers(args.get("suppliers", "")), agreement)
            out += bought_rows(name, agreement, bought, numbers)
        if (args.get("set_goods") or "").strip():
            for good in assess_set(book, read_set(args["set_goods"]), None, agreement,
                                   args.get("assembled") == "1").goods:
                if good.bought is not None:
                    out += bought_rows(name, agreement, good.bought, numbers)
    return out
