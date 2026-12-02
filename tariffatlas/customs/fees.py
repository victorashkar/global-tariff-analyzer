"""Federal fees on an entry, which are owed even when the duty is zero.

A formal entry pays the merchandise processing fee as a share of value, between a floor and
a cap. Goods worth $2,500 or less may go on an informal entry instead (19 CFR 143.21), which
pays one flat amount that depends on how the entry is prepared.
"""
from dataclasses import dataclass, field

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


@dataclass(frozen=True)
class FeeSchedule:
    """Floor and cap of the merchandise processing fee, and the flat fee of each kind of informal
    entry. CBP changes all of them each 1 October."""
    year: str
    floor: float
    cap: float
    source: str
    informal: dict = field(default_factory=dict)


FISCAL_2027 = FeeSchedule("fiscal 2027 (from 1 October 2026)", 34.58, 670.86,
                          "https://public-inspection.federalregister.gov/2026-15530.pdf",
                          {"informal automated": 2.77, "informal manual": 8.30, "informal by CBP": 12.45})


def merchandise_processing(value, schedule=FISCAL_2027, exempt=False, entry_type="formal"):
    """0.3464% of customs value, between the floor and the cap, on a formal entry; the flat fee
    on an informal one; nil for goods a trade agreement exempts, such as USMCA originating goods."""
    if exempt:
        return 0.0
    if entry_type != "formal":
        return schedule.informal[entry_type]
    return round(min(max(value * MPF_RATE, schedule.floor), schedule.cap), 2)


def harbor_maintenance(value, transport):
    """0.125% of the cargo's value, on ocean cargo only, without floor or cap."""
    return round(value * HMF_RATE, 2) if transport == "ocean" else 0.0
