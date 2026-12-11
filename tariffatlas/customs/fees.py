"""Federal fees on an entry, which are owed even when the duty is zero.

A formal entry pays the merchandise processing fee as a share of value, between a floor and
a cap. Goods worth $2,500 or less may go on an informal entry instead (19 CFR 143.21), which
pays one flat amount that depends on how the entry is prepared. A formal entry that is not filed
electronically adds a surcharge to the processing fee.

Other agencies charge too. APHIS (the Department of Agriculture's plant and animal health
service) charges an agricultural quarantine inspection (AQI) fee on each arrival of a commercial
vessel, truck, railroad car or aircraft, whatever it carries; CBP collects it at the border. CBP
charges its own user fee on the arrival of a commercial vessel, truck or railroad car (19 CFR 24.22),
up to a yearly limit, a lower fee and limit on a barge or bulk carrier from Canada or Mexico, and a
yearly fee (a decal) on a private vessel or aircraft. Both belong to the arrival, not to an entry: the
carrier owes them, often passes them on in the freight invoice, and several entries on one arrival share
one fee. Each rule also names arrivals that owe nothing (a ferry, a small passenger aircraft for APHIS,
an empty railroad car for CBP); such an arrival gets a line of zero that quotes the rule. APHIS and CBP
also charge each international air or cruise passenger, through the ticket; no cargo entry bears that.
FDA charges nothing for the prior notice that food must have, but the entry cannot be released
without it.
"""
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from ..paths import DATA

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
               "barge": "barge or other bulk carrier from Canada or Mexico, in ballast or with cargo laden there only "
                        "(not self-propelled, or carrying fungible goods unpackaged)",
               "lakes barge": "barge or bulk carrier from Canada sailing only within the Great Lakes or Cascadia, as "
                              "a Great Lakes vessel for APHIS",
               "aircraft": "commercial aircraft",
               "truck": "commercial truck",
               "rail": "commercial railroad car",
               "private vessel": "private vessel (a yacht or boat not carrying goods for hire)",
               "private aircraft": "private aircraft"}
CONVEYANCE_TRANSPORT = {"vessel": "ocean", "lakes vessel": "ocean", "barge": "ocean", "lakes barge": "ocean",
                        "aircraft": "air", "truck": "land", "rail": "land", "private vessel": "ocean",
                        "private aircraft": "air"}
CONVEYANCE_NAMES = {"vessel": "commercial vessel", "lakes vessel": "Great Lakes or Cascadia vessel",
                    "barge": "barge or bulk carrier", "lakes barge": "Great Lakes or Cascadia barge",
                    "aircraft": "commercial aircraft", "truck": "truck", "rail": "railroad car",
                    "private vessel": "private vessel", "private aircraft": "private aircraft"}
PRIVATE = ("private vessel", "private aircraft")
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


FEE_TEXTS = DATA / "fees"
CBP_DECISION = FEE_TEXTS / "cbp_dec_26-14.txt"           # CBP Dec. 26-14 as the Federal Register printed it
CBP_RULE_TEXT = FEE_TEXTS / "19_cfr_24.22.txt"            # 19 CFR 24.22 from the eCFR
AQI_RULE_TEXT = FEE_TEXTS / "7_cfr_354.3.txt"             # 7 CFR 354.3 from the eCFR
_ROW = re.compile(r"^\([\w()]+?\)\.*\s{2,}(?P<cfr>\(.+?)\.{2,}\s{2,}(?P<kind>Fee and Limitation|Fee|Limitation): "
                  r"(?P<name>.*?)\.*\s{2,}\$?(?P<amount>[\d,]+\.\d\d)$")


def read_table_1(path=CBP_DECISION):
    """{paragraph of 19 CFR 24.22: (name, amount)} read from Table 1 of the stored CBP Dec. 26-14, so that no fee of
    24.22 is typed in. A row's name runs on over the lines under it; footnote numbers are dropped from the name."""
    text = path.read_text(encoding="utf-8")
    start = text.index("Table 1--Customs COBRA User Fees")
    rows, current = {}, None
    for line in text[start:text.index("Table 2--", start)].splitlines():
        match = _ROW.match(line.rstrip())
        if match:
            current = match.group("cfr").strip()
            rows[current] = ["%s: %s" % (match.group("kind"), match.group("name").strip()),
                             float(match.group("amount").replace(",", ""))]
        elif current and line.startswith(" " * 40) and line.strip():
            rows[current][0] += " " + line.strip()
        elif not line.strip() or line.startswith("---"):
            current = None
    return {cfr: (re.sub(r"\s*(\\\d+\\|\d( \d)*)?\.?$", "", name), amount) for cfr, (name, amount) in rows.items()}


TABLE_1 = read_table_1()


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
# To APHIS a barge or bulk carrier is a commercial vessel (7 CFR 354.3(a)), so it pays a vessel's fee, or the Great
# Lakes or Cascadia fee when it sails only there. APHIS charges no fee on a private vessel or aircraft.
AQI_FISCAL_2027["barge"] = AQI_FISCAL_2027["vessel"]
AQI_FISCAL_2027["lakes barge"] = AQI_FISCAL_2027["lakes vessel"]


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


def _cbp(conveyance, fee, limit, prepaid_only, paragraphs, payer):
    """A CarrierFee whose amounts are the Table 1 rows of the given 19 CFR 24.22 paragraphs."""
    return CarrierFee(conveyance, TABLE_1[fee][1], TABLE_1[limit][1], prepaid_only, YEAR_2027,
                      "19 CFR 24.22%s; %s" % (paragraphs, CBP_SOURCE), payer)


# The fees of 19 CFR 24.22 for fiscal 2027, each read from Table 1 of CBP Dec. 26-14. A Great Lakes or Cascadia vessel
# is a commercial vessel to CBP and pays the same fee; CBP has no fee on the arrival of a commercial aircraft. A private
# vessel or aircraft pays one fee on its first arrival of the calendar year, which covers the year (a decal): the fee
# and its limit are the same row.
_VESSEL_PAYER = "the vessel's master, a licensed deck officer or the purser"
_BARGE_PAYER = "the barge's or bulk carrier's operator, owner or agent, on arrival"
_PRIVATE_PAYER = "the master or other person in charge of the %s, usually its owner"
CBP_FISCAL_2027 = {
    "vessel": _cbp("vessel", "(b)(1)(i)", "(b)(1)(ii)", False, "(b)(1)(i) and (ii)", _VESSEL_PAYER),
    "lakes vessel": _cbp("lakes vessel", "(b)(1)(i)", "(b)(1)(ii)", False, "(b)(1)(i) and (ii)", _VESSEL_PAYER),
    "barge": _cbp("barge", "(b)(2)(i)", "(b)(2)(ii)", False, "(b)(2)(i) and (ii)", _BARGE_PAYER),
    "lakes barge": _cbp("lakes barge", "(b)(2)(i)", "(b)(2)(ii)", False, "(b)(2)(i) and (ii)", _BARGE_PAYER),
    "truck": _cbp("truck", "(c)(1)", "(c)(2) and (3)", True, "(c)(1) to (3)",
                  "the truck's driver or person in charge, or its owner by transponder"),
    "rail": _cbp("rail", "(d)(1)", "(d)(2) and (3)", True, "(d)(1) to (3)",
                 "the railroad that receives the car in interchange, or that hauls it into the US"),
    "private vessel": _cbp("private vessel", "(e)(1) and (2)", "(e)(1) and (2)", False, "(e)(1) and (2)",
                           _PRIVATE_PAYER % "vessel"),
    "private aircraft": _cbp("private aircraft", "(e)(1) and (2)", "(e)(1) and (2)", False, "(e)(1) and (2)",
                             _PRIVATE_PAYER % "aircraft")}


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
    the year is prepaid (24.22(c)(3), (d)(3)); prepaid, it is charged as a cap, like the APHIS transponder. A barge
    or bulk carrier from Canada or Mexico pays its own lower fee up to its own lower limit (24.22(b)(2)). A private
    vessel or aircraft pays the year's fee on its first arrival and nothing after (24.22(e)(1)): a limit equal to the
    fee. An aircraft owes CBP no arrival fee."""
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


@dataclass(frozen=True)
class Exemption:
    """An arrival that a rule says owes an arrival fee nothing. waives is {"aphis" or "cbp": (paragraph, quote)}: the
    paragraph of 7 CFR 354.3 or 19 CFR 24.22 that waives each agency's fee, and its words as stored in data/fees/.
    A fee the exemption does not name is still charged. refused, when set, is the condition of the rule an entry of
    goods cannot meet, so choosing it is an error that quotes it."""
    key: str
    label: str
    conveyances: tuple
    waives: dict
    refused: str = ""


_VESSELS = ("vessel", "lakes vessel", "barge", "lakes barge")
_SHIPS = ("vessel", "lakes vessel")            # a barge is "any vessel, other than a ferry" (24.22(b)(2)(i))
EXEMPTIONS = {e.key: e for e in (
    Exemption("ferry", "a ferry: passengers, or vehicles and railroad cars, between places no more than 300 miles "
              "apart", _SHIPS, {
                  "cbp": ("19 CFR 24.22(b)(4)(iv)", "A ferry except for a ferry that began operations on or after "
                          "August 1, 1999, and operates south of 27 degrees latitude and east of 89 degrees "
                          "longitude."),
                  "aphis": ("7 CFR 354.3(a), definition of commercial vessel", "Commercial vessel. Any watercraft or "
                            "other contrivance used or capable of being used as a means of transportation on water "
                            "to transport property for compensation or hire, with the exception of any aircraft or "
                            "ferry.")}),
    Exemption("tugboat", "used solely as a tugboat at the time of arrival", _VESSELS, {
        "cbp": ("19 CFR 24.22(b)(4)(ii)", "Any vessel which, at the time of arrival, is being used solely as a "
                "tugboat"),
        "aphis": ("7 CFR 354.3(b)(2)(ii)", "Any vessel which, at the time of arrival, is being used solely as a "
                  "tugboat")}),
    Exemption("government vessel", "a government vessel, not carrying persons or goods for commercial purposes",
              _VESSELS, {
                  "cbp": ("19 CFR 24.22(b)(4)(iii)", "Any government vessel for which no report of arrival or entry "
                          "is required as provided in § 4.5 of this chapter"),
                  "aphis": ("7 CFR 354.3(b)(2)(iii)", "Vessels used exclusively in the governmental service of the "
                            "United States or a foreign government, including any agency or political subdivision of "
                            "the United States or a foreign government, so long as the vessel is not carrying persons "
                            "or merchandise for commercial purposes")}),
    Exemption("high seas passenger vessel", "a foreign passenger vessel making three or more trips a week to the "
              "high seas and back to the same US port", ("vessel",), {
                  "cbp": ("19 CFR 24.22(b)(4)(i)", "Foreign passenger vessels making at least three trips a week "
                          "from a port in the United States to the high seas and returning to the same U.S. port "
                          "without having touched any foreign port or place, even though formal entry is still "
                          "required")}),
    Exemption("distress or fuel", "arriving in distress or to take on fuel or stores (APHIS only)", _VESSELS, {
        "aphis": ("7 CFR 354.3(b)(2)(iv)", "Vessels arriving in distress or to take on fuel, sea stores, or ship's "
                  "stores")}),
    Exemption("fuel in Canada", "returning after going to Canada only to take on fuel (APHIS only)", _VESSELS, {
        "aphis": ("7 CFR 354.3(b)(2)(vi)", "Vessels returning to the United States after traveling to Canada solely "
                  "to take on fuel.")}),
    Exemption("small passenger aircraft", "a passenger aircraft of 64 seats or fewer, without fresh produce, plants, "
              "cotton, sugarcane or meat aboard and serving only drinks and snacks (APHIS only)", ("aircraft",), {
                  "aphis": ("7 CFR 354.3(e)(2)(iv)", "Any passenger aircraft with 64 or fewer seats, which is not "
                            "carrying the following cargo: Fresh fruits, fresh vegetables, plants, unprocessed plant "
                            "products, cotton or covers, sugarcane, or fresh or processed meats; and which does not "
                            "offer meal service other than beverages and prepackaged snacks that do not contain "
                            "meats derived from ruminants, swine, or poultry or fresh fruits and fresh vegetables.")}),
    Exemption("government aircraft", "a government aircraft, not carrying persons or goods for commercial purposes",
              ("aircraft",), {
                  "aphis": ("7 CFR 354.3(e)(2)(ii)", "Any aircraft used exclusively in the governmental services of "
                            "the United States or a foreign government, including any Agency or political subdivision "
                            "of the United States or a foreign government, as long as the aircraft is not carrying "
                            "persons or merchandise for commercial purposes")}),
    Exemption("emergency landing", "an emergency or forced landing of an aircraft bound for a foreign port",
              ("aircraft",), {
                  "aphis": ("7 CFR 354.3(e)(2)(iii)", "Any aircraft making an emergency or forced landing when the "
                            "original destination of the aircraft was a foreign port")}),
    Exemption("Virgin Islands to Puerto Rico", "an aircraft from the U.S. Virgin Islands to Puerto Rico",
              ("aircraft",), {
                  "aphis": ("7 CFR 354.3(e)(2)(v)", "Any aircraft moving from the U.S. Virgin Islands to Puerto "
                            "Rico")}),
    Exemption("truck on a vessel", "a truck carried in on a vessel other than a ferry (CBP only)", ("truck",), {
        "cbp": ("19 CFR 24.22(c)(1)", "The fees will not apply to any commercial truck which, at the time of "
                "arrival, is being transported by any vessel other than a ferry.")}),
    Exemption("empty railroad car", "an empty railroad car: CBP charges loaded or partly loaded cars only; APHIS "
              "charges it all the same", ("rail",), {
                  "cbp": ("19 CFR 24.22(d)(1)", "will be charged for the arrival of each loaded or partially loaded "
                          "passenger or commercial freight railroad car")}),
    Exemption("returning equipment", "a railroad car carrying only used containers, bins, racks, dunnage or other "
              "packing equipment (CBP only)", ("rail",), {
                  "cbp": ("19 CFR 24.22(d)(6)(ii)", "Any railroad car transporting only containers, bins, racks, "
                          "dunnage and other fixed or loose equipment or materials which have been used for "
                          "enclosing, supporting or protecting commercial freight")}),
    Exemption("railroad car on a vessel", "a railroad car carried in on a vessel other than a ferry (CBP only)",
              ("rail",), {
                  "cbp": ("19 CFR 24.22(d)(6)(iii)", "Any railroad car which, at the time of arrival, is being "
                          "transported by any vessel other than a ferry.")}),
    Exemption("Canadian through train", "a car on a train that starts and ends in Canada, nothing loaded or unloaded "
              "in the US", ("rail",), {
                  "cbp": ("19 CFR 24.22(d)(6)(i)", "Any railroad car whose journey originates and terminates in the "
                          "same country, provided that no passengers board or disembark from the train and no cargo "
                          "is loaded or unloaded from the car while the car is within any country other than the "
                          "country in which the car originates and terminates"),
                  "aphis": ("7 CFR 354.3(d)(2)(i)", "Any commercial railroad car that is part of a train whose "
                            "journey originates and terminates in Canada")},
              refused="no cargo is loaded or unloaded from the car while the car is within any country other "
                      "than the country in which the car originates and terminates"),
    Exemption("cruising license", "a private pleasure vessel under a cruising license, during its term",
              ("private vessel",), {
                  "cbp": ("19 CFR 24.22(e)(3)(ii)", "Any private pleasure vessel granted a cruising license under "
                          "§ 4.94 of this chapter, during the term of the license")}),
    Exemption("private vessel on a vessel", "a private vessel carried in on a vessel other than a ferry",
              ("private vessel",), {
                  "cbp": ("19 CFR 24.22(e)(3)(iii)", "Any private vessel which, at the time of arrival, is being "
                          "transported by any vessel other than a ferry.")}),
    Exemption("under 30 feet", "a private pleasure vessel under 30 feet long", ("private vessel",), {
        "cbp": ("19 CFR 24.22(e)(3)(i)", "Private pleasure vessels of less than 30 feet in length, so long as they "
                "are not carrying any goods required to be declared to CBP")},
              refused="so long as they are not carrying any goods required to be declared to CBP"))}


def exemption_for(conveyance, key, charged):
    """The Exemption chosen for an arrival, checked: it must exist, fit the conveyance, waive at least one of the
    fees charged ("aphis", "cbp" or "both") and not need a condition an entry of goods breaks."""
    if not key:
        return None
    if key not in EXEMPTIONS:
        raise FeeError("The exemption must be one of %s." % ", ".join(EXEMPTIONS))
    exemption = EXEMPTIONS[key]
    if conveyance not in exemption.conveyances:
        raise FeeError("The exemption for %s is for a %s, not a %s." % (
            exemption.label, " or ".join(CONVEYANCE_NAMES[c] for c in exemption.conveyances),
            CONVEYANCE_NAMES.get(conveyance, conveyance)))
    if exemption.refused:
        paragraph = next(iter(exemption.waives.values()))[0]
        raise FeeError("The exemption of %s does not apply to an arrival bringing goods to enter: it holds only "
                       "\u201c%s\u201d (%s)." % (exemption.label, exemption.refused, paragraph))
    agencies = ("aphis", "cbp") if charged == "both" else (charged,)
    if not any(a in exemption.waives for a in agencies):
        raise FeeError("The exemption of %s waives only %s's fee, which this entry does not charge." % (
            exemption.label, " and ".join(a.upper() for a in exemption.waives)))
    return exemption


def waived(exemption, agency):
    """(paragraph, quote) of the rule that waives the agency's fee on this arrival, or None if it is owed."""
    return exemption.waives.get(agency) if exemption is not None else None
