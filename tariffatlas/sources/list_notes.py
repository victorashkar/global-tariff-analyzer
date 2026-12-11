"""USITC Harmonized Tariff Schedule: the code lists behind the product-list duties of chapter 99.

A product-list heading does not name its goods itself. Heading 9903.82.02 says "articles of aluminum, of
steel or of copper ... as provided for in subdivisions (c)(i)-(v) of U.S. note 16"; the codes are in the note.
Seven such lists are read here, each tied to the heading that charges its duty:

    note 16(c)(i)-(v)  9903.82.02  Section 232: articles of aluminum, steel and copper and their derivatives
    note 33(b)         9903.94.01  Section 232: passenger vehicles and light trucks
    note 33(g)         9903.94.05  Section 232: parts of passenger vehicles and light trucks
    note 20(b)         9903.88.01  Section 301, China, list 1
    note 20(d)         9903.88.02  Section 301, China, list 2
    note 20(f)         9903.88.03  Section 301, China, list 3
    note 20(s)(i)      9903.88.15  Section 301, China, list 4A

The notes print each list as rows of codes run together without spaces, in two to four columns:
"7216.21.007216.10.0072157214" is 7216.21.00, 7216.10.00, 7215 and 7214. A code may have 4, 6, 8 or 10
digits; `split_codes` reads a row only when exactly one way of cutting it gives whole codes.

Like notes 50 and 52 (sources/notes.py), the notes exist only in the chapter 99 PDF. `excerpt` cuts the seven
lists out of the PDF's text with the sentence that introduces each; that excerpt is stored
(data/hts/notes_lists.txt) and `parse` reads it into one row per code.

Left out, and said so wherever the lists are used: list 3's products described in words (note 20(g)), the
exclusions USTR granted product by product (note 20(vvv) and (www)), and the conditions some lists carry
(a metal share of at least 15% by weight outside chapters 72, 73, 74 and 76; vehicles of note 33(b) that are
not passenger vehicles or light trucks go to heading 9903.94.02).
"""
import re

from .notes import FURNITURE

# (key, heading, note, subdivision, what, first line starts with, the line after the list starts with)
LISTS = (
    ("16c", "9903.82.02", "16", "(c)(i)-(v)", "Articles of aluminum, steel and copper and their derivatives",
     "(c) Headings 9903.82.02", "(vi) Derivative aluminum articles:"),
    ("33b", "9903.94.01", "33", "(b)", "Passenger vehicles and light trucks",
     "(b) The rates of duty set forth in headings 9903.94.01", "(c) Heading 9903.94.02 applies to:"),
    ("33g", "9903.94.05", "33", "(g)", "Parts of passenger vehicles and light trucks",
     "(g) Subject to a manufacturer's import adjustment", "(h) Heading 9903.94.06 applies"),
    ("20b", "9903.88.01", "20", "(b)", "Products of China, list 1",
     "(b) Heading 9903.88.01 applies", "(c) For the purposes of heading 9903.88.02"),
    ("20d", "9903.88.02", "20", "(d)", "Products of China, list 2",
     "(d) Heading 9903.88.02 applies", "(e) For the purposes of heading 9903.88.03"),
    ("20f", "9903.88.03", "20", "(f)", "Products of China, list 3",
     "(f) Heading 9903.88.03 applies", "(g) For the purposes of heading 9903.88.04"),
    ("20s", "9903.88.15", "20", "(s)(i)", "Products of China, list 4A",
     "(i) all products of China that are classified in the following 8-digit", "(ii) the following products of China:"),
)
NOTE_START = {"16": "16. (a)", "20": "20. (a)", "33": "33. (a)"}
MARK = re.compile(r"^== (\w+) (9903\.\d\d\.\d\d) note (\d+)(\S+) ==$")
CODE_ROW = re.compile(r"^[\d.]+$")
TOKEN = re.compile(r"\d{4}(?:\.\d\d(?:\.\d\d(?:\d\d)?)?)?")


class ListError(ValueError):
    """The PDF text does not hold a list where this reader expects one."""


def split_codes(row):
    """The codes printed run together on one row, in order, or ListError when no cut, or more than one,
    gives whole codes."""
    ways = []

    def walk(at, found):
        if len(ways) > 1:
            return
        if at == len(row):
            ways.append(found)
            return
        for size in (12, 10, 7, 4):          # 1234.56.7890, 1234.56.78, 1234.56, 1234
            piece = row[at:at + size]
            if len(piece) == size and TOKEN.fullmatch(piece):
                walk(at + size, found + [piece])

    walk(0, [])
    if len(ways) != 1:
        raise ListError("%d ways to read the row %r" % (len(ways), row))
    return ways[0]


def excerpt(text):
    """The seven lists from the text of the chapter 99 PDF, each under a line "== key heading note N(sub) ==",
    with the sentence that introduces it and without page headers and footers."""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and not FURNITURE.match(line)]
    out = []
    for key, heading, note, sub, _, first, after in LISTS:
        top = next((i for i, line in enumerate(lines) if line.startswith(NOTE_START[note])), None)
        if top is None:
            raise ListError("U.S. note %s not found" % note)
        start = next((i for i in range(top, len(lines)) if lines[i].startswith(first)), None)
        if start is None:
            raise ListError("note %s%s not found" % (note, sub))
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith(after)), None)
        if end is None:
            raise ListError("the end of note %s%s not found" % (note, sub))
        out.append("== %s %s note %s%s ==" % (key, heading, note, sub))
        out += lines[start:end]
    return "\n".join(out) + "\n"


def parse(text):
    """Rows (list_key, heading, note, subdivision, title, entry, hts_prefix, quote) of the stored excerpt.

    entry is the code as printed, hts_prefix its digits; quote is the sentence that introduces the list, up to
    the first list row. Within note 16 the sub-list titles ("(iii) Articles of steel:") are kept in title."""
    titles = {key: what for key, _, _, _, what, _, _ in LISTS}
    rows, current, lead, title = [], None, [], ""
    for line in text.splitlines():
        mark = MARK.match(line)
        if mark:
            current, lead, title = mark.groups(), [], ""
            continue
        if current is None:
            continue
        if CODE_ROW.match(line):
            key, heading, note, sub = current
            quote = re.sub(r"\s+", " ", " ".join(lead)).split(" [Compiler")[0]
            for entry in split_codes(line):
                rows.append(dict(list_key=key, heading=heading, note=note, subdivision=sub,
                                 title=title or titles[key], entry=entry, hts_prefix=entry.replace(".", ""),
                                 quote=quote))
        elif current[0] == "16c" and re.match(r"^\((?:i|ii|iii|iv|v)\) [A-Z]", line):
            title = line.rstrip(":")
        elif not any(r["list_key"] == current[0] for r in rows[-1:]):
            lead.append(line)
    return rows
