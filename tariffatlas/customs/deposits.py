"""Which cash deposit rate a shipment under an AD/CVD order pays, by who made and who sold the goods.

Commerce sets rates company by company, and every final results notice repeats the order in which CBP
applies them (here from the cash deposit section of the 2024-2025 review of CTL plate from Korea):

    (1) a company covered by the review pays the rate the review gave it;
    (2) a producer or exporter not covered by this review but covered in an earlier segment keeps the
        rate of the most recently completed segment in which it took part;
    (3) if the exporter has no rate of its own but the producer does, the producer's rate applies;
    (4) everyone else pays the all-others rate (in a non-market economy such as China, the rate of the
        country-wide entity).

Rules (1) and (2) are one query: the newest notice that names the company (deposit_rates_for_case.sql),
in its rate table or in the appendix that lists the companies a review did not examine one by one. Those
companies were covered by the review all the same: they pay the rate it set for them (usually the average of
the examined companies' margins), not the all-others rate of the investigation.
In a non-market economy the tables name exporter and producer pairs, and a separate rate belongs to the
pair: an exporter selling goods made by a producer it is not listed with pays the country-wide rate.
"""
from dataclasses import dataclass

from ..tariff_book import company_key

ALL_OTHERS = "All others"
KINDS = ("antidumping", "countervailing")


class DepositError(ValueError):
    """The company chosen cannot be looked up; the message is for the user."""


@dataclass(frozen=True)
class Pick:
    """The deposit rate found for a company under one order."""
    case_number: str
    company: str                # as chosen
    rate: float                 # percent of value, or dollars per kilogram (see unit); None when none is stored
    unit: str
    found_as: str               # the row that gave it: the company's label, or the all-others basis
    fallback: bool              # True when the all-others (or country-wide) rate applies
    why: str                    # one sentence for the worksheet
    document_number: str = ""
    document_title: str = ""
    document_date: str = ""
    url: str = ""
    kind: str = ""              # the row's kind: company, or appendix (named in a review's list of companies not
                                # examined one by one, at that review's rate for them); '' for a fall-back
    quote: str = ""             # the table row, sentence or appendix item that gives the rate, as printed
    paragraph: str = ""         # the heading it is printed under

    @property
    def usable(self):
        """Whether the rate can be filled in as a share of value."""
        return self.rate is not None and self.unit == "percent"


def _pair(company):
    """('exporter', 'producer') from a choice: 'Exporter | Producer', or one company for either."""
    exporter, _, producer = (company or "").partition("|")
    return exporter.strip(), producer.strip()


def _period(row):
    if row.period_start and row.period_end:
        return "%s %s to %s" % ("period of review" if row.segment == "review" else "period of investigation",
                                row.period_start, row.period_end)
    return "the %s" % ("review" if row.segment == "review" else "investigation")


def printed(row):
    """Where a notice prints the rate, for the worksheet: 'notice 2021-09318, under "Appendix": "..."'."""
    if not row.quote:
        return ""
    return "Notice %s%s: \u201c%s\u201d" % (row.document_number, ", under \u201c%s\u201d" % row.paragraph
                                         if row.paragraph else "", row.quote)


def _examined_in(row):
    return "review" if row.segment == "review" else "investigation"


def _segment(row):
    return "final results of the review" if row.segment == "review" else "order (or final determination)"


def find(book, case_number, company):
    """Pick for one company under one order. company: a label from the case's list ('Exporter' or
    'Exporter | Producer'), the word 'All others', or any exporter and producer typed in that form."""
    if not case_number:
        raise DepositError("Give the case number of the order before choosing a producer or exporter.")
    rows = book.deposit_rates(case_number)
    exporter, producer = _pair(company)
    if not exporter:
        raise DepositError("Name the exporter (and the producer, after a | sign) or choose All others.")
    wanted_exporter, wanted_producer = company_key(exporter), company_key(producer) if producer else ""
    if exporter.casefold() != ALL_OTHERS.casefold():
        singles = {r.company_key: r for r in rows if not r.producer}
        pairs = {r.company_key: r for r in rows if r.producer}
        row = None
        if wanted_producer and wanted_exporter + "|" + wanted_producer in pairs:
            row = pairs[wanted_exporter + "|" + wanted_producer]
            how = ("the rate the %s set for the companies it did not examine one by one (its list of them names "
                   "this exporter and producer pair)" % _examined_in(row) if row.kind == "appendix" else
                   "the rate of this exporter and producer pair")
        elif wanted_exporter in singles:
            row = singles[wanted_exporter]
            how = ("the rate the %s set for the companies it did not examine one by one (its appendix lists "
                   "this company among them)" % _examined_in(row) if row.kind == "appendix" else
                   "the company's own rate")
        elif not producer and not singles and any(key.startswith(wanted_exporter + "|") for key in pairs):
            raise DepositError("Under %s a rate belongs to an exporter and producer pair. Choose the pair, or "
                               "type the exporter and the producer as 'Exporter | Producer'." % case_number)
        elif wanted_producer and wanted_producer in singles:
            row = singles[wanted_producer]
            how = "the producer's rate, because the exporter has none of its own"
            if row.kind == "appendix":
                how += (" (the rate for the companies the %s did not examine, whose appendix lists the producer)"
                        % _examined_in(row))
        if row is not None:
            why = "%s: %s from the %s published %s (%s)." % (row.label, how, _segment(row), row.document_date,
                                                           _period(row))
            listed = book.appendix_notices(case_number)
            later = [r for r in rows if r.kind == "non-selected" and r.document_number not in listed and
                     (r.period_end or r.document_date) > (row.period_end or row.document_date)]
            if later:
                # A later review that did not examine the company may still have covered it, at the rate for
                # the companies not selected. When that notice's appendix was read, the company is not on it
                # (or this row would be the later one); when it was not, the worksheet says so.
                why += (" A later review (published %s) set %g%% for the companies it did not examine one by one; "
                        "if %s is listed in that notice, that rate applies instead." % (
                            later[0].document_date, later[0].rate, row.exporter))
            if row.quote:
                why += " " + printed(row) + "."
            return Pick(case_number, company, row.rate, row.unit, row.label, False, why,
                        row.document_number, row.document_title, row.document_date, row.url, row.kind,
                        row.quote, row.paragraph)
    others = book.all_others(case_number)
    lead = ("The" if exporter.casefold() == ALL_OTHERS.casefold() else
            "No company-specific rate is stored for %s%s under %s, so the" % (
                exporter, " with producer %s" % producer if producer else "", case_number))
    if others is None:
        return Pick(case_number, company, None, "", "", True,
                    "%s rate for all others applies, but no stored notice of %s states it: type the rate."
                    % (lead, case_number))
    basis = "%s rate" % others.basis if "wide" in others.basis else "all-others rate"
    amount = "%g%%" % others.rate if others.unit == "percent" else "$%g per kilogram" % others.rate
    why = "%s %s applies: %s, from the %s published %s." % (lead, basis, amount, _segment(others),
                                                          others.document_date)
    if others.quote:
        why += " " + printed(others) + "."
    return Pick(case_number, company, others.rate, others.unit, others.basis, True, why,
                others.document_number, others.document_title, others.document_date, others.url, "",
                others.quote, others.paragraph)


def choices(book, case_number):
    """(rates, all others) to offer for one order: [DepositRate] and AllOthers or None."""
    if not case_number:
        return [], None
    return book.deposit_rates(case_number), book.all_others(case_number)
