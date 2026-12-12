"""USITC Harmonized Tariff Schedule: the goods lists of US notes 50 and 52 to chapter 99, subchapter III.

Heading 9903.05.01 (Brazil, note 50) and headings 9903.05.20 to 9903.05.84 (one per country,
note 52) charge an extra duty on "all products" of a country. The exception headings under
them (9903.05.03 to .06, 9903.05.86 to 9903.06.21) say only "as provided for in subdivision (x)
of U.S. note 52"; the goods are in the note. The note lists them in three ways:

* a list of 8- or 10-digit codes ("classifiable in the following provisions of the HTSUS");
  every line under a listed code is excepted with it;
* named articles inside one subheading ("Etrogs (classifiable in subheading 0805.90.01)"),
  which free only that article, not the whole subheading;
* a condition on the whole origin with no list (Canada and Mexico: goods entered free of duty
  under USMCA), which no code can settle.

The notes exist only in the chapter 99 PDF. `excerpt` cuts notes 50 and 52 out of the PDF's text
and drops the page furniture; that excerpt is what is stored and what `parse` reads.
"""
import re

from . import http

PDF_URL = "https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2099"
NOTES = ("50", "52")
FURNITURE = re.compile(r"^(Harmonized Tariff Schedule of the United States.*|Annotated for Statistical Reporting "
                       r"Purposes|XXII|99 - III - \d+|U\.S\. Notes \(con\.\))$")
# Codes in a list are printed without spaces: "0201.20.040201.20.02" is two codes. A 10-digit code is
# printed 0409.00.0005; its last two digits count only if the next code (or the line end) follows them.
CODE = re.compile(r"\d{4}\.\d\d\.\d\d(?:\d\d(?=\d{4}\.|$))?")
CODE_LINE = re.compile(r"^(?:\d{4}\.\d\d\.\d{2,4})+$")
HEADING = r"9903\.\d\d\.\d\d"
ARTICLE = re.compile(r"\((\w+)\) ([^;]*?)\(classifiable in subheading (\d{4}\.\d\d\.\d\d)\)")


def pdf_text(data):
    """Text of the chapter 99 PDF, page after page. Needs pypdf, used only when refreshing."""
    import io

    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)


def excerpt(text):
    """Notes 50 and 52 from the text of the chapter 99 PDF, without page headers and footers.

    A note starts on a line that holds only its number ("52."). Note 52 ends where the table of
    headings starts again ("Rates of Duty").
    """
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and not FURNITURE.match(line)]
    out = []
    for note in NOTES:
        start = lines.index(note + ".")
        end = start + 1
        while end < len(lines) and not re.fullmatch(r"\d\d\.", lines[end]) and not lines[end].startswith("Rates of Duty"):
            end += 1
        out += lines[start:end]
    return "\n".join(out) + "\n"


def codes_in(line):
    """Digits of each code printed on one line of a list."""
    return [code.replace(".", "") for code in CODE.findall(line)]


def lifted(lead, numbers):
    """Headings whose duty the exception removes, from "the duties imposed by headings A–B, C and D"."""
    match = re.search(r"imposed by headings? (.*?) shall not apply", lead)
    if not match:
        return []
    out = []
    for first, last in re.findall(r"(%s)(?:\s*[–-]\s*(%s))?" % (HEADING, HEADING), match.group(1)):
        out += [n for n in numbers if first <= n <= (last or first)]
    return out


def condition(lead):
    """What the goods must be besides their code: '' when the code alone decides."""
    match = re.search(r"shall not apply to (.*?)(?:,? (?:and )?(?:that |which )?(?:are )?classifiable in the "
                      r"following (?:provisions|subheadings)|:|$)", lead)
    text = match.group(1) if match else ""
    text = re.sub(r"^(?:the following particular )?articles(?: the product of (?:a member state of the European Union|"
                  r"the [A-Z][a-z]+(?: [A-Z][a-z]+)*|[A-Z][a-z]+(?: [A-Z][a-z]+)*))?", "", text)
    return re.sub(r"^(?:that are|that|which are) ", "", text.strip(" ,")).strip(" ,")


def blocks(lines):
    """[(lead sentence, [list lines])] for each paragraph that begins "As provided in heading"."""
    out = []
    for line in lines:
        if CODE_LINE.match(line):
            if out:
                out[-1][1].append(line)
        elif "As provided in heading" in line:
            out.append([line[line.index("As provided in heading"):], []])
        elif out and not out[-1][1] and not re.fullmatch(r"\(\w+\)", line):
            out[-1][0] += " " + line
        elif out and out[-1][1] and line.startswith("[Compiler"):
            continue
        elif out:
            out.append(["", []])                 # text after a list closes it
    return [(re.sub(r"\s+", " ", lead), codes) for lead, codes in out if lead]


def parse(text, headings):
    """Rows (note, subdivision, heading, lifts, hts_prefix, condition_text, source_quote, entry).

    headings: {htsno: description} of the chapter 99 headings, to expand ranges such as
    9903.05.20–9903.05.84 and to find the subdivision each exception heading names.
    `lifts` is a list of the headings whose duty the exception removes.
    """
    numbers = sorted(headings)
    notes, current = {}, None
    for line in text.splitlines():
        if re.fullmatch(r"\d\d\.", line.strip()):
            current = line.strip()[:-1]
            notes[current] = []
        elif current:
            notes[current].append(line.strip())
    rows = []
    for note, lines in notes.items():
        for lead, list_lines in blocks(lines):
            if "shall not apply" not in lead:
                continue
            heading = re.search(r"As provided in heading (%s)" % HEADING, lead).group(1)
            found = re.search(r"subdivision (\S+) of U\.S\. note", headings.get(heading, ""))
            base = dict(note=note, subdivision=found.group(1) if found else "", heading=heading,
                        lifts=lifted(lead, numbers))
            quote = lead.split(": [Compiler")[0].rstrip(":")
            if list_lines:
                rule = condition(lead)
                rows += [dict(base, hts_prefix=code, condition_text=rule, source_quote=quote, entry=entry)
                         for line in list_lines for entry, code in zip(CODE.findall(line), codes_in(line))]
            elif "particular articles" in lead:
                rows += [dict(base, hts_prefix=code.replace(".", ""), condition_text=what.strip(" ,"),
                              source_quote="%s: (%s) %s(classifiable in subheading %s)" % (
                                  quote.split(":")[0], label, what, code), entry=code)
                         for label, what, code in ARTICLE.findall(lead)]
            elif not re.search(r"provided for in headings? %s" % HEADING, lead):
                rows.append(dict(base, hts_prefix="", condition_text=condition(lead), source_quote=lead,
                                 entry="any code"))
    return rows


def fetch(**kwargs):
    """(bytes of the chapter 99 PDF). About 14 MB."""
    return http.get(PDF_URL, timeout=180, **kwargs)


# The entries of note 52 as the dbt project reads them (data/hts/note52_lists.csv; staging model stg_note52_lists):
# one row per entry, `lifts` the headings whose duty it removes, separated by spaces.
NOTE52_FIELDS = ["subdivision", "heading", "lifts", "hts_prefix", "entry", "condition_text"]


def note52_rows(rows):
    """[row of NOTE52_FIELDS] of the rows of `parse` that belong to note 52, in the order of the note, each entry
    once per exception heading."""
    out, seen = [], set()
    for r in rows:
        key = (r["heading"], r["hts_prefix"], r["condition_text"])
        if r["note"] != "52" or key in seen:
            continue
        seen.add(key)
        out.append({"subdivision": r["subdivision"], "heading": r["heading"], "lifts": " ".join(r["lifts"]),
                    "hts_prefix": r["hts_prefix"], "entry": r["entry"], "condition_text": r["condition_text"]})
    return out
