"""The four tests the Appendix to USMCA Annex 4-B sets a passenger vehicle or a light truck.

Section B of Annex 4-B leaves headings 87.01 to 87.08 to the Appendix that follows it. For a passenger vehicle
(8703.21 to 8703.90) or a light truck (8704.21, 8704.31) the Appendix asks four things, all of them, on top of the
change of heading of its Article 2:

    (a) regional value content    (NC - VNM) / NC of the vehicle at least 75%                       Article 3.1(d)
    (b) core parts                every part of Table A.1 the vehicle uses is originating: its own
                                  (NC - VNM) / NC at least 75%, or, at the producer's option, all
                                  of them averaged as one "super-core" at least 75%                 Articles 3.2, 3.7, 3.9
    (c) steel and aluminum        at least 70% of the producer's purchases of steel, and of
                                  aluminum, by value in North America are originating              Article 6.1
    (d) labor value content       high-wage material and manufacturing expenditure (purchases from
                                  plants paying at least US$16 an hour, as points of the vehicle's
                                  net cost; at least 25 points, 30 for a light truck), plus
                                  high-wage technology expenditure (R&D and IT wages as points of
                                  production wages, at most 10) plus an assembly credit (at most 5,
                                  for an engine, transmission or advanced battery plant paying at
                                  least US$16 an hour): at least 40%, 45% for a light truck         Articles 7.1(d), 7.2, 7.3

Every threshold is read from the SQLite book (the dbt seed warehouse/seeds/automotive_thresholds.csv, each row
quoting the stored Appendix), and a core part is found in Table A.1 by its first six digits there too. The figures
are the producer's own: this module adds and divides them, it does not trace a supplier's certificate. A propulsion
battery of 8507.60 is left out of the 75% (Article 3.3 excepts it; its own rule decides), and a test whose figures
were not given is reported as not tested, so the vehicle is then not shown to meet the Appendix.
"""
from dataclasses import dataclass, field

from .tariff_shift import ShiftError, dotted, figure, read_code

VEHICLES = ("passenger vehicle", "light truck")
# The subheadings each kind of vehicle is defined by (Appendix, Article 1), as digits ranges.
VEHICLE_CODES = {"passenger vehicle": (("870321", "870390"),), "light truck": (("870421", "870421"), ("870431", "870431"))}
BATTERY = "850760"            # Article 3.3: a propulsion battery of 8507.60 is not held to the 75%
MAX_AMOUNT = 1e13
NAMES = {"rvc": "Regional value content", "core": "Core parts", "steel": "Steel and aluminum",
         "lvc": "Labor value content"}


@dataclass(frozen=True)
class CorePartLine:
    code: str                   # digits
    net_cost: float
    non_originating: float
    name: str
    core: object                # tariff_book.CorePart

    @property
    def label(self):
        return self.name or dotted(self.code)

    @property
    def battery(self):
        return self.code[:6] == BATTERY

    @property
    def content(self):
        """Regional value content by net cost, percent."""
        return 100 * (self.net_cost - self.non_originating) / self.net_cost


@dataclass(frozen=True)
class Purchase:
    value: float                # annual purchase value (APV), or labour costs of the assembly plant if elected
    wage: float                 # the plant's production wage, US dollars an hour
    name: str


@dataclass
class Test:
    key: str
    passes: object              # True, False, or None when the figures were not given
    lines: list = field(default_factory=list)        # the figures, worked
    rules: list = field(default_factory=list)        # [Threshold] it applies

    @property
    def name(self):
        return NAMES[self.key]

    @property
    def status(self):
        return {True: "met", False: "not met", None: "not tested"}[self.passes]


@dataclass
class Vehicle:
    """The four tests of one vehicle and the figures behind them."""
    vehicle: str
    requirements: dict          # measure -> Threshold
    tests: list
    parts: list
    purchases: list
    rvc: float = None           # percent
    super_core: tuple = None    # (net cost, VNM, percent) of the parts averaged, battery left out
    each_part_passes: bool = None
    steel_share: float = None
    aluminum_share: float = None
    material_points: float = None
    technology_points: float = None
    technology_raw: float = None
    assembly_points: float = None
    lvc: float = None
    lvc_base: float = None
    high_wage_total: float = None
    notes: list = field(default_factory=list)
    inputs: dict = field(default_factory=dict)      # the figures typed, by the Automotive sheet's input names

    @property
    def verdict(self):
        if any(t.passes is False for t in self.tests):
            return "fails"
        if all(t.passes for t in self.tests):
            return "meets"
        return "incomplete"

    def test(self, key):
        return next(t for t in self.tests if t.key == key)

    def threshold(self, measure):
        return self.requirements[measure].value

    @property
    def core_content(self):
        """The core-part content that decides test (b): the lowest part's when every part passes alone, else the
        super-core's; None when no part is tested."""
        tested = [p for p in self.parts if not p.battery]
        if not tested:
            return None
        if self.each_part_passes:
            return min(p.content for p in tested)
        return self.super_core[2]

    @property
    def core_method(self):
        if self.core_content is None:
            return "no core part listed"
        return "each part alone (Article 3.2)" if self.each_part_passes else "averaged as one super-core (Article 3.9)"


def wanted(args):
    """True when the page asked for the Appendix: a kind of vehicle was chosen."""
    return (args.get("auto_vehicle") or "").strip() in VEHICLES


def _amount(args, name, label):
    text = (args.get(name) or "").replace(",", "").replace("$", "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ShiftError("Enter the %s as a number of US dollars (got %r)." % (label, args.get(name)))
    if not 0 <= value < MAX_AMOUNT:
        raise ShiftError("Enter the %s as zero or more US dollars." % label)
    return value


def _numbers(field_text, what, number):
    try:
        return float(field_text.replace("$", "").replace(" ", ""))
    except ValueError:
        raise ShiftError("%s line %d: %r is not a number." % (what, number, field_text))


def read_parts(text, book):
    """[CorePartLine] from lines "code, net cost, VNM" or "code, net cost, VNM, name". A code not in Table A.1 is
    refused, since only core parts are tested here."""
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",", 3)]
        if len(parts) < 3:
            raise ShiftError("Core part line %d: write the code, the part's net cost and its non-originating materials, "
                             "such as 8407.34, 4000, 800, engine." % number)
        code = read_code(parts[0], "the code of core part line %d" % number)
        net_cost = _numbers(parts[1], "Core part", number)
        vnm = _numbers(parts[2], "Core part", number)
        if not 0 < net_cost < MAX_AMOUNT or not 0 <= vnm <= net_cost:
            raise ShiftError("Core part line %d: the net cost must be more than zero and the non-originating materials "
                             "between zero and the net cost." % number)
        core = book.core_part(code)
        if core is None:
            raise ShiftError("Core part line %d: %s is not a core part of Table A.1 of the Appendix (its 17 rows are "
                             "listed below the form); list only those." % (number, dotted(code)))
        out.append(CorePartLine(code, net_cost, vnm, parts[3] if len(parts) > 3 else "", core))
    return out


def read_purchases(text):
    """[Purchase] from lines "APV, wage an hour" or "APV, wage an hour, name"."""
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",", 2)]
        if len(parts) < 2:
            raise ShiftError("Purchase line %d: write the annual purchase value and the plant's production wage an "
                             "hour, such as 5600, 24.50, engine plant." % number)
        value = _numbers(parts[0], "Purchase", number)
        wage = _numbers(parts[1], "Purchase", number)
        if not 0 <= value < MAX_AMOUNT or not 0 <= wage < 1000:
            raise ShiftError("Purchase line %d: the value and the wage must be zero or more." % number)
        out.append(Purchase(value, wage, parts[2] if len(parts) > 2 else ""))
    return out


def _at_least(value, threshold):
    return round(value, 6) >= round(threshold, 6)


def _pct(value):
    return "%s%%" % figure(round(value, 2))


def assess(args, costs, book, good=""):
    """The Vehicle of the page's automotive inputs; costs: the page's regional_value.Costs (its net cost and VNM are
    the vehicle's); good: the HTS code typed, if any. ShiftError carries a message for the page."""
    vehicle = args["auto_vehicle"].strip()
    req = book.automotive_requirements(vehicle)
    if not req:
        raise ShiftError("The Appendix to Annex 4-B is not stored, so the automotive tests cannot be run.")
    parts = read_parts(args.get("auto_parts", ""), book)
    purchases = read_purchases(args.get("auto_purchases", ""))
    steel_total = _amount(args, "auto_steel_total", "steel purchases")
    steel_originating = _amount(args, "auto_steel_originating", "originating steel purchases")
    aluminum_total = _amount(args, "auto_aluminum_total", "aluminum purchases")
    aluminum_originating = _amount(args, "auto_aluminum_originating", "originating aluminum purchases")
    for total, originating, metal in ((steel_total, steel_originating, "steel"),
                                      (aluminum_total, aluminum_originating, "aluminum")):
        if originating is not None and total is not None and originating > total:
            raise ShiftError("The originating %s purchases are more than all %s purchases." % (metal, metal))
    lvc_base = _amount(args, "auto_lvc_base", "base of the labor value content")
    technology = _amount(args, "auto_technology_wages", "R&D and IT wages")
    production = _amount(args, "auto_production_wages", "production wages")
    assembly = (args.get("auto_assembly") or "") in ("1", "on", "yes")
    result = Vehicle(vehicle, req, [], parts, purchases)
    result.inputs = {"steel_total": steel_total, "steel_originating": steel_originating,
                     "aluminum_total": aluminum_total, "aluminum_originating": aluminum_originating,
                     "lvc_base": lvc_base, "technology_wages": technology, "production_wages": production,
                     "assembly": 1 if assembly else 0}
    if good and not any(low <= good[:6] <= high for low, high in VEHICLE_CODES[vehicle]):
        result.notes.append("%s is not a subheading the Appendix defines a %s by (%s), so check the kind of vehicle "
                            "chosen." % (dotted(good), vehicle, "8703.21 to 8703.90" if vehicle == "passenger vehicle"
                                         else "8704.21 or 8704.31"))

    # (a) Regional value content of the vehicle, by net cost.
    rvc = Test("rvc", None, rules=[req["vehicle_rvc_net_cost"]])
    nc, vnm = costs.net_cost, costs.non_originating
    if nc is None:
        rvc.lines.append("Not tested: give the producer's total cost and excluded costs above, for the net cost.")
    elif vnm > nc:
        rvc.lines.append("Not tested: the non-originating materials (%s) are more than the net cost (%s)."
                         % (figure(vnm), figure(nc)))
    else:
        result.rvc = 100 * (nc - vnm) / nc
        rvc.passes = _at_least(result.rvc, req["vehicle_rvc_net_cost"].value)
        rvc.lines.append("(NC - VNM) / NC = (%s - %s) / %s = %s, against at least %s%%."
                         % (figure(nc), figure(vnm), figure(nc), _pct(result.rvc), figure(req["vehicle_rvc_net_cost"].value)))

    # (b) Core parts: each at least 75% by net cost, or all of them averaged as one super-core.
    core = Test("core", None, rules=[req["core_part_rvc_net_cost"]])
    level = req["core_part_rvc_net_cost"].value
    tested = [p for p in parts if not p.battery]
    for p in parts:
        if p.battery:
            core.lines.append("%s (%s): a battery of 8507.60 used to propel an electric vehicle is excepted from the "
                              "%s%% (Article 3.3); its own rule of Annex 4-B decides, which is not tested here."
                              % (p.label, dotted(p.code), figure(level)))
        else:
            core.lines.append("%s (%s%s, Table A.1 row %d): (%s - %s) / %s = %s, %s." % (
                p.label, "Ex " if p.core.ex else "", p.core.printed, p.core.position, figure(p.net_cost),
                figure(p.non_originating), figure(p.net_cost), _pct(p.content),
                "originating" if _at_least(p.content, level) else "below %s%% alone" % figure(level)))
    if tested:
        result.each_part_passes = all(_at_least(p.content, level) for p in tested)
        total_nc = sum(p.net_cost for p in tested)
        total_vnm = sum(p.non_originating for p in tested)
        result.super_core = (total_nc, total_vnm, 100 * (total_nc - total_vnm) / total_nc)
        super_passes = _at_least(result.super_core[2], level)
        core.lines.append("Super-core (Article 3.9, the parts as one): (%s - %s) / %s = %s." % (
            figure(total_nc), figure(total_vnm), figure(total_nc), _pct(result.super_core[2])))
        core.passes = result.each_part_passes or super_passes
        if result.each_part_passes:
            core.lines.append("Every core part is originating by its own content.")
        elif super_passes:
            core.lines.append("Not every part reaches %s%% alone, but the super-core does, so all of them count as "
                              "originating (Article 3.9)." % figure(level))
        else:
            core.lines.append("A part is below %s%% and so is the super-core: the core parts are not originating."
                              % figure(level))
    else:
        core.lines.append("Not tested: list the core parts of Table A.1 the vehicle uses, each with its net cost and "
                          "non-originating materials.")

    # (c) Steel and aluminum purchases.
    metals = Test("steel", None, rules=[req["steel_originating"], req["aluminum_originating"]])
    shares = []
    for total, originating, metal, measure in ((steel_total, steel_originating, "steel", "steel_originating"),
                                               (aluminum_total, aluminum_originating, "aluminum", "aluminum_originating")):
        if not total or originating is None:
            metals.lines.append("Not tested: give the producer's %s purchases in North America and the originating "
                                "part of them." % metal)
            shares.append(None)
            continue
        share = 100 * originating / total
        shares.append(share)
        metals.lines.append("%s: %s originating of %s purchased = %s, against at least %s%%." % (
            metal.capitalize(), figure(originating), figure(total), _pct(share), figure(req[measure].value)))
    result.steel_share, result.aluminum_share = shares
    if None not in shares:
        metals.passes = (_at_least(shares[0], req["steel_originating"].value)
                         and _at_least(shares[1], req["aluminum_originating"].value))

    # (d) Labor value content.
    lvc = Test("lvc", None, rules=[req["lvc"], req["lvc_material_manufacturing"], req["lvc_technology"],
                                   req["lvc_assembly"], req["high_wage_rate"]])
    wage = req["high_wage_rate"].value
    base = lvc_base or nc
    if not purchases and technology is None and not assembly:
        lvc.lines.append("Not tested: give the high-wage purchases, the R&D and IT wages and the assembly credit.")
    elif not base:
        lvc.lines.append("Not tested: the material and manufacturing points are a share of the vehicle's net cost "
                         "(or of the plant's total assembly purchases); give one of them.")
    else:
        counted = [p for p in purchases if p.wage >= wage]
        result.lvc_base = base
        result.high_wage_total = sum(p.value for p in counted)
        result.material_points = 100 * result.high_wage_total / base
        result.technology_raw = 100 * technology / production if technology and production else 0.0
        result.technology_points = min(result.technology_raw, req["lvc_technology"].value)
        result.assembly_points = req["lvc_assembly"].value if assembly else 0.0
        result.lvc = result.material_points + result.technology_points + result.assembly_points
        for p in purchases:
            lvc.lines.append("%s: %s at US$%s an hour, %s." % (
                p.name or "purchase", figure(p.value), figure(p.wage),
                "counted" if p.wage >= wage else "not counted, below US$%s" % figure(wage)))
        lvc.lines.append("Material and manufacturing: %s / %s = %s points (at least %s)." % (
            figure(result.high_wage_total), figure(base), figure(round(result.material_points, 2)),
            figure(req["lvc_material_manufacturing"].value)))
        lvc.lines.append("Technology: %s / %s = %s points, counted %s (at most %s)." % (
            figure(technology or 0), figure(production or 0), figure(round(result.technology_raw, 2)),
            figure(round(result.technology_points, 2)), figure(req["lvc_technology"].value)))
        lvc.lines.append("Assembly credit: %s points (%s)." % (
            figure(result.assembly_points), "an engine, transmission or advanced battery plant paying at least US$%s an "
            "hour" % figure(wage) if assembly else "none claimed"))
        lvc.lines.append("Labor value content: %s + %s + %s = %s, against at least %s%%." % (
            figure(round(result.material_points, 2)), figure(round(result.technology_points, 2)),
            figure(result.assembly_points), _pct(result.lvc), figure(req["lvc"].value)))
        lvc.passes = (_at_least(result.lvc, req["lvc"].value)
                      and _at_least(result.material_points, req["lvc_material_manufacturing"].value))
        if not lvc.passes and _at_least(result.lvc, req["lvc"].value):
            lvc.lines.append("The total is enough, but the material and manufacturing points are fewer than %s."
                             % figure(req["lvc_material_manufacturing"].value))
    result.tests = [rvc, core, metals, lvc]
    return result


def rows(result):
    """[(test, the vehicle's figure, the figure asked, result)] for a table: one row per test, steel and aluminum
    each on its own row."""
    req = result.requirements

    def pct(value):
        return "" if value is None else _pct(value)

    def metal(share, measure):
        if share is None:
            return "not tested"
        return "met" if _at_least(share, req[measure].value) else "not met"
    out = [("Regional value content (net cost)", pct(result.rvc), "at least %s%%" % figure(req["vehicle_rvc_net_cost"].value),
            result.test("rvc").status),
           ("Core parts, %s" % result.core_method, pct(result.core_content),
            "at least %s%%" % figure(req["core_part_rvc_net_cost"].value), result.test("core").status),
           ("Steel purchases originating", pct(result.steel_share),
            "at least %s%%" % figure(req["steel_originating"].value), metal(result.steel_share, "steel_originating")),
           ("Aluminum purchases originating", pct(result.aluminum_share),
            "at least %s%%" % figure(req["aluminum_originating"].value),
            metal(result.aluminum_share, "aluminum_originating")),
           ("Labor value content", pct(result.lvc), "at least %s%%, of which %s points or more of material and "
            "manufacturing" % (figure(req["lvc"].value), figure(req["lvc_material_manufacturing"].value)),
            result.test("lvc").status)]
    return out

