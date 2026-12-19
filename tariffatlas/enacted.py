"""Partner measures against US goods as enacted, beside the WTO notices (issue 186).

A WTO notice (data/wto/notice_lines.csv) says what a member may charge; the member's regulation says what its customs
will charge and from when. The EU's implementing regulations are read by sources/eu_acts.py into data/enacted/:

- acts.csv: each act, when it was published, the day it entered into force and, for a repealed act, the day the act
  repealing it entered into force;
- annexes.csv: each annex of a measures act with the date Article 2 says its duty applies from and the quote;
- lines.csv: one row per printed line: CN code (8 digits), TARIC code (10 digits, where the annex prints one), the
  6-digit HS code, the cell as printed and the extra duty in percent;
- suspensions.csv: each period another act suspends a measures act, with the sentences the dates are read from;
- texts.jsonl: the whole text of each act, flat, for the quotes.

A line's status on a day, the same rule as the dbt model int_enacted_periods:

- before its act enters into force, or from the day the act repealing it enters into force: not enacted (the line
  is then "notified only" if a notice lists it, and absent otherwise);
- on a day a suspension of its act covers: "enacted, pending", reason "suspended by <act>";
- before the date its annex applies from: "enacted, pending", reason "applies from <date>";
- otherwise "in force".

For one CN code the best status of its lines wins (in force, then enacted pending, then notified only); where one
act lists the code in two annexes with the same status (2025/1564 lists 9504 40 00, playing cards, in Annex I at 10%
and Annex II at 4%) both duties are laid on and add up; where it prints the code as two TARIC lines at one rate
(aircraft, Annex XI) that rate counts once.
"""
import csv
import datetime
import json
import re
from collections import defaultdict
from pathlib import Path

from .sources import eu_acts

FOLDER = ("enacted",)
ACTS, ANNEXES, LINES, SUSPENSIONS, TEXTS = "acts.csv", "annexes.csv", "lines.csv", "suspensions.csv", "texts.jsonl"
IN_FORCE, PENDING, NOTIFIED = "in force", "enacted, pending", "notified only"
RANK = {IN_FORCE: 0, PENDING: 1, NOTIFIED: 2}


def folder(data):
    return Path(data).joinpath(*FOLDER)


def _write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def refresh(data, fetch=eu_acts.fetch, log=print):
    """Fetch every act of eu_acts.ACTS, read it and write the five files; return a summary for the manifest."""
    markups = {spec["act"]: fetch(spec["celex"]) for spec in eu_acts.ACTS}
    acts, annexes, lines, suspensions, texts = eu_acts.read_all(markups)
    out = folder(data)
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / ACTS, acts, eu_acts.ACT_FIELDS)
    _write_csv(out / ANNEXES, annexes, eu_acts.ANNEX_FIELDS)
    _write_csv(out / LINES, [dict(r, extra_rate="%g" % r["extra_rate"]) for r in lines], eu_acts.LINE_FIELDS)
    _write_csv(out / SUSPENSIONS, suspensions, eu_acts.SUSPENSION_FIELDS)
    by_act = {a["act"]: a for a in acts}
    (out / TEXTS).write_text("".join(json.dumps({"act": act, "celex": by_act[act]["celex"], "url": by_act[act]["url"],
                                                 "text": text}, ensure_ascii=False, sort_keys=True) + "\n"
                                     for act, text in texts.items()), encoding="utf-8")
    for a in acts:
        log("  %s %s, in force from %s%s" % (a["act"], a["kind"], a["in_force_from"],
                                             ", repealed from " + a["repealed_from"] if a["repealed_from"] else ""))
    return {"acts": len(acts), "annexes": len(annexes), "records": len(lines), "suspensions": len(suspensions)}


def act_key(act):
    """'2025/778' -> (2025, 778), so that 2025/1564 sorts after 2025/778."""
    year, number = act.split("/")
    return int(year), int(number)


NEW_FIELDS = ["act", "annex", "code", "reason"]


def new_lines(lines, notice_lines):
    """The enacted lines (CN code of 8 digits, per act and annex) that no stored notice of the same member lists,
    each with the reason of eu_acts.NEW_REASONS for its annex; ValueError for one whose annex has no reason."""
    notified = {(r["member"], r["code"]) for r in notice_lines}
    rows, unexplained = {}, set()
    for r in lines:
        if (r["member"], r["code"]) in notified:
            continue
        reason = eu_acts.NEW_REASONS.get((r["act"], r["annex"]))
        if reason is None:
            unexplained.add((r["act"], r["annex"], r["code"]))
        rows[(r["act"], r["annex"], r["code"])] = {"act": r["act"], "annex": r["annex"], "code": r["code"],
                                                   "reason": reason}
    if unexplained:
        raise ValueError("enacted lines on no stored notice, in an annex with no reason: %s" % sorted(unexplained))
    return [rows[k] for k in sorted(rows, key=lambda k: (act_key(k[0]), eu_acts.roman(k[1]), k[2]))]


def write_new_lines(data, seed):
    """Write the seed of enacted lines no stored notice lists from the stored files; return its row count."""
    rows = new_lines(_read_csv(folder(data) / LINES), _read_csv(Path(data) / "wto" / "notice_lines.csv"))
    _write_csv(Path(seed), rows, NEW_FIELDS)
    return len(rows)


def _date(text):
    return datetime.date.fromisoformat(text) if text else None


class Enacted:
    """The stored acts, annexes, lines and suspensions, with the notified lines beside them."""

    def __init__(self, data, manifest=None):
        out = folder(data)
        self.entry = (manifest or {}).get("enacted", {})
        self.acts = {a["act"]: a for a in _read_csv(out / ACTS)}
        self.annexes = {(a["act"], a["annex"]): a for a in _read_csv(out / ANNEXES)}
        self.suspensions = defaultdict(list)
        for s in _read_csv(out / SUSPENSIONS):
            self.suspensions[s["suspends"]].append(s)
        self.lines = defaultdict(list)
        for r in _read_csv(out / LINES):
            self.lines[r["code"]].append(dict(r, extra_rate=float(r["extra_rate"])))
        self.notified = defaultdict(list)
        notices = {n["symbol"]: n for n in _read_csv(Path(data) / "wto" / "notices.csv")}
        for r in _read_csv(Path(data) / "wto" / "notice_lines.csv"):
            notice = notices.get(r["symbol"], {})
            self.notified[r["code"]].append(dict(r, extra_rate=float(r["extra_rate"]) if r["extra_rate"] else None,
                                                 circulated=notice.get("circulated", "")))

    def __bool__(self):
        return bool(self.acts)

    @property
    def as_of(self):
        return _date(self.entry.get("retrieved", ""))

    def line_status(self, line, on):
        """(status, reason, reason act) of one printed line on a day, or None where its act is not law that day."""
        act = self.acts[line["act"]]
        if on < _date(act["in_force_from"]) or (act["repealed_from"] and on >= _date(act["repealed_from"])):
            return None
        for s in self.suspensions[line["act"]]:
            if _date(s["suspended_from"]) <= on and (not s["suspended_until"] or on <= _date(s["suspended_until"])):
                return PENDING, "suspended by %s" % s["act"], s["act"]
        applies = _date(self.annexes[(line["act"], line["annex"])]["applies_from"])
        if on < applies:
            return PENDING, "applies from %s" % applies.isoformat(), line["act"]
        return IN_FORCE, "", line["act"]

    def code_status(self, code, on, member=eu_acts.MEMBER):
        """The answer for one CN code of 8 digits on a day: a dict with status, the enacted rate with its act,
        annexes, the date it applies from and the reason, and the notified rate with its notice; None where the code
        is neither enacted nor notified that day."""
        notified = [n for n in self.notified.get(code, []) if n["member"] == member
                    and n["circulated"] and _date(n["circulated"]) <= on]
        rated = [n["extra_rate"] for n in notified if n["extra_rate"] is not None]
        answer = {"code": code, "on": on, "member": member,
                  "notices": sorted({n["symbol"] for n in notified}),
                  "notified_rate": max(rated) if rated else None,
                  "status": NOTIFIED if notified else None, "act": None, "annexes": [], "enacted_rate": None,
                  "applies_from": None, "reason": "", "reason_act": None, "url": None}
        held = []
        for line in self.lines.get(code, []):
            if line["member"] != member:
                continue
            found = self.line_status(line, on)
            if found:
                held.append((found, line))
        if not held:
            return answer if notified else None
        best = min(RANK[f[0]] for f, _ in held)
        held = [(f, line) for f, line in held if RANK[f[0]] == best]
        act = max((line["act"] for _, line in held), key=act_key)          # the newest act
        held = [(f, line) for f, line in held if line["act"] == act]
        by_annex = defaultdict(float)
        for _, line in held:
            by_annex[line["annex"]] = max(by_annex[line["annex"]], line["extra_rate"])
        (status, reason, reason_act) = min(f for f, _ in held)
        answer.update(status=status, act=act, annexes=sorted(by_annex, key=eu_acts.roman),
                      enacted_rate=sum(by_annex.values()), reason=reason, reason_act=reason_act,
                      applies_from=min(_date(self.annexes[(act, a)]["applies_from"]) for a in by_annex),
                      url=self.acts[act]["url"])
        return answer

    def below_notified(self, on, member=eu_acts.MEMBER):
        """The number of CN codes enacted (pending or in force) on a day at a lower rate than they were notified."""
        count = 0
        for code in sorted(set(self.lines) & set(self.notified)):
            answer = self.code_status(code, on, member)
            if answer and answer["act"] and answer["notified_rate"] is not None \
                    and answer["enacted_rate"] < answer["notified_rate"]:
                count += 1
        return count

    def summary(self, on, member=eu_acts.MEMBER):
        """{status: number of CN codes} on a day, over every code enacted or notified by the member."""
        counts = defaultdict(int)
        for code in sorted(set(self.lines) | set(self.notified)):
            answer = self.code_status(code, on, member)
            if answer:
                counts[answer["status"]] += 1
        return dict(counts)


def label(answer):
    """Which rate an answer gives: 'Enacted rate' where a regulation lists the code that day, else 'Notified rate'."""
    if answer is None:
        return None
    return "Enacted rate" if answer["act"] else "Notified rate"


def describe(answer):
    """One sentence for the country page and the question box, after its label (see `label`)."""
    if answer is None:
        return None
    code = "%s %s %s" % (answer["code"][:4], answer["code"][4:6], answer["code"][6:8])
    if answer["status"] == NOTIFIED:
        rate = ("%g%%" % answer["notified_rate"]) if answer["notified_rate"] is not None else "a rate not named"
        return ("CN %s, %s in %s; no enacted line on %s." % (
            code, rate, ", ".join(answer["notices"]), answer["on"].isoformat()))
    annexes = ("Annexes " + " and ".join(answer["annexes"])) if len(answer["annexes"]) > 1 \
        else "Annex " + answer["annexes"][0]
    text = "CN %s, %g%% under Implementing Regulation (EU) %s, %s, from %s" % (
        code, answer["enacted_rate"], answer["act"], annexes, answer["applies_from"].isoformat())
    if answer["status"] == IN_FORCE:
        text += "; in force on %s" % answer["on"].isoformat()
    else:
        text += "; on %s pending (%s)" % (answer["on"].isoformat(), answer["reason"])
    if answer["notices"]:
        if answer["notified_rate"] is not None:
            text += "; notified at %g%% in %s" % (answer["notified_rate"], ", ".join(answer["notices"]))
        else:
            text += "; notified in %s, which names no rate" % ", ".join(answer["notices"])
    else:
        text += "; not on any stored WTO notice"
    return text + "."


CODE = re.compile(r"(?<!\d)(\d{4})[ .]?(\d{2})[ .]?(\d{2})(?!\d)")


def read_code(text):
    """'1201 90 00', '1201.90.00' or '12019000' -> '12019000'; ValueError for anything else."""
    found = CODE.fullmatch((text or "").strip())
    if not found:
        raise ValueError("Enter a CN code of 8 digits, such as 1201 90 00")
    return "".join(found.groups())


def read_day(text, default):
    """A date written YYYY-MM-DD, or `default` when blank; ValueError otherwise."""
    text = (text or "").strip()
    if not text:
        return default
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise ValueError("Enter the date as YYYY-MM-DD, such as 2025-09-07")


def citation(enacted, answer):
    """The source line of one answer: the act read (EUR-Lex) for an enacted rate, the notice for a notified one."""
    if answer["act"]:
        act = enacted.acts[answer["act"]]
        annexes = ", ".join(answer["annexes"])
        return {"source": "Commission Implementing Regulation (EU) %s, Annex %s (EUR-Lex)" % (act["act"], annexes),
                "url": act["url"], "period": "published %s" % act["published"],
                "retrieved": enacted.entry.get("retrieved", "")}
    return {"source": "WTO notice %s" % ", ".join(answer["notices"]), "url": "https://docs.wto.org",
            "period": "", "retrieved": ""}


def searched_citation(enacted):
    """The source of an answer that finds a code on no list: every act and notice read."""
    measures = sorted((a for a in enacted.acts if enacted.acts[a]["kind"] == "measures"), key=act_key)
    return {"source": "Implementing Regulations %s and their suspensions, and the WTO notices against US goods" % (
                ", ".join("(EU) %s" % a for a in measures)),
            "url": enacted.acts[measures[-1]]["url"] if measures else "https://eur-lex.europa.eu",
            "period": "", "retrieved": enacted.entry.get("retrieved", "")}


def view(store, iso3, on_text=None, code_text=None):
    """What the country page shows of the measures enacted against US goods for one place: None where no member's
    notice covers it; else the member, the status counts on the chosen day, the acts and suspensions, and the
    answer for a code when one is asked, or the error that stops it. None too for a member with no notice against
    US goods stored (Brazil's are against the EU)."""
    member = store.partner_measures.member(iso3)
    if not member or not store.partner_measures.notices_for(iso3):
        return None
    enacted = store.enacted
    default = enacted.as_of or datetime.date.today()
    out = {"member": member, "on": default, "error": None, "answer": None, "sentence": None, "code": code_text or "",
           "as_of": enacted.as_of, "acts": [], "suspensions": [], "counts": {}, "below": 0}
    try:
        out["on"] = read_day(on_text, default)
        code = read_code(code_text) if (code_text or "").strip() else None
    except ValueError as exc:
        out["error"], code = str(exc), None
    if member != eu_acts.MEMBER or not enacted:
        return out
    out["acts"] = sorted((a for a in enacted.acts.values() if a["kind"] == "measures"), key=lambda a: act_key(a["act"]))
    out["suspensions"] = [s for a in out["acts"] for s in enacted.suspensions[a["act"]]]
    out["counts"] = enacted.summary(out["on"], member)
    out["below"] = enacted.below_notified(out["on"], member)
    if code:
        answer = enacted.code_status(code, out["on"], member)
        out["answer"], out["sentence"], out["label"] = answer, describe(answer), label(answer)
        if answer is None:
            out["sentence"] = ("CN %s %s %s: neither notified nor enacted by %s on %s." % (
                code[:4], code[4:6], code[6:], member, out["on"].isoformat()))
        else:
            out["citation"] = citation(enacted, answer)
    return out
