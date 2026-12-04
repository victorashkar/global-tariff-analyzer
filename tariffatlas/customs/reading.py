"""Turns text typed in a form or read from a CSV row into an Entry, with one message per problem."""
import csv
import io
import math

from . import rates, valuation
from .entry import Entry, EntryError

MONEY = ("price", "freight", "insurance", "inland_freight", *valuation.ADDITIONS, "first_sale")
COLUMNS = ("origin", "price", "terms", "freight", "insurance", "inland_freight", *valuation.ADDITIONS, "first_sale",
           "rate", "quantity", "transport", "fee_exempt", "product_lists", "exception", "two_headings",
           "antidumping", "countervailing", "entry_type")
DEPOSITS = ("antidumping", "countervailing")
REQUIRED = ("origin", "price", "rate")
YES = {"yes", "y", "true", "1", "on"}
NO = {"", "no", "n", "false", "0"}
MAX_ROWS = 2000
MAX_AMOUNT = 1e12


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


def read_entry(fields):
    """fields: {column: text}. Raises ReadingError."""
    text = {name: (fields.get(name) or "").strip() for name in COLUMNS}
    problems = []

    def attempt(function, *args):
        try:
            return function(*args)
        except (EntryError, rates.RateError, valuation.ValuationError) as exc:
            problems.append(str(exc))
            return None

    for name in REQUIRED:
        if not text[name] and name != "rate":            # the rate reader has its own message
            problems.append("%s is missing." % name.capitalize())
    money = {name: attempt(number, text[name], name.replace("_", " ").capitalize())
             for name in MONEY if text[name]}
    quantity = attempt(number, text["quantity"], "Quantity") if text["quantity"] else None
    deposits = {name: attempt(number, text[name].rstrip("%"), "The %s rate" % name)
                for name in DEPOSITS if text[name]}
    rate = attempt(rates.parse, text["rate"])
    exempt = text["fee_exempt"].lower()
    if exempt not in YES | NO:
        problems.append("Fee exempt must be yes or no, not %r." % text["fee_exempt"])
    if problems:
        raise ReadingError(problems)
    sale = attempt(lambda: valuation.Sale(terms=text["terms"].upper() or "FOB", **money))
    if sale is None:
        raise ReadingError(problems)
    entry = attempt(lambda: Entry(
        origin=text["origin"].upper(), sale=sale, rate=rate, quantity=quantity,
        transport=text["transport"].lower() or "ocean", fee_exempt=exempt in YES,
        product_lists=tuple(text["product_lists"].replace(";", " ").split()),
        exception=text["exception"] or None, two_headings=text["two_headings"].lower() or "largest",
        entry_type=" ".join(text["entry_type"].lower().split()).replace("cbp", "CBP") or "formal",
        **{name: rate / 100 for name, rate in deposits.items()}))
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
