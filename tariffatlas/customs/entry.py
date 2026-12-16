"""One shipment assessed from sale to landed cost, as a worksheet a reader can follow."""
import datetime
import re
from dataclasses import dataclass, field, replace

from . import fees, rates, stacking, valuation


MAX_DEPOSIT = 10.0                        # some antidumping rates pass 200%; none passes 1000%
DEPOSIT_RULE = "https://www.trade.gov/us-antidumping-and-countervailing-duties"
CASE_LETTER = {"antidumping": "A", "countervailing": "C"}


class EntryError(ValueError):
    """The shipment cannot be assessed as entered; the message is for the user."""


def deposit_basis(entry, name):
    """Whose rate the deposit is: the company chosen (or all others), or the rate typed in."""
    pick = getattr(entry, name + "_pick")
    if pick is None or getattr(entry, name + "_typed") or not pick.usable:
        return "the producer's rate in the order, as typed"
    if pick.fallback:
        basis = "%s rate" % pick.found_as if "wide" in pick.found_as else "all-others rate"
        if pick.company.casefold() == "all others":
            return "the " + basis
        return "the %s, because %s has no company-specific rate stored" % (basis, pick.company)
    if pick.kind == "appendix":
        return ("the rate Federal Register notice %s sets for the companies not examined one by one, whose list "
                "names %s" % (pick.document_number, pick.found_as))
    return "the rate of %s in Federal Register notice %s" % (pick.found_as, pick.document_number)


def deposit_url(entry, name):
    pick = getattr(entry, name + "_pick")
    return pick.url if pick is not None and pick.url and not getattr(entry, name + "_typed") else DEPOSIT_RULE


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
    claim: str = "higher"                 # the heading claimed of two a proclamation makes "one of the two"
    condition_share: float = 1.0          # part of the value stated to meet a stated condition (note 43(d) etc.)
    antidumping: float = 0.0              # cash deposit rates of the producer, fractions of entered value
    countervailing: float = 0.0
    antidumping_case: str = ""            # Commerce's case number of the order, e.g. A-570-900
    countervailing_case: str = ""
    antidumping_pick: object = None       # deposits.Pick: the company chosen and the rate stored for it
    countervailing_pick: object = None
    antidumping_typed: bool = False       # the rate was typed, and wins over a chosen company's
    countervailing_typed: bool = False
    entry_type: str = "formal"
    schedule: rates.ScheduleRate = None   # the HTS line the rate was looked up on, when a code was given
    rate_from: str = "typed"              # "typed" or "schedule": which rate the worksheet uses
    overridden: rates.DutyRate = None     # the schedule's rate, when a typed rate was used instead
    filing: str = "electronic"            # how a formal entry is filed: "electronic" or "manual"
    conveyance: str = "carrier"           # whose arrival fees this entry bears: "carrier" means none
    prepaid: bool = False                 # the truck has a transponder, or the railroad car is prepaid
    crossing: int = 1                     # which arrival of the calendar year this is, for a yearly limit
    carrier_fees: str = "aphis"           # which arrival fees the carrier passes on: "aphis", "cbp" or "both"
    food: bool = False                    # food under FDA's prior notice rule (21 CFR 1.276)
    arrival: str = ""                     # in a batch, entries naming the same arrival share its fee
    exempt: str = ""                      # key of fees.EXEMPTIONS: why the arrival owes a fee nothing
    entered: datetime.date = None         # the day the goods are, or are to be, entered: decides a quota's rate

    def __post_init__(self):
        if self.origin == "USA":
            raise EntryError("Goods of US origin are not covered; choose another origin.")
        if self.transport not in fees.TRANSPORT:
            raise EntryError("Transport must be one of %s." % ", ".join(fees.TRANSPORT))
        if self.entry_type not in fees.ENTRY_TYPES:
            raise EntryError("The entry type must be one of %s." % ", ".join(fees.ENTRY_TYPES))
        if self.filing not in fees.FILING:
            raise EntryError("The filing method must be one of %s." % ", ".join(fees.FILING))
        if self.filing == "manual" and self.entry_type == "informal automated":
            raise EntryError("An automated informal entry is filed electronically; choose the manual informal "
                             "entry or electronic filing.")
        if self.conveyance not in fees.CONVEYANCES:
            raise EntryError("The conveyance must be one of %s." % ", ".join(fees.CONVEYANCES))
        expected = fees.CONVEYANCE_TRANSPORT.get(self.conveyance, self.transport)
        if expected != self.transport:
            raise EntryError("A %s arrives by %s transport, not %s." % (self.conveyance, expected, self.transport))
        if self.prepaid and self.conveyance not in ("truck", "rail"):
            raise EntryError("Only a truck (by transponder) or a railroad car can prepay the inspection fee.")
        if self.carrier_fees not in fees.CARRIER_FEES:
            raise EntryError("The arrival fees passed on must be one of %s." % ", ".join(fees.CARRIER_FEES))
        if self.conveyance == "aircraft" and self.carrier_fees != "aphis":
            raise EntryError("CBP charges no fee on the arrival of a commercial aircraft; choose the APHIS fee only.")
        if self.conveyance in fees.PRIVATE and self.carrier_fees != "cbp":
            raise EntryError("APHIS charges no fee on a private vessel or aircraft (7 CFR 354.3 charges commercial "
                             "conveyances only); choose the CBP fee only.")
        if self.exempt and self.conveyance == "carrier":
            raise EntryError("An exemption is for an arrival whose fees this entry bears; choose the conveyance.")
        if self.conveyance != "carrier":
            try:
                fees.exemption_for(self.conveyance, self.exempt, self.carrier_fees)
            except fees.FeeError as exc:
                raise EntryError(str(exc))
        if not (isinstance(self.crossing, int) and 1 <= self.crossing <= 10000):
            raise EntryError("The crossing must be a whole number from 1 to 10,000.")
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
    part: str                 # "value", "duty", "chapter 99", "deposit", "fee" or "filing" (a step with no fee)
    label: str
    rule: str
    amount: float
    url: str = ""
    program: str = ""         # the tariff action of a chapter 99 step
    per: str = "entry"        # "entry", or "arrival" for a fee the conveyance owes once
    layer: object = None      # the stacking.Layer of a chapter 99 step, for the workbook's formula


@dataclass(frozen=True)
class Assessment:
    entry: Entry
    entered_value: int
    steps: list
    goods_cost: float
    notes: list = field(default_factory=list)
    quota: object = None      # quota.Status of a tariff-rate quota the entry date decides; None when none applies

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
                      fees.cents(ordinary), entry.schedule.url if entry.schedule else ""))
    code = entry.schedule.code if entry.schedule else None
    lists, quota = quota_lists(store, entry, code)
    for layer in stacking.layers(store, entry.origin, percent, lists, entry.exception,
                                 entry.two_headings, code, entry.claim, entry.condition_share):
        heading = layer.heading
        label = "%s, %s" % (heading["htsno"], heading["program"]["name"])
        if layer.cap is not None:
            label += ", cap of %g%% with column 1" % layer.cap
        why = layer.why
        if quota is not None and heading["htsno"] == quota.heading_charged:
            why = (why + "; " if why else "") + quota.sentence()
        steps.append(Step("chapter 99", label, why,
                          fees.cents(value * layer.points / 100), heading["url"], heading["program"]["id"],
                          layer=layer))
    for name in ("antidumping", "countervailing"):
        rate = getattr(entry, name)
        if rate:
            case = getattr(entry, name + "_case")
            steps.append(Step("deposit", "%s duty cash deposit%s" % (name.capitalize(), ", case " + case if case else ""),
                              "%g%% of $%s, %s; the final duty is set when the order is reviewed and may differ" % (
                                  round(rate * 100, 4), format(value, ","), deposit_basis(entry, name)),
                              fees.cents(value * rate), deposit_url(entry, name)))
    steps.append(Step("fee", "Merchandise processing fee", processing_rule(entry, schedule),
                      fees.merchandise_processing(value, schedule, entry.fee_exempt, entry.entry_type), fees.MPF_RULE))
    surcharge = fees.manual_surcharge(schedule, entry.fee_exempt, entry.entry_type, entry.filing)
    if surcharge:
        steps.append(Step("fee", "Surcharge for manual entry",
                          "formal entry not filed electronically, %s; added on top of the processing fee after its "
                          "floor and cap, 19 CFR 24.23(b)(1)(ii)" % schedule.year, surcharge, fees.SURCHARGE_RULE))
    steps.append(Step("fee", "Harbor maintenance fee",
                      "0.125% of value" if entry.transport == "ocean" else "ocean cargo only",
                      fees.harbor_maintenance(value, entry.transport), fees.HMF_RULE))
    if entry.conveyance != "carrier" and entry.carrier_fees in ("aphis", "both"):
        steps.append(inspection_step(entry))
    if entry.conveyance != "carrier" and entry.carrier_fees in ("cbp", "both"):
        steps.append(carrier_step(entry))
    if entry.food:
        steps.append(prior_notice_step(entry))
    notes = rate_notes(entry) + stacking.conditional_notes(store, entry.origin, code, entry.exception) + \
        notes_for(entry, value, schedule)
    result = Assessment(entry, value, steps, valuation.delivered_cost_before_duty(entry.sale), notes, quota)
    if entry.sale.first_sale is not None:
        notes.insert(0, first_sale_note(result, assess(store, replace(entry, sale=replace(entry.sale, first_sale=None)),
                                                       schedule)))
    return result


def quota_lists(store, entry, code):
    """(the product-list headings to charge, quota.Status or None). With an entry date, goods of a tariff-rate
    quota's partner on its heading (or on its list's heading under a subheading the quota names: the UK's cars of
    9903.94.01) pay the quota's heading where its quarter still had room that day, else the list's heading
    (customs/quota.py); without a date the headings chosen are charged as chosen."""
    if entry.entered is None:
        return entry.product_lists, None
    heading = store.quota.quota_for(entry.origin, code, entry.product_lists)
    if heading is None:
        return entry.product_lists, None
    status = store.quota.status(heading, entry.entered)
    other = status.list_heading if status.heading_charged == heading else heading
    return tuple(dict.fromkeys(status.heading_charged if h == other else h for h in entry.product_lists)), status


def exemption(entry):
    return fees.exemption_for(entry.conveyance, entry.exempt, entry.carrier_fees)


def exempt_rule(entry, agency):
    """The rule of a fee line the arrival does not owe, quoting the paragraph that waives it; "" if it is owed."""
    found = fees.waived(exemption(entry), agency)
    if found is None:
        return ""
    paragraph, quote = found
    return "not owed: %s, %s: \u201c%s\u201d" % (exemption(entry).label, paragraph, quote)


def arrival_label(entry, fee):
    return "%s, %s arrival%s" % (fee, entry.conveyance, ", " + entry.arrival if entry.arrival else "")


def inspection_step(entry, aqi=fees.AQI_FISCAL_2027):
    label = arrival_label(entry, "APHIS agricultural inspection fee")
    waived = exempt_rule(entry, "aphis")
    if waived:
        return Step("fee", label, waived, 0.0, fees.AQI_RULE, per="arrival")
    fee = aqi[entry.conveyance]
    amount = fees.inspection(entry.conveyance, entry.crossing, entry.prepaid, aqi)
    if not entry.prepaid:
        rule = "$%s per arrival, %s; %s" % (format(fee.per_arrival, ",.2f"), fee.year, fee.cited)
    else:
        rule = ("prepaid at $%s for the calendar year (%s, %s); crossing %d is charged $%.2f a crossing until the "
                "year's charges reach that amount" % (format(fee.prepaid, ",.2f"), fee.cited, fee.year,
                                                      entry.crossing, fee.per_arrival))
    return Step("fee", label, rule, amount, fees.AQI_RULE, per="arrival")


# The name of CBP's fee on each kind of conveyance, as the worksheet, the workbook and the brief show it.
CBP_FEE_NAMES = {"barge": "CBP barge and bulk carrier fee", "lakes barge": "CBP barge and bulk carrier fee",
                 "private vessel": "CBP private vessel or aircraft fee", "private aircraft":
                 "CBP private vessel or aircraft fee"}


def carrier_step(entry, cbp=fees.CBP_FISCAL_2027):
    label = arrival_label(entry, CBP_FEE_NAMES.get(entry.conveyance, "CBP user fee"))
    waived = exempt_rule(entry, "cbp")
    if waived:
        return Step("fee", label, waived, 0.0, fees.CBP_RULE, per="arrival")
    fee = cbp[entry.conveyance]
    amount = fees.carrier_fee(entry.conveyance, entry.crossing, entry.prepaid, cbp)
    if entry.conveyance in fees.PRIVATE:
        rule = ("$%s on the first arrival of the calendar year, covering every arrival that year (a decal; %s, %s); "
                "arrival %d of the year is charged $%s" % (format(fee.per_arrival, ",.2f"), fee.cited, fee.year,
                                                            entry.crossing, format(amount, ",.2f")))
    elif fee.prepaid_only and not entry.prepaid:
        rule = "$%s per arrival, %s; %s" % (format(fee.per_arrival, ",.2f"), fee.year, fee.cited)
    else:
        rule = ("$%s per arrival until the calendar year's fees reach $%s%s (%s, %s); arrival %d of the year is "
                "charged $%s" % (format(fee.per_arrival, ",.2f"), format(fee.limit, ",.2f"),
                                 ", prepaid" if fee.prepaid_only else "", fee.cited, fee.year, entry.crossing,
                                 format(amount, ",.2f")))
    return Step("fee", label, rule, amount, fees.CBP_RULE, per="arrival")


def prior_notice_step(entry):
    by = entry.conveyance if entry.conveyance in fees.PRIOR_NOTICE_HOURS else entry.transport
    if by in fees.PRIOR_NOTICE_HOURS:
        when = "at least %d hours before arrival" % fees.PRIOR_NOTICE_HOURS[by]
    else:
        when = "at least 2 hours before arrival by road, 4 by rail"
    return Step("filing", "FDA prior notice", "required for food, no fee; confirmed by FDA %s and no more than 30 "
                "days before it through ACE, 21 CFR 1.279" % when, 0.0, fees.PRIOR_NOTICE_RULE)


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
    return entry_type_notes(entry, value, schedule) + arrival_notes(entry)


CONVEYANCE_NAMES = {"rail": "railroad car", "lakes vessel": "Great Lakes or Cascadia vessel",
                    "barge": "barge or bulk carrier", "lakes barge": "Great Lakes or Cascadia barge"}


def arrival_notes(entry, aqi=fees.AQI_FISCAL_2027, cbp=fees.CBP_FISCAL_2027):
    """The arrival fees the carrier pays when this entry does not bear them, or the one it leaves to the carrier."""
    if entry.conveyance != "carrier":
        other = {"aphis": "cbp", "cbp": "aphis"}.get(entry.carrier_fees)
        if other is None or entry.conveyance == "aircraft" or entry.conveyance in fees.PRIVATE or \
                fees.waived(exemption(entry), other):
            return []
        if entry.carrier_fees == "aphis":
            fee = cbp[entry.conveyance]
            return ["CBP also charges the %s a user fee of $%s an arrival (%s). The carrier pays it; choose both fees "
                    "if its freight invoice passes it on." % (CONVEYANCE_NAMES.get(entry.conveyance, entry.conveyance),
                                                              format(fee.per_arrival, ",.2f"), fee.cited)]
        return ["APHIS also charges the %s an inspection fee of $%s an arrival (%s). The carrier pays it; choose both "
                "fees if its freight invoice passes it on." % (
                    CONVEYANCE_NAMES.get(entry.conveyance, entry.conveyance),
                    format(aqi[entry.conveyance].per_arrival, ",.2f"), aqi[entry.conveyance].cited)]
    kinds = [k for k, by in fees.CONVEYANCE_TRANSPORT.items() if by == entry.transport]
    if not kinds:
        return []
    inspected = [k for k in kinds if k in aqi and "barge" not in k]     # a barge pays APHIS what a vessel pays
    amounts = "; ".join("$%s %s %s" % (format(aqi[k].per_arrival, ",.2f"), "an" if k == "aircraft" else "a",
                                         CONVEYANCE_NAMES.get(k, k)) for k in inspected)
    shared = ["$%s a %s" % (format(cbp[k].per_arrival, ",.2f"), CONVEYANCE_NAMES.get(k, k))
              for k in kinds if k in cbp and k not in fees.PRIVATE and "lakes" not in k and k != "barge"]
    tail = (" CBP charges its own user fee too (%s, up to a yearly limit)." % "; ".join(shared)) if shared else ""
    if "barge" in kinds:
        barge = cbp["barge"]
        tail += (" A barge or bulk carrier from Canada or Mexico pays CBP $%s an arrival instead, up to $%s a "
                 "year." % (format(barge.per_arrival, ",.2f"), format(barge.limit, ",.2f")))
    private = [k for k in kinds if k in fees.PRIVATE]
    if private:
        tail += (" A %s pays CBP $%s once a calendar year, on its first arrival, and APHIS nothing." % (
            private[0], format(cbp[private[0]].per_arrival, ",.2f")))
    return ["APHIS charges an inspection fee on each arrival of the conveyance (%s, %s), whatever it carries.%s "
            "The carrier pays and usually passes them on in the freight, so they are not on this worksheet; choose "
            "the conveyance to charge them here." % (amounts, aqi[inspected[0]].year, tail)]


def entry_type_notes(entry, value, schedule):
    if entry.entry_type != "formal":
        return ["Some goods must be entered formally whatever their value, for example under a quota; the "
                "program does not check this."]
    if value > fees.INFORMAL_LIMIT or entry.fee_exempt:
        return []
    return ["At $%s or less an informal entry may be possible. Filed electronically, its processing fee would be "
            "$%.2f instead of $%.2f." % (format(int(fees.INFORMAL_LIMIT), ","), schedule.informal["informal automated"],
                                        fees.merchandise_processing(value, schedule))]
