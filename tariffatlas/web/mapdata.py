"""One number per country for the map, with the reason when there is none."""
from ..analysis import default_heading
from ..store import US, WORLD

METRICS = {
    "mfn": {"label": "MFN tariff it charges (trade-weighted, %)", "unit": "%"},
    "applied": {"label": "Applied tariff it charges, all partners (trade-weighted, %)", "unit": "%"},
    "on_us": {"label": "Applied tariff it charges on US goods (trade-weighted, %)", "unit": "%"},
    "us_on": {"label": "Ordinary US tariff on it, before chapter 99 (trade-weighted, %)", "unit": "%"},
    "us_extra": {"label": "US country-wide chapter 99 duty on it (headline points)", "unit": " pts"},
    "overhang": {"label": "Room to raise tariffs under its WTO bindings: bound minus MFN simple average, all "
                          "products (points)", "unit": " pts"},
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


def value(store, metric, iso3):
    if metric == "overhang":
        return _overhang(store, iso3)
    if metric == "mfn":
        return _table_value(store, iso3, WORLD, "mfn_weighted")
    if metric == "applied":
        return _table_value(store, iso3, WORLD, "ahs_weighted")
    if iso3 == US:
        return {"value": None, "why": "this measure is about other countries"}
    if metric == "on_us":
        return _table_value(store, iso3, US, "ahs_weighted")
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
