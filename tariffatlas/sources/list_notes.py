"""USITC Harmonized Tariff Schedule: the code lists behind the product-list duties of chapter 99.

A product-list heading does not name its goods itself. Heading 9903.82.02 says "articles of aluminum, of
steel or of copper ... as provided for in subdivisions (c)(i)-(v) of U.S. note 16"; the codes are in the note.
Twenty-nine such lists are read here, each tied to the heading that charges its duty:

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
    note 43(c)(1)-(3)  9903.08.21  Section 232: drones, docking stations, heavy-drone parts (100%)
    note 43(c)(4)      9903.08.22  Section 232: drones without thermal imaging (25%)

and three whose note gives a condition the user has to state, since no code can show it (STATED):

    note 38(j)         9903.74.09  parts of any code certified for US truck production or repair, outside
                                   chapters 72, 73 and 76 and the codes of notes 38(i) and 33(g)
    note 31(k)(i)      9903.91.12  intermodal chassis of China under three codes (from January 10, 2027)
    note 31(l)(i)      9903.91.14  ship-to-shore gantry cranes of 8426.19.00 of China, or with Chinese parts or
                                   owners (from January 10, 2027)
    note 43(d)         9903.08.23  drones of the United Kingdom (10%) and 9903.08.24 of the EU, Japan, Korea,
                       9903.08.24  Switzerland, Liechtenstein and Taiwan (15% with the column 1 rate), when their
                                   critical components and technology are certified to come from those countries
                                   or the US; their codes are those of subdivision (c) (SAME_CODES)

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

Note 43(a) says its headings 9903.08.21 to 9903.08.26 are "mutually exclusive": a drone pays one of them, and
which one turns on a fact the code does not show (thermal imaging, the maker's country and certification).
`exclusive` reads that sentence. Note 43(d) prints no code: headings 9903.08.23 and 9903.08.24 "apply to articles
provided for in subdivision (c) of this note if substantially all the critical components and technology are the
product of" the US or the partners it names, so their lists are the codes of (c)(1) to (4), each once, and the
user states the certification before a scenario takes them.

Left out, and said so wherever the lists are used: list 3's products described in words (note 20(g)), the
exclusions USTR granted product by product (note 20(vvv) and (www)), the conditions some older lists carry (a
metal share of at least 15% by weight outside chapters 72, 73, 74 and 76).
"""
import datetime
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
    ("43c", "9903.08.21", "43", "(c)(1)-(3)",
     "Unmanned aircraft, docking stations, parts of heavy drones and drones with thermal imaging",
     "(c) Headings 9903.08.21", "(4) Unmanned aircraft without thermal imaging:"),
    ("43d", "9903.08.22", "43", "(c)(4)", "Unmanned aircraft without thermal imaging",
     "(4) Unmanned aircraft without thermal imaging:", "(d) Headings 9903.08.23 and 9903.08.24 apply"),
    ("43e", "9903.08.23", "43", "(d)", "Unmanned aircraft of the United Kingdom, certified (10%)",
     "(d) Headings 9903.08.23 and 9903.08.24 apply", "50."),
    ("43f", "9903.08.24", "43", "(d)",
     "Unmanned aircraft of the EU, Japan, Korea, Switzerland, Liechtenstein or Taiwan, certified (15% with column 1)",
     "(d) Headings 9903.08.23 and 9903.08.24 apply", "50."),
    ("38j", "9903.74.09", "38", "(j)", "Parts of medium- and heavy-duty vehicles certified for US production or repair",
     "(j) Heading 9903.74.09 applies", "(k) Heading 9903.74.10 applies"),
    ("31k", "9903.91.12", "31", "(k)(i)", "Products of China, intermodal chassis and their parts (from January 10, 2027)",
     "(i) Heading 9903.91.12 applies", "(ii) Heading 9903.91.13 applies"),
    ("31l", "9903.91.14", "31", "(l)(i)",
     "Ship-to-shore gantry cranes of China, or with Chinese parts or owners (from January 10, 2027)",
     "(i) Heading 9903.91.14 applies", "(ii) A ship-to-shore gantry crane of a country"),
)
# Lists whose codes are named inside a sentence rather than printed as rows: every code in the section counts,
# except the chapter 99 heading the sentence names.
PROSE = frozenset(["31e", "31h", "31i", "31k", "31l"])
# Lists whose note gives a condition instead of (or besides) codes, which no code can show: a scenario takes one
# only when the user states the condition (the note's first sentence, `statements`). 38(j) names no code at all:
# it reaches every chapter but those it names ("articles classifiable in HTSUS chapters 72, 73 or 76") and
# leaves out the codes of the lists it names (`excludes`).
STATED = frozenset(["38j", "31k", "31l", "43e", "43f"])
# Lists whose note names no code of its own but the codes of other lists: note 43(d) applies headings 9903.08.23
# and 9903.08.24 "to articles provided for in subdivision (c) of this note", the lists 43c and 43d read before them.
SAME_CODES = {"43e": ("43c", "43d"), "43f": ("43c", "43d")}
# Sub-lists with their own title line, kept in title: note 16's metals, note 43's kinds of drone.
TITLED = {"16c": re.compile(r"^\((?:i|ii|iii|iv|v)\) [A-Z]"), "43c": re.compile(r"^\([1-3]\) [A-Z]")}

# The sentence of a note that narrows a list: goods on the codes that the heading does not charge, or charges
# only when a fact the code cannot show is true. (list keys, note, first line starts with, the line after it)
CONDITIONS = (
    (("33b",), "33", "(c) Heading 9903.94.02 applies to:", "(d) Heading 9903.94.03 applies"),
    (("37f",), "37", "(g) Heading 9903.76.04 applies", "(h) Except for as provided by heading 9903.76.04"),
    (("38b",), "38", "(e) Heading 9903.74.05 applies", "(f) Heading 9903.74.06 applies"),
    (("38i",), "38", "(l) Heading 9903.74.11 applies", "39."),
    (("39b",), "39", "To be included within the definition", "For the purposes of this note, total processing"),
    (("40c",), "40", "(d) Heading 9903.04.60 applies", "(e) Heading 9903.04.61 applies"),
    (("43c", "43d", "43e", "43f"), "43", "(a) Except for heading 9903.08.20", "(b) For imported articles provided"),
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

# The tariff-rate quotas of a list: a heading that charges a lower rate on a yearly number of a partner's goods of
# the list, the rest paying the list's own rate (note 33(i): the United Kingdom's passenger vehicles under
# 9903.94.31, 7.5 points within 100,000 vehicles a year, "Articles entered in excess of this quantity are subject to
# all applicable tariffs", which for a car is 9903.94.01's 25). (list key, heading, note, first line starts with,
# the line after it.) `quotas` reads the stored section.
QUOTAS = (
    ("33b", "9903.94.31", "33", "(i) Heading 9903.94.31 sets forth", "(j) Heading 9903.94.32 sets forth"),
)
QUOTA_MARK = re.compile(r"^== quota (\w+) (9903\.\d\d\.\d\d) note (\d+)(\S+) ==$")
# The partners a quota names, as the note words them.
QUOTA_PARTNERS = {"the United Kingdom": "GBR"}
QUOTA_FIELDS = ["list_key", "heading", "note", "subdivision", "partner", "unit", "subheadings", "first_year",
                "first_year_limit", "annual_from", "annual_limit", "quarter_limit", "quote"]

NOTE_START = {"16": r"16\. \(a\)", "20": r"20\. \(a\)", "31": r"31\. \(a\)", "33": r"33\. \(a\)",
              "37": r"37\.$", "38": r"38\.$", "39": r"39\.$", "40": r"40\.$",
              "43": r"43\.$"}
MARK = re.compile(r"^== (\w+) (9903\.\d\d\.\d\d) note (\d+)(\S+) ==$")
SIDE_MARK = re.compile(r"^== (condition|stacking) ([\w ]+) note (\d+)(\S+) ==$")
CODE_ROW = re.compile(r"^[\d.]+$")
NUMBERED = re.compile(r"^\(\d+\) (\d{4}\.\d\d\.\d\d(?:\d\d)?)$")
IN_WORDS = re.compile(r"\b\d{4}\.\d\d\.\d\d(?:\d\d)?\b")
TOKEN = re.compile(r"\d{4}(?:\.\d\d(?:\.\d\d(?:\d\d)?)?)?")
HEADING_RANGE = re.compile(r"(9903\.\d\d)\.(\d\d)(?:\s*[–-]\s*9903\.\d\d\.(\d\d))?")
CHAPTERS_OUT = re.compile(r"articles classifiable in HTSUS chapters ([\d, ]+(?:or|and) \d+)")
LISTS_OUT = re.compile(r"provisions of subdivision \((\w+)\) of (?:U\.S\. note (\d+)|this note)")
EXCLUSIVE = re.compile(r"headings (9903\.\d\d)\.(\d\d)\s*[–-]\s*9903\.\d\d\.(\d\d) provide.*mutually exclusive")
FIRST_SENTENCE = re.compile(r"^(.*?\.)(?= [A-Z]|$)")
LAST_CHAPTER = 97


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
    for key, heading, note, first, after in QUOTAS:
        found = _section(lines, note, first, after, "the quota of %s" % heading)
        sub = re.match(r"^(\([a-z]+\))", found[0])
        out.append("== quota %s %s note %s%s ==" % (key, heading, note, sub.group(1)))
        out += found
    return "\n".join(out) + "\n"


def _flat(lines):
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _chapters_out(words):
    """The chapters a list of every chapter leaves out, from "articles classifiable in HTSUS chapters 72, 73 or 76"."""
    found = CHAPTERS_OUT.search(words)
    if not found:
        raise ListError("no chapters named in %r" % words[:80])
    return {int(n) for n in re.findall(r"\d+", found.group(1))}


def parse(text):
    """Rows (list_key, heading, note, subdivision, title, entry, hts_prefix, quote) of the stored excerpt.

    entry is the code as printed, hts_prefix its digits; quote is the sentence that introduces the list, up to
    the first list row (for a list named in words, PROSE, or by a condition, STATED, the whole subdivision). A
    list of SAME_CODES gives each code of the lists it names once, in their order, with the title it has there.
    Within note 16 the sub-list titles ("(iii) Articles of steel:") and within note 43 the kinds of drone ("(3)
    Unmanned aircraft with thermal imaging:") are kept in title. A list of every chapter but some (38(j)) gives
    one row per chapter, its entry the chapter's two digits."""
    titles = {key: what for key, _, _, _, what, _, _ in LISTS}
    rows, current, lead, title, section = [], None, [], "", []

    def add(entries, quote, named=None):
        key, heading, note, sub = current
        for entry in entries:
            rows.append(dict(list_key=key, heading=heading, note=note, subdivision=sub,
                             title=named or title or titles[key], entry=entry, hts_prefix=entry.replace(".", ""),
                             quote=quote))

    def close():
        if current is None:
            return
        words = _flat(section)
        if current[0] in PROSE:
            add([c for c in IN_WORDS.findall(words) if not c.startswith("9903.")], words)
        elif current[0] in SAME_CODES:
            seen = {}
            for row in rows:
                if row["list_key"] in SAME_CODES[current[0]]:
                    seen.setdefault(row["entry"], row["title"])
            if not seen:
                raise ListError("%s takes the codes of %s, which are not read before it"
                                % (current[0], " and ".join(SAME_CODES[current[0]])))
            for entry, named in seen.items():
                add([entry], words, named)
        elif current[0] in STATED:
            out = _chapters_out(words)
            add(["%02d" % n for n in range(1, LAST_CHAPTER + 1) if n not in out], words,
                "Any chapter but %s" % ", ".join(str(n) for n in sorted(out)))

    for line in text.splitlines():
        mark = MARK.match(line)
        if mark or line.startswith("== "):
            close()
            current, lead, title, section = (mark.groups() if mark else None), [], "", []
            continue
        if current is None:
            continue
        if current[0] in PROSE or current[0] in STATED:
            section.append(line)
            continue
        numbered = NUMBERED.match(line)
        if CODE_ROW.match(line) or numbered:
            quote = _flat(lead).split(" [Compiler")[0]
            add([numbered.group(1)] if numbered else split_codes(line), quote)
        elif current[0] in TITLED and TITLED[current[0]].match(line):
            title = line.rstrip(":")
        elif current[0] in TITLED and title and not (rows and rows[-1]["title"] == title):
            title = (title + " " + line).rstrip(":")      # a title printed over two lines, before its codes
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


def exclusive(text):
    """{list key: [headings]}: the headings a list's heading is mutually exclusive with, from a condition that says
    "headings A–B provide ... These headings are mutually exclusive" (note 43(a)); the list's own heading is left
    out. A good on two such lists pays one of the two duties, never both."""
    heading = {key: h for key, h, *_ in LISTS}
    out = {}
    for key, words in conditions(text).items():
        found = EXCLUSIVE.search(words)
        if found:
            prefix, low, high = found.groups()
            out[key] = ["%s.%02d" % (prefix, n) for n in range(int(low), int(high) + 1)
                        if "%s.%02d" % (prefix, n) != heading[key]]
    return out


def statements(text):
    """{list key: the sentence the user must state}: the first sentence of each list of STATED."""
    out = {}
    for row in parse(text):
        if row["list_key"] in STATED and row["list_key"] not in out:
            out[row["list_key"]] = FIRST_SENTENCE.match(row["quote"]).group(1)
    return out


def excludes(text):
    """{list key: [headings]}: for a list of STATED, the headings of the lists whose codes its note leaves out
    ("articles classifiable in the provisions of subdivision (i) of this note" and "... of subdivision (g) of U.S.
    note 33"). The trade those lists name is taken off it."""
    by_place = {(note, sub.split(")")[0] + ")"): heading for _, heading, note, sub, *_ in LISTS}
    out = {}
    for row in parse(text):
        if row["list_key"] in STATED and row["list_key"] not in out:
            named = []
            for sub, note in LISTS_OUT.findall(row["quote"]):
                place = (note or row["note"], "(%s)" % sub)
                if place not in by_place:
                    raise ListError("%s names subdivision %s of note %s, which is not read" % (row["list_key"], *place[::-1]))
                named.append(by_place[place])
            out[row["list_key"]] = sorted(set(named))
    return out


def _count(text):
    return int(text.replace(",", ""))


def quotas(text):
    """[row of QUOTA_FIELDS]: each tariff-rate quota of QUOTAS, read from its stored section. subheadings: the
    8-digit subheadings the quota names (rows of codes run together, as the lists print them), without dots,
    separated by spaces; first_year and first_year_limit: the first calendar year's own limit ("for calendar year
    2025 shall be limited to 65,205 passenger vehicles"); annual_from and annual_limit: the limit of every year from
    that date ("Beginning on January 1, 2026, and annually thereafter, ... limited to 100,000 passenger vehicles per
    year"); quarter_limit: the most that may enter in one quarter before any carry-forward; quote: those sentences
    and the one on goods beyond the quota, word for word. ListError when a sentence is not there."""
    out, current, lines = [], None, []

    def close():
        if current is None:
            return
        key, heading, note, sub = current
        words = _flat(lines)
        partner = re.search(r"passenger vehicles that are products of (the [A-Z][a-z]+ [A-Z][a-z]+|[A-Z][a-z]+)", words)
        first = re.search(r"for calendar year (\d{4}) shall be limited to ([\d,]+) passenger vehicles\.", words)
        annual = re.search(r"Beginning on ([A-Z][a-z]+ \d{1,2}, \d{4}), and annually thereafter, the aggregate annual "
                           r"import volume under heading [\d.]+ for such products of [\w ]+ shall be limited to "
                           r"([\d,]+) passenger vehicles per year\.", words)
        quarter = re.search(r"in excess of ([\d,]+) passenger vehicles, except to the extent", words)
        beyond = re.search(r"Articles entered in excess of this quantity are subject to all applicable tariffs\.", words)
        if not (partner and first and annual and quarter and beyond) or partner.group(1) not in QUOTA_PARTNERS:
            raise ListError("the quota of %s is not worded as this reader expects" % heading)
        codes = [c for line in lines if CODE_ROW.match(line) for c in split_codes(line)]
        if not codes or any(len(c.replace(".", "")) != 8 for c in codes):
            raise ListError("the quota of %s names no 8-digit subheadings" % heading)
        start = words.index("The aggregate annual import volume")
        begins = datetime.datetime.strptime(annual.group(1), "%B %d, %Y").date().isoformat()
        out.append(dict(list_key=key, heading=heading, note=note, subdivision=sub,
                        partner=QUOTA_PARTNERS[partner.group(1)], unit="passenger vehicles",
                        subheadings=" ".join(sorted(c.replace(".", "") for c in codes)),
                        first_year=int(first.group(1)), first_year_limit=_count(first.group(2)),
                        annual_from=begins, annual_limit=_count(annual.group(2)),
                        quarter_limit=_count(quarter.group(1)), quote=words[start:beyond.end()]))

    for line in text.splitlines():
        if line.startswith("== "):
            close()
            mark = QUOTA_MARK.match(line)
            current, lines = (mark.groups() if mark else None), []
        elif current is not None:
            lines.append(line)
    close()
    return out
