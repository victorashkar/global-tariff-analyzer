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
    "make_date": r"\bmake_date\s*\(",
    "date_diff with a quoted unit": r"\bdate_diff\s*\(\s*'",
    "struct field of a JSON column": r"\b(hts|fedreg|chapters|wits|wits_bound|lists|comtrade|census)\.(retrieved|months)\b",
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


def compiled_manifest(compiled):
    import json
    return json.loads((compiled.parent.parent / "manifest.json").read_text())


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
    assert re.search(r"from dummy\.raw\.manifest", coverage)
    programs = (compiled / "models" / "staging" / "stg_programs.sql").read_text()
    # Snowflake counts array elements from 0: a range [low, high] is value[0] and value[1].
    assert "cast(_exploded_span.value[0] as varchar) as low" in programs
    assert "cast(_exploded_span.value[1] as varchar) as high" in programs


def test_the_three_list_mart_compiles_with_the_dispatched_macros(compiled):
    """list_triple_overlap's DuckDB-only SQL (list_contains, string_split, sum ... order by, struct fields) sits
    behind the macros of macros/portable.sql, so its Snowflake form uses array_contains, split, a plain sum and a
    VARIANT path, and reads the pair rules and units from the staging schema."""
    triple = (compiled / "models" / "marts" / "list_triple_overlap.sql").read_text()
    assert "array_contains(t.partner::variant, split(r.countries_c, ' '))" in triple
    assert re.search(r"sum\(t\.value_usd \* s\.share_abc\)", triple)
    assert 'cast(lists:"retrieved" as date)' in triple
    assert re.search(r"from dummy\.staging\.int_list_pair_rules\b", triple)
    assert re.search(r"join dummy\.staging\.int_list_units\b", triple)
    rules = (compiled / "models" / "intermediate" / "int_list_pair_rules.sql").read_text()
    assert "regexp_substr(h.description, $$" in rules and "array_contains(b.heading::variant" in rules


def test_the_same_models_compile_with_duckdbs_functions_locally():
    """The DuckDB side of each macro is what the local build runs; scripts/warehouse.py rebuilds the committed
    history with it in CI (git diff --exit-code data/history)."""
    from dbt.cli.main import dbtRunner
    result = dbtRunner().invoke(["parse", "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE),
                                 "--quiet"])
    assert result.success


def test_the_profile_reads_snowflake_credentials_from_the_environment():
    """The secrets have no default; the role, warehouse, database and schema default to what infra/ creates."""
    profile = (WAREHOUSE / "profiles.yml").read_text()
    block = profile[profile.index("    snowflake:"):]
    for name in ("account", "user", "password"):
        assert re.search(r"%s: \"\{\{ env_var\('SNOWFLAKE_%s'\) \}\}\"" % (name, name.upper()), block), name
    for name in ("role", "warehouse", "database", "schema"):
        assert re.search(r"%s: \"\{\{ env_var\('SNOWFLAKE_%s', '[A-Z_]+'\) \}\}\"" % (name, name.upper()), block), name


def test_each_layer_compiles_into_its_own_snowflake_schema(compiled):
    """Staging models in staging, marts in marts, the stored files in raw (the schemas infra/ creates); the local
    DuckDB build keeps them all in main (macros/schema_name.sql)."""
    overlap = (compiled / "models" / "marts" / "list_pair_overlap.sql").read_text()
    assert re.search(r"join dummy\.staging\.int_list_units\b", overlap)
    tableau = (compiled / "models" / "marts" / "tableau" / "tableau_rates.sql").read_text()
    assert re.search(r"from dummy\.staging\.wits_rates_history\b", tableau, re.IGNORECASE)  # a snapshot
    assert re.search(r"join dummy\.marts\.tableau_refreshes\b", tableau)
    assert "dummy.stored." not in overlap and "dummy.main." not in overlap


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
        assert any(s.startswith("copy into main.%s_history_csv from @raw.tariff_files/history/%s.csv " % (name, name))
                   for s in statements)


def test_copy_into_loads_each_stored_csv_by_the_position_of_its_header(capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    files = {"wits": "wits/tariffs.csv", "wits_bound": "wits/bound.csv", "lists": "hts/lists.csv",
             "list_codes": "hts/list_codes.csv", "code_trade": "comtrade/us_imports_hs6.csv",
             "countries": "countries.csv", "note52_lists": "hts/note52_lists.csv", "imf_imports": "imf/us_imports.csv",
             "comtrade_chapter99": "comtrade/chapter99.csv",
             "census_country_totals": "census/country_totals.csv", "wto_notices": "wto/notices.csv",
             "us_exports": "wto/us_exports_hs6.csv"}
    for table, path in files.items():
        with (DATA / path).open() as handle:
            header = next(csv.reader(handle))
        create = next(s for s in statements if re.match(r"create or replace table \w+\.raw\.%s \(" % table, s))
        assert [c.strip('"') for c in re.findall(r'("?\w+"?) varchar', create)] == header, table
        assert any(re.match(r"copy into \w+\.raw\.%s from @raw\.tariff_files/%s " % (table, path), s)
                   for s in statements)


def test_the_monthly_model_compiles_for_snowflake_as_an_incremental_merge_on_its_unique_key(compiled):
    """The incremental config resolved on the snowflake target: month_strategy (macros/portable.sql) dispatches to
    merge there (delete+insert on DuckDB), on the key of year, month, partner and code."""
    node = compiled_manifest(compiled)["nodes"]["model.tariff_history.usmca_claims_monthly"]
    config = node["config"]
    assert config["materialized"] == "incremental" and config["incremental_strategy"] == "merge"
    assert config["unique_key"] == ["year", "month", "partner", "hs6"] and config["on_schema_change"] == "fail"
    sql = (compiled / "models" / "marts" / "usmca_claims_monthly.sql").read_text()
    assert re.search(r"from dummy\.staging\.stg_census_imports\b", sql)
    census = (compiled / "models" / "staging" / "stg_census_imports.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_monthly\b", census)
    mart = (compiled / "models" / "marts" / "usmca_claimed_share.sql").read_text()
    assert re.search(r"from dummy\.marts\.usmca_claims_monthly\b", mart)
    assert re.search(r"from dummy\.staging\.int_usmca_scopes\b", mart)
    scopes = (compiled / "models" / "intermediate" / "int_usmca_scopes.sql").read_text()
    assert re.search(r"join dummy\.staging\.int_note52_code_shares\b", scopes)


def test_the_10_digit_monthly_model_compiles_for_snowflake_as_an_incremental_merge_on_its_unique_key(compiled):
    """usmca_claims_monthly_hts10 takes the same dispatched strategy as usmca_claims_monthly, on year, month, partner
    and 10-digit number, from raw.census_monthly_hts10; the marts read it through int_usmca_claims_parts."""
    node = compiled_manifest(compiled)["nodes"]["model.tariff_history.usmca_claims_monthly_hts10"]
    config = node["config"]
    assert config["materialized"] == "incremental" and config["incremental_strategy"] == "merge"
    assert config["unique_key"] == ["year", "month", "partner", "hts10"] and config["on_schema_change"] == "fail"
    sql = (compiled / "models" / "marts" / "usmca_claims_monthly_hts10.sql").read_text()
    assert re.search(r"from dummy\.staging\.stg_census_imports_hts10\b", sql)
    staging = (compiled / "models" / "staging" / "stg_census_imports_hts10.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_monthly_hts10\b", staging)
    parts = (compiled / "models" / "intermediate" / "int_usmca_claims_parts.sql").read_text()
    assert re.search(r"from dummy\.marts\.usmca_claims_monthly_hts10\b", parts)
    for mart in ("usmca_claimed_share", "usmca_claimed_share_recent"):
        assert re.search(r"from dummy\.staging\.int_usmca_claims_parts\b",
                         (compiled / "models" / "marts" / ("%s.sql" % mart)).read_text())


def test_the_windows_of_months_compile_with_snowflakes_date_functions(compiled):
    """macros/month_windows.sql: the first of a month and the months between two dates are date_from_parts and
    datediff(month, ...) on Snowflake (make_date and date_diff('month', ...) on DuckDB); the weights are the same
    plain SQL on both."""
    recent = (compiled / "models" / "marts" / "usmca_claimed_share_recent.sql").read_text()
    assert "datediff(month, date_from_parts(year, month, 1), max(date_from_parts(year, month, 1)) over ())" in recent
    assert "case when months_back < 12 then 1.0 else 0.0 end" in recent
    assert "power(0.5, months_back / 6.0)" in recent
    assert "'weighted' as window_name" in recent and "half-life 6 months" in recent
    monthly = (compiled / "models" / "intermediate" / "int_usmca_claims_by_month.sql").read_text()
    assert "datediff(month, date_from_parts(m.year, m.month, 1), l.last_month)" in monthly
    assert re.search(r"from dummy\.marts\.usmca_claims_monthly\b", recent)


def test_the_same_model_is_a_delete_and_insert_on_duckdb():
    from dbt.cli.main import dbtRunner
    result = dbtRunner().invoke(["parse", "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE),
                                 "--quiet"])
    assert result.success
    import json
    manifest = json.loads((WAREHOUSE / "target" / "manifest.json").read_text())
    config = manifest["nodes"]["model.tariff_history.usmca_claims_monthly"]["config"]
    assert config["incremental_strategy"] == "delete+insert"


def test_the_monthly_census_files_are_appended_by_one_copy_into_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    copy = next(s for s in statements if s.startswith("copy into ") and ".raw.census_monthly (" in s)
    months = sorted((DATA / "census" / "usmca_monthly").glob("*.csv"))
    assert months
    for path in months:
        with path.open() as handle:
            header = next(csv.reader(handle))
        assert re.search(r"census_monthly \(([^)]*)\)", copy).group(1).split(", ") == header, path.name
    assert "from @raw.tariff_files/census/usmca_monthly/ " in copy
    assert "format_name = '" in copy and ".raw.tariff_census_csv'" in copy
    assert "pattern = '.*[0-9]{4}-[0-9]{2}[.]csv'" in copy
    # It adds to the table infra/ creates: nothing replaces it.
    assert not any(re.match(r"create or replace table \w+\.raw\.census_monthly\b", s) for s in statements)


def test_the_monthly_10_digit_files_are_appended_by_one_copy_into_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    copy = next(s for s in statements if s.startswith("copy into ") and ".raw.census_monthly_hts10 (" in s)
    months = sorted((DATA / "census" / "usmca_monthly_hts10").glob("*.csv"))
    assert len(months) == 19
    for path in months:
        with path.open() as handle:
            header = next(csv.reader(handle))
        assert re.search(r"census_monthly_hts10 \(([^)]*)\)", copy).group(1).split(", ") == header, path.name
    assert "from @raw.tariff_files/census/usmca_monthly_hts10/ " in copy
    assert ".raw.tariff_census_monthly_hts10_csv'" in copy and "pattern = '.*[0-9]{4}-[0-9]{2}[.]csv'" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_monthly_hts10\b", s) for s in statements)


def test_the_monthly_files_of_every_chapter_are_appended_by_one_copy_into_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    copy = next(s for s in statements if s.startswith("copy into ") and ".raw.census_monthly_hts10_all (" in s)
    months = sorted((DATA / "census" / "usmca_monthly_hts10_all").glob("*.csv"))
    assert len(months) == 12
    for path in months:
        with path.open() as handle:
            header = next(csv.reader(handle))
        assert re.search(r"census_monthly_hts10_all \(([^)]*)\)", copy).group(1).split(", ") == header, path.name
    assert "from @raw.tariff_files/census/usmca_monthly_hts10_all/ " in copy
    assert ".raw.tariff_census_monthly_hts10_all_csv'" in copy and "pattern = '.*[0-9]{4}-[0-9]{2}[.]csv'" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_monthly_hts10_all\b", s) for s in statements)


def test_the_census_10_digit_file_is_appended_by_one_copy_into_with_the_columns_of_its_header(
        capsys, tmp_path, monkeypatch):
    statements = show_load(capsys, tmp_path, monkeypatch)
    copy = next(s for s in statements if s.startswith("copy into ") and ".raw.census_hts10 (" in s)
    with (DATA / "census" / "imports_hts10_ch44_87_94.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"census_hts10 \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/census/ " in copy and ".raw.tariff_census_hts10_csv'" in copy
    assert "pattern = '.*imports_hts10_ch44_87_94[.]csv'" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_hts10\b", s) for s in statements)
    # The 6-digit totals are small and replaced whole, as the other stored files.
    assert any(re.match(r"create or replace table \w+\.raw\.census_hs6 \(partner varchar, year varchar, hs6 varchar, "
                        r"value_usd varchar\)", s) for s in statements)


def test_the_census_charges_file_is_appended_by_one_copy_into_with_the_columns_of_its_header(
        capsys, tmp_path, monkeypatch):
    """RAW.CENSUS_CHARGES is infra/'s typed table: never re-created, appended from the one file by its own format."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    copy = next(s for s in statements if s.startswith("copy into ") and ".raw.census_charges (" in s)
    with (DATA / "census" / "charges_hts10.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"census_charges \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/census/ " in copy and ".raw.tariff_census_charges_csv'" in copy
    assert "pattern = '.*charges_hts10[.]csv'" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_charges\b", s) for s in statements)


def test_the_freight_models_read_the_raw_charges_table_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_census_charges.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_charges\b", staged)
    mart = (compiled / "models" / "marts" / "freight_by_code.sql").read_text()
    assert "int_census_charges_hs6" in mart and "int_valuation_basis" in mart


def test_the_comtrade_totals_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.COMTRADE_TOTALS is infra/'s typed table: never re-created, emptied and refilled from the one file."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements) if s.startswith("truncate table ") and s.endswith(".raw.comtrade_totals;"))
    copy = statements[at + 1]
    assert copy.startswith("copy into ") and ".raw.comtrade_totals (" in copy
    with (DATA / "comtrade" / "totals.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"comtrade_totals \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/comtrade/ files = ('totals.csv')" in copy
    assert ".raw.tariff_comtrade_totals_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.comtrade_totals\b", s) for s in statements)


def test_the_quota_months_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.CENSUS_QUOTA_MONTHLY is infra/'s typed table: never re-created, emptied and refilled from the one file,
    which a refresh writes whole (every month of the year read again)."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.census_quota_monthly;"))
    copy = statements[at + 1]
    with (DATA / "census" / "quota_monthly_hts10.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"census_quota_monthly \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/census/ files = ('quota_monthly_hts10.csv')" in copy
    assert ".raw.tariff_census_quota_monthly_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_quota_monthly\b", s) for s in statements)


def test_the_covered_share_codes_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.COVERED_SHARE_CODES is infra/'s typed table: never re-created, emptied and refilled from the one file the
    Spark step covered_shares_hts10 writes whole."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.covered_share_codes;"))
    copy = statements[at + 1]
    with (DATA / "comtrade" / "covered_share_codes.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"covered_share_codes \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/comtrade/ files = ('covered_share_codes.csv')" in copy
    assert ".raw.tariff_covered_share_codes_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.covered_share_codes\b", s) for s in statements)


def test_the_eurostat_lines_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.EUROSTAT_CN8 is infra/'s typed table: never re-created, emptied and refilled from the one file the refresh
    step eurostat_cn8 writes whole."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.eurostat_cn8;"))
    copy = statements[at + 1]
    with (DATA / "eurostat" / "imports_from_us_cn8.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"eurostat_cn8 \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/eurostat/ files = ('imports_from_us_cn8.csv')" in copy
    assert ".raw.tariff_eurostat_cn8_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.eurostat_cn8\b", s) for s in statements)


def test_the_eu_lines_are_read_from_the_raw_table_and_dated_by_the_manifest_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_eurostat_cn8.sql").read_text()
    assert re.search(r"from dummy\.raw\.eurostat_cn8\b", staged)
    mart = (compiled / "models" / "marts" / "partner_measures_on_us.sql").read_text()
    assert 'eurostat_cn8:"retrieved"' in mart and "int_eu_listed_codes" in mart


def test_the_census_export_tables_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.CENSUS_EXPORTS_SB8 and RAW.CENSUS_EXPORTS_HS6 are infra/'s typed tables: never re-created, each emptied and
    refilled from the file the refresh step census_exports_sb8 writes whole."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    for table, path in (("census_exports_sb8", "exports_sb8.csv"), ("census_exports_hs6", "exports_hs6.csv")):
        at = next(n for n, s in enumerate(statements)
                  if s.startswith("truncate table ") and s.endswith(".raw.%s;" % table))
        copy = statements[at + 1]
        with (DATA / "census" / path).open() as handle:
            header = next(csv.reader(handle))
        assert re.search(r"%s \(([^)]*)\)" % table, copy).group(1).split(", ") == header
        assert "from @raw.tariff_files/census/ files = ('%s')" % path in copy
        assert ".raw.tariff_census_exports_csv'" in copy and "force = true" in copy
        assert not any(re.match(r"create or replace table \w+\.raw\.%s\b" % table, s) for s in statements)


def test_the_us_side_is_read_from_the_raw_tables_and_dated_by_the_manifest_on_snowflake(compiled):
    for model, table in (("stg_census_exports_sb8", "census_exports_sb8"),
                         ("stg_census_exports_hs6", "census_exports_hs6")):
        staged = (compiled / "models" / "staging" / (model + ".sql")).read_text()
        assert re.search(r"from dummy\.raw\.%s\b" % table, staged)
    mart = (compiled / "models" / "marts" / "partner_measures_on_us.sql").read_text()
    assert 'census_exports_sb8:"retrieved"' in mart and "int_eu_listed_codes_us_side" in mart


def test_the_spark_code_shares_are_read_from_the_raw_table_and_checked_against_the_lines_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_covered_share_codes.sql").read_text()
    assert re.search(r"from dummy\.raw\.covered_share_codes\b", staged)
    check = next(compiled.glob("tests/covered_share_codes_match_the_dbt_lines.sql")).read_text()
    assert "stg_covered_share_codes" in check and "int_note52_code_shares" in check


def test_the_spark_claims_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.USMCA_CLAIMS_HTS10_SPARK is infra/'s typed table: never re-created, emptied and refilled from the one file
    the Spark job usmca_claims_hts10 writes whole."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.usmca_claims_hts10_spark;"))
    copy = statements[at + 1]
    with (DATA / "census" / "usmca_claims_hts10_all.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"usmca_claims_hts10_spark \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/census/ files = ('usmca_claims_hts10_all.csv')" in copy
    assert ".raw.tariff_usmca_claims_hts10_spark_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.usmca_claims_hts10_spark\b", s) for s in statements)


def test_the_spark_aves_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.BOUND_UNIT_AVES_SPARK is infra/'s typed table: never re-created, emptied and refilled from the one file the
    Spark job bound_unit_aves writes whole; the weights and the exchange rate are stored files like the others."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.bound_unit_aves_spark;"))
    copy = statements[at + 1]
    with (DATA / "wto" / "bound_unit_aves.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"bound_unit_aves_spark \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/wto/ files = ('bound_unit_aves.csv')" in copy
    assert ".raw.tariff_bound_unit_aves_spark_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.bound_unit_aves_spark\b", s) for s in statements)
    for name in ("us_exports_bound_weights", "bound_exchange_rates"):
        assert any(re.match(r"create or replace table \w+\.raw\.%s\b" % name, s) for s in statements), name


def test_the_unit_aves_compile_for_snowflake_and_are_checked_against_spark(compiled):
    """int_bound_unit_aves reads the duty per 100 kg with Snowflake's REGEXP_SUBSTR, and the Spark file from its RAW
    table, held to the model by a test."""
    model = (compiled / "models" / "intermediate" / "int_bound_unit_aves.sql").read_text()
    assert "regexp_substr(bound_text, $$^([0-9]+([.][0-9]+)?) Fr[.]/100 kg brut$$$, 1, 1, 'e', 1)" in model
    staged = (compiled / "models" / "staging" / "stg_bound_unit_aves_spark.sql").read_text()
    assert re.search(r"from dummy\.raw\.bound_unit_aves_spark\b", staged)
    check = next(compiled.glob("tests/int_bound_unit_aves_match_the_spark_job.sql")).read_text()
    assert "stg_bound_unit_aves_spark" in check and "int_bound_unit_aves" in check


def test_the_line_claims_of_every_chapter_compile_as_a_merge_and_are_checked_against_spark_on_snowflake(compiled):
    """usmca_claims_monthly_hts10_all reads the RAW table of every chapter and compiles as an incremental merge on its
    key; the Spark sums are read from their RAW table and held to it by a test."""
    config = compiled_manifest(compiled)["nodes"]["model.tariff_history.usmca_claims_monthly_hts10_all"]["config"]
    assert config["materialized"] == "incremental" and config["incremental_strategy"] == "merge"
    assert config["unique_key"] == ["year", "month", "partner", "hts10"] and config["on_schema_change"] == "fail"
    model = (compiled / "models" / "marts" / "usmca_claims_monthly_hts10_all.sql").read_text()
    assert re.search(r"from dummy\.staging\.stg_census_imports_hts10_all\b", model)
    staged = (compiled / "models" / "staging" / "stg_usmca_claims_hts10_spark.sql").read_text()
    assert re.search(r"from dummy\.raw\.usmca_claims_hts10_spark\b", staged)
    check = next(compiled.glob("tests/usmca_claims_hts10_all_match_the_spark_job.sql")).read_text()
    assert "stg_usmca_claims_hts10_spark" in check and "usmca_claims_monthly_hts10_all" in check
    parts = (compiled / "models" / "intermediate" / "int_usmca_claims_parts.sql").read_text()
    assert re.search(r"from dummy\.marts\.usmca_claims_monthly_hts10_all\b", parts)
    assert re.search(r"from dummy\.staging\.int_usmca_note52_split_lines\b", parts)


def test_the_quota_year_is_emptied_and_copied_in_again_with_the_columns_of_its_header(
        capsys, tmp_path, monkeypatch):
    """RAW.CENSUS_QUOTA_YEAR is infra/'s typed table: never re-created, emptied and refilled from the one file, which a
    refresh writes whole (every published month of 2026 read again). The 6-digit totals beside it are a stored file
    like the others, copied into a table of their own."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.census_quota_year;"))
    copy = statements[at + 1]
    with (DATA / "census" / "quota_monthly_hts10_2026.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"census_quota_year \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/census/ files = ('quota_monthly_hts10_2026.csv')" in copy
    assert ".raw.tariff_census_quota_year_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.census_quota_year\b", s) for s in statements)
    assert any("census/quota_monthly_hs6_2026.csv" in s for s in statements)


def test_the_quota_fill_reads_the_raw_months_table_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_census_quota_monthly.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_quota_monthly\b", staged)
    mart = (compiled / "models" / "marts" / "quota_fill_monthly.sql").read_text()
    assert "stg_census_quota_monthly" in mart and "stg_list_quotas" in mart
    assert "stg_census_quota_year" in mart and "stg_census_quota_year_hs6" in mart
    year = (compiled / "models" / "staging" / "stg_census_quota_year.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_quota_year\b", year)
    check = next(compiled.glob("tests/quota_year_lines_add_up_to_census_hs6.sql")).read_text()
    assert "stg_census_quota_year" in check and "stg_census_quota_year_hs6" in check
    quotas = (compiled / "models" / "intermediate" / "int_list_quotas.sql").read_text()
    assert "quota_fill_monthly" in quotas


def test_the_valuation_basis_reads_the_raw_totals_table_on_snowflake(compiled):
    model = (compiled / "models" / "intermediate" / "int_valuation_basis.sql").read_text()
    assert re.search(r"from dummy\.raw\.comtrade_totals\b", model)


def test_the_vehicles_and_wood_models_read_the_raw_tables_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_census_hts10.sql").read_text()
    assert re.search(r"from dummy\.raw\.census_hts10\b", staged)
    mart = (compiled / "models" / "marts" / "vehicles_wood_off_lists.sql").read_text()
    assert 'census_hts10:"retrieved"' in mart


def test_the_wto_notice_lines_are_emptied_and_copied_in_again_with_the_columns_of_their_header(
        capsys, tmp_path, monkeypatch):
    """RAW.WTO_NOTICE_LINES is infra/'s typed table (a blank extra_rate is NULL): emptied and refilled from the file."""
    statements = show_load(capsys, tmp_path, monkeypatch)
    at = next(n for n, s in enumerate(statements)
              if s.startswith("truncate table ") and s.endswith(".raw.wto_notice_lines;"))
    copy = statements[at + 1]
    with (DATA / "wto" / "notice_lines.csv").open() as handle:
        header = next(csv.reader(handle))
    assert re.search(r"wto_notice_lines \(([^)]*)\)", copy).group(1).split(", ") == header
    assert "from @raw.tariff_files/wto/ files = ('notice_lines.csv')" in copy
    assert ".raw.tariff_wto_notice_lines_csv'" in copy and "force = true" in copy
    assert not any(re.match(r"create or replace table \w+\.raw\.wto_notice_lines\b", s) for s in statements)


def test_the_notice_lines_model_reads_the_raw_table_on_snowflake(compiled):
    staged = (compiled / "models" / "staging" / "stg_wto_notice_lines.sql").read_text()
    assert re.search(r"from dummy\.raw\.wto_notice_lines\b", staged)
    mart = (compiled / "models" / "marts" / "partner_measures_on_us.sql").read_text()
    assert 'wto_notifications:"retrieved"' in mart and 'us_exports:"retrieved"' in mart
