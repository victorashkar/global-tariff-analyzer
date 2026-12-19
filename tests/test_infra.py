"""The Terraform of infra/, read as HCL, against the dbt project and the Databricks bundle it serves.

Nothing here signs in anywhere: CI runs `terraform fmt -check`, `init -backend=false`, `validate` and `test` (with
mocked providers); this file checks that the names agree with warehouse/ and databricks.yml, and that the READER
role can only read. Neither Snowflake nor Databricks has seen this configuration.
"""
import re

import pytest

hcl2 = pytest.importorskip("hcl2")      # infra/requirements.txt
yaml = pytest.importorskip("yaml")      # comes with dbt and with spark/requirements.txt

from tariffatlas.paths import ROOT     # noqa: E402

INFRA = ROOT / "infra"
WAREHOUSE = ROOT / "warehouse"


def plain(value):
    """A parsed HCL value with the quotes of its string literals removed; expressions stay as ${...}."""
    if isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace('\\"', '"')
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {plain(k): plain(v) for k, v in value.items() if k not in ("__is_block__", "__comments__")}
    return value


def terraform():
    """Every block of every .tf file of infra/: {'resource': {(type, name): body}, 'locals': {...}, ...}."""
    found = {"resource": {}, "locals": {}, "variable": {}, "output": {}, "provider": {}, "terraform": []}
    for path in sorted(INFRA.glob("*.tf")):
        with path.open() as handle:
            parsed = plain(hcl2.load(handle))
        for block in parsed.get("resource", []):
            for kind, named in block.items():
                for name, body in named.items():
                    found["resource"][(kind, name)] = body
        for block in parsed.get("locals", []):
            found["locals"].update(block)
        for key in ("variable", "output", "provider"):
            for block in parsed.get(key, []):
                found[key].update(block)
        found["terraform"] += parsed.get("terraform", [])
    return found


TF = terraform()
LOCALS = TF["locals"]


def resources(kind):
    return {name: body for (k, name), body in TF["resource"].items() if k == kind}


def resolve(text):
    """${local.x} inside a string replaced by its value."""
    return re.sub(r"\$\{local\.(\w+)\}", lambda m: LOCALS[m.group(1)], text) if isinstance(text, str) else text


def role_of(reference):
    """The role name behind ${snowflake_account_role.<name>.name}."""
    name = re.fullmatch(r"\$\{snowflake_account_role\.(\w+)\.name\}", reference).group(1)
    return resolve(resources("snowflake_account_role")[name]["name"])


def grants():
    """(resource name, role, privileges, body) for each grant of privileges, one per role a for_each gives it."""
    out = []
    for name, body in resources("snowflake_grant_privileges_to_account_role").items():
        target = body["account_role_name"]
        each = body.get("for_each")
        if target == "${each.value}":
            roles = [role_of(v) for v in each.values()]
        elif target == "${each.value[0]}":
            roles = [role_of(v[0]) for v in each.values()]
        else:
            roles = [role_of(target)]
        for role in roles:
            out.append((name, role, set(body["privileges"]), body))
    return out


def schemas_named(body):
    """The schema names a grant's on_schema or on_schema_object block points at."""
    text = resolve(str({k: v for k, v in body.items() if k.startswith("on_")}))
    return set(re.findall(r'\\?"%s\\?"\.\\?"(\w+)\\?"' % LOCALS["database"], text))


# The dbt project: its schemas and the defaults of its Snowflake profile.

def dbt_schemas():
    project = yaml.safe_load((WAREHOUSE / "dbt_project.yml").read_text())
    found = {project["vars"]["snowflake_raw_schema"]}

    def walk(config):
        for key, value in config.items():
            if key == "+schema":
                found.add(value)
            elif isinstance(value, dict):
                walk(value)
    walk(project["models"])
    return {name.upper() for name in found}, project["vars"]


def profile_defaults():
    profile = (WAREHOUSE / "profiles.yml").read_text()
    block = profile[profile.index("    snowflake:"):]
    return dict(re.findall(r"env_var\('SNOWFLAKE_(\w+)', '([^']+)'\)", block))


def test_the_schemas_are_the_dbt_layers():
    names, variables = dbt_schemas()
    assert LOCALS["schemas"] == ["RAW", "STAGING", "MARTS"]
    assert set(LOCALS["schemas"]) == names
    (layer,) = resources("snowflake_schema").values()
    assert layer["for_each"] == "${toset(local.schemas)}"
    # The stage and the file formats sit in RAW under the names the dbt macros use.
    assert variables["snowflake_stage"].upper() == "RAW." + LOCALS["stage"]
    stage = resources("snowflake_stage")["tariff_files"]
    assert stage["schema"] == '${snowflake_schema.layer["RAW"].name}' and resolve(stage["name"]) == "TARIFF_FILES"
    macros = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    assert "{{ var('snowflake_raw_schema') }}.tariff_{{ format }}" in macros
    formats = resources("snowflake_file_format")
    assert {resolve(f["name"]) for f in formats.values()} == {"TARIFF_CSV", "TARIFF_JSON", "TARIFF_CENSUS_CSV",
                                                                  "TARIFF_CENSUS_HTS10_CSV",
                                                                  "TARIFF_CENSUS_MONTHLY_HTS10_CSV",
                                                                  "TARIFF_CENSUS_MONTHLY_HTS10_ALL_CSV",
                                                                  "TARIFF_CENSUS_CHARGES_CSV",
                                                                  "TARIFF_CENSUS_QUOTA_MONTHLY_CSV",
                                                                  "TARIFF_CENSUS_QUOTA_YEAR_CSV",
                                                                  "TARIFF_COVERED_SHARE_CODES_CSV",
                                                                  "TARIFF_USMCA_CLAIMS_HTS10_SPARK_CSV",
                                                                  "TARIFF_EUROSTAT_CN8_CSV",
                                                                  "TARIFF_CENSUS_EXPORTS_CSV",
                                                                  "TARIFF_COMTRADE_TOTALS_CSV",
                                                                  "TARIFF_WTO_NOTICE_LINES_CSV",
                                                                  "TARIFF_BOUND_LINES_CSV"}


def test_the_role_warehouse_database_and_schema_are_the_profile_defaults():
    defaults = profile_defaults()
    assert defaults == {"ROLE": "TRANSFORMER", "WAREHOUSE": "TARIFF_WH", "DATABASE": "TARIFF_HISTORY",
                        "SCHEMA": "STAGING"}
    assert defaults["ROLE"] == LOCALS["transformer_role"]
    assert defaults["DATABASE"] == LOCALS["database"]
    assert defaults["WAREHOUSE"] == LOCALS["warehouse"]
    assert defaults["SCHEMA"] in LOCALS["schemas"]
    assert {role_of("${snowflake_account_role.%s.name}" % n) for n in resources("snowflake_account_role")} == {
        "LOADER", "TRANSFORMER", "READER"}


def test_reader_has_only_select_and_usage_and_only_on_marts():
    reader = [g for g in grants() if g[1] == "READER"]
    assert {name for name, *_ in reader} == {"warehouse_usage", "database_usage", "reader_marts",
                                            "reader_marts_objects", "reader_marts_future_objects"}
    for name, _, privileges, body in reader:
        assert privileges <= {"SELECT", "USAGE"}, name
        assert not body.get("all_privileges") and not body.get("with_grant_option"), name
        if "on_account_object" not in body:
            assert schemas_named(body) == {"MARTS"}, name
    # SELECT on every table and view of MARTS, now and later.
    selects = {(name, kind) for name, _, privileges, body in reader if privileges == {"SELECT"}
               for kind in [body["for_each"]]}
    assert selects == {("reader_marts_objects", '${toset(["TABLES", "VIEWS"])}'),
                       ("reader_marts_future_objects", '${toset(["TABLES", "VIEWS"])}')}
    assert not resources("snowflake_grant_ownership")


def test_transformer_reads_raw_and_builds_staging_and_marts():
    transformer = [g for g in grants() if g[1] == "TRANSFORMER"]
    creates = set()
    for name, _, privileges, body in transformer:
        named = schemas_named(body)
        if "RAW" in named:
            assert privileges <= {"USAGE", "SELECT", "READ"}, name
        if any(p.startswith("CREATE") for p in privileges):
            creates.add(name)
    build = resources("snowflake_grant_privileges_to_account_role")["transformer_build"]
    assert build["for_each"] == '${toset(["STAGING", "MARTS"])}'
    assert set(build["privileges"]) == {"USAGE", "CREATE TABLE", "CREATE VIEW"}
    assert creates == {"transformer_build"}
    # Only LOADER writes to the stage or creates tables in RAW.
    writers = {g[1] for g in grants() if g[2] & {"WRITE", "CREATE TABLE"} and "RAW" in schemas_named(g[3])}
    assert writers == {"LOADER"}


def test_the_warehouse_is_xsmall_suspends_within_60_seconds_and_has_a_monthly_monitor():
    warehouse = resources("snowflake_warehouse")["tariff_wh"]
    assert resolve(warehouse["name"]) == "TARIFF_WH" and warehouse["warehouse_size"] == "XSMALL"
    assert 0 < warehouse["auto_suspend"] <= 60
    assert warehouse["resource_monitor"] == "${snowflake_resource_monitor.tariff_wh.name}"
    monitor = resources("snowflake_resource_monitor")["tariff_wh"]
    assert monitor["frequency"] == "MONTHLY" and monitor["credit_quota"] == "${var.monthly_credit_quota}"
    assert monitor["suspend_trigger"] == 100 and monitor["suspend_immediate_trigger"] > 100


def test_the_csv_format_reads_the_files_as_duckdb_does():
    csv_format = resources("snowflake_file_format")["csv"]
    assert csv_format["format_type"] == "CSV" and csv_format["skip_header"] == 1
    assert csv_format["field_optionally_enclosed_by"] == '"'
    assert csv_format["empty_field_as_null"] is False and csv_format["null_if"] == []
    assert resources("snowflake_file_format")["json"]["strip_outer_array"] is True


def test_every_variable_has_a_description_and_a_validation():
    assert TF["variable"]
    for name, body in TF["variable"].items():
        assert body["description"].strip(), name
        assert body.get("validation"), name
        assert "default" in body, name
    for name, body in TF["output"].items():
        assert body["description"].strip(), name


def test_no_credential_is_written_in_the_configuration():
    snowflake, databricks = TF["provider"]["snowflake"], TF["provider"]["databricks"]
    assert set(snowflake) == {"preview_features_enabled"} and databricks == {}
    secret = re.compile(r"^\s*(password|token|private_key\w*|client_secret|passcode)\s*=", re.MULTILINE)
    for path in list(INFRA.glob("*.tf")) + list(INFRA.glob("tests/*.tftest.hcl")):
        assert not secret.search(path.read_text()), path
    assert not list(INFRA.rglob("*.tfvars"))


def test_the_providers_are_pinned_and_locked():
    pinned = {}
    for block in TF["terraform"]:
        for providers in block.get("required_providers", []):
            for name, spec in providers.items():
                pinned[spec["source"].lower()] = spec["version"]
    assert set(pinned) == {"snowflake-labs/snowflake", "databricks/databricks"}
    lock = (INFRA / ".terraform.lock.hcl").read_text()
    for source, version in pinned.items():
        assert re.fullmatch(r"\d+\.\d+\.\d+", version), source
        block = lock[lock.index('provider "registry.terraform.io/%s"' % source):]
        assert re.search(r'version\s+= "%s"' % re.escape(version), block.split("}")[0]), source
        assert re.search(r'constraints = "%s"' % re.escape(version), block.split("}")[0]), source


# The Databricks job against the bundle.

def bundle_job():
    main = yaml.safe_load((ROOT / "databricks.yml").read_text())
    (resource,) = [p for pattern in main["include"] for p in sorted(ROOT.glob(pattern))]
    (job,) = yaml.safe_load(resource.read_text())["resources"]["jobs"].values()
    return main, job, resource.parent


def test_the_job_has_the_bundles_tasks_in_its_order():
    main, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    assert [t["task_key"] for t in job["task"]] == [t["task_key"] for t in bundled["tasks"]] == [
        "covered_shares", "freight_by_code", "ordinary_rates", "unit_values", "unit_values_hts8", "list_sets",
        "covered_shares_hts10", "eu_listed_lines", "bound_rates", "usmca_claims_hts10"]
    for ours, theirs in zip(job["task"], bundled["tasks"]):
        key = ours["task_key"]
        assert [d["task_key"] for d in ours.get("depends_on", [])] == [
            d["task_key"] for d in theirs.get("depends_on", [])], key
        assert ours["job_cluster_key"] == theirs["job_cluster_key"] == "spark"
        (python,) = ours["spark_python_task"]
        assert python["source"] == "GIT"
        # The same file: the bundle's path is relative to resources/, the git checkout's to the repository.
        assert ROOT / python["python_file"] == (folder / theirs["spark_python_task"]["python_file"]).resolve()
        assert (ROOT / python["python_file"]).is_file()
        extra = ["--chapters", "{{job.parameters.line_chapters}}"] if key == "covered_shares_hts10" else []
        assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners",
                                        "{{job.parameters.partners}}"] + extra
        assert python["parameters"] == [a.replace("${var.base_path}", "${var.databricks_base_path}")
                                        for a in theirs["spark_python_task"]["parameters"]], key
    # partners from the variable twin; line_chapters from the local census_all_chapters, which the bundle's variable
    # line_chapters spells out (tests/test_databricks_bundle.py checks the two name the same chapters).
    assert [(p["name"], p["default"]) for p in job["parameter"]] == [
        (p["name"], p["default"].replace("var.partners", "var.databricks_partners")
         .replace("${var.line_chapters}", '${join(",", local.census_all_chapters)}')) for p in bundled["parameters"]] \
        == [("partners", "${var.databricks_partners}"), ("line_chapters", '${join(",", local.census_all_chapters)}')]
    main, _, _ = bundle_job()
    assert TF["variable"]["databricks_partners"]["default"] == main["variables"]["partners"]["default"] == ""
    assert job["name"] == bundled["name"] and job["max_concurrent_runs"] == bundled["max_concurrent_runs"]


def test_the_second_task_runs_after_covered_shares_and_before_the_ordinary_rates():
    """freight_by_code: it waits for covered_shares, and ordinary_rates waits for it, since the ordinary rates and the
    AVEs read the ratios it writes; its file and parameters as in the bundle."""
    _, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    ours, theirs = job["task"][1], bundled["tasks"][1]
    assert ours["task_key"] == theirs["task_key"] == "freight_by_code"
    assert ours["depends_on"] == [{"task_key": "covered_shares"}] == theirs["depends_on"]
    assert job["task"][2]["depends_on"] == [{"task_key": "freight_by_code"}] == bundled["tasks"][2]["depends_on"]
    (python,) = ours["spark_python_task"]
    assert python["python_file"] == "spark/jobs/freight_by_code.py" and (ROOT / python["python_file"]).is_file()
    assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners", "{{job.parameters.partners}}"]
    assert theirs["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                         "{{job.parameters.partners}}"]


def test_the_fifth_task_runs_after_unit_values_with_the_base_path_and_the_partners():
    """unit_values_hts8: its name, the one task it waits for, its file and its parameters, as in the bundle."""
    _, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    ours, theirs = job["task"][4], bundled["tasks"][4]
    assert ours["task_key"] == theirs["task_key"] == "unit_values_hts8"
    assert ours["depends_on"] == [{"task_key": "unit_values"}] and theirs["depends_on"] == [{"task_key": "unit_values"}]
    (python,) = ours["spark_python_task"]
    assert python["python_file"] == "spark/jobs/unit_values_hts8.py"
    assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners", "{{job.parameters.partners}}"]
    assert theirs["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                         "{{job.parameters.partners}}"]


def test_the_sixth_task_waits_for_covered_shares_alone_with_the_base_path_and_the_partners():
    """list_sets: it reads the dbt build's files and the trade by code, nothing the other tasks write, so it waits for
    the first task only and runs beside the other four, in Terraform as in the bundle."""
    _, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    ours, theirs = job["task"][5], bundled["tasks"][5]
    assert ours["task_key"] == theirs["task_key"] == "list_sets"
    assert ours["depends_on"] == [{"task_key": "covered_shares"}] == theirs["depends_on"]
    (python,) = ours["spark_python_task"]
    assert python["python_file"] == "spark/jobs/list_sets.py" and (ROOT / python["python_file"]).is_file()
    assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners", "{{job.parameters.partners}}"]
    waiting = {t["task_key"]: [d["task_key"] for d in t.get("depends_on", [])] for t in job["task"]}
    assert [key for key, before in waiting.items() if "covered_shares" in before] == [
        "freight_by_code", "list_sets", "covered_shares_hts10"]


def test_the_seventh_task_rewrites_the_covered_shares_after_the_first_with_the_base_path_and_the_partners():
    """covered_shares_hts10: it rewrites the Canadian and Mexican rows of the covered_shares.csv the first task wrote,
    so it waits for that task alone; its file reads Census's 10-digit months under the base path; in Terraform as in
    the bundle."""
    _, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    ours, theirs = job["task"][6], bundled["tasks"][6]
    assert ours["task_key"] == theirs["task_key"] == "covered_shares_hts10"
    assert ours["depends_on"] == [{"task_key": "covered_shares"}] == theirs["depends_on"]
    (python,) = ours["spark_python_task"]
    assert python["python_file"] == "spark/jobs/covered_shares_hts10.py" and (ROOT / python["python_file"]).is_file()
    assert python["source"] == "GIT" and ours["job_cluster_key"] == "spark"
    assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners", "{{job.parameters.partners}}",
                                    "--chapters", "{{job.parameters.line_chapters}}"]
    assert not any(d["task_key"] == "covered_shares_hts10" for t in job["task"] for d in t.get("depends_on", []))


def test_the_eighth_task_matches_the_eu_lists_to_the_cn_lines_on_its_own_with_the_base_path_and_the_partners():
    """eu_listed_lines reads Eurostat's CN lines and the notices' lines under the base path and nothing another task
    writes, so it waits for none and none waits for it; in Terraform as in the bundle."""
    _, bundled, folder = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    ours, theirs = job["task"][7], bundled["tasks"][7]
    assert ours["task_key"] == theirs["task_key"] == "eu_listed_lines"
    assert "depends_on" not in ours and "depends_on" not in theirs
    (python,) = ours["spark_python_task"]
    assert python["python_file"] == "spark/jobs/eu_listed_lines.py" and (ROOT / python["python_file"]).is_file()
    assert python["source"] == "GIT" and ours["job_cluster_key"] == "spark"
    assert python["parameters"] == ["--base", "${var.databricks_base_path}", "--partners", "{{job.parameters.partners}}"]
    assert not any(d["task_key"] == "eu_listed_lines" for t in job["task"] for d in t.get("depends_on", []))


def test_the_job_cluster_is_sized_by_variables_with_the_bundles_defaults():
    main, bundled, _ = bundle_job()
    job = resources("databricks_job")["trade_by_code"]
    (cluster,) = job["job_cluster"]
    (new,) = cluster["new_cluster"]
    theirs = bundled["job_clusters"][0]["new_cluster"]
    assert new["data_security_mode"] == theirs["data_security_mode"] == "SINGLE_USER"
    for attribute, bundle_variable in (("spark_version", "spark_version"), ("node_type_id", "node_type_id"),
                                       ("num_workers", "num_workers")):
        variable = "databricks_" + attribute
        assert new[attribute] == "${var.%s}" % variable
        assert TF["variable"][variable]["default"] == main["variables"][bundle_variable]["default"], attribute
    assert TF["variable"]["databricks_base_path"]["default"] == main["variables"]["base_path"]["default"]
    assert TF["output"]["bundle_vars"]["value"]["num_workers"] == "${var.databricks_num_workers}"


def test_the_terraform_job_takes_the_list_of_the_194_smaller_partners_unchanged():
    """The Terraform twin of the bundle's job: its `partners` parameter defaults to var.databricks_partners (empty;
    its validation takes any length of ISO codes joined by commas), and each task passes it on as the bundle does, so the 775-character list of the 194 smaller
    partners reaches every task as the same 194 codes (tests/test_databricks_bundle.py works the list out)."""
    from tariffatlas.spark import arguments
    from tests.test_databricks_bundle import smaller_partners
    job = resources("databricks_job")["trade_by_code"]
    parameter, chapters = job["parameter"]
    assert set(parameter) == {"name", "default"} and parameter["default"] == "${var.databricks_partners}"
    assert chapters == {"name": "line_chapters", "default": '${join(",", local.census_all_chapters)}'}
    assert TF["output"]["bundle_vars"]["value"]["partners"] == "${var.databricks_partners}"
    value = ",".join(smaller_partners())
    for task in job["task"]:
        (python,) = task["spark_python_task"]
        argv = [a.replace("{{job.parameters.partners}}", value).replace("${var.databricks_base_path}", "/v")
                for a in python["parameters"]]
        assert arguments(argv)[1] == sorted(smaller_partners())


def test_the_census_table_has_the_columns_of_the_monthly_files_in_their_order():
    import csv
    table = resources("snowflake_table")["census_monthly"]
    assert resolve(table["name"]) == "CENSUS_MONTHLY"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    for path in sorted((ROOT / "data" / "census" / "usmca_monthly").glob("*.csv")):
        with path.open() as handle:
            assert next(csv.reader(handle)) == columns, path.name
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro, re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns


def test_the_census_format_is_the_one_dbt_names_and_refuses_a_line_of_another_layout():
    census = resources("snowflake_file_format")["census_csv"]
    assert resolve(census["name"]) == "TARIFF_CENSUS_CSV" and census["skip_header"] == 1
    assert census["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_transformer_gets_only_select_on_the_census_table_and_loader_only_adds_to_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census"], granted["loader_census"]
    assert transformer["account_role_name"] == "${snowflake_account_role.transformer.name}"
    assert transformer["privileges"] == ["SELECT"]
    assert loader["account_role_name"] == "${snowflake_account_role.loader.name}"
    assert set(loader["privileges"]) == {"INSERT", "SELECT"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE" and resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_MONTHLY"'
    # No role may delete from, update or truncate the table: it only grows. The only TRUNCATEs in infra/ are LOADER's
    # on the Comtrade totals, the WTO notices' lines and the quota's months, which a refresh replaces whole
    # (test_loader_only_replaces_the_comtrade_totals..., test_loader_only_replaces_the_wto_notice_lines...,
    # test_loader_only_replaces_the_quota_months...).
    for name, body in granted.items():
        replaced = {"loader_comtrade_totals", "loader_wto_notice_lines", "loader_bound_lines",
                    "loader_census_quota_monthly",
                    "loader_census_quota_year",
                    "loader_covered_share_codes", "loader_usmca_claims_hts10_spark", "loader_eurostat_cn8",
                    "loader_census_exports"}
        refused = {"DELETE", "UPDATE", "OWNERSHIP"} | ({"TRUNCATE"} if name not in replaced else set())
        assert not set(body.get("privileges", [])) & refused, name


def test_the_census_hts10_table_has_the_columns_of_the_file_in_their_order():
    """RAW.CENSUS_HTS10 takes data/census/imports_hts10_ch44_87_94.csv by position, as the macro names its columns."""
    import csv
    table = resources("snowflake_table")["census_hts10"]
    assert resolve(table["name"]) == "CENSUS_HTS10"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "census" / "imports_hts10_ch44_87_94.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_hts10_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro, re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])


def test_the_census_hts10_format_is_its_own_and_the_one_dbt_names():
    found = resources("snowflake_file_format")["census_hts10_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_HTS10_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_hts10_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_the_monthly_hts10_table_has_the_columns_of_the_monthly_files_in_their_order():
    """RAW.CENSUS_MONTHLY_HTS10 takes data/census/usmca_monthly_hts10/*.csv by position, as the macro names them."""
    import csv
    table = resources("snowflake_table")["census_monthly_hts10"]
    assert resolve(table["name"]) == "CENSUS_MONTHLY_HTS10"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    files = sorted((ROOT / "data" / "census" / "usmca_monthly_hts10").glob("*.csv"))
    assert len(files) == 19
    for path in files:
        with path.open() as handle:
            assert next(csv.reader(handle)) == columns, path.name
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_hts10_monthly_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])
    found = resources("snowflake_file_format")["census_monthly_hts10_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_MONTHLY_HTS10_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_monthly_hts10_csv')" in macro


def test_the_monthly_hts10_table_takes_the_chapters_of_the_lists():
    """local.census_line_chapters, census.CLAIM_CHAPTERS and the dbt var usmca_line_chapters are the same 13 chapters,
    and the table's comment names them through the local."""
    import yaml
    from tariffatlas.sources import census
    assert LOCALS["census_line_chapters"] == list(census.CLAIM_CHAPTERS)
    project = yaml.safe_load((WAREHOUSE / "dbt_project.yml").read_text())
    assert project["vars"]["usmca_line_chapters"] == list(census.CLAIM_CHAPTERS)
    comment = resources("snowflake_table")["census_monthly_hts10"]["comment"]
    assert '${join(", ", local.census_line_chapters)}' in comment


def test_loader_only_adds_to_the_monthly_hts10_table_and_transformer_only_reads_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_monthly_hts10"], granted["loader_census_monthly_hts10"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER" and set(loader["privileges"]) == {"INSERT", "SELECT"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_MONTHLY_HTS10"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_hts10_mon"] == ["${snowflake_account_role.loader.name}",
                                         "${local.census_monthly_hts10_format}"]


def test_the_table_of_every_chapter_has_the_columns_of_its_files_and_the_chapters_of_the_local():
    """RAW.CENSUS_MONTHLY_HTS10_ALL takes data/census/usmca_monthly_hts10_all/*.csv by position (the same columns as
    the 13-chapter files), with a format of its own the dbt macro names; its comment names the chapters of
    local.census_all_chapters, range(1, 98), the 97 chapters of census.ALL_CHAPTERS."""
    import csv
    from tariffatlas.sources import census
    assert LOCALS["census_all_chapters"] == '${[for n in range(1, 98) : format("%02d", n)]}'
    assert tuple("%02d" % n for n in range(1, 98)) == census.ALL_CHAPTERS
    table = resources("snowflake_table")["census_monthly_hts10_all"]
    assert resolve(table["name"]) == "CENSUS_MONTHLY_HTS10_ALL"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    files = sorted((ROOT / "data" / "census" / "usmca_monthly_hts10_all").glob("*.csv"))
    assert len(files) == 12
    for path in files:
        with path.open() as handle:
            assert next(csv.reader(handle)) == columns == census.HTS10_MONTHLY_FIELDNAMES, path.name
    assert all(c["nullable"] is False for c in table["column"])
    assert "local.census_all_chapters[0]" in table["comment"] and "length(local.census_all_chapters)" in table["comment"]
    found = resources("snowflake_file_format")["census_monthly_hts10_all_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_MONTHLY_HTS10_ALL_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_monthly_hts10_all_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_loader_only_adds_to_the_table_of_every_chapter_and_transformer_only_reads_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_monthly_hts10_all"], granted["loader_census_monthly_hts10_all"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER" and set(loader["privileges"]) == {"INSERT", "SELECT"}
    for grant in (transformer, loader):
        assert resolve(grant["on_schema_object"][0]["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_MONTHLY_HTS10_ALL"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_hts10_all"] == ["${snowflake_account_role.loader.name}", "${local.census_hts10_all_format}"]
    assert not any(k.startswith("transformer") and "hts10_all" in k for k in usage)


def test_loader_only_adds_to_the_census_hts10_table_and_transformer_only_reads_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_hts10"], granted["loader_census_hts10"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER" and set(loader["privileges"]) == {"INSERT", "SELECT"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE" and resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_HTS10"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_hts10"] == ["${snowflake_account_role.loader.name}", "${local.census_hts10_format}"]
    assert not any("hts10" in key for key in usage if key.startswith("transformer"))


def test_the_census_charges_table_has_the_columns_of_the_file_in_their_order():
    """RAW.CENSUS_CHARGES takes data/census/charges_hts10.csv by position, as the macro names its columns, in its own
    file format."""
    import csv
    table = resources("snowflake_table")["census_charges"]
    assert resolve(table["name"]) == "CENSUS_CHARGES"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "census" / "charges_hts10.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_charges_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])
    found = resources("snowflake_file_format")["census_charges_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_CHARGES_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_charges_csv')" in macro


def test_loader_only_adds_to_the_census_charges_table_and_transformer_only_reads_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_charges"], granted["loader_census_charges"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER" and set(loader["privileges"]) == {"INSERT", "SELECT"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_CHARGES"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_charges"] == ["${snowflake_account_role.loader.name}", "${local.census_charges_format}"]
    assert not any("charges" in key for key in usage if key.startswith("transformer"))


def test_the_comtrade_totals_table_has_the_columns_of_the_file_in_their_order():
    """RAW.COMTRADE_TOTALS takes data/comtrade/totals.csv by position, as the macro names its columns."""
    import csv
    table = resources("snowflake_table")["comtrade_totals"]
    assert resolve(table["name"]) == "COMTRADE_TOTALS"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "comtrade" / "totals.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_comtrade_totals_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])
    assert [c["type"] for c in table["column"]][3:] == ["NUMBER(18,0)", "NUMBER(18,0)"]


def test_the_comtrade_totals_format_is_its_own_and_the_one_dbt_names():
    found = resources("snowflake_file_format")["comtrade_totals_csv"]
    assert resolve(found["name"]) == "TARIFF_COMTRADE_TOTALS_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('comtrade_totals_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_loader_only_replaces_the_comtrade_totals_and_transformer_only_reads_them():
    """TRUNCATE is granted on this table, which a refresh replaces whole, on the WTO notices' lines, the quota's
    months and the Spark code shares, which are replaced the same way; on no other."""
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_comtrade_totals"], granted["loader_comtrade_totals"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."COMTRADE_TOTALS"'
    assert [name for name, body in granted.items() if "TRUNCATE" in body.get("privileges", [])] == [
        "loader_comtrade_totals", "loader_census_quota_monthly", "loader_census_quota_year", "loader_covered_share_codes",
        "loader_usmca_claims_hts10_spark", "loader_wto_notice_lines", "loader_bound_lines", "loader_eurostat_cn8",
        "loader_census_exports"]
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_totals"] == ["${snowflake_account_role.loader.name}", "${local.comtrade_totals_format}"]
    assert not any("totals" in key for key in usage if key.startswith("transformer"))


def test_the_quota_months_table_has_the_columns_of_the_file_in_their_order():
    """RAW.CENSUS_QUOTA_MONTHLY takes data/census/quota_monthly_hts10.csv by position, as the macro names its columns,
    in its own file format; no column may be null, and the 10-digit number is text so that a leading zero stays."""
    import csv
    table = resources("snowflake_table")["census_quota_monthly"]
    assert resolve(table["name"]) == "CENSUS_QUOTA_MONTHLY"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "census" / "quota_monthly_hts10.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_quota_monthly_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])
    types = {c["name"]: c["type"] for c in table["column"]}
    assert types["HTS10"] == "VARCHAR(10)" and types["QUANTITY1"] == types["VALUE_USD"] == "NUMBER(18,0)"
    found = resources("snowflake_file_format")["census_quota_monthly_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_QUOTA_MONTHLY_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_quota_monthly_csv')" in macro


def test_loader_only_replaces_the_quota_months_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_quota_monthly"], granted["loader_census_quota_monthly"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_QUOTA_MONTHLY"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_quota"] == ["${snowflake_account_role.loader.name}", "${local.census_quota_monthly_format}"]
    assert not any("quota" in key for key in usage if key.startswith("transformer"))


def test_the_covered_share_codes_table_has_the_columns_of_the_file_in_their_order():
    """RAW.COVERED_SHARE_CODES takes data/comtrade/covered_share_codes.csv (the Spark step covered_shares_hts10) by
    position, as the macro names its columns; only the line share may be null, and it is empty in the file exactly on
    the even split's rows."""
    import csv
    table = resources("snowflake_table")["covered_share_codes"]
    assert resolve(table["name"]) == "COVERED_SHARE_CODES"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "comtrade" / "covered_share_codes.csv").open() as handle:
        rows = csv.reader(handle)
        assert next(rows) == columns
        for row in rows:
            assert (row[columns.index("line_listed_share")] == "") == (row[columns.index("basis")] == "even split")
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_covered_share_codes_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert [c["name"] for c in table["column"] if c["nullable"]] == ["LINE_LISTED_SHARE"]
    fmt = resources("snowflake_file_format")["covered_share_codes_csv"]
    assert fmt["empty_field_as_null"] is True and fmt["error_on_column_count_mismatch"] is True


def test_loader_only_replaces_the_covered_share_codes_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_covered_share_codes"], granted["loader_covered_share_codes"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."COVERED_SHARE_CODES"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_covered"] == ["${snowflake_account_role.loader.name}", "${local.covered_share_codes_format}"]
    assert not any("covered" in key for key in usage if key.startswith("transformer"))


def test_the_spark_claims_table_has_the_columns_of_the_file_in_their_order():
    """RAW.USMCA_CLAIMS_HTS10_SPARK takes data/census/usmca_claims_hts10_all.csv (the Spark job usmca_claims_hts10) by
    position, as the macro names its columns and as the job writes them; no column may be null."""
    import csv
    from tariffatlas.spark import usmca_claims_hts10
    table = resources("snowflake_table")["usmca_claims_hts10_spark"]
    assert resolve(table["name"]) == "USMCA_CLAIMS_HTS10_SPARK"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "census" / usmca_claims_hts10.OUTPUT).open() as handle:
        assert next(csv.reader(handle)) == columns == list(usmca_claims_hts10.FIELDS)
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_usmca_claims_hts10_spark_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert not any(c["nullable"] for c in table["column"])
    fmt = resources("snowflake_file_format")["usmca_claims_hts10_spark_csv"]
    assert fmt["error_on_column_count_mismatch"] is True and fmt["skip_header"] == 1


def test_loader_only_replaces_the_spark_claims_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_usmca_claims_hts10_spark"], granted["loader_usmca_claims_hts10_spark"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."USMCA_CLAIMS_HTS10_SPARK"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_claims"] == ["${snowflake_account_role.loader.name}", "${local.usmca_claims_spark_format}"]
    assert not any("claims" in key for key in usage if key.startswith("transformer"))


def test_the_eurostat_cn8_table_has_the_columns_of_the_file_in_their_order():
    """RAW.EUROSTAT_CN8 takes data/eurostat/imports_from_us_cn8.csv (Eurostat's Comext) by position, as the macro names
    its columns; no field may be null, and none is empty in the file; the code columns are text so that a leading
    zero stays."""
    import csv
    table = resources("snowflake_table")["eurostat_cn8"]
    assert resolve(table["name"]) == "EUROSTAT_CN8"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "eurostat" / "imports_from_us_cn8.csv").open() as handle:
        rows = csv.reader(handle)
        assert next(rows) == columns
        assert all(all(field != "" for field in row) for row in rows)
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_eurostat_cn8_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert not any(c["nullable"] for c in table["column"])
    assert {c["name"]: c["type"] for c in table["column"]}["CN8"] == "VARCHAR(8)"
    fmt = resources("snowflake_file_format")["eurostat_cn8_csv"]
    assert fmt["error_on_column_count_mismatch"] is True and resolve(fmt["name"]) == "TARIFF_EUROSTAT_CN8_CSV"
    assert "snowflake_file_format('eurostat_cn8_csv')" in macro


def test_loader_only_replaces_the_eurostat_lines_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_eurostat_cn8"], granted["loader_eurostat_cn8"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."EUROSTAT_CN8"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_eurostat"] == ["${snowflake_account_role.loader.name}", "${local.eurostat_cn8_format}"]
    assert not any("eurostat" in key for key in usage if key.startswith("transformer"))


def test_the_census_export_tables_have_the_columns_of_their_files_in_their_order():
    """RAW.CENSUS_EXPORTS_SB8 and RAW.CENSUS_EXPORTS_HS6 take data/census/exports_sb8.csv and exports_hs6.csv by
    position, as the macro names their columns; no field may be null, and none is empty in the files; the codes are
    text so that a leading zero stays."""
    import csv
    tables = resources("snowflake_table")
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_exports_columns\(\) %}\s*{{ return\(\{(.*?)\}\) }}", macro,
                       re.S).group(1)
    for key, name, path in (("census_exports_sb8", "CENSUS_EXPORTS_SB8", "exports_sb8.csv"),
                            ("census_exports_hs6", "CENSUS_EXPORTS_HS6", "exports_hs6.csv")):
        table = tables[key]
        assert resolve(table["name"]) == name and table["schema"] == '${snowflake_schema.layer["RAW"].name}'
        columns = [c["name"].lower() for c in table["column"]]
        with (ROOT / "data" / "census" / path).open() as handle:
            rows = csv.reader(handle)
            assert next(rows) == columns
            assert all(all(field != "" for field in row) for row in rows)
        named = re.search(r"'%s': \[(.*?)\]" % key, listed).group(1)
        assert re.findall(r"'(\w+)'", named) == columns
        assert not any(c["nullable"] for c in table["column"])
        assert {c["name"]: c["type"] for c in table["column"]}["HS6"] == "VARCHAR(6)"
    fmt = resources("snowflake_file_format")["census_exports_csv"]
    assert fmt["error_on_column_count_mismatch"] is True and resolve(fmt["name"]) == "TARIFF_CENSUS_EXPORTS_CSV"
    assert "snowflake_file_format('census_exports_csv')" in macro


def test_loader_only_replaces_the_census_export_tables_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_exports"], granted["loader_census_exports"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        assert {k: resolve(v) for k, v in grant["for_each"].items()} == {"sb8": "CENSUS_EXPORTS_SB8",
                                                                          "hs6": "CENSUS_EXPORTS_HS6"}
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."${each.value}"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_exports"] == ["${snowflake_account_role.loader.name}", "${local.census_exports_format}"]
    assert not any("exports" in key for key in usage if key.startswith("transformer"))


def test_the_quota_year_table_has_the_columns_of_the_file_in_their_order():
    """RAW.CENSUS_QUOTA_YEAR takes data/census/quota_monthly_hts10_2026.csv by position, as the macro names its columns,
    in its own file format; no column may be null, and the 10-digit number is text so that a leading zero stays."""
    import csv
    table = resources("snowflake_table")["census_quota_year"]
    assert resolve(table["name"]) == "CENSUS_QUOTA_YEAR"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "census" / "quota_monthly_hts10_2026.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_census_quota_year_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert all(c["nullable"] is False for c in table["column"])
    types = {c["name"]: c["type"] for c in table["column"]}
    assert types["HTS10"] == "VARCHAR(10)" and types["QUANTITY1"] == types["VALUE_USD"] == "NUMBER(18,0)"
    found = resources("snowflake_file_format")["census_quota_year_csv"]
    assert resolve(found["name"]) == "TARIFF_CENSUS_QUOTA_YEAR_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True
    assert "snowflake_file_format('census_quota_year_csv')" in macro


def test_loader_only_replaces_the_quota_year_and_transformer_only_reads_it():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_census_quota_year"], granted["loader_census_quota_year"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."CENSUS_QUOTA_YEAR"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_quota_yr"] == ["${snowflake_account_role.loader.name}", "${local.census_quota_year_format}"]


def test_the_wto_notice_lines_table_has_the_columns_of_the_file_in_their_order():
    """RAW.WTO_NOTICE_LINES takes data/wto/notice_lines.csv by position, as the macro names its columns; only the
    extra rate may be null (G/L/1574 lists its products at no stated rate)."""
    import csv
    table = resources("snowflake_table")["wto_notice_lines"]
    assert resolve(table["name"]) == "WTO_NOTICE_LINES"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "wto" / "notice_lines.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_wto_notice_lines_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert [c["nullable"] for c in table["column"]] == [False] * 6 + [True]
    assert table["column"][5]["type"] == "VARCHAR(6)" and table["column"][6]["type"] == "NUMBER(6,2)"


def test_the_bound_lines_table_has_the_columns_of_the_file_in_their_order():
    """RAW.BOUND_LINES takes data/wto/bound_lines.csv by position, as the macro names its columns; the rate may be
    null (a line bound per unit, or unbound), and so may a description or the printed duty."""
    import csv
    table = resources("snowflake_table")["bound_lines"]
    assert resolve(table["name"]) == "BOUND_LINES"
    assert table["schema"] == '${snowflake_schema.layer["RAW"].name}'
    columns = [c["name"].lower() for c in table["column"]]
    with (ROOT / "data" / "wto" / "bound_lines.csv").open() as handle:
        assert next(csv.reader(handle)) == columns
    macro = (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()
    listed = re.search(r"macro snowflake_bound_lines_columns\(\) %}\s*{{ return\(\[(.*?)\]\) }}", macro,
                       re.S).group(1)
    assert re.findall(r"'(\w+)'", listed) == columns
    assert [c["nullable"] for c in table["column"]] == [False] * 4 + [True, True, False, True]
    assert table["column"][3]["type"] == "VARCHAR(6)" and table["column"][7]["type"] == "NUMBER(8,3)"
    # Every stored line fits its column: the longest Schedule code, part, line, printed duty and kind, and every
    # rate within NUMBER(8,3) (at most 99,999.999, three decimals).
    with (ROOT / "data" / "wto" / "bound_lines.csv").open(newline="", encoding="utf-8") as handle:
        lines = list(csv.DictReader(handle))
    widths = {c["name"].lower(): int(c["type"][8:-1]) for c in table["column"] if c["type"].startswith("VARCHAR(")}
    for name, width in widths.items():
        assert max(len(r[name]) for r in lines) <= width, name
    rates = [r["bound_rate"] for r in lines if r["bound_rate"]]
    assert all(float(rate) < 100000 and len(rate.partition(".")[2]) <= 3 for rate in rates)


def test_loader_only_replaces_the_bound_lines_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_bound_lines"], granted["loader_bound_lines"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        assert resolve(grant["on_schema_object"][0]["object_name"]) == '"TARIFF_HISTORY"."RAW"."BOUND_LINES"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_bound"] == ["${snowflake_account_role.loader.name}", "${local.bound_lines_format}"]
    assert not any("bound" in key for key in usage if key.startswith("transformer"))
    found = resources("snowflake_file_format")["bound_lines_csv"]
    assert resolve(found["name"]) == "TARIFF_BOUND_LINES_CSV" and found["empty_field_as_null"] is True
    assert "snowflake_file_format('bound_lines_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_the_wto_notice_lines_format_is_its_own_reads_a_blank_rate_as_null_and_is_the_one_dbt_names():
    found = resources("snowflake_file_format")["wto_notice_lines_csv"]
    assert resolve(found["name"]) == "TARIFF_WTO_NOTICE_LINES_CSV" and found["skip_header"] == 1
    assert found["error_on_column_count_mismatch"] is True and found["empty_field_as_null"] is True
    assert "snowflake_file_format('wto_notice_lines_csv')" in (WAREHOUSE / "macros" / "snowflake_stage.sql").read_text()


def test_loader_only_replaces_the_wto_notice_lines_and_transformer_only_reads_them():
    granted = resources("snowflake_grant_privileges_to_account_role")
    transformer, loader = granted["transformer_wto_notice_lines"], granted["loader_wto_notice_lines"]
    assert role_of(transformer["account_role_name"]) == "TRANSFORMER" and transformer["privileges"] == ["SELECT"]
    assert role_of(loader["account_role_name"]) == "LOADER"
    assert set(loader["privileges"]) == {"INSERT", "SELECT", "TRUNCATE"}
    for grant in (transformer, loader):
        target = grant["on_schema_object"][0]
        assert target["object_type"] == "TABLE"
        assert resolve(target["object_name"]) == '"TARIFF_HISTORY"."RAW"."WTO_NOTICE_LINES"'
    usage = granted["file_format_usage"]["for_each"]
    assert usage["loader_wto"] == ["${snowflake_account_role.loader.name}", "${local.wto_notice_lines_format}"]
    assert not any("wto" in key for key in usage if key.startswith("transformer"))
