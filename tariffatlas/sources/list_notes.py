"""USITC Harmonized Tariff Schedule: the code lists behind the product-list duties of chapter 99.

A product-list heading does not name its goods itself. Heading 9903.82.02 says "articles of aluminum, of
steel or of copper ... as provided for in subdivisions (c)(i)-(v) of U.S. note 16"; the codes are in the note.
Twenty-two such lists are read here, each tied to the heading that charges its duty:

    note 16(c)(i)-(v)  9903.82.02  Section 232: articles of aluminum, steel and copper and their derivatives
    note 33(b)         9903.94.01  Section 232: passenger vehicles and light trucks
    note 33(g)         9903.94.05  Section 232: parts of passenger vehicles and light trucks
    note 20(b)         9903.88.01  Section 301, China, list 1
    note 20(d)         9903.88.02  Section 301, China, list 2
    note 20(f)         9903.88.03  Section 301, China, list 3
    note 20(s)(i)      9903.88.15  Section 301, China, list 4A
    note 37(b)         9903.76.01  Section 232: softwood timber and lumber
    note 37(d)         9903.76.02  Section 232: upholstered wooden furniture
    note 37(f)         9903.76.03  Section 232: kitchen cabinets and vanities and their parts
    note 38(b)         9903.74.01  Section 232: medium- and heavy-duty vehicles
    note 38(c)         9903.74.02  Section 232: buses
    note 38(i)         9903.74.08  Section 232: parts of medium- and heavy-duty vehicles
    note 39(b)         9903.79.01  Section 232: semiconductor articles (with technical parameters)
    note 40(c)         9903.04.60  Section 232: patented pharmaceutical articles
    note 31(b)-(j)     9903.91.01-.08 and .11  Section 301, China, the 2024 increases (nine headings)

The notes print most lists as rows of codes run together without spaces, in one to five columns:
"7216.21.007216.10.0072157214" is 7216.21.00, 7216.10.00, 7215 and 7214. A code may have 4, 6, 8 or 10
digits; `split_codes` reads a row only when exactly one way of cutting it gives whole codes. Note 31 numbers
some lists ("(1) 8541.42.00") and names a few codes inside a sentence (PROSE: "described in statistical
reporting number 6307.90.9870"); those are read as written.

Like notes 50 and 52 (sources/notes.py), the notes exist only in the chapter 99 PDF. `excerpt` cuts the lists
out of the PDF's text with the sentence that introduces each, the sentence that narrows a list where the note
has one (CONDITIONS) and the paragraph that says which other duties a list's goods are not subject to
(STACKING); that excerpt is stored (data/hts/notes_lists.txt) and `parse`, `conditions` and `not_subject_to`
read it.

Left out, and said so wherever the lists are used: list 3's products described in words (note 20(g)), the
exclusions USTR granted product by product (note 20(vvv) and (www)), the conditions some older lists carry (a
metal share of at least 15% by weight outside chapters 72, 73, 74 and 76), and the headings whose note names
goods by a condition the codes cannot show or that had not started on the schedule's date (UNREAD).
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
    ("37b", "9903.76.01", "37", "(b)", "Softwood timber and lumber",
     "(b) The rates of duty set forth in heading 9903.76.01", "(c) Heading 9903.76.02 provides"),
    ("37d", "9903.76.02", "37", "(d)", "Upholstered wooden furniture",
     "(d) The rates of duty set forth in headings 9903.76.02", "(e) Except for as provided by heading 9903.76.04"),
    ("37f", "9903.76.03", "37", "(f)", "Kitchen cabinets and vanities and their parts",
     "(f) Except for as provided by heading 9903.76.04, the rates", "(g) Heading 9903.76.04 applies"),
    ("38b", "9903.74.01", "38", "(b)", "Medium- and heavy-duty vehicles",
     "(b) The rate of duty set forth in heading 9903.74.01", "(c) Heading 9903.74.02 applies"),
    ("38c", "9903.74.02", "38", "(c)", "Buses and other vehicles of heading 8702",
     "(c) Heading 9903.74.02 applies", "(d) Heading 9903.74.03 applies"),
    ("38i", "9903.74.08", "38", "(i)", "Parts of medium- and heavy-duty vehicles",
     "(i) Subject to a manufacturer", "(j) Heading 9903.74.09 applies"),
    ("39b", "9903.79.01", "39", "(b)", "Semiconductor articles",
     "(b) For the purposes of this note, “semiconductor articles”", "To be included within the definition"),
    ("40c", "9903.04.60", "40", "(c)", "Patented pharmaceutical articles",
     "(c) The headings provided in subdivision (a) of this note", "For the purposes of this note:"),
    ("31b", "9903.91.01", "31", "(b)", "Products of China, 2024 increase, 25%",
     "(b) Heading 9903.91.01 applies", "(c) Heading 9903.91.02 applies"),
    ("31c", "9903.91.02", "31", "(c)", "Products of China, 2024 increase, 50% (solar cells and modules)",
     "(c) Heading 9903.91.02 applies", "(d) Heading 9903.91.03 applies"),
    ("31d", "9903.91.03", "31", "(d)", "Products of China, 2024 increase, 100% (electric vehicles, syringes)",
     "(d) Heading 9903.91.03 applies", "(e) Heading 9903.91.04 applies"),
    ("31e", "9903.91.04", "31", "(e)", "Products of China, 2024 increase, disposable face masks (2025 only)",
     "(e) Heading 9903.91.04 applies", "(f)"),
    ("31f", "9903.91.05", "31", "(f)(i)", "Products of China, 2024 increase, 50% (polysilicon, wafers and semiconductors)",
     "(i) Heading 9903.91.05 applies", "(ii) The additional rate of duty under heading 9903.91.05"),
    ("31g", "9903.91.06", "31", "(g)", "Products of China, 2024 increase, 25% (natural graphite, magnets, batteries)",
     "(g) Heading 9903.91.06 applies", "(h) Heading 9903.91.07 applies"),
    ("31h", "9903.91.07", "31", "(h)", "Products of China, 2024 increase, 50% (respirators and face masks)",
     "(h) Heading 9903.91.07 applies", "(i) Heading 9903.91.08 applies"),
    ("31i", "9903.91.08", "31", "(i)", "Products of China, 2024 increase, 100% (medical gloves)",
     "(i) Heading 9903.91.08 applies", "(j) Heading 9903.91.11 applies"),
    ("31j", "9903.91.11", "31", "(j)", "Products of China, 2024 increase, 25% (tungsten)",
     "(j) Heading 9903.91.11 applies", "(k)"),
)
# Lists whose codes are named inside a sentence rather than printed as rows: every code in the section counts,
# except the chapter 99 heading the sentence names.
PROSE = frozenset(["31e", "31h", "31i"])

# The sentence of a note that narrows a list: goods on the codes that the heading does not charge, or charges
# only when a fact the code cannot show is true. (list keys, note, first line starts with, the line after it)
CONDITIONS = (
    (("33b",), "33", "(c) Heading 9903.94.02 applies to:", "(d) Heading 9903.94.03 applies"),
    (("37f",), "37", "(g) Heading 9903.76.04 applies", "(h) Except for as provided by heading 9903.76.04"),
    (("38b",), "38", "(e) Heading 9903.74.05 applies", "(f) Heading 9903.74.06 applies"),
    (("38i",), "38", "(l) Heading 9903.74.11 applies", "39."),
    (("39b",), "39", "To be included within the definition", "For the purposes of this note, total processing"),
    (("40c",), "40", "(d) Heading 9903.04.60 applies", "(e) Heading 9903.04.61 applies"),
)

# The paragraph that ends "... except that entries of <these goods> shall not be subject to:" followed by the
# other headings whose duties they do not pay. (list keys, note, first line starts with, the line after it)
STACKING = (
    (("33b",), "33", "(a) Except as provided for in headings 9903.94.02", "(b) The rates of duty set forth"),
    (("33g",), "33", "(f) Except as provided for in heading 9903.94.06", "(g) Subject to a manufacturer"),
    (("38b", "38c"), "38", "(a) Except as provided for in headings 9903.74.03", "(b) The rate of duty set forth"),
    (("38i",), "38", "(h) Except as provided for in headings 9903.74.10", "(i) Subject to a manufacturer"),
    (("39b",), "39", "(a) Except as provided for in headings 9903.79.02", "(b) For the purposes of this note"),
)

# Product-list headings of the same actions that are not read as code lists, with why. Each is listed in
# DATA.md and HOW_IT_WORKS.md; none is guessed.
UNREAD = (
    ("9903.74.09", "38(j)", "parts of any code certified by the importer for use in US truck production or repair; "
                            "a condition on the use, not a code list"),
    ("9903.91.12", "31(k)", "intermodal chassis and their parts under three codes, described in words; not started "
                            "on the schedule's date (January 10, 2027) and its rate is not a single number"),
    ("9903.91.14", "31(l)", "ship-to-shore gantry cranes of 8426.19.00 described in words, also of other countries "
                            "with Chinese parts or owners; not started on the schedule's date (January 10, 2027)"),
)

NOTE_START = {"16": r"16\. \(a\)", "20": r"20\. \(a\)", "31": r"31\. \(a\)", "33": r"33\. \(a\)",
              "37": r"37\.$", "38": r"38\.$", "39": r"39\.$", "40": r"40\.$"}
MARK = re.compile(r"^== (\w+) (9903\.\d\d\.\d\d) note (\d+)(\S+) ==$")
SIDE_MARK = re.compile(r"^== (condition|stacking) ([\w ]+) note (\d+)(\S+) ==$")
CODE_ROW = re.compile(r"^[\d.]+$")
NUMBERED = re.compile(r"^\(\d+\) (\d{4}\.\d\d\.\d\d(?:\d\d)?)$")
IN_WORDS = re.compile(r"\b\d{4}\.\d\d\.\d\d(?:\d\d)?\b")
TOKEN = re.compile(r"\d{4}(?:\.\d\d(?:\.\d\d(?:\d\d)?)?)?")
HEADING_RANGE = re.compile(r"(9903\.\d\d)\.(\d\d)(?:\s*[–-]\s*9903\.\d\d\.(\d\d))?")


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


def _starts(line, prefix):
    """Whether a line starts with prefix, also when the note's number comes first ("33. (a) Except ...")."""
    return line.startswith(prefix) or re.sub(r"^\d+\. ", "", line).startswith(prefix)


def _section(lines, note, first, after, what):
    top = next((i for i, line in enumerate(lines) if re.match(NOTE_START[note], line)), None)
    if top is None:
        raise ListError("U.S. note %s not found" % note)
    start = next((i for i in range(top, len(lines)) if _starts(lines[i], first)), None)
    if start is None:
        raise ListError("%s of note %s not found" % (what, note))
    end = next((i for i in range(start + 1, len(lines)) if _starts(lines[i], after)), None)
    if end is None:
        raise ListError("the end of %s of note %s not found" % (what, note))
    return lines[start:end]


def excerpt(text):
    """The lists from the text of the chapter 99 PDF, each under a line "== key heading note N(sub) ==", with the
    sentence that introduces it and without page headers and footers; then each condition under "== condition
    keys note N(sub) ==" and each stacking paragraph under "== stacking keys note N(sub) ==" ."""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and not FURNITURE.match(line)]
    out = []
    for key, heading, note, sub, _, first, after in LISTS:
        out.append("== %s %s note %s%s ==" % (key, heading, note, sub))
        out += _section(lines, note, first, after, "subdivision %s" % sub)
    for kind, table in (("condition", CONDITIONS), ("stacking", STACKING)):
        for keys, note, first, after in table:
            found = _section(lines, note, first, after, "the %s of %s" % (kind, "/".join(keys)))
            sub = re.match(r"^(?:\d+\. )?(\([a-z]+\))", found[0])
            out.append("== %s %s note %s%s ==" % (kind, " ".join(keys), note, sub.group(1) if sub else "(b)"))
            out += found
    return "\n".join(out) + "\n"


def _flat(lines):
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def parse(text):
    """Rows (list_key, heading, note, subdivision, title, entry, hts_prefix, quote) of the stored excerpt.

    entry is the code as printed, hts_prefix its digits; quote is the sentence that introduces the list, up to
    the first list row (for a list named in words, PROSE, the whole subdivision). Within note 16 the sub-list
    titles ("(iii) Articles of steel:") are kept in title."""
    titles = {key: what for key, _, _, _, what, _, _ in LISTS}
    rows, current, lead, title, section = [], None, [], "", []

    def add(entries, quote):
        key, heading, note, sub = current
        for entry in entries:
            rows.append(dict(list_key=key, heading=heading, note=note, subdivision=sub,
                             title=title or titles[key], entry=entry, hts_prefix=entry.replace(".", ""),
                             quote=quote))

    def close():
        if current is not None and current[0] in PROSE:
            add([c for c in IN_WORDS.findall(" ".join(section)) if not c.startswith("9903.")], _flat(section))

    for line in text.splitlines():
        mark = MARK.match(line)
        if mark or line.startswith("== "):
            close()
            current, lead, title, section = (mark.groups() if mark else None), [], "", []
            continue
        if current is None:
            continue
        if current[0] in PROSE:
            section.append(line)
            continue
        numbered = NUMBERED.match(line)
        if CODE_ROW.match(line) or numbered:
            quote = _flat(lead).split(" [Compiler")[0]
            add([numbered.group(1)] if numbered else split_codes(line), quote)
        elif current[0] == "16c" and re.match(r"^\((?:i|ii|iii|iv|v)\) [A-Z]", line):
            title = line.rstrip(":")
        elif not any(r["list_key"] == current[0] for r in rows[-1:]):
            lead.append(line)
    close()
    return rows


def _sides(text, kind):
    """{list key: text of its section of this kind} from the stored excerpt."""
    out, keys, lines = {}, None, []
    for line in text.splitlines() + ["== end =="]:
        if line.startswith("== "):
            if keys:
                for key in keys:
                    out[key] = _flat(lines)
            side = SIDE_MARK.match(line)
            keys = side.group(2).split() if side and side.group(1) == kind else None
            lines = []
        elif keys:
            lines.append(line)
    return out


def conditions(text):
    """{list key: the note's sentence that narrows the list}, quoted from the stored excerpt."""
    return _sides(text, "condition")


def not_subject_to(text):
    """{list key: [headings]}: the headings whose duties the goods of a list are not subject to, read from the
    words after "shall not be subject to:" in its stacking paragraph. A range "9903.82.04–9903.82.26" is
    written out heading by heading."""
    out = {}
    for key, words in _sides(text, "stacking").items():
        if "shall not be subject to:" not in words:
            raise ListError("the stacking paragraph of %s has no 'shall not be subject to:'" % key)
        named = []
        for prefix, low, high in HEADING_RANGE.findall(words.split("shall not be subject to:", 1)[1]):
            named += ["%s.%02d" % (prefix, n) for n in range(int(low), int(high or low) + 1)]
        out[key] = sorted(set(named))
    return out
