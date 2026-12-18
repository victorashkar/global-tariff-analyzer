"""Partner measures against US goods notified to the WTO, as the map and the country page show them.

Three stored files: data/wto/notices.csv (each notice of proposed suspension of concessions against the US, its status
and the sentence that states it), data/wto/notice_lines.csv (their product lines) and the dbt mart
partner_measures_on_us (data/history/partner_measures_on_us.csv: per partner, notice and WITS group, the share of US
exports the list reaches and the points of duty it would add). For the EU's members the mart counts only the part of a
listed code its printed 8-digit lines hold in the member's imports from the US by CN line (Eurostat; basis 'CN lines,
partner side'), with the 6-digit match, an upper bound, beside it (covered_share_upper, extra_points_upper), and the
same share read on the US side, off US exports to the member by 8-digit Schedule B line (Census; basis_us 'Schedule B
lines, US side': covered_share_us, and the gap between the two in points, share_gap). The two sides are mirror
statistics: the same trade recorded at the US border as an export and at the EU's as an import, in different months
and at different values, so the page shows both rather than trusting one.

The extra points a partner's notices add to its WITS applied rate on US goods are the sum of `extra_points` over its
notices that give a rate (no code is on the rated lists of two notices of one member: the dbt test
wto_one_rate_per_code). They are added whatever the notice's status, and the status is always shown beside them: every
notice stored so far is a proposal, a right reserved and not yet a duty, so the sum is what the duty would be if the
member applied what it notified, not what US goods pay today.
"""
import csv
from collections import defaultdict

from .sources import wto

ALL = "All Products"
LINES = "CN lines, partner side"
US_LINES = "Schedule B lines, US side"
UPPER = "6-digit upper bound"
# The name the CN side's basis had on rows kept before 17 December 2026.
OLD_LINES = "8-digit lines"


def _csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _number(text):
    return float(text) if text not in ("", None) else None


class PartnerMeasures:
    def __init__(self, data, manifest):
        folder = data / "wto"
        notices = folder / "notices.csv"
        self.notices = [dict(r, rate=_number(r["rate"]), lines=int(r["lines"])) for r in _csv(notices)] \
            if notices.exists() else []
        self.entry = manifest.get("wto_notifications", {})
        self.exports_entry = manifest.get("us_exports", {})
        self.lines_entry = manifest.get("eurostat_cn8", {})
        self.sb_entry = manifest.get("census_exports_sb8", {})
        self.places = {}
        for member, places in wto.MEMBERS.items():
            for iso3 in places:
                self.places[iso3] = member
        self.groups, self.as_of = self._load_mart(data / "history" / "partner_measures_on_us.csv")

    @staticmethod
    def _load_mart(path):
        """({partner: {product group: {symbol: row}}}, as_of) of the newest date of the mart."""
        rows = _csv(path) if path.exists() else []
        if not rows:
            return {}, None
        newest = max(r["as_of"] for r in rows)
        money = ("exports_usd", "listed_usd", "covered_share", "notice_rate", "extra_duty_usd", "extra_points",
                 "listed_rate", "listed_usd_upper", "covered_share_upper", "extra_points_upper", "listed_usd_us",
                 "covered_share_us", "undecided_usd_us", "share_gap")
        out = defaultdict(lambda: defaultdict(dict))
        for r in rows:
            if r["as_of"] == newest:
                out[r["partner"]][r["product_group"]][r["symbol"]] = dict(
                    r, year=int(r["year"]), codes_listed=int(r["codes_listed"]),
                    codes_on_lines=int(r.get("codes_on_lines") or 0),
                    basis=LINES if r.get("basis") == OLD_LINES else r.get("basis") or UPPER,
                    basis_us=r.get("basis_us") or None, codes_on_sb_lines=int(r.get("codes_on_sb_lines") or 0),
                    **{f: _number(r.get(f)) for f in money})
        return out, newest

    def member(self, iso3):
        """The member whose notices tax this place's imports (the EU for its 27 members), or None."""
        return self.places.get(iso3)

    def notices_for(self, iso3):
        """The notices against the US whose member taxes this place, oldest first."""
        member = self.member(iso3)
        return sorted((n for n in self.notices if n["member"] == member), key=lambda n: (n["circulated"], n["symbol"]))

    def by_group(self, iso3):
        """{product group: {symbol: row of the mart}} for one place; {} when no notice of it lists products."""
        return self.groups.get(iso3, {})

    def added(self, iso3, group=ALL):
        """(points, [symbols]) the place's notices with a rate add to its trade-weighted rate on US goods in one group:
        the sum of their extra_points. (0.0, []) when none gives a rate."""
        rows = [r for r in self.by_group(iso3).get(group, {}).values() if r["extra_points"] is not None]
        return sum(r["extra_points"] for r in rows), sorted(r["symbol"] for r in rows)

    def searched(self):
        return self.entry.get("retrieved")

    def reason(self, iso3, name=None):
        """Why nothing is added to the place's rate on US goods, or None when a notice with a rate is. `name` is how
        the place is called when no member's notice covers it."""
        notices = self.notices_for(iso3)
        searched = self.searched() or "the last refresh"
        if not notices:
            return ("no notice of proposed suspension of concessions against US goods: the WTO's Article 12.5 "
                    "notices (G/SG/N/12) circulated from 1 January 2025 to %s hold none from %s" % (
                        searched, self.member(iso3) or name or iso3))
        if self.added(iso3)[1]:
            return None
        listed = [n for n in notices if n["lines"]]
        if listed:
            return ("%s's notice %s lists products but names no rate, so there is no duty to add (\"%s\")" % (
                notices[0]["member"], ", ".join(n["symbol"] for n in listed), listed[0]["form_quote"]))
        return ("%s has notified %d proposed suspensions against US goods (%s), and none lists products or a rate: "
                "\"%s\"" % (notices[0]["member"], len(notices), ", ".join(n["symbol"] for n in notices),
                            notices[-1]["form_quote"]))

    def citation(self):
        lines = "; EU members' imports from the US by CN line from Eurostat's Comext (%s, read %s)" % (
            self.lines_entry.get("year", ""), self.lines_entry.get("retrieved")) if self.lines_entry else ""
        sb = "; US exports by Schedule B line from Census's export file (%s, read %s)" % (
            self.sb_entry.get("year", ""), self.sb_entry.get("retrieved")) if self.sb_entry else ""
        return {"source": "WTO, Council for Trade in Goods: notices under Article 12.5 of the Agreement on "
                          "Safeguards; US exports from UN Comtrade (%s)%s%s" % (self.exports_entry.get("year", ""),
                                                                                lines, sb),
                "retrieved": self.entry.get("retrieved"), "as_of": self.as_of,
                "lines_retrieved": self.lines_entry.get("retrieved"), "sb_retrieved": self.sb_entry.get("retrieved"),
                "sb_url": self.sb_entry.get("url")}


def view(store, iso3):
    """What the country page shows: the place's notices against US goods (each with its status quote and form
    sentence), and per WITS group the applied rate on US goods (WITS), each rated notice's covered share and points,
    and the two added; or the reason nothing is added."""
    from .sources import wits
    from .store import US
    measures = store.partner_measures
    notices = measures.notices_for(iso3)
    table = store.table(iso3, US)
    by_group = measures.by_group(iso3)
    listed = [n for n in notices if n["lines"]]
    rows, bases, us_bases = [], set(), set()
    for group in (ALL,) + tuple(wits.PRODUCT_GROUPS):
        found = by_group.get(group, {})
        if not found:
            continue
        applied = table.rows.get(group, {}).get("ahs_weighted") if table else None
        points, symbols = measures.added(iso3, group)
        any_row = next(iter(found.values()))
        bases.update(r["basis"] for r in found.values())
        us_bases.update(r["basis_us"] for r in found.values() if r["basis_us"])
        rows.append({"group": group, "exports_usd": any_row["exports_usd"], "year": any_row["year"],
                     "applied": applied, "notices": [found.get(n["symbol"]) for n in listed],
                     "added": points if symbols else None,
                     "total": applied + points if applied is not None and symbols else None})
    return {"notices": notices, "listed": listed, "rows": rows, "reason": measures.reason(iso3, store.name(iso3)),
            "member": measures.member(iso3), "wits_year": table.year if table else None,
            "citation": measures.citation(), "as_of": measures.as_of,
            "basis": LINES if bases == {LINES} else UPPER if bases else None,
            "basis_us": US_LINES if us_bases == {US_LINES} else UPPER if us_bases else None}
