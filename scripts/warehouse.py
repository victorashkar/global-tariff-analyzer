"""Record the stored data in the dated history with dbt (DuckDB, local; no account).

    python scripts/warehouse.py                 record data/ in data/history/
    python scripts/warehouse.py 2026-12-01 2026-12-09   and print what changed between two dates

scripts/refresh.py calls `record` after every refresh. The steps:

1. `dbt run-operation restore_history` loads data/history/*.csv into a scratch DuckDB file. If the history
   already has the manifest's refresh date, that date's record is taken back first, so running twice on one
   day replaces the day instead of adding a period that starts and ends on it.
2. `dbt build` cleans the stored files (staging models), adds a period wherever a checked column changed
   (snapshots), lists the changes between two dates (the changes_between model) and runs every test.
3. `dbt run-operation export_history` writes the snapshots back to data/history/*.csv.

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


def record(data_dir=DATA, history_dir=None, start_date="", end_date="", database=None):
    """Add the stored data in data_dir to the history in history_dir; return the changes between two dates
    as a list of dicts (blank dates mean the first and the last date in the history)."""
    history_dir = Path(history_dir or Path(data_dir) / "history")
    history_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        database = Path(database or Path(scratch) / "history.duckdb")
        if database.exists():
            database.unlink()
        paths = dict(data_dir=Path(data_dir).resolve(), history_dir=history_dir.resolve(), database=database)
        dbt("run-operation", "restore_history", **paths)
        dbt("build", **paths, start_date=start_date, end_date=end_date)
        dbt("run-operation", "export_history", **paths)
        return read_changes(database)


def read_changes(database):
    import duckdb
    with duckdb.connect(str(database)) as connection:
        cursor = connection.execute("select * from main.changes_between")
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def main(argv):
    changes = record(start_date=argv[0] if argv else "", end_date=argv[1] if len(argv) > 1 else "")
    for change in changes:
        print("%(part)s %(htsno)s %(change)s %(field)s: %(before_value)r -> %(after_value)r" % change)
    print("%d changes" % len(changes))


if __name__ == "__main__":
    main(sys.argv[1:])
