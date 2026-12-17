"""USMCA Chapter 4: the product-specific rules of origin of Annex 4-B and the exceptions to de minimis of Annex 4-A.

Annex 4-B gives each chapter, heading or subheading of the Harmonized System its own rule. Most are a
change of tariff classification ("CTC"): every non-originating material used to make the good must be
classified outside the good's chapter, heading or subheading. Some add a regional value content (RVC)
test, some offer one as the other way to qualify, and many name codes a material may not come from:

    04.05     A change to heading 04.05 from any other chapter, except from tariff item 1901.90.aa or
              2106.90.dd.
    8402.90   A change to subheading 8402.90 from any other heading; or
              No required change in tariff classification to subheading 8402.90, provided there is a
              regional value content of not less than: (a) 60 percent where the transaction value
              method is used; or (b) 50 percent where the net cost method is used.

The annex exists as a PDF of the whole of Chapter 4 on USTR's site. `excerpt` keeps Annex 4-A and
Sections A and B of Annex 4-B, without page numbers and the footnote that sends vehicle parts to the
Appendix; that text is what is stored and what `parse` reads. Each rule keeps its words, so the page
can quote them.

What `parse` turns into data, for each alternative of a rule (the alternatives are joined by "or"):

* the shift a material must make: chapter, heading, subheading or tariff item, or "group" when the rule
  says "from any heading outside that group", or none ("No required change");
* codes a material may also come from ("from subheading 8401.40, whether or not there is also a change
  from any other heading", "from within that subheading");
* codes it may not come from ("except from heading 38.23");
* the RVC thresholds, when the alternative asks for one;
* any other condition, kept as text (weights, processes, "more than one of the following").

An alternative whose words do not fit this grammar is kept with parsed = False, so that the page quotes
it and says it must be read by hand, instead of guessing.
"""
import re

from . import http

PDF_URL = "https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/04%20Rules%20of%20Origin.pdf"
LEVELS = {"chapter": 2, "heading": 4, "subheading": 6, "tariff item": 8}
# Words the PDF's text layer splits in two; each one was seen in the stored text.
SPLIT_WORDS = {"he ading": "heading", "headin g": "heading", "sub heading": "subheading", "subh eading": "subheading",
               "tha t": "that", "othe r": "other"}
FOOTNOTE = re.compile(r"^\d+\s+If the good is for use in (?:a )?vehicle of Chapter 87, the provisions of the "
                      r"Appendix to this\s+Annex apply\.\s*$")
PAGE_NUMBER = re.compile(r"^4-[AB]-\d+$")
# Codes as the annex prints them: heading 04.05, subheading 8402.90, tariff item 1901.90.aa (Party-specific).
CODE = r"(?:\d{4}\.\d{2}\.[a-z]{2}|\d{4}\.\d{2}|\d{2}\.\d{2})"
# A rule starts a paragraph with its code or range. Digits glued after the code are a footnote mark
# ("8407.31-8407.3415" is 8407.31 to 8407.34, footnote 15).
HEADER = re.compile(r"^(?P<first>%s)\d*(?:\s*[-–]\s*(?P<last>%s)\d*)?(?:\s+(?P<rest>.*))?$" % (CODE, CODE))
SECTION = re.compile(r"^Section [IVXL]+\s*-")
CHAPTER = re.compile(r"^Chapter (\d{1,2})\s+(?=[A-Z])(.*)$")
STARTS = ("A change", "No required change", "No required tariff change", "No change")
# A note that brings in the rule in force from a date on: the rule printed before it (a transitional one
# that ran "until January 1, 2023") no longer applies.
THEREAFTER = re.compile(r"^Note: Beginning on (?!the date of entry into force of the Agreement until).*thereafter")
RVC = re.compile(r",? provided (?:that )?there is (?:also )?a regional value content of not less than:?\s*"
                 r"(?:\(a\)\s*)?(?:(?P<tv>\d+) percent (?:where|under) the transaction value(?: method)? is used"
                 r"(?:[;,]?\s*or\s*(?:\(b\)\s*)?)?)?(?:(?P<nc>\d+) percent (?:where|under) the net cost method(?: is used)?)?"
                 r"\.?\s*$")
# The same clause as KORUS Annex 6-A and CAFTA-DR Annex 4.1 write it, by the build-up and build-down methods (and,
# for some KORUS goods, net cost): "provided there is a regional value content of not less than: (a) 35 percent
# under the build-up method, or (b) 45 percent under the build-down method".
RVC_LEVEL = r"(?:\([a-c]\)\s*)?(?P<level>\d+) percent (?:where|under|when) the (?P<method>build[- ]?up|build[- ]?down|net cost|transaction value)[- ]method(?: is used)?"
RVC_METHODS = re.compile(r",? provided (?:that )?there is (?:also )?(?:a )?regional value content of not less than:?\s*"
                         r"(?P<levels>%s(?:[;,]?\s*(?:or|and)?\s*%s)*)\.?\s*$" % ((re.sub(r"\?P<\w+>", "", RVC_LEVEL),) * 2))
METHOD_KEYS = {"transaction value": "rvc_transaction_value", "net cost": "rvc_net_cost", "build-up": "rvc_build_up",
               "build-down": "rvc_build_down"}
ALTERNATIVE_BREAK = re.compile(r"[;,]\s*(?:or\s+)?(?=(?:A change|No required change|No required tariff change|No change) |"
                               r"For (?:sub)?headings? [\d.]+[^;]*?, no change )")


def pdf_text(data):
    """Text of the Chapter 4 PDF, page after page. Needs pypdf, used only when refreshing."""
    import io

    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)


def fetch(**kwargs):
    """Bytes of the Chapter 4 PDF (about 1 MB, 270 pages)."""
    return http.get(PDF_URL, timeout=120, **kwargs)


def excerpt(text):
    """Annex 4-A and Sections A and B of Annex 4-B, one paragraph per block, without page furniture.

    Annex 4-A starts at its title line; Section C (the table of Party-specific tariff items) ends the
    excerpt. Blank lines are kept, since they separate paragraphs.
    """
    lines = [line.rstrip() for line in text.splitlines()]
    start = next(i for i, line in enumerate(lines) if line.strip() == "ANNEX 4-A")
    end = next(i for i, line in enumerate(lines) if line.strip().startswith("Section C: Revised Tariff Items"))
    out = []
    for line in lines[start:end]:
        line = re.sub(r"\s+", " ", line).strip()
        if PAGE_NUMBER.match(line) or FOOTNOTE.match(line):
            continue
        for split, whole in SPLIT_WORDS.items():
            line = re.sub(r"\b%s\b" % split, whole, line)
        line = re.sub(r"\b(\d{4}\.) (\d{2})\b", r"\1\2", line.replace(" ,", ","))
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip() + "\n"


def paragraphs(text, section=SECTION, notes=("Note",)):
    """[paragraph text] of the excerpt, whitespace joined. A blank line ends a paragraph, and so does a line
    that starts a rule, a note, a chapter or a scope ("For a good of subheading 8408.20 for use in a heavy
    truck:"), since the PDF does not always leave a blank line before one."""
    out, previous = [[]], ""
    for line in text.splitlines():
        heading = HEADER.match(line)
        starts = (heading and re.match(r"^(?:%s|Note|For )|$" % "|".join(STARTS), heading.group("rest") or "")
                  or line.startswith(notes) or CHAPTER.match(line) or section.match(line)
                  or (line.startswith("For ") and previous.endswith((".", ":", ";"))))
        if not line.strip() or starts:
            out.append([])
        if line.strip():
            out[-1].append(line.strip())
            previous = line.strip()
    return [" ".join(block) for block in out if block]


def annex_4b(text):
    """The part of the excerpt that holds the rules: Section B of Annex 4-B."""
    return text[text.index("Section B: Product-Specific Rules of Origin"):]


def digits(code):
    """'04.05' -> '0405'; '1901.90.aa' -> '190190aa'."""
    return code.replace(".", "")


def code_ranges(text):
    """[(low, high)] digit ranges named in a list such as "heading 51.06 through 51.13, 52.04 through 52.12
    or Chapter 54 through 55". A bare number counts as a chapter only after the word Chapter. A range whose two ends
    are printed at different levels ("5403.42 through heading 54.08") is one range of the longer length:
    ('540342', '540899')."""
    tokens = re.findall(r"[Cc]hapters?|tariff items?|subheadings?|headings?|through|%s|\b\d{1,2}\b" % CODE, text)
    out, chapter, pending_through = [], False, False
    for token in tokens:
        if token.startswith(("Chapter", "chapter")):
            chapter = True
        elif token.startswith(("heading", "subheading", "tariff item")):
            chapter = False
        elif token == "through":
            pending_through = bool(out)
        else:
            if re.fullmatch(CODE, token):
                code = digits(token)
            elif chapter:
                code = token.zfill(2)
            else:
                continue
            if pending_through and len(out[-1][0]) == len(code):
                out[-1] = (out[-1][0], code)
            elif pending_through and out[-1][0] == out[-1][1] and out[-1][0].isdigit() and code.isdigit():
                # "subheading 5403.42 through heading 54.08", "heading 55.01 through subheading 5503.20": one range at
                # the longer length, the shorter end widened to the first or last code it holds.
                low, size = out[-1][0], max(len(out[-1][0]), len(code))
                out[-1] = (low.ljust(size, "0"), code.ljust(size, "9"))
            else:
                out.append((code, code))
            pending_through = False
    return out


def _target(text):
    """(level, applies_to) of "A change to <target>": the level of the good's code, and the target's words
    when they narrow the good ("savory, crushed or ground, of subheading 0712.90"); '' when the target is
    just codes ("a good of any of subheading 0907.10 through 0907.20")."""
    match = re.search(r"\b(chapter|heading|subheading|tariff item)s? %s" % CODE, text)
    if not match:
        return None, text
    plain = re.fullmatch(r"(?:a good of |any other good of )?(?:any of )?(?:chapter|heading|subheading|tariff item)s? "
                         r"%s(?: through %s)?" % (CODE, CODE), text.strip())
    return match.group(1), "" if plain else text.strip()


def _sources(text):
    """Read the from-clause of one alternative: (shift, also, within, unread).

    shift: the level a material must change at ('chapter', 'heading', 'subheading', 'tariff item',
    'group' for "outside that group", or None); also: [(low, high)] codes a material may come from anyway;
    within: 'subheading', 'heading' or 'group' when a material may come from within the good's own
    subheading, heading or range; unread: the words no pattern took.
    """
    shift, also, within, unread = None, [], None, []
    parts = [p.strip() for p in re.split(r",? or (?:from )?|, (?=any other|within|any \w+ outside)", text) if p.strip()]
    for part in parts:
        part = re.sub(r"^from ", "", part)
        level = re.fullmatch(r"any other (chapter|heading|subheading|tariff item)"
                             r"(?:, including another (?:heading|subheading) within that group)?", part)
        outside = re.fullmatch(r"any (?:heading|subheading) outside that group", part)
        inside = re.fullmatch(r"(?:any other good )?within (?:that|the same) (subheading|heading)|"
                              r"any other (?:good|subheading) within that (group|subheading|heading)|"
                              r"any other good of (?:that )?(subheading|heading)(?: within that group)?", part)
        listed = re.fullmatch(r"(?:(?:chapters?|headings?|subheadings?|tariff items?) )?%s(?: through %s)?"
                              r"(?:,? (?:%s)(?: through %s)?)*" % (CODE, CODE, CODE, CODE), part)
        if level:
            shift = level.group(1)
        elif outside:
            shift = "group"
        elif inside:
            within = next(g for g in inside.groups() if g)
        elif listed:
            also += code_ranges(part)
        else:
            unread.append(part)
    return shift, also, within, unread


def parse_alternative(text):
    """One alternative of a rule as data; see the module docstring. parsed is False when any part of the
    words was not understood; the page then quotes the alternative and does not apply it."""
    rest = text.strip().rstrip(";.").strip()
    rest = re.sub(r";?\s*or$", "", rest).strip()
    alternative = {"text": text.strip(), "shift": None, "also_from": [], "within": None, "except_from": [],
                   "rvc_transaction_value": None, "rvc_net_cost": None, "rvc_build_up": None, "rvc_build_down": None,
                   "condition": "", "applies_to": "", "parsed": True}
    rvc = RVC.search(rest)
    methods = RVC_METHODS.search(rest)
    if methods and re.search(r"build[- ]?(?:up|down)", methods.group("levels")):
        for found in re.finditer(RVC_LEVEL, methods.group("levels")):
            method = re.sub(r"^build[- ]?", "build-", found.group("method"))
            alternative[METHOD_KEYS[method]] = int(found.group("level"))
        rest = rest[:methods.start()].strip(" ,")
    elif rvc:
        alternative["rvc_transaction_value"] = int(rvc.group("tv")) if rvc.group("tv") else None
        alternative["rvc_net_cost"] = int(rvc.group("nc")) if rvc.group("nc") else None
        if alternative["rvc_transaction_value"] is None and alternative["rvc_net_cost"] is None:
            alternative["parsed"] = False
        rest = rest[:rvc.start()].strip(" ,")
    condition = re.search(r",? provided (?:that )?.*$", rest)
    if condition:
        alternative["condition"] = condition.group(0).strip(" ,")
        rest = rest[:condition.start()].strip(" ,")
        if "regional value content" in alternative["condition"]:
            alternative["parsed"] = False
    no_change = re.match(r"^No (?:required )?(?:tariff )?change(?: in tariff classification)? (?:is )?(?:required )?(?:to|for) "
                         r"(?:a good of )?(?:any of )?(.*)$", rest)
    # KORUS and CAFTA-DR also write it without the good: "No change in tariff classification is required", and
    # KORUS for some subheadings of the rule only: "For subheading 8413.92, no change in tariff classification is
    # required, provided ...".
    bare = re.match(r"^No change in (?:a )?tariff classification is required$", rest)
    some = re.match(r"^For ((?:sub)?headings? .+?), no change in (?:a )?tariff classification is required$", rest)
    if some:
        alternative["applies_to"] = some.group(1)
    if bare or some:
        alternative["parsed"] &= alternative["rvc_build_down"] is not None
        return alternative
    if no_change:
        # CAFTA-DR: "No change in tariff classification to subheading 8431.10, ... is required provided ...".
        level, alternative["applies_to"] = _target(re.sub(r" is required$", "", no_change.group(1)))
        # USMCA's "No required change" ways all give a net cost threshold; KORUS's and CAFTA-DR's give build-up and
        # build-down instead.
        alternative["parsed"] &= level is not None and (alternative["rvc_net_cost"] is not None
                                                         or alternative["rvc_build_down"] is not None)
        return alternative
    change = re.match(r"^A change to (?P<target>.+?) from (?P<sources>.+)$", rest)
    if not change:
        alternative["parsed"] = False
        return alternative
    level, alternative["applies_to"] = _target(change.group("target"))
    sources = change.group("sources")
    whether = re.search(r",? whether or not there is also a change from (.*?)(?=, except|$)", sources)
    if whether:
        sources = sources[:whether.start()] + sources[whether.end():]
    excepted = re.search(r",? except from (.*)$", sources)
    if excepted:
        if re.match(r"more than one of the following", excepted.group(1)):
            alternative["condition"] = ("except from " + excepted.group(1) + " " + alternative["condition"]).strip()
            alternative["parsed"] = False
        else:
            alternative["except_from"] = code_ranges(excepted.group(1))
            words = re.sub(r"[Cc]hapters?|tariff items?|subheadings?|headings?|through|%s|\b\d{1,2}\b|,|\bor\b|\band\b"
                           % CODE, "", excepted.group(1)).strip()
            if words or not alternative["except_from"]:
                alternative["parsed"] = False
        sources = sources[:excepted.start()]
    shift, also, within, unread = _sources(sources)
    if whether:
        more_shift, more_also, more_within, more_unread = _sources(whether.group(1))
        shift = shift or more_shift
        also += more_also
        within = within or more_within
        unread += more_unread
    alternative.update(shift=shift, also_from=also, within=within)
    if level is None or unread or (shift is None and not also and not within):
        alternative["parsed"] = False
    return alternative


def split_alternatives(text):
    """The alternatives of a rule's text, joined in the annex by "; or" (sometimes by ";" or ", or")."""
    return [part.strip() for part in ALTERNATIVE_BREAK.split(text) if part.strip()]


def rvc_role(alternatives):
    """'none' when no alternative asks for regional value content, 'addition' when every one does (the
    good needs the change and the content), 'alternative' when some do and some do not."""
    asks = [any(a.get(key) is not None for key in METHOD_KEYS.values()) for a in alternatives]
    return "none" if not any(asks) else "addition" if all(asks) else "alternative"


def parse(text):
    """[rule] of Section B, in the order printed. A rule: first, last (digits), level, chapter, chapter_title,
    scope, note, vehicle_note, text, rvc_role, alternatives (see parse_alternative).

    A code with rules for parts of its goods ("For a good of subheading 8408.20 for use in a heavy truck:")
    gives one rule per scope, each with the same codes; scope is '' for the usual case.
    """
    return parse_rules(annex_4b(text))


def parse_rules(text, section=SECTION, notes=("Note",), scope=r"^For .*:$", keep_noted=False):
    """[rule] of a text that holds only rules, chapter titles, notes and section titles, in the annex's own layout
    (Section B of USMCA Annex 4-B, or Part II of KORUS Annex 6-A and CAFTA-DR Annex 4.1, which print a section's
    number and title on lines of their own: section is the pattern of such a paragraph). notes: the words a note on a
    rule starts with; scope: the pattern of a paragraph that limits the rules after it to some goods of the code;
    keep_noted: keep a code whose only words are a note ("See Annex 4-A"), the note as its rule."""
    rules, current, chapter, state = [], None, ("", ""), None
    footnoted = {code for line in text.splitlines() for code in _footnoted(line)}

    def start(first, last, scope, text, note=""):
        rule = {"first": digits(first), "last": digits(last or first), "level": _level(first), "chapter": chapter[0],
                "chapter_title": chapter[1], "scope": scope, "note": note, "text": text,
                "vehicle_note": first in footnoted or (last or "") in footnoted}
        rules.append(rule)
        return rule

    for paragraph in paragraphs(text, section, notes):
        heading = HEADER.match(paragraph)
        rest = (heading.group("rest") or "") if heading else ""
        title = CHAPTER.match(paragraph)
        if title:
            chapter, current, state = (title.group(1).zfill(2), title.group(2)), None, None
        elif section.match(paragraph):
            current, state = None, None
        elif heading and (not rest or rest.startswith(STARTS + ("For ", "Note"))):
            codes = heading.group("first"), heading.group("last")
            current = start(*codes, "", "")
            state = "header"
            if rest.startswith("For "):
                current["scope"], state = rest.rstrip(":"), "scope"
            elif rest.startswith("Note"):
                current["note"], state = rest, "note"
            elif rest:
                current["text"], state = rest, "rule"
        elif current is None:
            continue
        elif re.match(scope, paragraph):
            if current["text"] or current["scope"]:
                current = start(*_printed(current), paragraph.rstrip(":"), "", current["note"])
            else:
                current["scope"] = paragraph.rstrip(":")
            state = "scope"
        elif paragraph.startswith(notes):
            if THEREAFTER.match(paragraph):
                current["text"] = ""
            current["note"] = (current["note"] + " " + paragraph).strip()
            state = "note"
        elif paragraph.startswith(STARTS) or state == "rule":
            current["text"] = (current["text"] + " " + paragraph).strip()
            state = "rule"
        elif state == "note":
            current["note"] += " " + paragraph
    if keep_noted:
        for rule in rules:
            if not rule["text"] and rule["note"]:
                rule["text"], rule["note"] = rule["note"], ""
    rules = [r for r in rules if r["text"]]
    for rule in rules:
        rule["alternatives"] = [parse_alternative(a) for a in split_alternatives(rule["text"])]
        rule["rvc_role"] = rvc_role(rule["alternatives"])
    return rules


def _footnoted(line):
    """The codes of a rule's first line that carry a footnote mark: 8407.31 and 8407.34 in
    "8407.31-8407.3415" (footnote 15, which sends goods for vehicles to the Appendix)."""
    match = re.match(r"^(%s)(\d*)(?:\s*[-–]\s*(%s)(\d*))?(?:\s|$)" % (CODE, CODE), line)
    if not match or not (match.group(2) or match.group(4)):
        return []
    return [code for code in (match.group(1), match.group(3)) if code]


def _printed(rule):
    """The codes of a rule as the annex prints them, to start another scope of the same codes."""
    def dotted(code):
        if len(code) == 4:
            return code[:2] + "." + code[2:]
        return code[:4] + "." + code[4:6] + ("." + code[6:] if len(code) > 6 else "")
    return dotted(rule["first"]), dotted(rule["last"]) if rule["last"] != rule["first"] else None


def _level(code):
    return {5: "heading", 7: "subheading", 10: "tariff item"}[len(code)]


# -- Section C: which national lines each Party-specific tariff item stands for -----------------------------

# Section C of Annex 4-B is a table on 26 pages (4-B-182 to 4-B-207): each Party-specific tariff item of the
# rules (1901.10.aa) with the 8-digit lines of Canada's, the United States' and Mexico's schedules (HS 2012)
# it stands for, and a description. Its columns only survive pypdf's layout mode, which keeps each word
# where it is printed; `section_c_excerpt` stores that text, one page after another, and `parse_section_c`
# reads it by column: a code printed under "USA" is a US line.
SECTION_C_TITLE = "Section C: R"            # "Section C: R evised Tariff  Items (HS 2012)" in layout mode
APPENDIX_TITLE = "APPENDIX"
PARTIES = ("canada", "usa", "mexico")
ITEM = re.compile(r"^\d{4}\.\d{2}\.[a-z]{2}$")
NATIONAL = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")
LAYOUT_PAGE_NUMBER = re.compile(r"^\s*4-\s*B-\d+\s*$")


def section_c_excerpt(data):
    """The layout text of the pages of Section C, from its title to the page before the Appendix. Trailing
    spaces are cut and runs of blank lines kept as one, since a blank line ends a description's paragraph;
    a form feed separates pages, since the columns are found again on each page. Needs pypdf."""
    import io

    from pypdf import PdfReader
    pages, inside = [], False
    for page in PdfReader(io.BytesIO(data)).pages:
        text = page.extract_text(extraction_mode="layout") or ""
        lines = [line.rstrip() for line in text.splitlines()]
        first = next((line.strip() for line in lines if line.strip()), "")
        if first.startswith(SECTION_C_TITLE):
            inside = True
        elif inside and first.startswith(APPENDIX_TITLE):
            break
        if inside:
            kept = []
            for line in lines:
                if line or (kept and kept[-1]):
                    kept.append(line)
            pages.append("\n".join(kept).strip("\n"))
    return "\n\f\n".join(pages) + "\n"


def _segments(line):
    """[(start, text)] of a layout line: text separated by two spaces or more is another cell."""
    return [(m.start(), m.group(0)) for m in re.finditer(r"\S+(?: \S+)*", line)]


def _anchors(lines):
    """Where each column of a page starts: item, canada, usa, mexico, description. The second header line
    prints "(HS 2012)" over each country's codes; the first prints "TARIFF" and "DESCRIPTION"."""
    first = next(i for i, line in enumerate(lines) if "DESCRIPTION" in line)
    second = lines[first + 1]
    countries = [m.start() for m in re.finditer(r"\(HS 2012\)", second)]
    if len(countries) != 3:
        raise ValueError("Section C: a page header without three (HS 2012) columns: %r" % second)
    return {"item": lines[first].index("TARIFF"), "canada": countries[0], "usa": countries[1],
            "mexico": countries[2], "description": lines[first].index("DESCRIPTION") - 2}, first + 2


def parse_section_c(text):
    """[item] of the Section C table, in the order printed. An item: code (digits, '190110aa'), printed
    ('1901.10.aa'), description (with the headings above it, "Parts: Of stoves ...: Cooking chambers"),
    page (0 for the first), and for each Party a list of {line (digits), printed, partial}. partial is True for
    a line marked "ex." (only part of it is the item); a Party's entry may instead be "see 8414.80.aa", kept
    as {line: '', printed: 'see 8414.80.aa'}.

    A code belongs to the item of its own subheading printed on its line or nearest above it on the page,
    else to the first such item below it on the page (7407.29.aa prints its Canadian lines above its own
    line), else to the last one before the page.
    """
    items, headings = [], []
    for page_number, page in enumerate(text.split("\f")):
        lines = page.split("\n")
        anchors, start = _anchors(lines)
        order = sorted(anchors.items(), key=lambda kv: kv[1])
        cells = []                          # (line index, column, start, text)
        for index in range(start, len(lines)):
            line = lines[index]
            if LAYOUT_PAGE_NUMBER.match(line):
                continue
            for at, words in _segments(line):
                column = min(order, key=lambda kv: abs(kv[1] - at))[0]
                if column == "description" or at >= anchors["description"]:
                    column = "description"
                cells.append((index, column, at, words))
        page_items = []
        for index, column, at, words in cells:
            if column == "item" and ITEM.match(words):
                item = {"code": digits(words), "printed": words, "description": "", "page": page_number,
                        "line": index, **{party: [] for party in PARTIES}}
                page_items.append(item)
        if not page_items:
            raise ValueError("Section C: no item on page %d" % (page_number + 1))
        marks = {}                          # column -> "ex." or "see" waiting for the next code below it
        for index, column, at, words in cells:
            if column not in PARTIES:
                continue
            if words in ("ex.", "see"):
                marks[column] = words
                continue
            mark = marks.pop(column, None)
            if mark == "see" and ITEM.match(words):
                owner = _owner(page_items, items, index, None)
                owner[column].append({"line": "", "printed": "see " + words, "partial": False})
            elif NATIONAL.match(words):
                owner = _owner(page_items, items, index, digits(words)[:6])
                owner[column].append({"line": digits(words), "printed": words, "partial": mark == "ex."})
            else:
                raise ValueError("Section C: cannot read %r under %s on page %d" % (words, column, page_number + 1))
        headings = _describe(cells, page_items, items, headings)
        items += page_items
    for item in items:
        del item["line"]
    return items


def _owner(page_items, before, index, subheading):
    """The item a code printed on line `index` belongs to; see parse_section_c."""
    same = [i for i in page_items if subheading is None or i["code"][:6] == subheading]
    above = [i for i in same if i["line"] <= index]
    if above:
        return above[-1]
    if same:
        return same[0]
    earlier = [i for i in before if subheading is None or i["code"][:6] == subheading]
    if not earlier:
        raise ValueError("Section C: no item for a code of %s" % subheading)
    return earlier[-1]


def _describe(cells, page_items, before, headings):
    """Fill each item's description from the description column, and return the headings still open.

    The column holds runs of lines split by blank lines. A run that ends with a colon just before an item's
    line ("Fruit or vegetable juices, fortified with minerals or vitamins:") heads the items below it that are
    printed further right; any other run belongs to the item above it (or below it, at the top of a page)."""
    lines = {}
    for index, column, at, words in cells:
        if column == "description":
            lines.setdefault(index, (at, []))[1].append(words)
    starts = {i["line"]: i for i in page_items}
    runs, run, last = [], None, None
    for index in sorted(set(lines) | set(starts)):
        if index in starts or run is None or index != last + 1:
            run = {"first": index, "last": index, "indent": None, "text": [], "item": starts.get(index)}
            runs.append(run)
        run["last"] = index
        if index in lines:
            at, words = lines[index]
            run["indent"] = at if run["indent"] is None else run["indent"]
            run["text"].append(" ".join(words))
        last = index
    current = before[-1] if before else None
    pending = []

    def finish(item, headings):
        """The item's description from the headings open above it, closing those its own words are not under."""
        own = item.pop("_own", [])
        indent = min((r["indent"] for r in own), default=None)
        if indent is not None:
            headings = [h for h in headings if h["indent"] < indent]
        words = [" ".join(h["text"]) for h in headings] + [" ".join(r["text"]) for r in own]
        item["description"] = re.sub(r"\s+", " ", " ".join(words)).replace(" -", "-").strip()
        return headings

    for run in runs:
        if run["item"] is None:
            pending.append(run)
            continue
        # Headings waiting above this item, then the item's own words. A heading may end on the item's own
        # line ("... fortified with minerals or" above, "vitamins:" beside 2106.90.bb).
        heading_here = None
        if run["text"] and run["text"][-1].endswith(":") and pending and pending[-1]["last"] == run["first"] - 1:
            above = pending.pop()
            heading_here = dict(above, text=above["text"] + run["text"])
            run = dict(run, text=[])
        new_headings = []
        for waiting in pending:
            if waiting["text"] and waiting["text"][-1].endswith(":"):
                new_headings.append(waiting)
            elif current is not None and current["page"] == run["item"]["page"]:
                _add(current, waiting)
            else:
                _add(run["item"], waiting)
        if heading_here:
            new_headings.append(heading_here)
        if current is not None and "_own" in current:
            headings = finish(current, headings)
        for heading in new_headings:
            headings = [h for h in headings if h["indent"] < heading["indent"]] + [heading]
        pending = []
        current = run["item"]
        current["_own"] = []
        _add(current, run)
    for waiting in pending:
        _add(current, waiting)
    if current is not None and current in page_items:
        headings = finish(current, headings)
    return headings


def _add(item, run):
    if run["text"]:
        item.setdefault("_own", []).append(run)


# -- Articles 4.11 (Accumulation) and 4.12 (De Minimis), quoted on the origin workbook's Sources sheet ------

ARTICLES = ("Article 4.11:", "Article 4.13:")


def articles_excerpt(text):
    """Articles 4.11 and 4.12 of the chapter's text, one paragraph per line, without page numbers and with the
    spaces pypdf puts inside words ("non- originating", "othe rwise") where the stored text shows them."""
    start = text.index(ARTICLES[0])
    end = text.index(ARTICLES[1], start)
    paragraphs, current = [], []
    for line in text[start:end].splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if re.fullmatch(r"4-\d+", line):
            continue
        if not line:
            if current:
                paragraphs.append(" ".join(current))
            current = []
            continue
        current.append(line)
    if current:
        paragraphs.append(" ".join(current))
    out = "\n\n".join(paragraphs)
    for split, whole in (("non- ", "non-"), ("Product- ", "Product-"), ("othe rwise", "otherwise"),
                         ("adjust ed", "adjusted"), ("Article s", "Articles"), ("4- A", "4-A"), ("Party  when", "Party when"),
                         ("the  territory", "the territory")):
        out = out.replace(split, whole)
    return out + "\n"


def article_paragraph(text, article, number):
    """The words of paragraph `number` of Article 4.11 or 4.12 in the stored excerpt."""
    body = text[text.index("Article %s:" % article):]
    following = re.search(r"\nArticle \d", body[1:])
    body = body[:following.start() + 1] if following else body
    match = re.search(r"(?ms)^%d\. (.*?)(?=^\d+\. |\Z)" % number, body)
    return re.sub(r"\s+", " ", match.group(1)).strip()


# -- The three items the rules name that Section C leaves out, from the US text of the rules --------------------------

# The rules of Section B name 118 Party-specific tariff items; the table of Section C gives 115 of them their lines and
# leaves out 8483.50.aa, 8529.90.cc and 8702.90.bb. The agreement's own text says what 8529.90.cc covers (Note 3 to
# Chapter 85) but prints no line for any of the three. The United States wrote the same rules into its tariff schedule
# as General Note 11 of the HTSUS, with each Party-specific item replaced by the US 8-digit lines it stands for; three
# passages of that note give the US lines of the three items. `general_note_11_excerpt` keeps those passages word for
# word (and the edition they were read from), and warehouse/seeds/section_c_supplement.csv quotes them line by line.
GENERAL_NOTE_11_URL = "https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes"
GENERAL_NOTE_11_PASSAGES = (
    # (label, the words the passage starts with, the words it ends with)
    ("Chapter 40, subdivision 6(A) (for 8702.90.bb)",
     "6. (A) A change to tubes, pipes, or hoses of subheading 4009.12,", "except from headings 4010 through 4017;"),
    ("Chapter 84, subdivision 178 (for 8483.50.aa)",
     "178. A change to subheading 8462.10 from any other heading,", "8483.50.40, 8483.50.60 or 8483.50.90."),
    ("Chapter 85, Chapter Rule 3 (for 8529.90.cc)",
     "Chapter Rule 3: Tariff items 8529.90.83,", "(e) Audio detection and amplification systems."),
)
EDITION = re.compile(r"Harmonized Tariff Schedule of the United States (Revision \d+ \(\d{4}\)|\(\d{4}\)[^\n]*)")


def general_note_11_excerpt(text):
    """The edition line and the three passages of General Note 11 (the text of the HTSUS General Notes PDF, page
    after page), each as one paragraph under its label. ValueError when a passage is not found, so a changed note is
    not stored in part."""
    flat = re.sub(r"\s+", " ", text)
    edition = EDITION.search(text)
    out = ["HTSUS General Note 11 (United States-Mexico-Canada Agreement), %s"
           % ("Harmonized Tariff Schedule of the United States " + edition.group(1) if edition else "edition not printed")]
    for label, start, end in GENERAL_NOTE_11_PASSAGES:
        at = flat.find(start)
        stop = flat.find(end, at)
        if at < 0 or stop < 0:
            raise ValueError("General Note 11: the passage %r was not found" % label)
        out.append("%s:\n%s" % (label, flat[at:stop + len(end)].strip()))
    return "\n\n".join(out) + "\n"


def general_note_11_passage(text, label_start):
    """The words of the stored passage whose label starts with label_start ("Chapter 84")."""
    match = re.search(r"(?m)^%s[^\n]*:\n(.*)$" % re.escape(label_start), text)
    return match.group(1).strip()


# -- Chapter 6, Article 6.1: de minimis by weight for textile and apparel goods ----------------------------------------

# Article 4.12.4 sends a textile or apparel good to Articles 6.1.2 and 6.1.3 in place of de minimis by value: the
# non-originating materials (chapters 50 to 60 and heading 96.19), or the fibers and yarns of the component that
# determines classification (chapters 61 to 63), that do not make the change may weigh no more than 10 percent of the
# good or of that component, and their elastomeric content no more than 7 percent. `chapter6_excerpt` keeps Article 6.1
# up to "Treatment of Sets", one paragraph a line, with the spaces pypdf puts inside words taken out.
CHAPTER_6_URL = "https://ustr.gov/sites/default/files/files/agreements/FTA/USMCA/Text/06%20Textiles%20and%20Apparel.pdf"


def chapter6_excerpt(text):
    """Paragraphs 1 to 3 of Article 6.1 of the Chapter 6 PDF's text, with their headings, one paragraph per block."""
    start = text.index("Article 6.1:")
    end = text.index("Treatment of Sets", start)
    paragraphs, current = [], []
    for line in text[start:end].splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if re.fullmatch(r"6-\d+", line):
            continue
        starts = re.match(r"^(\d+\.|Application of|De Minimis$)", line)
        if (not line or starts) and current:
            paragraphs.append(" ".join(current))
            current = []
        if line:
            current.append(line)
    if current:
        paragraphs.append(" ".join(current))
    out = "\n\n".join(paragraphs)
    for split, whole in (("non- originating", "non-originating"), ("Annex 4- B", "Annex 4-B"), (" ,", ",")):
        out = out.replace(split, whole)
    return re.sub(r" {2,}", " ", out) + "\n"


def chapter6_paragraph(text, number):
    """The words of paragraph `number` of Article 6.1 in the stored excerpt."""
    match = re.search(r"(?ms)^%d\. (.*?)(?=\n\n|\Z)" % number, text)
    return re.sub(r"\s+", " ", match.group(1)).strip()


# -- The Appendix to Annex 4-B: core parts, steel and aluminum, and labor value content of passenger vehicles and light trucks

# Section B sends headings 87.01 to 87.08 to the Appendix that follows Section C in the same Chapter 4 PDF. For a passenger
# vehicle or a light truck it adds four tests to the rule of its code: regional value content of 75 percent by net cost
# (Article 3.1), core parts of Table A.1 that are themselves originating at 75 percent, alone or averaged as one
# super-core (Articles 3.2, 3.7 and 3.9), 70 percent originating steel and aluminum among the producer's purchases
# (Article 6) and a labor value content of 40 or 45 percent (Article 7). `appendix_excerpt` keeps Articles 1, 3, 6 and 7
# and Tables A.1 and A.2 as text: paragraphs joined across page breaks, page numbers left out, the footnotes of those
# articles gathered at the end, a table row on one line; warehouse/seeds/automotive_core_parts.csv and
# automotive_thresholds.csv quote it.
APPENDIX_PARTS = (("Article 1:", "Article 2:"), ("Article 3:", "Article 4:"), ("Article 6:", "Article 8:"),
                  ("TABLE A.1", "TABLE B"))
APPENDIX_PAGE = re.compile(r"^4-B-1-\d+$")
APPENDIX_SPLITS = (("wi th", "with"), ("pourin g", "pouring"), ("permi tting", "permitting"), ("on -road", "on-road"),
                   ("off -road", "off-road"), ("off- road", "off-road"), ("compression -ignition", "compression-ignition"),
                   ("compression- ignition", "compression-ignition"), ("entertainmen t", "entertainment"),
                   ("high- wage", "high-wage"), ("high -wage", "high-wage"), ("regi onal", "regional"),
                   ("r egional", "regional"), ("alum inum", "aluminum"), ("sub ject", "subject"), ("discus s", "discuss"),
                   ("expe nditures", "expenditures"), ("prod uction", "production"), ("no t ", "not "),
                   ("cas e", "case"), ("p rovide", "provide"), ("ir on", "iron"), ("in to force", "into force"),
                   ("Annex 4- B", "Annex 4-B"), ("Product -Specific", "Product-Specific"),
                   ("Product- Specific", "Product-Specific"), ("high - wage", "high-wage"), ("High -wage", "High-wage"), ("all -terrain", "all-terrain"),
                   ("self -propelled", "self-propelled"), ("SAEJ3016- 2016", "SAEJ3016-2016"),
                   ("off -", "off-"), (" ,", ","))
TABLE_ROW = re.compile(r"^(?:Ex )?\d{4}\.\d{2} (?=[A-Z])")
SUPER_CORE_ROW = re.compile(r"^[A-Z][A-Z ]*[A-Z] (?=[A-Z][a-z])")
LIST_START = re.compile(r"^(?:\([a-z]+\)|\d+\.|Article \d|TABLE|Note:)")


def _appendix_lines(text):
    """The Appendix's lines from its title to Table B, as (line, page_break_before, page), without page numbers, and
    its footnotes as {number: (words, page)}. A run of spaces alone on a line starts the footnotes at the foot of a
    page; the page number ends them."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "APPENDIX"
                 and i > next(j for j, l in enumerate(lines) if l.strip().startswith(SECTION_C_TITLE[:9])))
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "TABLE B")
    body, notes, in_notes, broke, current, page = [], {}, False, False, None, 0
    for raw in lines[start:end]:
        line = re.sub(r"\s+", " ", raw).strip()
        if APPENDIX_PAGE.match(line):
            in_notes, broke, page = False, True, page + 1
            continue
        if not line and len(raw) >= 20:
            in_notes = True
            continue
        if in_notes:
            mark = re.match(r"^(\d{2,3}) (?=[A-Z])(.*)$", line)
            if mark and (current is None or int(mark.group(1)) == current + 1 or int(mark.group(1)) not in notes):
                current = int(mark.group(1))
                notes[current] = [mark.group(2), page]
            elif line and current is not None:
                notes[current][0] += " " + line
            continue
        if line:
            body.append((line, broke, page))
            broke = False
        elif not broke:
            body.append(("", False, page))
    return body, notes


def _fix(words):
    words = re.sub(r"\s+", " ", words).strip()
    for split, whole in APPENDIX_SPLITS:
        words = words.replace(split, whole)
    return words


def appendix_excerpt(text):
    """Articles 1, 3, 6 and 7 and Tables A.1 and A.2 of the Appendix to Annex 4-B (the Chapter 4 PDF's text), see above.
    ValueError when a part is not found, so a changed text is not stored in part."""
    body, notes = _appendix_lines(text)
    out, kept_notes = [], []
    for first, stop in APPENDIX_PARTS:
        at = next((i for i, (line, _, _) in enumerate(body) if line.startswith(first)), None)
        if at is None:
            raise ValueError("Appendix: %r was not found" % first)
        until = next((i for i in range(at + 1, len(body)) if body[i][0].startswith(stop)), len(body))
        table = first.startswith("TABLE")
        blocks, block = [], []
        pages = {page for _, _, page in body[at:until]}
        for line, broke, _ in body[at:until]:
            if table:
                if not line:
                    continue
                if line.startswith("TABLE") or TABLE_ROW.match(line) or SUPER_CORE_ROW.match(line) or not block \
                        or block[-1].endswith(("APPENDIX", "TRUCKS")) or line.startswith(("Note:", "HS 2012", "Column 1",
                                                                                          "PARTS ", "CORE PARTS")):
                    block.append(line)
                else:
                    block[-1] += " " + line
                continue
            if not line:
                if block:
                    blocks.append(block)
                block = []
                continue
            if broke:
                previous = " ".join(block or (blocks[-1] if blocks else []))
                ends = re.search(r"(?:[.;:]\d*(?:, \d+)*| or| and)$", previous) or LIST_START.match(line)
                if block and ends:
                    blocks.append(block)
                    block = []
                elif not block and blocks and not ends:
                    block = blocks.pop()
            block.append(line)
        if block:
            blocks.append(block)
        if table:
            out.append("\n".join(_fix(line) for line in block))
        else:
            out += [_fix(" ".join(b)) for b in blocks]
            for paragraph in out[-len(blocks):]:
                kept_notes += [int(n) for n in re.findall(r"(?<=[A-Za-z.;,)$])\s?(\d{2})(?=[\s,;.]|$)", paragraph)
                               if int(n) in notes and notes[int(n)][1] in pages]
    out = ["APPENDIX TO ANNEX 4-B: PROVISIONS RELATED TO THE PRODUCT-SPECIFIC RULES OF ORIGIN FOR AUTOMOTIVE GOODS "
           "(Articles 1, 3, 6 and 7, Tables A.1 and A.2)"] + out
    if kept_notes:
        out.append("Footnotes")
        out += ["%d %s" % (n, _fix(notes[n][0])) for n in sorted(set(kept_notes))]
    return "\n\n".join(out) + "\n"


def core_parts(text):
    """[{subheading, ex, description, row}] of Table A.1 in the stored excerpt, in the order printed: subheading as
    printed ('8407.31'), ex True for a row marked "Ex" (only some goods of the subheading are core parts: the
    description says which), row the line as stored."""
    table = text[text.index("TABLE A.1"):text.index("TABLE A.2")]
    out = []
    for line in table.splitlines():
        match = re.match(r"^(Ex )?(\d{4}\.\d{2}) (.*)$", line)
        if match:
            out.append({"subheading": match.group(2), "ex": bool(match.group(1)), "description": match.group(3),
                        "row": line})
    return out


def super_core_parts(text):
    """[(part, components)] of Table A.2 in the stored excerpt: Column 1 (the parts averaged as one super-core under
    Article 3.9) and Column 2 (the components whose value may be counted alone under Article 3.8(b))."""
    table = text[text.index("TABLE A.2"):]
    table = table[:table.index("\n\n")] if "\n\n" in table else table
    out = []
    for line in table.splitlines():
        match = SUPER_CORE_ROW.match(line)
        if match:
            out.append((match.group(0).strip(), line[match.end():].strip()))
    return out


def appendix_flat(text):
    """The stored excerpt with every run of whitespace made one space, for finding a quote that crosses lines."""
    return re.sub(r"\s+", " ", text)
