"""Which chapter 99 headings belong to which tariff action, and is it still running?

The schedule prints ended duties next to live ones. data/programs.json assigns each
reviewed range of headings a status, and every status must quote a stored Federal
Register document word for word. `missing_evidence` is the check; a test runs it.
Headings outside every range are reported as "not reviewed" and never counted.
"""
import json

from .paths import DATA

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


def overlapping_ranges(programs):
    spans = sorted((low, high, p["id"]) for p in programs for low, high in p["ranges"])
    return [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] <= a[1]]


def missing_evidence(programs, documents):
    """[(program id, document number)] whose quote is not in the stored text."""
    text = {d["document_number"]: d["text"] for d in documents}
    missing = []
    for program in programs:
        if not program["evidence"]:
            missing.append((program["id"], None))
        for item in program["evidence"]:
            if item["quote"] not in text.get(item["document"], ""):
                missing.append((program["id"], item["document"]))
    return missing
