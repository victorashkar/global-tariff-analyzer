"""USITC change records of the Harmonized Tariff Schedule: which 8-digit lines a revision deleted, added or
redesignated, and when.

Every edition of the schedule comes with a change record, a table of "Item changed / Nature of change / Effective
date / Source". It is the schedule's own history of its numbers:

    8708.29.2000 Deleted 2004/12/18 P.L. 108-429
    8708.29.2100 Added 2004/12/18 P.L. 108-429
    1901.90.38 Redesignated as 1901.90.60 January 1, 2017 PP 9549
    8507.80.41  Added  January 27, 2022  PP 10326

The table of Section C of USMCA Annex 4-B names US lines of an older schedule, and 33 of them are no longer lines
today. The concordance of warehouse/seeds/section_c_concordance.csv follows each one through the records stored
here, one step a row, each row quoting the entries it rests on; tests/test_section_c_concordance.py holds every
quote to the stored text with `entries`.

A record says that a line was deleted and others added, not where the goods of the old line went. That is read
from the words of the lines in the editions before and after (named in the seed's description columns); where a
record says "Redesignated as" it says it itself. Older records write a line with its statistical suffix
(8708.29.2000 for 8708.29.20), newer ones with 8 digits: `entries` reads both.
"""
import re

from . import http

# The four records the concordance cites, oldest first: key -> where it is published and what it covers.
RECORDS = {
    "2005_supplement_1": {
        "title": "Harmonized Tariff Schedule of the United States (2005), Supplement 1: Change Record, 17th Edition",
        "url": "https://www.usitc.gov/publications/docs/tata/hts/bychapter/0510chgs.pdf"},
    "2007_basic": {
        "title": "Harmonized Tariff Schedule of the United States (2007): Change Record, 19th Edition",
        "url": "https://www.usitc.gov/publications/docs/tata/hts/bychapter/0700chgs.pdf"},
    "2017_basic": {
        "title": "Harmonized Tariff Schedule of the United States, Basic Edition (2017): Change Record",
        "url": "https://hts.usitc.gov/reststop/file?release=basicCorrections2&filename=Change%20Record"},
    "2022_basic": {
        "title": "Harmonized Tariff Schedule of the United States (2022): Change Record",
        "url": "https://hts.usitc.gov/reststop/file?release=2022HTSABasic&filename=Change%20Record"},
}
FOLDER = ("hts", "change_records")
# An entry: the item changed (a heading, a subheading, an 8-digit line or a 10-digit number), then its nature.
ENTRY = re.compile(r"^(?P<item>\d{4}(?:\.\d{2}){1,2}(?:\.?\d{2,4})?),?\s+(?P<nature>\S.*?)\s*$")


def fetch(key):
    """The PDF of one record, as bytes. www.usitc.gov refuses the project's user agent, so Python's default one
    is sent (see http.get)."""
    return http.get(RECORDS[key]["url"], timeout=120, agent=None)


def pdf_text(data):
    """The text of a record as pypdf reads it, page after page, with the no-break spaces of the 2022 record as
    plain spaces: the stored form."""
    import io
    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages).replace("\xa0", " ")


def line_of(item):
    """The 8-digit line an entry is about, in digits, or '' for a heading or subheading:
    '8708.29.2000' -> '87082920', '8421.39.40' -> '84213940', '2202.90' -> ''."""
    digits = item.replace(".", "")
    return digits[:8] if len(digits) >= 8 else ""


def entries(text, line):
    """[(item as printed, nature, the whole printed entry)] of the record's text about one 8-digit line (digits or
    dotted), its 10-digit numbers included: '8708.29.20' finds '8708.29.2000 Deleted 2004/12/18 P.L. 108-429'.
    The whole entry is the line of text, spaces as stored, for a quote to be found in it word for word."""
    wanted = line.replace(".", "")
    out = []
    for raw in text.splitlines():
        match = ENTRY.match(raw.strip())
        if match and line_of(match.group("item")) == wanted:
            out.append((match.group("item"), match.group("nature"), raw.strip()))
    return out


def deleted(nature):
    """Does the nature of change take the line out of the schedule (deleted, or redesignated as another)?"""
    return bool(re.match(r"(?i)(deleted|redesignated as)\b", nature))


def added(nature):
    return bool(re.match(r"(?i)added\b", nature))
