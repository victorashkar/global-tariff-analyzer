"""Federal fees on an entry, which are owed even when the duty is zero.

A formal entry pays the merchandise processing fee as a share of value, between a floor and
a cap. Goods worth $2,500 or less may go on an informal entry instead (19 CFR 143.21), which
pays one flat amount that depends on how the entry is prepared. A formal entry that is not filed
electronically adds a surcharge to the processing fee.

Other agencies charge too. APHIS (the Department of Agriculture's plant and animal health
service) charges an agricultural quarantine inspection (AQI) fee on each arrival of a commercial
vessel, truck, railroad car or aircraft, whatever it carries; CBP collects it at the border. CBP
charges its own user fee on the arrival of a commercial vessel, truck or railroad car (19 CFR 24.22),
up to a yearly limit. Both belong to the arrival, not to an entry: the carrier owes them, often passes
them on in the freight invoice, and several entries on one arrival share one fee. APHIS and CBP also
charge each international air or cruise passenger, through the ticket; no cargo entry bears that.
FDA charges nothing for the prior notice that food must have, but the entry cannot be released
without it.
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

MPF_RATE = 0.003464
HMF_RATE = 0.00125
MPF_RULE = "https://www.ecfr.gov/current/title-19/section-24.23"
HMF_RULE = "https://www.ecfr.gov/current/title-19/section-24.24"
INFORMAL_LIMIT = 2500.0
TRANSPORT = {"ocean": "vessel at a US port", "air": "aircraft", "land": "truck or rail"}
ENTRY_TYPES = {"formal": "formal entry, any value",
               "informal automated": "informal, filed electronically by the importer or broker",
               "informal manual": "informal, on paper, prepared by the importer or broker",
               "informal by CBP": "informal, prepared by CBP officers"}
FILING = {"electronic": "electronic, through ABI/ACE",
          "manual": "manual: on paper, by a filer not operational on ABI"}
SURCHARGE_RULE = "https://www.ecfr.gov/current/title-19/section-24.23"
CONVEYANCES = {"carrier": "not charged on this entry (the carrier pays the arrival fees)",
               "vessel": "commercial vessel of 100 net tons or more",
               "lakes vessel": "commercial vessel sailing only between the US and Canada within the Great Lakes "
                               "or Cascadia, with no cargo from a third country, plants, animals or wood packaging",
               "aircraft": "commercial aircraft",
               "truck": "commercial truck",
               "rail": "commercial railroad car, loaded or partly loaded"}
CONVEYANCE_TRANSPORT = {"vessel": "ocean", "lakes vessel": "ocean", "aircraft": "air", "truck": "land", "rail": "land"}
CARRIER_FEES = {"aphis": "APHIS inspection fee only", "cbp": "CBP user fee only", "both": "APHIS and CBP fees"}
AQI_RULE = "https://www.ecfr.gov/current/title-7/section-354.3"
CBP_RULE = "https://www.ecfr.gov/current/title-19/section-24.22"
PRIOR_NOTICE_RULE = "https://www.ecfr.gov/current/title-21/section-1.279"
# 21 CFR 1.279(a): prior notice must be confirmed by FDA no less than this long before arrival
PRIOR_NOTICE_HOURS = {"vessel": 8, "ocean": 8, "air": 4, "rail": 4, "truck": 2}


def cents(amount):
    """An amount in whole cents, half a cent rounded up, as a spreadsheet's ROUND(x, 2) does.

    Python's round(x, 2) works on the binary float, so 0.125% of $26,564 (33.205) gives 33.20 while
    Excel gives 33.21. The amount is first cut to 9 decimals, so that float noise such as
    3161.6249999999995 counts as the half cent it stands for."""
    exact = Decimal(repr(float(amount))).quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP)
    return float(exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class FeeError(ValueError):
    """An arrival fee asked for in a way the rule does not provide."""


@dataclass(frozen=True)
class FeeSchedule:
    """Floor and cap of the merchandise processing fee, and the flat fee of each kind of informal
    entry. CBP changes all of them each 1 October."""
    year: str
    floor: float
    cap: float
    source: str
    informal: dict = field(default_factory=dict)
    manual_surcharge: float = 0.0


# CBP Dec. 26-14, FR Doc. 2026-15530 (published 31 July 2026), table 2: the limits of 19 CFR 24.23(b)(1)(i)(B), the surcharge of
# (b)(1)(ii) and the informal fees of (b)(2), as adjusted for fiscal 2027.
FISCAL_2027 = FeeSchedule("fiscal 2027 (from 1 October 2026)", 34.58, 670.86,
                          "https://public-inspection.federalregister.gov/2026-15530.pdf",
                          {"informal automated": 2.77, "informal manual": 8.30, "informal by CBP": 12.45},
                          manual_surcharge=4.15)


@dataclass(frozen=True)
class ArrivalFee:
    """APHIS's AQI user fee on one kind of conveyance for one fiscal year (7 CFR 354.3).

    prepaid is the calendar-year fee that covers every arrival of one truck (bought as a transponder)
    or one railroad car; None where the rule offers no prepayment."""
    conveyance: str
    per_arrival: float
    prepaid: float
    year: str
    cited: str
    payer: str = ""


YEAR_2027 = "fiscal 2027 (from 1 October 2026)"
AQI_SOURCE = "7 CFR 354.3, as amended at 90 FR 39308 (15 August 2025)"
AQI_FISCAL_2027 = {
    "vessel": ArrivalFee("vessel", 3059.61, None, YEAR_2027, "7 CFR 354.3(b)(1), table 1, row of 1 October 2026",
                         "the vessel's master, owner, operator or agent"),
    "lakes vessel": ArrivalFee("lakes vessel", 862.54, None, YEAR_2027,
                               "7 CFR 354.3(b)(3), table 2, row of 1 October 2026",
                               "the vessel's master, owner, operator or agent"),
    "aircraft": ArrivalFee("aircraft", 320.61, None, YEAR_2027, "7 CFR 354.3(e)(1), table 5, row of 1 October 2026",
                           "the airline or its agent"),
    "truck": ArrivalFee("truck", 14.50, 870.60, YEAR_2027, "7 CFR 354.3(c)(1), table 3, row of 1 October 2026",
                        "the truck's driver or person in charge, or its owner by transponder"),
    "rail": ArrivalFee("rail", 7.97, 382.56, YEAR_2027, "7 CFR 354.3(d)(1), table 4, row of 1 October 2026",
                       "the railroad that brings the car into the US")}


@dataclass(frozen=True)
class CarrierFee:
    """CBP's user fee on the arrival of one kind of commercial conveyance (19 CFR 24.22), as adjusted for one
    fiscal year.

    limit is the most charged for one vessel, truck or railroad car in a calendar year. A vessel's limit applies to
    every vessel by itself (24.22(b)(1)(ii)); a truck's or a railroad car's only once the year is prepaid (24.22(c)(2)
    and (d)(2)), so prepaid_only says which."""
    conveyance: str
    per_arrival: float
    limit: float
    prepaid_only: bool
    year: str
    cited: str
    payer: str


CBP_SOURCE = "CBP Dec. 26-14, 91 FR 48398 (31 July 2026), table 1"
CBP_SOURCE_URL = "https://www.federalregister.gov/documents/2026/07/31/2026-15530"
# Table 1 of CBP Dec. 26-14: the fees of 19 CFR 24.22 adjusted for fiscal 2027. A Great Lakes or Cascadia vessel is a
# commercial vessel to CBP and pays the same fee; CBP has no fee on the arrival of a commercial aircraft.
_VESSEL_CBP = dict(per_arrival=604.47, limit=8237.06, prepaid_only=False, year=YEAR_2027,
                   cited="19 CFR 24.22(b)(1)(i) and (ii); %s" % CBP_SOURCE,
                   payer="the vessel's master, a licensed deck officer or the purser")
CBP_FISCAL_2027 = {
    "vessel": CarrierFee("vessel", **_VESSEL_CBP),
    "lakes vessel": CarrierFee("lakes vessel", **_VESSEL_CBP),
    "truck": CarrierFee("truck", 7.60, 138.32, True, YEAR_2027, "19 CFR 24.22(c)(1) to (3); %s" % CBP_SOURCE,
                        "the truck's driver or person in charge, or its owner by transponder"),
    "rail": CarrierFee("rail", 11.41, 138.32, True, YEAR_2027, "19 CFR 24.22(d)(1) to (3); %s" % CBP_SOURCE,
                       "the railroad that receives the car in interchange, or that hauls it into the US")}


@dataclass(frozen=True)
class PassengerFee:
    """APHIS's AQI fee on each international passenger (7 CFR 354.3(f)). The ticket seller collects it from the
    passenger and the airline or cruise line remits it, so it is never part of a cargo entry."""
    kind: str
    per_passenger: float
    year: str
    cited: str


PASSENGER_FISCAL_2027 = {
    "air": PassengerFee("air", 3.98, YEAR_2027, "7 CFR 354.3(f)(1), table 6, row of 1 October 2026"),
    "cruise": PassengerFee("cruise", 1.34, YEAR_2027, "7 CFR 354.3(f)(1), table 7, row of 1 October 2026")}


def merchandise_processing(value, schedule=FISCAL_2027, exempt=False, entry_type="formal"):
    """0.3464% of customs value, between the floor and the cap, on a formal entry; the flat fee
    on an informal one; nil for goods a trade agreement exempts, such as USMCA originating goods."""
    if exempt:
        return 0.0
    if entry_type != "formal":
        return schedule.informal[entry_type]
    return cents(min(max(value * MPF_RATE, schedule.floor), schedule.cap))


def manual_surcharge(schedule=FISCAL_2027, exempt=False, entry_type="formal", filing="electronic"):
    """The surcharge on a formal entry not filed electronically. 19 CFR 24.23(b)(1)(i)(B) puts the floor
    and the cap on the ad valorem fee only, and (b)(1)(ii) adds the surcharge "in addition to any ad
    valorem fee charged under paragraphs (b)(1)(i)(A) and (B)", so a capped manual entry pays more than
    the cap. Goods exempt from the fee are exempt from the surcharge too (24.23(c))."""
    if exempt or entry_type != "formal" or filing != "manual":
        return 0.0
    return schedule.manual_surcharge


def inspection(conveyance, crossing=1, prepaid=False, schedule=AQI_FISCAL_2027):
    """APHIS's AQI fee for one arrival of a vessel, a truck or one railroad car.

    Paid per arrival, the fee is the same every time; a vessel has no yearly limit (354.3(b)(1): "for
    each arrival regardless of the number of arrivals"). A truck with a transponder, or a prepaid railroad
    car, pays the year's fee once, so here each crossing is charged the per-arrival fee until the year's
    charges reach the prepaid amount, and nothing after: crossing is the number of this arrival in the
    calendar year."""
    fee = schedule[conveyance]
    if not prepaid:
        return fee.per_arrival
    if fee.prepaid is None:
        raise FeeError("A %s pays the inspection fee on every arrival; it cannot be prepaid." % conveyance)
    return capped(fee.per_arrival, fee.prepaid, crossing)


def capped(per_arrival, limit, crossing):
    """The fee of the crossing-th arrival of a calendar year when the year's charges stop at limit:
    MIN(fee, MAX(limit - (crossing - 1) x fee, 0)), as the workbook writes it."""
    left = limit - (crossing - 1) * per_arrival
    return cents(min(per_arrival, max(left, 0.0)))


def carrier_fee(conveyance, crossing=1, prepaid=False, schedule=CBP_FISCAL_2027):
    """CBP's user fee for one arrival of a commercial vessel, truck or railroad car (19 CFR 24.22).

    A vessel pays on each arrival until its fees of the calendar year reach the limit (24.22(b)(1)(ii)), prepaid or
    not; crossing is the number of this arrival in the year. A truck or a railroad car pays on every arrival unless
    the year is prepaid (24.22(c)(3), (d)(3)); prepaid, it is charged as a cap, like the APHIS transponder. An
    aircraft owes CBP no arrival fee."""
    if conveyance == "aircraft":
        raise FeeError("CBP charges no fee on the arrival of a commercial aircraft (19 CFR 24.22); its passengers "
                       "pay through the ticket.")
    fee = schedule[conveyance]
    if fee.prepaid_only and not prepaid:
        return fee.per_arrival
    return capped(fee.per_arrival, fee.limit, crossing)


def passenger_inspection(kind, passengers, schedule=PASSENGER_FISCAL_2027):
    """APHIS's fee on a number of international air or cruise passengers, collected with their tickets."""
    return cents(schedule[kind].per_passenger * passengers)


def harbor_maintenance(value, transport):
    """0.125% of the cargo's value, on ocean cargo only, without floor or cap."""
    return cents(value * HMF_RATE) if transport == "ocean" else 0.0
