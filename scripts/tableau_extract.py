"""Write the dated tariff history into a Tableau extract (.hyper) with the Tableau Hyper API.

    python scripts/tableau_extract.py        record the history (scripts/warehouse.py) and write the extract

scripts/refresh.py runs this after every refresh that records the history. The tables come from the dbt
project in warehouse/ (models/marts/tableau/), so the extract holds what dbt built and tested, not a second
reading of the CSV files:

    rates            the fact: WITS averages and bound rates by refresh date, reporter, partner and product
                     group, with the binding flag and the overhang of the mart binding_overhang
    countries        one row per country code the fact uses (reporter or partner), with its name
    product_groups   one row per product group, with how WITS cuts the trade into it
    refreshes        one row per refresh date, with the headings and ordinary lines added and ended on it
    list_coverage    the second fact: per product-list heading, partner and product group, the partner's US
                     imports, the dollars the list names and the rate the partner pays on it (the mart
                     scenario_list_coverage of this build)
    lists            one row per product-list heading and heading whose rate a partner pays on it (the list's
                     general row, and one per partner's own heading such as 9903.94.43 for Japan's car parts),
                     keyed on rate_key: its note, rate, status, number of codes, the note's sentence that narrows
                     it and the headings its goods are not subject to
    usmca_claims     the third fact: US imports from Canada and Mexico by month, scope (the whole trade, or the
                     trade off note 52's unconditional lists and the car and wood lists) and product group, with
                     the dollars entered free under USMCA (the model tableau_usmca_claims, from the Census files of
                     data/census/, by 10-digit number in chapters 44, 87 and 94)
    list_triples     the fourth fact: per set of three product lists that name a good in common, partner and
                     product group, the dollars on each of the seven parts the three lists cut the group's imports
                     into (each list only, each pair only, all three) and what a good on all three pays (the mart
                     list_triple_overlap of this build)
    list_sets        the fifth fact: per set of two to five product lists that name a good in common, partner,
                     product group and exclusive part (the goods on exactly those lists of the set), the dollars in
                     the part and what a good in it pays (the mart list_set_overlap of this build)

    reconciliation   the sixth fact: per partner, the seven bridges from the IMF's figure for US imports to its
                     Comtrade codes, with where each step starts and ends and the one that is the reason (the mart
                     comtrade_imf_reconciliation of this build)
    partner_measures the seventh fact: per partner, WTO notice of proposed suspension of concessions against US
                     goods and product group, the US exports the notice's list reaches and the points of duty it
                     would add (the mart partner_measures_on_us of this build)
    quota_fill       the eighth fact: a tariff-rate quota filled month by month in order of entry (note 33(i): the
                     UK's cars under 9903.94.31, 25,000 a quarter plus what is carried into it, 100,000 a year), with
                     each month's cars and dollars within the quota and beyond it (the model tableau_quota_fill)
    bound_groups     the ninth fact: per place whose WTO Schedule was read line by line and product group, the
                     lines by how they are bound, the simple and trade-weighted bound averages, WITS's MFN averages
                     and both overhangs (the mart bound_rates_by_group of this build), with the products that make the
                     trade-weighted figures add over any set of rows
    measure_lines    the tenth fact: each CN code a partner has notified to the WTO against US goods or enacted
                     against them, period by period, 'notified only', 'enacted, pending' or 'in force', with the
                     enacted rate, act and reason beside the notified rate (the model tableau_partner_measure_lines)
    wto_notices      one row per such notice, keyed on its symbol: the member, the date, the status with the
                     notice's sentence that states it, the rate and the form sentence (the measure as a dimension)

All fifteen sit in the schema "Extract" of data/tableau/tariff_history.hyper. The workbook
data/tableau/tariff_history.twb reads them from the file beside it.

The Hyper API is a free library (Apache 2.0) that runs Tableau's Hyper engine locally; it needs no Tableau
licence or account. Tableau Desktop itself is not used here.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EXTRACT = DATA / "tableau" / "tariff_history.hyper"
WORKBOOK = DATA / "tableau" / "tariff_history.twb"
SCHEMA = "Extract"

# Extract table: (dbt model, key columns). The fact first, then the dimensions.
TABLES = {
    "rates": ("tableau_rates", ["refresh_date", "reporter_iso3", "partner_iso3", "product_group"]),
    "countries": ("tableau_countries", ["country_iso3"]),
    "product_groups": ("tableau_product_groups", ["product_group"]),
    "refreshes": ("tableau_refreshes", ["refreshed_on"]),
    "list_coverage": ("tableau_list_coverage", ["heading", "partner_iso3", "product_group"]),
    "lists": ("tableau_lists", ["rate_key"]),
    "usmca_claims": ("tableau_usmca_claims", ["month", "partner_iso3", "scope", "product_group"]),
    "list_triples": ("tableau_list_triples", ["heading_a", "heading_b", "heading_c", "partner_iso3", "product_group"]),
    "list_sets": ("tableau_list_sets", ["list_set", "partner_iso3", "product_group", "mask"]),
    "reconciliation": ("tableau_reconciliation", ["partner_iso3", "step"]),
    "partner_measures": ("tableau_partner_measures", ["partner_iso3", "symbol", "product_group"]),
    "wto_notices": ("tableau_wto_notices", ["symbol"]),
    "quota_fill": ("tableau_quota_fill", ["quota_heading", "month"]),
    "bound_groups": ("tableau_bound_groups", ["place_iso3", "product_group"]),
    "measure_lines": ("tableau_partner_measure_lines", ["member", "code", "period_from"]),
}

# How each fact joins its dimensions: (fact table, fact column, dimension table, dimension column).
JOINS = [("rates", "reporter_iso3", "countries", "country_iso3"), ("rates", "partner_iso3", "countries", "country_iso3"),
         ("rates", "product_group", "product_groups", "product_group"),
         ("rates", "refresh_date", "refreshes", "refreshed_on"),
         ("list_coverage", "rate_key", "lists", "rate_key"),
         ("list_coverage", "partner_iso3", "countries", "country_iso3"),
         ("list_coverage", "product_group", "product_groups", "product_group"),
         ("usmca_claims", "partner_iso3", "countries", "country_iso3"),
         ("usmca_claims", "product_group", "product_groups", "product_group"),
         ("list_triples", "partner_iso3", "countries", "country_iso3"),
         ("list_triples", "product_group", "product_groups", "product_group"),
         ("list_sets", "partner_iso3", "countries", "country_iso3"),
         ("list_sets", "product_group", "product_groups", "product_group"),
         ("reconciliation", "partner_iso3", "countries", "country_iso3"),
         ("partner_measures", "partner_iso3", "countries", "country_iso3"),
         ("partner_measures", "product_group", "product_groups", "product_group"),
         ("partner_measures", "symbol", "wto_notices", "symbol"),
         ("quota_fill", "partner_iso3", "countries", "country_iso3"),
         ("bound_groups", "place_iso3", "countries", "country_iso3"),
         ("bound_groups", "product_group", "product_groups", "product_group")]


class ExtractError(RuntimeError):
    pass


def hyper_type(duckdb_type):
    from tableauhyperapi import SqlType
    types = {"VARCHAR": SqlType.text, "DATE": SqlType.date, "DOUBLE": SqlType.double, "INTEGER": SqlType.int,
             "BIGINT": SqlType.big_int, "BOOLEAN": SqlType.bool}
    if duckdb_type not in types:
        raise ExtractError("no Hyper type for the DuckDB type %s" % duckdb_type)
    return types[duckdb_type]()


def read_tables(database):
    """{extract table: (columns [(name, DuckDB type)], rows)} from the dbt models in the DuckDB file."""
    import duckdb
    out = {}
    with duckdb.connect(str(database)) as connection:
        for table, (model, keys) in TABLES.items():
            columns = [(name, kind) for name, kind, *_ in connection.execute("describe main.%s" % model).fetchall()]
            rows = connection.execute("select * from main.%s order by %s" % (model, ", ".join(keys))).fetchall()
            out[table] = (columns, rows)
    return out


def hyper_process():
    """A local Hyper server that sends no usage data and writes no log file into the working directory."""
    from tableauhyperapi import HyperProcess, Telemetry
    return HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""})


def write(database, path=EXTRACT):
    """Write the tables of TABLES from the DuckDB file built by dbt into the .hyper file at path; return
    {table: row count}. The file is written beside the old one and moved over it only when complete."""
    from tableauhyperapi import Connection, CreateMode, Inserter, NOT_NULLABLE, NULLABLE, TableDefinition, TableName
    tables = read_tables(database)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, partial = tempfile.mkstemp(suffix=".hyper", dir=str(path.parent))
    os.close(handle)
    os.unlink(partial)
    counts = {}
    try:
        with hyper_process() as hyper:
            with Connection(hyper.endpoint, partial, CreateMode.CREATE_AND_REPLACE) as connection:
                connection.catalog.create_schema(SCHEMA)
                for table, (columns, rows) in tables.items():
                    keys = TABLES[table][1]
                    definition = TableDefinition(TableName(SCHEMA, table), [
                        TableDefinition.Column(name, hyper_type(kind), NOT_NULLABLE if name in keys else NULLABLE)
                        for name, kind in columns])
                    connection.catalog.create_table(definition)
                    with Inserter(connection, definition) as inserter:
                        inserter.add_rows(rows)
                        inserter.execute()
                    counts[table] = len(rows)
        os.replace(partial, str(path))
        os.chmod(str(path), 0o644)
    finally:
        if os.path.exists(partial):
            os.unlink(partial)
    return counts


def build(path=EXTRACT, data_dir=DATA, history_dir=None, powerbi_dir=None):
    """Record the stored data in the history with dbt (scripts/warehouse.py), then write the extract from the
    tables dbt built. With powerbi_dir, the same build also writes the CSV files of the Power BI model there.
    Returns (changes, {table: row count})."""
    import warehouse
    with tempfile.TemporaryDirectory() as scratch:
        database = Path(scratch) / "history.duckdb"
        changes = warehouse.record(data_dir=data_dir, history_dir=history_dir, database=database,
                                   powerbi_dir=powerbi_dir)
        return changes, write(database, path)


def main():
    import warehouse
    _, counts = build(powerbi_dir=warehouse.POWERBI)
    print("wrote %s: %s" % (EXTRACT.relative_to(ROOT), ", ".join("%s %d rows" % kv for kv in counts.items())))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
