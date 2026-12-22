"""One number per country for the map, with the reason when there is none."""
from ..analysis import default_heading
from ..store import US, WORLD

METRICS = {
    "mfn": {"label": "MFN tariff it charges (trade-weighted, %)", "unit": "%"},
    "applied": {"label": "Applied tariff it charges, all partners (trade-weighted, %)", "unit": "%"},
    "on_us": {"label": "Applied tariff it charges on US goods (trade-weighted, %)", "unit": "%"},
    "on_us_notified": {"label": "Applied tariff it charges on US goods, plus the extra duty notified to the WTO "
                                "against them (trade-weighted, %)", "unit": "%"},
    "us_on": {"label": "Ordinary US tariff on it, before chapter 99 (trade-weighted, %)", "unit": "%"},
    "us_extra": {"label": "US country-wide chapter 99 duty on it (headline points)", "unit": " pts"},
    "overhang": {"label": "Room to raise tariffs under its WTO bindings: bound minus MFN simple average, all "
                          "products (points)", "unit": " pts"},
    "overhang_us": {"label": "Room to raise tariffs on US goods under its WTO bindings: bound minus MFN, "
                             "trade-weighted on what it buys from the US, from its bound rates by tariff line "
                             "(points)", "unit": " pts"},
}


def _table_value(store, reporter, partner, field):
    table = store.table(reporter, partner)
    value = table.total[field] if table and table.total else None
    if value is None:
        return {"value": None, "why": store.gap(reporter, partner) or "no average for all products"}
    return {"value": value, "period": str(table.year)}


def _overhang(store, iso3):
    rows = {r["product_group"]: r for r in store.bindings(iso3)}
    row = rows.get("All Products")
    if row is None:
        return {"value": None, "why": "no bound rate in the World Bank's WITS series (not a WTO member, or no "
                                      "schedule in the WTO's databases)"}
    if row["overhang"] is None:
        return {"value": None, "why": row["why"]}
    return {"value": row["overhang"], "period": str(row["year"]),
            "note": "bound %.2f%%, MFN %.2f%%" % (row["bound_simple"], row["mfn_simple"])}


def _overhang_us(store, iso3):
    """The trade-weighted overhang over all products of the mart bound_rates_by_group: the bound rates of every line
    weighted by what the place buys from the US, minus WITS's MFN average on US goods."""
    row = store.line_bindings.total(iso3)
    if row is None:
        return {"value": None, "why": store.line_bindings.missing(iso3, store.name(iso3))}
    if row.get("bound_weighted_ave") is not None:
        return _overhang_us_ave(store, row)
    if row["overhang_weighted"] is None:
        return {"value": None, "why": row["why_weighted"]}
    return {"value": round(row["overhang_weighted"], 2), "period": "WTO Schedule of %s, US exports %s" % (
                store.line_bindings.schedule_name(iso3), row["year"]),
            "note": "bound %.2f%% trade-weighted, MFN %.2f%% on US goods (WITS %s); simple %.2f%% and %.2f%%; US goods "
                    "matched %.1f%% directly, %.1f%% through the HS correlation, %.1f%% unmatched" % (
                row["bound_weighted"], row["mfn_weighted_us"], row["mfn_year"], row["bound_simple"],
                row["mfn_simple"], row["direct_share"] or 0.0, row["correlated_share"] or 0.0,
                row["unmatched_share"] or 0.0)}


def _overhang_us_ave(store, row):
    """The same with the ad valorem equivalents of the duties per 100 kg counted (Switzerland's), saying what share of
    US goods has one and how much of it rests on a heading's or an estimated weight rather than the code's own."""
    converted = ("equivalents of the duties per 100 kg on %.2f%% of US goods (%.2f%% on their own reported weight, "
                 "%.2f%% on a heading's or an estimated one)" % (
                     row["ave_share"], row["ave_share"] - row["ave_fallback_share"], row["ave_fallback_share"]))
    if row["overhang_weighted_ave"] is None:
        return {"value": None, "why": "with %s, bound %.2f%% trade-weighted against an MFN rate on US goods of %.2f%%: "
                                      "%s" % (converted, row["bound_weighted_ave"], row["mfn_weighted_us"],
                                              row["why_ave"])}
    return {"value": round(row["overhang_weighted_ave"], 2), "period": "WTO Schedule of %s, US exports %s" % (
                store.line_bindings.schedule_name(row["place"]), row["year"]),
            "note": "bound %.2f%% trade-weighted with %s, MFN %.2f%% on US goods (WITS %s)" % (
                row["bound_weighted_ave"], converted, row["mfn_weighted_us"], row["mfn_year"])}


def _notified(store, iso3):
    """WITS's applied rate on US goods plus the points of the extra duty the partner's WTO notices list (the dbt mart
    partner_measures_on_us, all products), with the notices and their status in the note; the WITS rate alone, with
    the reason nothing is added, for a partner whose notices give no rate or that has none."""
    base = _table_value(store, iso3, US, "ahs_weighted")
    if base["value"] is None:
        return base
    measures = store.partner_measures
    points, symbols = measures.added(iso3)
    if not symbols:
        return dict(base, note="WITS %.2f%%, nothing added: %s" % (base["value"], measures.reason(iso3, store.name(iso3))))
    status = sorted({n["status"] for n in measures.notices_for(iso3) if n["symbol"] in symbols})
    return dict(base, value=round(base["value"] + points, 2),
                note="WITS %.2f%% (%s) + %.2f points notified to the WTO in %s (%s, on US exports of %d)" % (
                    base["value"], base["period"], points, ", ".join(symbols), " and ".join(status),
                    measures.by_group(iso3)["All Products"][symbols[0]]["year"]))


def value(store, metric, iso3):
    if metric == "overhang":
        return _overhang(store, iso3)
    if metric == "overhang_us":
        if iso3 == US:
            return {"value": None, "why": "this measure is about other countries"}
        return _overhang_us(store, iso3)
    if metric == "mfn":
        return _table_value(store, iso3, WORLD, "mfn_weighted")
    if metric == "applied":
        return _table_value(store, iso3, WORLD, "ahs_weighted")
    if iso3 == US:
        return {"value": None, "why": "this measure is about other countries"}
    if metric == "on_us":
        return _table_value(store, iso3, US, "ahs_weighted")
    if metric == "on_us_notified":
        return _notified(store, iso3)
    if metric == "us_on":
        return _table_value(store, US, iso3, "ahs_weighted")
    heading = default_heading(store, iso3)
    if heading is None:
        return {"value": None, "why": "no live country-wide heading names it"}
    note = "total, absorbs the ordinary rate" if heading["kind"] == "total" else "on top of the ordinary rate"
    return {"value": heading["points"], "period": store.release["title"],
            "note": "heading %s, %s" % (heading["htsno"], note)}


def build(store, metric):
    return {"metric": metric, "label": METRICS[metric]["label"], "unit": METRICS[metric]["unit"],
            "countries": {r["numeric"]: dict(value(store, metric, iso), iso3=iso, name=r["name"])
                          for iso, r in store.countries.items()}}
