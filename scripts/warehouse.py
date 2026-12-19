"""Record the stored data in the dated history with dbt (DuckDB, local; no account).

    python scripts/warehouse.py                 record data/ in data/history/ and write data/powerbi/
    python scripts/warehouse.py 2026-12-01 2026-12-09   and print what changed between two dates

scripts/refresh.py calls `record` after every refresh. The steps:

1. `dbt run-operation restore_history` loads data/history/*.csv into a scratch DuckDB file. If the history
   already has the manifest's refresh date, that date's record is taken back first, so running twice on one
   day replaces the day instead of adding a period that starts and ends on it.
2. `dbt build` cleans the stored files (staging models), adds a period wherever a checked column changed
   (snapshots), lists the changes between two dates (the changes_between model) and runs every test.
3. `dbt run-operation export_history` writes the snapshots back to data/history/*.csv, with the marts
   scenario_list_coverage and list_pair_overlap kept by the date of their inputs, and the inputs of the Spark job
   tariffatlas/spark/list_sets.py to data/list_sets/ (the split of int_list_units, the pair rules, the partners'
   own rates on the lists).
4. The command line (and scripts/refresh.py) also writes the tables of the Power BI model in powerbi/ that are
   not in data/history/ to data/powerbi/*.csv: the Tableau star schema, its list dimension tableau_lists, the
   monthly USMCA claims tableau_usmca_claims, the date table powerbi_dates and the dimension of the WTO notices
   against US goods tableau_wto_notices, the UK's car quota filled month by month tableau_quota_fill and each CN
   code notified or enacted against US goods period by period, tableau_partner_measure_lines.
5. Every build writes the mart comtrade_imf_reconciliation to data/comtrade/comtrade_imf_reconciliation.csv,
   which the coverage report of tariffatlas/trade_refresh.py reads for the reason of each flagged partner, and the
   model int_valuation_basis (each partner's FOB-to-CIF ratio from Comtrade's totals) to
   data/comtrade/valuation_basis.csv, which the report scales the codes to FOB by. `reconcile` builds those two
   alone, for the Airflow task of the same name.

The web app reads those CSV files with tariffatlas/history.py and needs neither dbt nor DuckDB.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse"
DATA = ROOT / "data"
POWERBI = DATA / "powerbi"

# The dbt models written to data/powerbi/ for the Power BI model, each with the columns it is sorted by (a key that
# dbt tests unique), so that a rebuild gives the same file byte for byte. scenario_list_coverage, list_pair_overlap
# and usmca_claimed_share_recent are read from data/history/, where every date of their inputs is kept.
# tableau_usmca_claims is the monthly claims of usmca_claims_monthly added up by month, partner, scope and product
# group: the code-level rows have no product group to relate to.
POWERBI_TABLES = {
    "tableau_rates": ["refresh_date", "reporter_iso3", "partner_iso3", "product_group"],
    "tableau_countries": ["country_iso3"],
    "tableau_product_groups": ["product_group"],
    "tableau_refreshes": ["refreshed_on"],
    "tableau_lists": ["rate_key"],
    "tableau_usmca_claims": ["month", "partner_iso3", "scope", "product_group"],
    "powerbi_dates": ["calendar_date"],
    "tableau_wto_notices": ["symbol"],
    "tableau_quota_fill": ["quota_heading", "month"],
    "tableau_partner_measure_lines": ["member", "code", "period_from"],
}


# The mart that steps from the IMF's figure to the Comtrade codes, its sort key and where it is written.
RECONCILIATION = ("comtrade_imf_reconciliation", ["partner", "step"])
# The model of each partner's FOB-to-CIF ratio, its sort key and its file name under data/comtrade/.
VALUATION_BASIS = ("int_valuation_basis", ["partner", "year"], "valuation_basis.csv")


def reconciliation_path(data_dir=DATA):
    return Path(data_dir) / "comtrade" / ("%s.csv" % RECONCILIATION[0])


class WarehouseError(RuntimeError):
    pass


def dbt(*args, data_dir, history_dir, database, **variables):
    """Run one dbt command in-process; raise WarehouseError with dbt's message when it fails."""
    from dbt.cli.main import dbtRunner             # imported here: the app and most tests never need dbt
    variables.update(data_dir=str(data_dir), history_dir=str(history_dir))
    os.environ["TARIFF_WAREHOUSE_DB"] = str(database)
    errors = []

    def keep_errors(event):
        if event.info.level == "error":
            errors.append(event.info.msg)

    result = dbtRunner(callbacks=[keep_errors]).invoke([
        *args, "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE),
        "--vars", json.dumps(variables), "--quiet"])
    if not result.success:
        raise WarehouseError("dbt %s failed: %s" % (args[0], "\n".join(map(str, errors)) or result.exception))
    return result.result


def record(data_dir=DATA, history_dir=None, start_date="", end_date="", database=None, powerbi_dir=None,
           keep_database=False, census_reload_from=""):
    """Add the stored data in data_dir to the history in history_dir; return the changes between two dates
    as a list of dicts (blank dates mean the first and the last date in the history). With powerbi_dir, also
    write the tables of POWERBI_TABLES there as CSV.

    The DuckDB file starts empty, so the incremental model usmca_claims_monthly takes in every stored month. With
    keep_database and a database path, a file left by an earlier run is kept: the model then takes in only the
    months it does not hold yet (census_reload_from, 'YYYY-MM', takes that month and every later one in again)."""
    history_dir = Path(history_dir or Path(data_dir) / "history")
    history_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        database = Path(database or Path(scratch) / "history.duckdb")
        if database.exists() and not keep_database:
            database.unlink()
        paths = dict(data_dir=Path(data_dir).resolve(), history_dir=history_dir.resolve(), database=database)
        dbt("run-operation", "restore_history", **paths)
        dbt("build", **paths, start_date=start_date, end_date=end_date, census_reload_from=census_reload_from)
        (paths["data_dir"] / "list_sets").mkdir(exist_ok=True)
        dbt("run-operation", "export_history", **paths)
        export_reconciliation(database, paths["data_dir"])
        if powerbi_dir is not None:
            export_powerbi(database, powerbi_dir)
        return read_changes(database)


def build_models(selector, data_dir=DATA):
    """`dbt build --select selector` on the stored files in data_dir, in a scratch DuckDB file: the selected models
    and seeds (selector: dbt's syntax, such as '+model' for a model and all upstream of it) and the tests whose every
    model is selected (indirect selection 'cautious'). Nothing is written to data/history/. Returns the
    number of nodes dbt ran (models, seeds and tests); raises WarehouseError when one fails. The Airflow task
    census_hts10 builds +vehicles_wood_off_lists and stg_census_hs6 this way right after the Census file is read, so that a file whose
    10-digit lines do not add up to its 6-digit totals stops the run before the history is recorded."""
    with tempfile.TemporaryDirectory() as scratch:
        result = dbt("build", "--select", *selector.split(), "--indirect-selection", "cautious",
                     data_dir=Path(data_dir).resolve(),
                     history_dir=Path(scratch) / "history", database=Path(scratch) / "build.duckdb")
        return len(result.results)


def _export(database, model, keys, path):
    import duckdb
    path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database)) as connection:
        connection.execute("copy (select * from main.%s order by %s) to '%s' (format csv, header true)"
                           % (model, ", ".join(keys), str(path).replace("'", "''")))
        return connection.execute("select count(*) from main.%s" % model).fetchone()[0]


def export_reconciliation(database, data_dir=DATA):
    """Write the mart comtrade_imf_reconciliation from the DuckDB file to data_dir/comtrade/, sorted by partner
    and step, and int_valuation_basis beside it as valuation_basis.csv; return the mart's row count."""
    model, keys, name = VALUATION_BASIS
    _export(database, model, keys, Path(data_dir) / "comtrade" / name)
    model, keys = RECONCILIATION
    return _export(database, model, keys, reconciliation_path(data_dir))


def reconcile(data_dir=DATA):
    """Build comtrade_imf_reconciliation and int_valuation_basis and everything upstream of them with their tests in
    a scratch DuckDB file, and write them to data_dir/comtrade/comtrade_imf_reconciliation.csv and
    valuation_basis.csv; return {partners, rows}. A partner whose
    bridges do not add up to its codes fails the build (the test reconciliation_bridges_sum_to_codes) and nothing
    is written. The Airflow task `reconcile` runs this once the codes, chapter 99 and the totals are stored."""
    with tempfile.TemporaryDirectory() as scratch:
        database = Path(scratch) / "reconcile.duckdb"
        dbt("build", "--select", "+%s" % RECONCILIATION[0], "+%s" % VALUATION_BASIS[0],
            "--indirect-selection", "cautious",
            data_dir=Path(data_dir).resolve(), history_dir=Path(scratch) / "history", database=database)
        rows = export_reconciliation(database, data_dir)
        return {"rows": rows, "partners": rows // 7}


def export_powerbi(database, folder):
    """Write each model of POWERBI_TABLES from the DuckDB file dbt built to folder/<model>.csv, sorted by its key;
    return {model: row count}."""
    import duckdb
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    counts = {}
    with duckdb.connect(str(database)) as connection:
        for model, keys in POWERBI_TABLES.items():
            path = folder / ("%s.csv" % model)
            connection.execute("copy (select * from main.%s order by %s) to '%s' (format csv, header true)"
                               % (model, ", ".join(keys), str(path).replace("'", "''")))
            counts[model] = connection.execute("select count(*) from main.%s" % model).fetchone()[0]
    return counts


def read_changes(database):
    import duckdb
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.changes_between")
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def main(argv):
    changes = record(start_date=argv[0] if argv else "", end_date=argv[1] if len(argv) > 1 else "",
                     powerbi_dir=POWERBI)
    for change in changes:
        print("%(part)s %(htsno)s %(change)s %(field)s: %(before_value)r -> %(after_value)r" % change)
    print("%d changes" % len(changes))


if __name__ == "__main__":
    main(sys.argv[1:])
