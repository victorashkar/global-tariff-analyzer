"""Federal fees on a formal entry, which are owed even when the duty is zero."""
from dataclasses import dataclass

MPF_RATE = 0.003464
HMF_RATE = 0.00125
MPF_RULE = "https://www.ecfr.gov/current/title-19/section-24.23"
HMF_RULE = "https://www.ecfr.gov/current/title-19/section-24.24"
INFORMAL_LIMIT = 2500.0
TRANSPORT = {"ocean": "vessel at a US port", "air": "aircraft", "land": "truck or rail"}


@dataclass(frozen=True)
class FeeSchedule:
    """Floor and cap of the merchandise processing fee. CBP changes both each 1 October."""
    year: str
    floor: float
    cap: float
    source: str


FISCAL_2027 = FeeSchedule("fiscal 2027 (from 1 October 2026)", 34.58, 670.86,
                          "https://public-inspection.federalregister.gov/2026-15530.pdf")


def merchandise_processing(value, schedule=FISCAL_2027, exempt=False):
    """0.3464% of customs value, between the floor and the cap; nil for goods a trade
    agreement exempts, such as USMCA originating goods."""
    if exempt:
        return 0.0
    return round(min(max(value * MPF_RATE, schedule.floor), schedule.cap), 2)


def harbor_maintenance(value, transport):
    """0.125% of the cargo's value, on ocean cargo only, without floor or cap."""
    return round(value * HMF_RATE, 2) if transport == "ocean" else 0.0
