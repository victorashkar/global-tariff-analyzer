"""The dbt project compiled for its second target, Snowflake, with dummy credentials and no connection.

`dbt compile --no-populate-cache --no-introspect` renders every model, snapshot and test in Snowflake's dialect
without logging in. That checks the Jinja and the dispatch of macros/portable.sql, not that Snowflake accepts
the SQL: nothing here, or anywhere in this project, has run against a Snowflake account.
"""
import csv
import re

import pytest

pytest.importorskip("dbt.cli.main")
pytest.importorskip("dbt.adapters.snowflake")

from tariffatlas.paths import DATA, ROOT                       # noqa: E402

WAREHOUSE = ROOT / "warehouse"
DUMMY = {"SNOWFLAKE_ACCOUNT": "dummy", "SNOWFLAKE_USER": "dummy", "SNOWFLAKE_PASSWORD": "dummy",
         "SNOWFLAKE_ROLE": "dummy", "SNOWFLAKE_WAREHOUSE": "dummy", "SNOWFLAKE_DATABASE": "dummy"}

# Functions and syntax DuckDB has and Snowflake does not (or reads otherwise). Each was in a model before the
# models went through macros/portable.sql.
DUCKDB_ONLY = {
    "read_csv": r"\bread_csv(_auto)?\s*\(",
    "read_json": r"\bread_json(_auto)?\s*\(",
    "glob": r"\bglob\s*\(",
    "list functions": r"\blist_(contains|sort|distinct|transform|filter|value)\s*\(",
    "string_split": r"\bstring_split\s*\(",
    "unnest": r"\bunnest\s*\(",
    "strptime": r"\bstrptime\s*\(",
    "strftime": r"\bstrftime\s*\(",
    "regexp_extract": r"\bregexp_extract\s*\(",
    "string_agg": r"\bstring_agg\s*\(",
    "infinity": r"'infinity'",
    "union by name": r"\bunion\s+all\s+by\s+name\b",
    "lateral values": r"\blateral\s*\(\s*values\b",
    "list comprehension": r"\[[^\]]*\bfor\s+\w+\s+in\b",
    "ordered sum": r"\bsum\s*\([^()]*\border\s+by\b",
    "struct field of a JSON column": r"\b(hts|fedreg|chapters|wits|wits_bound|lists|comtrade)\.retrieved\b",
}


@pytest.fixture(scope="module")
def compiled(tmp_path_factory, monkeypatch_module):
    from dbt.cli.main import dbtRunner
    target = tmp_path_factory.mktemp("snowflake")
    for name, value in DUMMY.items():
        monkeypatch_module.setenv(name, value)
    result = dbtRunner().invoke([
        "compile", "--target", "snowflake", "--no-populate-cache", "--no-introspect",
        "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE), "--target-path", str(target), "--quiet"])
    assert result.success, result.exception
    return target / "compiled" / "tariff_history"


@pytest.fixture(scope="module")
def monkeypatch_module():
    patch = pytest.MonkeyPatch()
    yield patch
    patch.undo()


def test_every_model_compiles_for_snowflake(compiled):
    models = sorted(p.relative_to(compiled / "models").as_posix() for p in (compiled / "models").rglob("*.sql")
                    if p.parent.suffix != ".yml")
    expected = sorted(p.relative_to(WAREHOUSE / "models").as_posix() for p in (WAREHOUSE / "models").rglob("*.sql"))
    assert models == expected
    assert "marts/list_pair_overlap.sql" in models


def test_no_compiled_model_or_test_holds_a_duckdb_only_function(compiled):
    found = []
    for path in compiled.rglob("*.sql"):
        sql = path.read_text()
        found += ["%s: %s" % (path.relative_to(compiled), name)
                  for name, pattern in DUCKDB_ONLY.items() if re.search(pattern, sql, re.IGNORECASE)]
    assert found == []


def test_the_snowflake_sql_uses_snowflakes_own_functions(compiled):
    headings = (compiled / "models" / "staging" / "stg_headings.sql").read_text()
    assert "lateral flatten(input => c.headings)" in headings
    assert "regexp_substr(h.description, $$" in headings
    assert "to_date(runs_until, 'MMMM DD, YYYY')" in headings
    coverage = (compiled / "models" / "marts" / "scenario_list_coverage.sql").read_text()
    assert "array_contains(p.partner::variant, split(l.countries, ' '))" in coverage
    assert re.search(r"from dummy\.stored\.manifest", coverage)
    programs = (compiled / "models" / "staging" / "stg_programs.sql").read_text()
    # Snowflake counts array elements from 0: a range [low, high] is value[0] and value[1].
    assert "cast(_exploded_span.value[0] as varchar) as low" in programs
    assert "cast(_exploded_span.value[1] as varchar) as high" in programs


def test_the_same_models_compile_with_duckdbs_functions_locally():
    """The DuckDB side of each macro is what the local build runs; scripts/warehouse.py rebuilds the committed
    history with it in CI (git diff --exit-code data/history)."""
    from dbt.cli.main import dbtRunner
    result = dbtRunner().invoke(["parse", "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE),
                                 "--quiet"])
    assert result.success


def test_the_profile_reads_snowflake_credentials_from_the_environment():
    profile = (WAREHOUSE / "profiles.yml").read_text()
    block = profile[profile.index("    snowflake:"):]
    for name in ("account", "user", "password", "role", "warehouse", "database"):
        assert re.search(r"%s: \"\{\{ env_var\('SNOWFLAKE_%s'\) \}\}\"" % (name, name.upper()), block), name


def show_load(capsys, tmp_path, monkeypatch):
    """The statements of load_stored_files and of the history's COPY INTO, printed (not run) on the local target."""
    from dbt.cli.main import dbtRunner
    monkeypatch.setenv("TARIFF_WAREHOUSE_DB", str(tmp_path / "scratch.duckdb"))
    result = dbtRunner().invoke(["run-operation", "show_snowflake_load", "--project-dir", str(WAREHOUSE),
                                 "--profiles-dir", str(WAREHOUSE), "--quiet"])
    assert result.success, result.exception
    return [line for line in capsys.readouterr().out.splitlines() if line.strip()]


def test_copy_into_loads_each_history_csv_with_the_columns_of_its_header(capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    for name in ("headings", "ordinary_lines", "wits_rates"):
        with (DATA / "history" / (name + ".csv")).open() as handle:
            header = next(csv.reader(handle))
        create = next(s for s in statements if s.startswith("create or replace table main.%s_history_csv " % name))
        assert re.findall(r"(\w+) varchar", create) == header
        assert any(s.startswith("copy into main.%s_history_csv from @stored.tariff_files/history/%s.csv " % (name, name))
                   for s in statements)


def test_copy_into_loads_each_stored_csv_by_the_position_of_its_header(capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    files = {"wits": "wits/tariffs.csv", "wits_bound": "wits/bound.csv", "lists": "hts/lists.csv",
             "list_codes": "hts/list_codes.csv", "code_trade": "comtrade/us_imports_hs6.csv",
             "countries": "countries.csv"}
    for table, path in files.items():
        with (DATA / path).open() as handle:
            header = next(csv.reader(handle))
        create = next(s for s in statements if re.match(r"create or replace table \w+\.stored\.%s \(" % table, s))
        assert [c.strip('"') for c in re.findall(r'("?\w+"?) varchar', create)] == header, table
        assert any(re.match(r"copy into \w+\.stored\.%s from @stored\.tariff_files/%s " % (table, path), s)
                   for s in statements)
