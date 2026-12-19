"""Bound rates by the 16 WITS product groups, from the bound rate of every tariff line, as the app shows them.

The dbt mart bound_rates_by_group (data/history/bound_rates_by_group.csv) gives, per place whose WTO Schedule was
read line by line (tariffatlas/bound_refresh.SCHEDULES) and product group, the simple bound average over the ad
valorem lines, the trade-weighted one over what the place buys from the US, WITS's MFN averages and the overhang of
each, with the unbound and non ad valorem lines counted and kept out of the averages. WITS's own bound averages
(data/wits/bound.csv, tariffatlas/binding.py) cover three groups only and are simple averages; these cover every group.
"""
import csv


ALL = "All Products"
NUMBERS = ("bound_simple", "exports_usd", "matched_usd", "weighted_usd", "unbound_usd", "non_ad_valorem_usd",
           "bound_weighted", "mfn_simple", "mfn_weighted_us", "us_imports_kusd", "gap_simple", "gap_weighted",
           "overhang_simple", "overhang_weighted", "direct_usd", "correlated_usd", "unmatched_usd", "merged_usd",
           "direct_share", "correlated_share", "unmatched_share", "bound_weighted_direct")
COUNTS = ("lines", "ad_valorem_lines", "non_ad_valorem_lines", "unbound_lines")
SCHEDULE_NAMES = {"EUN": "the European Union", "JPN": "Japan", "CHN": "China", "IND": "India", "CAN": "Canada",
                  "MEX": "Mexico", "KOR": "Korea", "BRA": "Brazil", "CHE": "Switzerland", "AUS": "Australia",
                  "VNM": "Viet Nam", "TWN": "Chinese Taipei", "GBR": "the United Kingdom"}
# Places whose Schedule bound_refresh.SCHEDULES asks for but the CTS does not print, with the reason.
NOT_IN_CTS = {
    "GBR": ("the United Kingdom's own WTO Schedule (in force since 1 January 2021) is not in the WTO's Consolidated "
            "Tariff Schedules yet: its CTS pages list no tariff lines and no HS edition, and the WTO's Goods Schedules "
            "e-library lists its procedure, G/MA/TAR/RS/570, as under reservations"),
}

WHY_NOT = {
    "unbound": "no line of the group is bound at an ad valorem rate",
    "no applied rate": "WITS has no MFN average of the group",
}
NEGATIVE = ("the bound average is %.2f points below the applied one, which bindings forbid line by line, so the two "
            "averages are not taken alike (WITS counts duties per unit at their ad valorem equivalents, over its own "
            "lines) and their difference is not room")
PER_UNIT = ("%.0f%% of the %s %s bound per unit, with no rate to average, while WITS's MFN average counts them, so the "
            "two averages are not taken over the same goods")


def _number(text):
    return float(text) if text not in ("", None) else None


class LineBindings:
    def __init__(self, data, manifest, conversion=None):
        self.entry = manifest.get("bound_lines", {})
        self.correlation_entry = manifest.get("hs_correlation", {})
        self.conversion = conversion
        self.editions = {}
        editions = data / "wto" / "bound_editions.csv"
        if editions.exists():
            with editions.open(newline="", encoding="utf-8") as handle:
                self.editions = {r["schedule"]: r for r in csv.DictReader(handle)}
        self.exports_entry = manifest.get("us_exports", {})
        path = data / "history" / "bound_rates_by_group.csv"
        rows = []
        if path.exists():
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        self.as_of = max((r["as_of"] for r in rows), default=None)
        self.places = {}
        for r in rows:
            if r["as_of"] == self.as_of:
                clean = dict(r, year=int(r["year"]) if r["year"] else None,
                             mfn_year=int(r["mfn_year"]) if r["mfn_year"] else None,
                             **{f: _number(r[f]) for f in NUMBERS}, **{f: int(r[f]) for f in COUNTS})
                clean["why"] = self.why_not(clean)
                clean["why_weighted"] = self.why_not(clean, weighted=True)
                self.places.setdefault(r["place"], {})[r["product_group"]] = clean

    @staticmethod
    def why_not(row, weighted=False):
        """Why a row has no simple (or, with `weighted`, trade-weighted) overhang, or None when it has one. The rule
        of the mart: a fully or partly bound group, a gap that is not negative and at most 1 line (or dollar) in 10
        bound per unit."""
        overhang, gap = ("overhang_weighted", "gap_weighted") if weighted else ("overhang_simple", "gap_simple")
        if row[overhang] is not None:
            return None
        if row["binding"] in WHY_NOT:
            return WHY_NOT[row["binding"]]
        if row[gap] is None:
            return "there is no trade-weighted bound rate or no MFN rate on US goods" if weighted else \
                "there is no simple bound average"
        if weighted and row["non_ad_valorem_usd"] * 10 > row["matched_usd"]:
            return PER_UNIT % (100 * row["non_ad_valorem_usd"] / row["matched_usd"], "dollars", "are on lines")
        if not weighted and row["non_ad_valorem_lines"] * 10 > row["lines"]:
            return PER_UNIT % (100 * row["non_ad_valorem_lines"] / row["lines"], "lines", "are")
        return NEGATIVE % -row[gap]

    def rows(self, iso3, order=None):
        """[row] of the place: 'All Products' first, then the groups in `order` (default: alphabetical); [] when its
        Schedule has not been read line by line."""
        groups = self.places.get(iso3, {})
        rest = [g for g in (order or sorted(groups)) if g in groups and g != ALL]
        return ([groups[ALL]] if ALL in groups else []) + [groups[g] for g in rest]

    def total(self, iso3):
        return self.places.get(iso3, {}).get(ALL)

    def schedule_name(self, iso3):
        row = self.total(iso3)
        return SCHEDULE_NAMES.get(row["schedule"], row["schedule"]) if row else None

    def edition(self, iso3):
        """{schedule, hs_edition, quote, url} of the place's Schedule, or None."""
        row = self.total(iso3)
        return self.editions.get(row["schedule"]) if row else None

    def converted(self, iso3):
        """The largest of the place's US goods matched through the correlation (bound_conversion.converted)."""
        if self.conversion is None or self.total(iso3) is None:
            return []
        return self.conversion.converted(iso3)

    def missing(self, iso3, name):
        """Why a place has no row: a Schedule the CTS does not print, or one not read yet."""
        if iso3 in NOT_IN_CTS:
            return "%s's Schedule has not been read line by line: %s" % (name, NOT_IN_CTS[iso3])
        codes = []
        for groups in self.places.values():
            code = groups[ALL]["schedule"] if ALL in groups else None
            if code and code not in codes:
                codes.append(code)
        read = ", ".join(SCHEDULE_NAMES.get(code, code) for code in codes)
        return ("%s's Schedule has not been read line by line; the Schedules read so far are those of %s"
                % (name, read))

    def citation(self):
        return {"source": "WTO Consolidated Tariff Schedules (final bound duty of every tariff line, read from "
                          "ttd.wto.org); US exports by 6-digit code from UN Comtrade (%s, FOB); MFN averages from "
                          "WITS; the Schedules' HS editions converted to HS2022 with the WCO's correlation tables "
                          "(Table II, 2002-2007 to 2017-2022, retrieved %s)" % (
                              self.exports_entry.get("year", ""), self.correlation_entry.get("retrieved", "")),
                "url": "https://ttd.wto.org/en/data/cts", "retrieved": self.entry.get("retrieved", ""),
                "period": "Schedules as consolidated when read", "as_of": self.as_of}
