"""Which chapter 99 headings belong to which tariff action, and is it still running?

The schedule prints ended duties next to live ones. data/programs.json assigns each
reviewed range of headings a status, and every status must quote a stored Federal
Register document word for word. So must a program's drawback rule and each condition it sets, where its document states them. `missing_evidence` is the check; a test runs it.
Headings outside every range are reported as "not reviewed" and never counted.
"""
import datetime
import json
import re

from .paths import DATA
from .sources import fedreg

NOT_REVIEWED = {"id": "not-reviewed", "name": "Not reviewed", "authority": "", "ranges": [],
                "scope": "unknown", "status": "not reviewed",
                "note": "The heading is in the schedule, but this project has not matched it to a "
                        "Federal Register document, so it is listed and not used in any calculation.",
                "evidence": []}


def load(path=DATA / "programs.json"):
    return json.loads(path.read_text(encoding="utf-8"))


def program_for(htsno, programs):
    for program in programs:
        if any(low <= htsno <= high for low, high in program["ranges"]):
            return program
    return NOT_REVIEWED


DATE = r"([A-Z][a-z]+ \d{1,2}, \d{4})"
STARTS = re.compile(r"^Effective with respect to entries,? on or after " + DATE)
RUNS = re.compile(r"on or after " + DATE + r",? and before " + DATE)
NOTE = re.compile(r"\[Compiler.s note:[^\]]*\b(suspended|terminated|expired)\b", re.I)


def _date(text):
    return datetime.datetime.strptime(text, "%B %d, %Y").date()


def heading_status(description, program_status, as_of):
    """A heading's own words can switch it off even while its action runs.

    as_of is the date the schedule was retrieved, not the date the app is opened.
    """
    if program_status != "in force":
        return program_status
    note = NOTE.search(description)
    if note:
        return "suspended" if note.group(1).lower() == "suspended" else "ended"
    runs = RUNS.search(description)
    if runs and _date(runs.group(2)) <= as_of:
        return "ended"
    starts = STARTS.search(description)
    if starts and _date(starts.group(1)) > as_of:
        return "not started"
    return program_status


def overlapping_ranges(programs):
    spans = sorted((low, high, p["id"]) for p in programs for low, high in p["ranges"])
    return [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] <= a[1]]


def quoted_text(document, part=None):
    """The text a quote must be found in: the whole document, or the one part it names ("body", "Annex I")."""
    if document is None:
        return ""
    if part is None:
        return document["text"]
    found = [p for p in fedreg.split_parts(document["text"], document.get("type") == "Presidential Document")
             if p["part"] == part]
    return "".join(document["text"][p["char_start"]:p["char_end"]] for p in found)


def missing_evidence(programs, documents):
    """[(program id, document number)] whose quote is not in the stored text, or not in the annex it names."""
    by_number = {d["document_number"]: d for d in documents}
    missing = []
    for program in programs:
        if not program["evidence"]:
            missing.append((program["id"], None))
        rule = program.get("drawback")
        conditions = [dict(c, document=rule["document"]) for c in rule.get("conditions", ())] if rule else []
        for item in program["evidence"] + ([rule] if rule else []) + conditions:
            if item["quote"] not in quoted_text(by_number.get(item["document"]), item.get("part")):
                missing.append((program["id"], item["document"]))
    return missing
