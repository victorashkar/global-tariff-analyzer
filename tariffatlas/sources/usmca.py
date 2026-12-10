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
ALTERNATIVE_BREAK = re.compile(r"[;,]\s*(?:or\s+)?(?=(?:A change|No required change|No required tariff change|No change) )")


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


def paragraphs(text):
    """[paragraph text] of the excerpt, whitespace joined. A blank line ends a paragraph, and so does a line
    that starts a rule, a note, a chapter or a scope ("For a good of subheading 8408.20 for use in a heavy
    truck:"), since the PDF does not always leave a blank line before one."""
    out, previous = [[]], ""
    for line in text.splitlines():
        heading = HEADER.match(line)
        starts = (heading and re.match(r"^(?:%s|Note|For )|$" % "|".join(STARTS), heading.group("rest") or "")
                  or line.startswith("Note") or CHAPTER.match(line) or SECTION.match(line)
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
    or Chapter 54 through 55". A bare number counts as a chapter only after the word Chapter."""
    tokens = re.findall(r"Chapters?|tariff items?|subheadings?|headings?|through|%s|\b\d{1,2}\b" % CODE, text)
    out, chapter, pending_through = [], False, False
    for token in tokens:
        if token.startswith("Chapter"):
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
                   "rvc_transaction_value": None, "rvc_net_cost": None, "condition": "", "applies_to": "",
                   "parsed": True}
    rvc = RVC.search(rest)
    if rvc:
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
    if no_change:
        level, alternative["applies_to"] = _target(no_change.group(1))
        alternative["parsed"] &= level is not None and alternative["rvc_net_cost"] is not None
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
            words = re.sub(r"Chapters?|tariff items?|subheadings?|headings?|through|%s|\b\d{1,2}\b|,|\bor\b|\band\b"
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
    asks = [a["rvc_net_cost"] is not None or a["rvc_transaction_value"] is not None for a in alternatives]
    return "none" if not any(asks) else "addition" if all(asks) else "alternative"


def parse(text):
    """[rule] of Section B, in the order printed. A rule: first, last (digits), level, chapter, chapter_title,
    scope, note, vehicle_note, text, rvc_role, alternatives (see parse_alternative).

    A code with rules for parts of its goods ("For a good of subheading 8408.20 for use in a heavy truck:")
    gives one rule per scope, each with the same codes; scope is '' for the usual case.
    """
    rules, current, chapter, state = [], None, ("", ""), None
    footnoted = {code for line in text.splitlines() for code in _footnoted(line)}

    def start(first, last, scope, text, note=""):
        rule = {"first": digits(first), "last": digits(last or first), "level": _level(first), "chapter": chapter[0],
                "chapter_title": chapter[1], "scope": scope, "note": note, "text": text,
                "vehicle_note": first in footnoted or (last or "") in footnoted}
        rules.append(rule)
        return rule

    for paragraph in paragraphs(annex_4b(text)):
        heading = HEADER.match(paragraph)
        rest = (heading.group("rest") or "") if heading else ""
        title = CHAPTER.match(paragraph)
        if title:
            chapter, current, state = (title.group(1).zfill(2), title.group(2)), None, None
        elif SECTION.match(paragraph):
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
        elif paragraph.startswith("For ") and paragraph.endswith(":"):
            if current["text"] or current["scope"]:
                current = start(*_printed(current), paragraph.rstrip(":"), "", current["note"])
            else:
                current["scope"] = paragraph.rstrip(":")
            state = "scope"
        elif paragraph.startswith("Note"):
            if THEREAFTER.match(paragraph):
                current["text"] = ""
            current["note"] = (current["note"] + " " + paragraph).strip()
            state = "note"
        elif paragraph.startswith(STARTS) or state == "rule":
            current["text"] = (current["text"] + " " + paragraph).strip()
            state = "rule"
        elif state == "note":
            current["note"] += " " + paragraph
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
