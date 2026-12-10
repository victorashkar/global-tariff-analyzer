"""Federal fees on an entry, which are owed even when the duty is zero.

A formal entry pays the merchandise processing fee as a share of value, between a floor and
a cap. Goods worth $2,500 or less may go on an informal entry instead (19 CFR 143.21), which
pays one flat amount that depends on how the entry is prepared. A formal entry that is not filed
electronically adds a surcharge to the processing fee.

Other agencies charge too. APHIS (the Department of Agriculture's plant and animal health
service) charges an agricultural quarantine inspection (AQI) fee on each arrival of a commercial
vessel, truck or railroad car, whatever it carries; CBP collects it at the border. That fee
belongs to the arrival, not to an entry, so several entries on one arrival share one fee. FDA
charges nothing for the prior notice that food must have, but the entry cannot be released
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
CONVEYANCES = {"carrier": "not charged on this entry (the carrier pays the arrival fee)",
               "vessel": "commercial vessel of 100 net tons or more",
               "truck": "commercial truck",
               "rail": "commercial railroad car"}
CONVEYANCE_TRANSPORT = {"vessel": "ocean", "truck": "land", "rail": "land"}
AQI_RULE = "https://www.ecfr.gov/current/title-7/section-354.3"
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


AQI_SOURCE = "7 CFR 354.3, as amended at 90 FR 39308 (15 August 2025)"
AQI_FISCAL_2027 = {
    "vessel": ArrivalFee("vessel", 3059.61, None, "fiscal 2027 (from 1 October 2026)",
                         "7 CFR 354.3(b)(1), table 1, row of 1 October 2026"),
    "truck": ArrivalFee("truck", 14.50, 870.60, "fiscal 2027 (from 1 October 2026)",
                        "7 CFR 354.3(c)(1), table 3, row of 1 October 2026"),
    "rail": ArrivalFee("rail", 7.97, 382.56, "fiscal 2027 (from 1 October 2026)",
                       "7 CFR 354.3(d)(1), table 4, row of 1 October 2026")}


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
    left = fee.prepaid - (crossing - 1) * fee.per_arrival
    return cents(min(fee.per_arrival, max(left, 0.0)))


def harbor_maintenance(value, transport):
    """0.125% of the cargo's value, on ocean cargo only, without floor or cap."""
    return cents(value * HMF_RATE) if transport == "ocean" else 0.0
