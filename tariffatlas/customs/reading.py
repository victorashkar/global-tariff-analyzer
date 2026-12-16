"""Turns text typed in a form or read from a CSV row into an Entry, with one message per problem."""
import csv
import datetime
import io
import math

from . import deposits as deposit_lookup
from . import fees, quota, rates, valuation
from .entry import Entry, EntryError

MONEY = ("price", "freight", "insurance", "inland_freight", *valuation.ADDITIONS, "first_sale")
COLUMNS = ("origin", "price", "terms", "freight", "insurance", "inland_freight", *valuation.ADDITIONS, "first_sale",
           "hts", "rate", "quantity", "transport", "fee_exempt", "product_lists", "exception", "two_headings",
           "claim", "condition_share",
           "antidumping", "countervailing", "antidumping_case", "countervailing_case", "antidumping_company",
           "countervailing_company", "entry_type",
           "filing", "conveyance", "prepaid", "crossing", "food", "arrival", "carrier_fees", "exempt",
           "entry_date", "quota_quarter_used", "quota_year_used", "quota_carried_in")
QUOTA_FIELDS = (("quota_quarter_used", "Quota used this quarter"), ("quota_year_used", "Quota used this year"),
                ("quota_carried_in", "Quota carried in"))
DEPOSITS = ("antidumping", "countervailing")
REQUIRED = ("origin", "price")
RATE_COLUMNS = ("hts", "rate")          # a file needs one of them; a row needs a code or a rate
YES = {"yes", "y", "true", "1", "on"}
NO = {"", "no", "n", "false", "0"}
MAX_ROWS = 2000
MAX_AMOUNT = 1e12


def exemption_key(text):
    """The key of fees.EXEMPTIONS typed in any case; unknown text is kept for the entry to reject by name."""
    found = {key.casefold(): key for key in fees.EXEMPTIONS}
    return found.get(" ".join(text.split()).casefold(), text.strip())


class ReadingError(ValueError):
    """Holds every problem found, so that the user can fix them in one go."""

    def __init__(self, problems):
        super().__init__(" ".join(problems))
        self.problems = problems


def number(text, name):
    cleaned = text.replace(",", "").replace("$", "").strip()
    try:
        value = float(cleaned)
    except ValueError:
        raise EntryError("%s must be a number, not %r." % (name, text))
    if not math.isfinite(value) or abs(value) > MAX_AMOUNT:
        raise EntryError("%s is out of range." % name)
    return value


def whole_number(text, name):
    value = number(text, name)
    if value != int(value):
        raise EntryError("%s must be a whole number, not %r." % (name, text))
    return int(value)


def condition_share(text):
    """The part (0 to 1) of the value stated to meet a stated condition, from a percent. Raises EntryError naming the
    field."""
    value = number(text.rstrip("%"), "Share meeting the condition")
    if not 0 <= value <= 100:
        raise EntryError("Share meeting the condition must be from 0 to 100 percent, not %r." % text)
    return value / 100


def entry_date(text):
    """datetime.date of a date typed as YYYY-MM-DD. Raises EntryError naming the field."""
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise EntryError("Date of entry must be written YYYY-MM-DD, for example 2026-02-17, not %r." % text)


def quota_typed(text):
    """quota.Typed of the national fill typed (as CBP reports it), or None when the used counts are blank, so that
    the fill is estimated. Raises EntryError."""
    if not any(text[name] for name, _ in QUOTA_FIELDS):
        return None
    if not (text["quota_quarter_used"] and text["quota_year_used"]):
        raise EntryError("Type both the quota used this quarter and used this year, as CBP reports them, or leave "
                         "all three quota fields blank to estimate them from Census's months.")
    counts = {}
    for name, label in QUOTA_FIELDS:
        if text[name]:
            counts[name] = whole_number(text[name], label)
            if counts[name] < 0:
                raise EntryError("%s cannot be below zero." % label)
    return quota.Typed(counts["quota_quarter_used"], counts["quota_year_used"], counts.get("quota_carried_in"))


def ordinary_rate(text, book):
    """(DutyRate, ScheduleRate or None, the code's rate when a typed rate overrides it).

    A typed rate wins; a code alone is looked up in the stored schedule. Raises RateError."""
    if not text["hts"]:
        return rates.parse(text["rate"]), None, None
    if book is None:
        raise rates.RateError("%s: the tariff schedule is not loaded here; type the rate." % rates.CODE_FIELD)
    found, schedule = rates.lookup(book, text["hts"], text["origin"].upper() or None)
    if not text["rate"]:
        return found, schedule, None
    return rates.parse(text["rate"]), schedule, found


def company_rate(book, case_number, company, kind):
    """deposits.Pick for the producer or exporter chosen under an order. Raises EntryError."""
    if book is None:
        raise EntryError("The %s deposit rate of a company needs the stored orders; type the rate." % kind)
    try:
        return deposit_lookup.find(book, case_number, company)
    except deposit_lookup.DepositError as exc:
        raise EntryError("%s: %s" % (kind.capitalize(), exc))


def read_entry(fields, book=None):
    """fields: {column: text}; book: the stored TariffBook, needed when a row gives an HTS code. Raises
    ReadingError."""
    text = {name: (fields.get(name) or "").strip() for name in COLUMNS}
    problems = []

    def attempt(function, *args):
        try:
            return function(*args)
        except (EntryError, rates.RateError, valuation.ValuationError) as exc:
            problems.append(str(exc))
            return None

    for name in REQUIRED:
        if not text[name]:
            problems.append("%s is missing." % name.capitalize())
    money = {name: attempt(number, text[name], name.replace("_", " ").capitalize())
             for name in MONEY if text[name]}
    quantity = attempt(number, text["quantity"], "Quantity") if text["quantity"] else None
    deposits = {name: attempt(number, text[name].rstrip("%"), "The %s rate" % name)
                for name in DEPOSITS if text[name]}
    picks = {}
    for name in DEPOSITS:
        if text[name + "_company"]:
            pick = attempt(company_rate, book, text[name + "_case"].upper(), text[name + "_company"], name)
            if pick is not None:
                picks[name] = pick
                if not text[name] and pick.usable:      # a typed rate wins over the stored one
                    deposits[name] = pick.rate
    looked = attempt(ordinary_rate, text, book)
    flags = {}
    for name, label in (("fee_exempt", "Fee exempt"), ("prepaid", "Prepaid"), ("food", "Food")):
        flags[name] = text[name].lower() in YES
        if text[name].lower() not in YES | NO:
            problems.append("%s must be yes or no, not %r." % (label, text[name]))
    crossing = attempt(whole_number, text["crossing"], "The crossing") if text["crossing"] else 1
    share = attempt(condition_share, text["condition_share"]) if text["condition_share"] else 1.0
    entered = attempt(entry_date, text["entry_date"]) if text["entry_date"] else None
    typed_fill = attempt(quota_typed, text)
    if problems:
        raise ReadingError(problems)
    sale = attempt(lambda: valuation.Sale(terms=text["terms"].upper() or "FOB", **money))
    if sale is None:
        raise ReadingError(problems)
    rate, schedule, overridden = looked
    entry = attempt(lambda: Entry(
        origin=text["origin"].upper(), sale=sale, rate=rate, quantity=quantity, schedule=schedule,
        rate_from="typed" if text["rate"] else "schedule", overridden=overridden,
        transport=text["transport"].lower() or "ocean", fee_exempt=flags["fee_exempt"],
        filing=text["filing"].lower() or "electronic", conveyance=text["conveyance"].lower() or "carrier",
        prepaid=flags["prepaid"], crossing=crossing, food=flags["food"], arrival=text["arrival"],
        carrier_fees=text["carrier_fees"].lower() or ("cbp" if text["conveyance"].lower() in fees.PRIVATE else "aphis"),
        exempt=exemption_key(text["exempt"]),
        product_lists=tuple(text["product_lists"].replace(";", " ").split()),
        exception=text["exception"] or None, two_headings=text["two_headings"].lower() or "largest",
        claim=text["claim"].lower() or "higher", condition_share=share,
        antidumping_case=text["antidumping_case"].upper(), countervailing_case=text["countervailing_case"].upper(),
        antidumping_pick=picks.get("antidumping"), countervailing_pick=picks.get("countervailing"),
        antidumping_typed=bool(text["antidumping"]), countervailing_typed=bool(text["countervailing"]),
        entry_type=" ".join(text["entry_type"].lower().split()).replace("cbp", "CBP") or "formal",
        entry_date=entered, quota_typed=typed_fill,
        **{name: share / 100 for name, share in deposits.items()}))
    if entry is None:
        raise ReadingError(problems)
    return entry


def without_blank(row, blank):
    """The row without its unnamed columns; "unnamed" holds whatever was written in them."""
    written = [(row.pop(key) or "").strip() for key in blank]
    if any(written):
        row["unnamed"] = [text for text in written if text]
    return row


def read_rows(raw):
    """[(line number, {column: text})] from CSV bytes or text. Raises ReadingError when it is not a usable table."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ReadingError(["The file is not UTF-8 text. Save it as CSV (UTF-8)."])
    if not raw.strip():
        raise ReadingError(["The file is empty."])
    if "\x00" in raw:                     # a binary or UTF-16 file; older csv modules raise on it
        raise ReadingError(["The file is not a readable CSV: it holds NUL bytes. Save it as CSV (UTF-8)."])
    reader = csv.DictReader(io.StringIO(raw), restkey="extra")
    header = [(name or "").strip().lower() for name in reader.fieldnames]
    missing = [name for name in REQUIRED if name not in header]
    if not any(name in header for name in RATE_COLUMNS):
        missing.append("rate or hts")
    if missing:
        raise ReadingError(["The first line must name the columns. Missing: %s." % ", ".join(missing)])
    repeated = sorted({name for name in header if name and header.count(name) > 1})
    if repeated:
        raise ReadingError(["The column %r appears twice." % repeated[0]])
    # A spreadsheet saved as CSV often ends each line with empty columns that have no name. Each gets a key no
    # column name can equal, so they do not count as repeated, and is then dropped from the row.
    blank = [(None, i) for i, name in enumerate(header) if not name]
    reader.fieldnames = [name or (None, i) for i, name in enumerate(header)]
    try:
        rows = [(reader.line_num, without_blank(row, blank)) for row in reader]
    except csv.Error as exc:
        raise ReadingError(["The file is not a readable CSV: %s." % exc])
    if not rows:
        raise ReadingError(["The file has a header and no shipments."])
    if len(rows) > MAX_ROWS:
        raise ReadingError(["The file has %d shipments; the limit is %d." % (len(rows), MAX_ROWS)])
    return rows
