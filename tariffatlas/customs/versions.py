"""What changed between two versions of a shipment worksheet: the inputs, every line, and the stored schedule."""
import hashlib
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode

from ..history import touching
from .reading import COLUMNS


@dataclass(frozen=True)
class Line:
    label: str
    before: float          # None when the line is only in the other version
    after: float

    @property
    def change(self):
        return (self.after or 0.0) - (self.before or 0.0)


def lines(result):
    """{label: amount} of every line, totals included."""
    out = {}
    for step in result.steps:
        out[step.label] = out.get(step.label, 0.0) + step.amount
    out.update({"Entered value": result.entered_value, "Duty and fees owed": result.owed,
                "Landed cost": result.landed_cost})
    return out


def compare(before, after):
    """[Line] in the order of the later version, lines dropped from it last; unchanged lines left out."""
    old, new = lines(before), lines(after)
    labels = list(new) + [label for label in old if label not in new]
    return [Line(label, old.get(label), new.get(label)) for label in labels
            if old.get(label) is None or new.get(label) is None or abs(new[label] - old[label]) >= 0.005]


def changed_inputs(before, after):
    """[(field, before, after)] of the text fields that differ."""
    return [(name, before.get(name, ""), after.get(name, "")) for name in dict.fromkeys([*before, *after])
            if (before.get(name) or "").strip() != (after.get(name) or "").strip()]


def kept_fields(query):
    """{column: text} of a kept version's link query, as the shipment form reads it: several product lists become
    one text, and anything that is not a column is left out."""
    fields = {name: "" for name in COLUMNS}
    lists = []
    for name, value in parse_qsl(query or "", keep_blank_values=True):
        if name == "product_lists":
            lists.append(value)
        elif name in fields:
            fields[name] = value
    fields["product_lists"] = " ".join(v for v in lists if v)
    return fields


def kept_id(query, kept_on):
    """A short id of one kept version: the same inputs kept on the same data date always give the same id, whatever
    the order of the link's fields or its blank ones."""
    fields = kept_fields(query)
    canonical = urlencode(sorted((name, value.strip()) for name, value in fields.items() if value.strip()))
    return hashlib.sha256(("%s|%s" % (canonical, kept_on)).encode("utf-8")).hexdigest()[:12]


def schedule_changes(history, since, result):
    """[history.Change] recorded in the stored schedule after `since` (the date of the data a version was worked out
    on) that can move this shipment's duty: its own HTS line, the chapter 99 headings on its worksheet, and any
    heading that names its origin. Empty when nothing was recorded after `since`."""
    dates = history.dates()
    if not dates or since >= dates[-1]:
        return []
    codes = {step.label.split(",")[0] for step in result.steps if step.part == "chapter 99"}
    if result.entry.schedule is not None:
        codes |= {result.entry.schedule.line.htsno, result.entry.schedule.rate_line.htsno}
    return touching(history.changes_between(since, dates[-1]), codes, result.entry.origin)
