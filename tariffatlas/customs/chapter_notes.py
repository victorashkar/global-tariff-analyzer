"""The chapter notes of USMCA Annex 4-B for chapters 61 to 63: materials that must be formed in the region whatever
the rule of the good's code says.

The rule of a garment's code (say 62.05: "a change ... from any other chapter, except from" the yarns and fabrics of
chapters 51 to 55, 58 and 60) is yarn forward: the fabric of the shell must be woven or knit in the region from yarn
spun there. Chapter Note 2 of chapter 62 (Note 1 of chapters 61 and 63) applies the rule only to the component that
determines the good's classification, so sewing thread, pocket bags and narrow elastic tape are outside it, and de
minimis by weight (Article 6.1.3) would forgive them anyway. The notes below reach them "notwithstanding" that:

    sewing thread       61 Note 3, 62 Note 4: thread of heading 52.04, 54.01 or 55.08, or yarn of 54.02 used as
                        sewing thread, must be formed and finished in the territory of the Parties (from July 1, 2021)
    pocket bag fabric   61 Note 4, 62 Note 5: formed and finished in the Parties from yarn wholly formed in the
                        Parties (from January 1, 2022; blue denim apparel, 62 Note 5's first paragraph, from
                        January 1, 2023)
    narrow fabrics      61 Note 2, 62 Note 3: fabrics of 5806.20 (narrow woven, with elastomeric yarn) or 60.02
                        (narrow knit, with elastomeric yarn) formed from yarn and finished in the Parties (from
                        January 1, 2022)
    coated fabrics      63 Note 2: every fabric used to make a fabric of 59.03 formed and finished in the Parties (from
                        January 1, 2022), except for goods of 63.05, 6306.12, 6306.22 and of 6307.90 other than
                        surgical drapes and national flags

The dates count from entry into force, July 1, 2020 (Proclamation 10053, stored). Chapter 62 Note 1 and the notes of
6205.20-6205.30 and 6207.11 let apparel whose outer shell is wholly of a fabric they list originate when cut and sewn
in the Parties and lift Notes 3 through 5; the page asks the user to say so (the box `listed_shell`), since no code can.
Annex 4-B sets no visible-lining rule for USMCA (NAFTA's Chapter 62 Note 2 had one): no such row is stored.

A good fails when one material a note reaches was formed outside the Parties, before the rule of its code is applied.
Materials are given on lines of their own (the field `note_materials`): what it is, its code, the country where it
was formed and finished, and for a pocket bag the country where its yarn was formed (`yarn Mexico`), for a fabric of
59.03 where the fabric it was made from was formed (`base fabric China`). A note whose material is not given is not
checked, and says so.

The notes are rows of the dbt seed warehouse/seeds/usmca_chapter_notes.csv, read for a code by
sql/chapter_notes_for_code.sql (tariff_book.chapter_notes); the page, the workbook's Chapter notes sheet and the
brief's slide all read these rows.
"""
import re
from dataclasses import dataclass, field
from datetime import date

from ..tariff_book import digits
from .tariff_shift import PARTIES, PARTY_WORDS, dotted

ENTRY_INTO_FORCE = date(2020, 7, 1)     # Proclamation 10053: "the USMCA will enter into force on July 1, 2020"
KINDS = {"sewing thread": "sewing_thread", "thread": "sewing_thread", "pocket bag": "pocket_bag",
         "pocket bag fabric": "pocket_bag", "fabric": "fabric"}
KIND_WORDS = {"sewing_thread": "sewing thread", "pocket_bag": "pocket bag fabric", "fabric": "fabric"}
NAMED = ("fabric", "sewing_thread", "pocket_bag")      # the kinds of note that name a material
YARN = re.compile(r"^yarn\s+(?:formed\s+in\s+|from\s+)?(.+)$", re.IGNORECASE)
BASE = re.compile(r"^base\s+fabrics?\s+(?:formed\s+in\s+|from\s+)?(.+)$", re.IGNORECASE)
COATED = "5903"                         # the heading of 63 Note 2, whose base fabric is asked


class NoteError(ValueError):
    pass


def party(words):
    """'Mexico' -> 'MX'; a country outside the Parties is kept as typed."""
    words = words.strip()
    return PARTY_WORDS.get(words.lower(), words)


def place(code):
    """'MX' -> 'Mexico'; another country as typed."""
    return PARTIES.get(code, code)


@dataclass(frozen=True)
class NoteMaterial:
    kind: str                   # sewing_thread, pocket_bag or fabric
    code: str                   # digits
    formed_in: str              # CA, MX, US, or a country as typed
    yarn_in: str = ""           # a pocket bag: where its yarn was formed
    base_in: str = ""           # a fabric of 59.03: where the fabric it was made from was formed
    line: int = 0

    @property
    def label(self):
        return "%s (%s)" % (KIND_WORDS[self.kind], dotted(self.code))


def read_note_materials(text):
    """[NoteMaterial] from lines "what, code, formed and finished in" with, for a pocket bag, "yarn <country>" and,
    for a fabric of 59.03, "base fabric <country>". NoteError names the first bad line."""
    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3 or not parts[2]:
            raise NoteError("Chapter-note material line %d: write what it is, its code and where it was formed, such "
                            "as sewing thread, 5508.10, Mexico." % number)
        kind = KINDS.get(parts[0].lower())
        if kind is None:
            raise NoteError("Chapter-note material line %d: %r is not one the notes name; write sewing thread, pocket "
                            "bag or fabric." % (number, parts[0]))
        code = digits(parts[1])
        if not code.isdigit() or not 4 <= len(code) <= 10:
            raise NoteError("Chapter-note material line %d: %r is not an HS code." % (number, parts[1]))
        yarn = base = ""
        for extra in parts[3:]:
            if YARN.match(extra):
                yarn = party(YARN.match(extra).group(1))
            elif BASE.match(extra):
                base = party(BASE.match(extra).group(1))
            elif extra:
                raise NoteError("Chapter-note material line %d: %r is not understood; write yarn Mexico or base fabric "
                                "Mexico." % (number, extra))
        if kind == "pocket_bag" and not yarn:
            raise NoteError("Chapter-note material line %d: the pocket bag notes ask where its yarn was formed too: add "
                            "yarn and the country, such as yarn Mexico." % number)
        if kind == "fabric" and code.startswith(COATED) and not base:
            raise NoteError("Chapter-note material line %d: Chapter 63 Note 2 asks where the fabrics used to make a "
                            "fabric of 59.03 were formed: add base fabric and the country, such as base fabric "
                            "Mexico." % number)
        out.append(NoteMaterial(kind, code, party(parts[2]), yarn, base, number))
    return out


@dataclass
class NoteCheck:
    note: object                # tariff_book.ChapterNote
    status: str                 # met, fails, depends, not given, not reached, not in force, lifted, applies, not claimed
    why: str
    material: NoteMaterial = None

    @property
    def reaches(self):
        """1 when the note reaches the good on the date of entry, as the workbook's input says."""
        return 1 if self.status in ("met", "fails", "depends", "not given") else 0

    @property
    def needs_yarn(self):
        return self.note.needs == "formed_and_yarn"

    @property
    def second_place(self):
        """Where the yarn (pocket bag) or the base fabric (59.03) was formed, or ''."""
        if self.material is None:
            return ""
        return self.material.yarn_in if self.note.needs == "formed_and_yarn" else \
            self.material.base_in if self.note.needs == "base_fabric" else ""

    @property
    def tested_place(self):
        """Where the material the note tests was formed: the material itself, or for 59.03 its base fabric."""
        if self.material is None:
            return ""
        return self.material.base_in if self.note.needs == "base_fabric" else self.material.formed_in


@dataclass
class NotesResult:
    good: str
    chapter: str
    entered: date
    checks: list                # [NoteCheck], in the order printed
    unmatched: list = field(default_factory=list)      # [(NoteMaterial, why)] no note of the chapter names
    denim: bool = False
    listed_shell: bool = False

    @property
    def failing(self):
        return [c for c in self.checks if c.status == "fails"]

    @property
    def depending(self):
        return [c for c in self.checks if c.status == "depends"]

    @property
    def unasked(self):
        return [c for c in self.checks if c.status == "not given"]

    @property
    def verdict(self):
        """'fails' when a note fails the good, 'depends' when one fails it only for some goods of the code, else
        'met'."""
        return "fails" if self.failing else "depends" if self.depending else "met"

    @property
    def rows(self):
        """[NoteCheck] of the notes that name a material: the rows of the workbook's sheet and the brief's table."""
        return [c for c in self.checks if c.note.kind in NAMED]


def in_party(where):
    return where in PARTIES


def _test(note, m):
    """(status, why) of one material against the note that names it."""
    if note.needs == "base_fabric":
        ok = in_party(m.base_in)
        why = "the fabric it was made from was formed and finished in %s" % place(m.base_in)
    elif note.needs == "formed_and_yarn":
        ok = in_party(m.formed_in) and in_party(m.yarn_in)
        why = "formed and finished in %s, from yarn formed in %s" % (place(m.formed_in), place(m.yarn_in))
    else:
        ok = in_party(m.formed_in)
        why = "formed and finished in %s" % place(m.formed_in)
    if ok:
        return "met", "%s: %s, in the territory of the Parties." % (m.label, why)
    outside = "outside Canada, Mexico and the United States"
    if note.not_for_unless:
        return "depends", ("%s: %s, %s, so the note fails the good if it is one of the %s, and does not reach it "
                           "otherwise." % (m.label, why, outside, note.unless_words))
    return "fails", "%s: %s, %s, so the good is not originating, whatever the rule of its code." % (m.label, why, outside)


def _named(note, m):
    """Does the note name this material? A note with material codes names those headings or subheadings only."""
    if m.kind != note.kind:
        return False
    return not note.material_codes or any(m.code.startswith(c) for c in note.material_codes.split())


def assess(book, good, materials, entered=None, denim=False, listed_shell=False):
    """NotesResult of a good of chapters 61 to 63 under the chapter notes of USMCA Annex 4-B, or None for a good the
    notes do not cover. materials: [NoteMaterial]; entered: the date of entry (None: today); denim: the good is apparel
    of blue denim fabric of 5209.42, 5211.42, 5212.24 or 5514.30 (62 Note 5's first paragraph); listed_shell: its outer
    shell is wholly of a fabric 62 Note 1 (or the note of its subheading) lists, which lifts Notes 3 through 5."""
    good = digits(good)
    notes = book.chapter_notes(good) if book is not None else []
    if not notes:
        return None
    entered = entered or date.today()
    lifting = [n for n in notes if n.kind == "listed_fabrics"]
    used = set()
    checks = []
    for note in notes:
        if note.kind == "component":
            checks.append(NoteCheck(note, "applies", "The rule of the good's code is applied to the component that "
                                                     "determines its classification: list that component's materials "
                                                     "and give its weight for de minimis (Article 6.1.3)."))
            continue
        if note.kind == "listed_fabrics":
            checks.append(NoteCheck(note, "lifted" if listed_shell else "not claimed",
                                    "You state the outer shell is wholly of a fabric it lists: Notes 3 through 5 do not "
                                    "apply." if listed_shell else
                                    "Not claimed: the outer shell is not stated to be wholly of a fabric it lists."))
            continue
        named = [m for m in materials if _named(note, m)]
        used.update(id(m) for m in named)

        def put(status, why):
            for m in named or [None]:
                checks.append(NoteCheck(note, status, why, m))
        if listed_shell and lifting:
            put("lifted", "Lifted by %s: \u201cSuch apparel goods shall not be subject to Notes 3 through 5 of this "
                          "Chapter.\u201d" % " and ".join(n.note for n in lifting))
        elif note.denim == "yes" and not denim:
            put("not reached", "For apparel of blue denim only; the good is not stated to be.")
        elif note.denim == "no" and denim:
            put("not reached", "For apparel other than blue denim; the good is stated to be of blue denim (the first "
                               "paragraph applies).")
        elif note.not_for:
            put("not reached", "The note says it shall not apply to goods of %s." % dotted(good[:6]))
        elif entered.isoformat() < note.effective_from:
            put("not in force", "In effect from %s (%d months after entry into force); the good entered on %s." % (
                note.effective_from, note.months_after, entered.isoformat()))
        elif not named:
            put("not given", "Not checked: no %s was given. If the good contains one, give it with where it was "
                             "formed." % note.asks_for)
        else:
            for m in named:
                status, why = _test(note, m)
                checks.append(NoteCheck(note, status, why, m))
    unmatched = [(m, "No chapter note of chapter %s names a %s of %s (%s), so it is not tested here." % (
        good[:2], KIND_WORDS[m.kind], dotted(m.code),
        "; ".join("%s names %s" % (n.note, n.asks_for) for n in notes if n.kind == m.kind) or "none names one"))
        for m in materials if id(m) not in used]
    return NotesResult(good, good[:2], entered, checks, unmatched, denim, listed_shell)
