"""What changed between two versions of a shipment worksheet: the inputs and every line."""
from dataclasses import dataclass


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
