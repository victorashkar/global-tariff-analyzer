"""One shipment assessed from sale to landed cost, as a worksheet a reader can follow."""
import re
from dataclasses import dataclass, field, replace

from . import fees, rates, stacking, valuation


MAX_DEPOSIT = 10.0                        # some antidumping rates pass 200%; none passes 1000%
DEPOSIT_RULE = "https://www.trade.gov/us-antidumping-and-countervailing-duties"
CASE_LETTER = {"antidumping": "A", "countervailing": "C"}


class EntryError(ValueError):
    """The shipment cannot be assessed as entered; the message is for the user."""


@dataclass(frozen=True)
class Entry:
    """A shipment declared for consumption in the United States."""
    origin: str
    sale: valuation.Sale
    rate: rates.DutyRate
    quantity: float = None
    transport: str = "ocean"
    fee_exempt: bool = False              # originating under an agreement that waives the processing fee
    product_lists: tuple = ()
    exception: str = None
    two_headings: str = "largest"
    antidumping: float = 0.0              # cash deposit rates of the producer, fractions of entered value
    countervailing: float = 0.0
    antidumping_case: str = ""            # Commerce's case number of the order, e.g. A-570-900
    countervailing_case: str = ""
    entry_type: str = "formal"
    schedule: rates.ScheduleRate = None   # the HTS line the rate was looked up on, when a code was given
    rate_from: str = "typed"              # "typed" or "schedule": which rate the worksheet uses
    overridden: rates.DutyRate = None     # the schedule's rate, when a typed rate was used instead

    def __post_init__(self):
        if self.origin == "USA":
            raise EntryError("Goods of US origin are not covered; choose another origin.")
        if self.transport not in fees.TRANSPORT:
            raise EntryError("Transport must be one of %s." % ", ".join(fees.TRANSPORT))
        if self.entry_type not in fees.ENTRY_TYPES:
            raise EntryError("The entry type must be one of %s." % ", ".join(fees.ENTRY_TYPES))
        if self.quantity is not None and not self.quantity > 0:
            raise EntryError("The quantity must be more than zero.")
        for name in ("antidumping", "countervailing"):
            if not 0 <= getattr(self, name) <= MAX_DEPOSIT:
                raise EntryError("The %s deposit rate must be between 0%% and %d%%." % (name, MAX_DEPOSIT * 100))
            case = getattr(self, name + "_case")
            if case and not re.fullmatch(r"%s-\d{3}-\d{3}" % CASE_LETTER[name], case):
                raise EntryError("The %s case number must look like %s-570-900, not %r." % (name, CASE_LETTER[name], case))


@dataclass(frozen=True)
class Step:
    part: str                 # "value", "duty", "chapter 99", "deposit" or "fee"
    label: str
    rule: str
    amount: float
    url: str = ""
    program: str = ""         # the tariff action of a chapter 99 step


@dataclass(frozen=True)
class Assessment:
    entry: Entry
    entered_value: int
    steps: list
    goods_cost: float
    notes: list = field(default_factory=list)

    def part(self, name):
        return sum(s.amount for s in self.steps if s.part == name)

    @property
    def duty(self):
        """Ordinary, chapter 99, and antidumping and countervailing deposits."""
        return self.part("duty") + self.part("chapter 99") + self.part("deposit")

    @property
    def owed(self):
        return self.duty + self.part("fee")

    @property
    def landed_cost(self):
        return self.goods_cost + self.owed

    @property
    def effective_rate(self):
        """All duty, without fees, as a share of entered value."""
        return self.duty / self.entered_value


def whole_dollars(amount):
    """Entry summaries state value in whole dollars; halves round up."""
    return int(amount + 0.5)


def assess(store, entry, schedule=fees.FISCAL_2027):
    if entry.origin not in store.countries:
        raise EntryError("Unknown country code %r." % entry.origin)
    steps = [Step("value", label, "", amount) for label, amount in valuation.customs_value(entry.sale)]
    value = whole_dollars(valuation.total((s.label, s.amount) for s in steps))
    if not value:
        raise EntryError("The customs value rounds to zero dollars.")
    if entry.entry_type != "formal" and value > fees.INFORMAL_LIMIT:
        raise EntryError("An informal entry is only for goods worth $%s or less; these are worth $%s. Choose a "
                         "formal entry." % (format(int(fees.INFORMAL_LIMIT), ","), format(value, ",")))
    ordinary = entry.rate.duty(value, entry.quantity)
    percent = 100 * entry.rate.equivalent(value, entry.quantity)
    steps.append(Step("duty", "Ordinary duty (%s)" % entry.rate.kind, ordinary_rule(entry, value, percent),
                      round(ordinary, 2), entry.schedule.url if entry.schedule else ""))
    code = entry.schedule.code if entry.schedule else None
    for layer in stacking.layers(store, entry.origin, percent, entry.product_lists, entry.exception,
                                 entry.two_headings, code):
        heading = layer.heading
        steps.append(Step("chapter 99", "%s, %s" % (heading["htsno"], heading["program"]["name"]), layer.why,
                          round(value * layer.points / 100, 2), heading["url"], heading["program"]["id"]))
    for name in ("antidumping", "countervailing"):
        rate = getattr(entry, name)
        if rate:
            case = getattr(entry, name + "_case")
            steps.append(Step("deposit", "%s duty cash deposit%s" % (name.capitalize(), ", case " + case if case else ""),
                              "%g%% of $%s, the producer's rate in the order; the final duty is set when the "
                              "order is reviewed and may differ" % (round(rate * 100, 4), format(value, ",")),
                              round(value * rate, 2), DEPOSIT_RULE))
    steps.append(Step("fee", "Merchandise processing fee", processing_rule(entry, schedule),
                      fees.merchandise_processing(value, schedule, entry.fee_exempt, entry.entry_type), fees.MPF_RULE))
    steps.append(Step("fee", "Harbor maintenance fee",
                      "0.125% of value" if entry.transport == "ocean" else "ocean cargo only",
                      fees.harbor_maintenance(value, entry.transport), fees.HMF_RULE))
    notes = rate_notes(entry) + stacking.conditional_notes(store, entry.origin, code, entry.exception) + \
        notes_for(entry, value, schedule)
    result = Assessment(entry, value, steps, valuation.delivered_cost_before_duty(entry.sale), notes)
    if entry.sale.first_sale is not None:
        notes.insert(0, first_sale_note(result, assess(store, replace(entry, sale=replace(entry.sale, first_sale=None)),
                                                       schedule)))
    return result


def first_sale_note(first, last):
    return ("On the price you paid the entered value would be $%s and the duty and fees $%s, so the first sale "
            "saves $%s. Customs accepts it only if that sale was at arm's length and the goods were already meant "
            "for the US; the importer must be able to show both." % (
                format(last.entered_value, ","), format(last.owed, ",.2f"), format(last.owed - first.owed, ",.2f")))


def rate_source(entry):
    """Which rate the worksheet uses, and where it comes from."""
    line = entry.schedule
    if line is None:
        return "rate typed in"
    if entry.rate_from == "typed":
        return "rate typed in, used instead of the %s rate of HTS %s" % (line.text, line.code)
    return line.rule()


def rate_notes(entry):
    line = entry.schedule
    if line is None:
        return []
    notes = ["HTS %s: %s. Unit of quantity: %s." % (
        line.code, line.line.full_description, line.line.unit or "given on the 10-digit lines")]
    if line.inherited:
        notes.append("The rate is printed on the 8-digit line %s; the last two digits of %s are for statistics "
                     "and do not change the duty." % (line.rate_line.htsno, line.code))
    if line.column == "column 2":
        notes.append("Goods of %s pay the column 2 rate, the rate for countries without normal trade relations."
                     % rates.COLUMN_2[entry.origin])
    for program, rate, name in line.agreements:
        notes.append("Under %s (%s) this line prints %s. That rate needs proof that the goods originate under the "
                     "agreement's rules; the worksheet does not use it unless you type it as the rate." % (
                         name, program, rate))
    return notes


def ordinary_rule(entry, value, percent):
    return "%s: %s" % (rate_source(entry), duty_sum(entry, value, percent))


def duty_sum(entry, value, percent):
    rate, parts = entry.rate, []
    if rate.specific:
        parts.append("$%.4g x %g %s" % (rate.specific, entry.quantity, rate.unit))
    if rate.ad_valorem:
        parts.append("%g%% of $%s" % (round(rate.ad_valorem * 100, 4), format(value, ",")))
    if not parts:
        return "no ordinary duty"
    tail = " = %.2f%% of value" % percent if rate.specific else ""
    return " + ".join(parts) + tail


def processing_rule(entry, schedule):
    if entry.fee_exempt:
        return "waived for originating goods"
    if entry.entry_type != "formal":
        return "flat fee of an %s entry, %s" % (entry.entry_type, schedule.year)
    return "0.3464%% of value, from $%.2f to $%.2f, %s" % (schedule.floor, schedule.cap, schedule.year)


def notes_for(entry, value, schedule):
    if entry.entry_type != "formal":
        return ["Some goods must be entered formally whatever their value, for example under a quota; the "
                "program does not check this."]
    if value > fees.INFORMAL_LIMIT or entry.fee_exempt:
        return []
    return ["At $%s or less an informal entry may be possible. Filed electronically, its processing fee would be "
            "$%.2f instead of $%.2f." % (format(int(fees.INFORMAL_LIMIT), ","), schedule.informal["informal automated"],
                                        fees.merchandise_processing(value, schedule))]
