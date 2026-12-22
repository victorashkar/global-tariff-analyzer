"""The Databricks asset bundle, read as YAML: one job of eleven tasks on one job cluster (five in order, the sixth
and seventh beside them after the first, the eighth to eleventh on their own), each running an
entry point that exists and calls a job of tariffatlas/spark/ with the base path. It is never deployed here; the
last test runs one entry point as a plain script in local mode instead."""
import ast
import filecmp
import os
import re
import shutil
import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest
import yaml  # spark/requirements.txt

from tariffatlas.paths import DATA, ROOT
from tariffatlas.spark import JOBS

BUNDLE = ROOT / "databricks.yml"


def bundle():
    """databricks.yml with the resource files it includes merged in, and the folder each came from."""
    main = yaml.safe_load(BUNDLE.read_text(encoding="utf-8"))
    jobs = {}
    for pattern in main["include"]:
        for path in sorted(ROOT.glob(pattern)):
            for name, job in yaml.safe_load(path.read_text(encoding="utf-8"))["resources"]["jobs"].items():
                jobs[name] = (job, path.parent)
    return main, jobs


def test_one_job_of_eleven_tasks_on_one_job_cluster():
    main, jobs = bundle()
    assert main["bundle"]["name"] == "tariffatlas" and list(jobs) == ["trade_by_code"]
    job, _ = jobs["trade_by_code"]
    tasks = job["tasks"]
    assert [t["task_key"] for t in tasks] == list(JOBS) == ["covered_shares", "freight_by_code", "ordinary_rates",
                                                            "unit_values", "unit_values_hts8", "list_sets",
                                                            "covered_shares_hts10", "eu_listed_lines",
                                                            "bound_rates", "usmca_claims_hts10", "bound_unit_aves"]
    assert "depends_on" not in tasks[0]
    for before, task in zip(tasks[:5], tasks[1:5]):
        assert task["depends_on"] == [{"task_key": before["task_key"]}]
    assert tasks[5]["depends_on"] == [{"task_key": "covered_shares"}]
    assert tasks[6]["depends_on"] == [{"task_key": "covered_shares"}]
    assert all("depends_on" not in task for task in tasks[7:])
    clusters = [c["job_cluster_key"] for c in job["job_clusters"]]
    assert clusters == ["spark"] and {t["job_cluster_key"] for t in tasks} == {"spark"}
    assert job["job_clusters"][0]["new_cluster"]["data_security_mode"] == "SINGLE_USER"


def test_each_entry_point_exists_and_runs_its_job_with_the_base_path():
    main, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    for task in job["tasks"]:
        python = task["spark_python_task"]
        path = (folder / python["python_file"]).resolve()
        assert path.is_file() and path.parent == ROOT / "spark" / "jobs", path
        extra = ["--chapters", "{{job.parameters.line_chapters}}"] if task["task_key"] == "covered_shares_hts10" else []
        assert python["parameters"] == ["--base", "${var.base_path}", "--partners", "{{job.parameters.partners}}"] + extra
        calls = [n for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Call)
                 and getattr(n.func, "id", None) == "run_task"]
        assert [c.args[0].value for c in calls] == [task["task_key"]], path
        assert callable(import_module("tariffatlas.spark." + task["task_key"]).run)
    assert (ROOT / "spark" / "jobs" / "task.py").is_file()


def test_the_job_takes_the_partner_list_as_a_parameter_and_the_jobs_read_only_those_files(tmp_path):
    """The job parameter `partners` (empty: every file) reaches each task as --partners; the jobs then read only
    the named partner files. Here two files, CAN and MEX, of which --partners can keeps Canada alone."""
    from tariffatlas.spark import arguments, partner_files
    _, jobs = bundle()
    job, _ = jobs["trade_by_code"]
    main, _ = bundle()
    # The default is the bundle variable `partners`, itself empty: every file unless a deploy passes a list.
    assert job["parameters"] == [{"name": "partners", "default": "${var.partners}"},
                                 {"name": "line_chapters", "default": "${var.line_chapters}"}]
    assert main["variables"]["partners"]["default"] == ""
    # Databricks puts the parameter's value in place of {{job.parameters.partners}}: empty, or a list.
    assert arguments(["--base", str(tmp_path), "--partners", ""]) == (tmp_path, None)
    assert arguments(["--base", str(tmp_path), "--partners", "gbr, FRA"]) == (tmp_path, ["FRA", "GBR"])
    for iso3 in ("CAN", "MEX"):
        (tmp_path / ("%s.csv" % iso3)).write_text("partner\n")
    (tmp_path / "VIR.failed.txt").write_text("no code\n")
    assert [p.name for p in partner_files(tmp_path)] == ["CAN.csv", "MEX.csv"]
    assert [p.name for p in partner_files(tmp_path, arguments(["--partners", "can"])[1])] == ["CAN.csv"]


def test_the_second_task_gives_each_code_its_ratio_before_the_ordinary_rates_read_it():
    """freight_by_code writes comtrade/freight_by_code.csv, which ordinary_rates and unit_values read: it waits for
    covered_shares, and ordinary_rates waits for it."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][1]
    assert task["task_key"] == "freight_by_code" and task["depends_on"] == [{"task_key": "covered_shares"}]
    assert job["tasks"][2]["depends_on"] == [{"task_key": "freight_by_code"}]
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "freight_by_code.py"
    for reader in ("ordinary_rates", "unit_values"):
        assert "freight_by_code.csv" in import_module("tariffatlas.spark." + reader).__doc__


def test_the_fifth_task_waits_for_unit_values_and_takes_the_same_parameters():
    """unit_values_hts8 rewrites ordinary_rates.csv after unit_values has, so it must wait for that task alone."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][4]
    assert task["task_key"] == "unit_values_hts8" and task["depends_on"] == [{"task_key": "unit_values"}]
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "unit_values_hts8.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]


def test_the_sixth_task_waits_for_covered_shares_alone_and_takes_the_same_parameters():
    """list_sets reads what the dbt build wrote to <base>/list_sets/ and the trade by code, nothing the other tasks
    write: it waits for the first task only, so on the cluster it runs beside freight_by_code and the three after it."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][5]
    assert task["task_key"] == "list_sets" and task["depends_on"] == [{"task_key": "covered_shares"}]
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / "list_sets.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]
    written = {t["task_key"] for t in job["tasks"][:5]}
    reads = import_module("tariffatlas.spark.list_sets").__doc__
    assert "list_sets/" in reads and not any(name + ".csv" in reads for name in written)


def test_the_seventh_task_rewrites_what_the_first_wrote_and_nothing_else_reads_it():
    """covered_shares_hts10 rewrites the Canadian and Mexican rows of comtrade/covered_shares.csv after covered_shares
    has written the file, and reads Census's 10-digit months under the base path: it waits for the first task alone,
    and no task waits for it, since no other job reads covered_shares.csv."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][6]
    assert task["task_key"] == "covered_shares_hts10" and task["depends_on"] == [{"task_key": "covered_shares"}]
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "covered_shares_hts10.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}", "--chapters",
                                                       "{{job.parameters.line_chapters}}"]
    doc = import_module("tariffatlas.spark.covered_shares_hts10").__doc__
    assert "covered_shares.csv" in doc and "usmca_monthly_hts10_all" in doc
    assert not any(d["task_key"] == "covered_shares_hts10" for t in job["tasks"] for d in t.get("depends_on", []))
    for other in JOBS[1:6] + JOBS[7:]:
        assert "covered_shares.csv" not in import_module("tariffatlas.spark." + other).__doc__, other


def test_the_eighth_task_reads_only_the_cn_lines_and_the_notices_so_it_waits_for_none():
    """eu_listed_lines reads Eurostat's CN lines and the WTO notices' lines under the base path and writes two files of
    eurostat/ that no other task reads: it waits for no task and no task waits for it."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][7]
    assert task["task_key"] == "eu_listed_lines" and "depends_on" not in task
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "eu_listed_lines.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]
    doc = import_module("tariffatlas.spark.eu_listed_lines").__doc__
    assert "eurostat/imports_from_us_cn8.csv" in doc and "wto/notice_lines.csv" in doc
    assert not any(d["task_key"] == "eu_listed_lines" for t in job["tasks"] for d in t.get("depends_on", []))
    for other in JOBS[:7] + JOBS[8:]:
        assert "listed_codes.csv" not in import_module("tariffatlas.spark." + other).__doc__, other


def test_the_ninth_task_reads_only_the_bound_lines_and_the_exports_so_it_waits_for_none():
    """bound_rates reads the WTO Schedules' lines, the places they bind and US exports to them under the base path and
    writes wto/bound_groups.csv, which no other task reads: it waits for no task and no task waits for it."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][8]
    assert task["task_key"] == "bound_rates" and "depends_on" not in task
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / "bound_rates.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]
    doc = import_module("tariffatlas.spark.bound_rates").__doc__
    assert "wto/bound_lines.csv" in doc and "wto/bound_groups.csv" in doc
    assert not any(d["task_key"] == "bound_rates" for t in job["tasks"] for d in t.get("depends_on", []))
    for other in JOBS:
        if other != "bound_rates":
            assert "bound_groups.csv" not in import_module("tariffatlas.spark." + other).__doc__, other


def test_the_tenth_task_reads_only_the_census_lines_so_it_waits_for_none():
    """usmca_claims_hts10 reads Census's monthly files by 10-digit number in every chapter under the base path and
    writes census/usmca_claims_hts10_all.csv, which no other task reads (a dbt test reads it): it waits for no task and
    no task waits for it, and it takes no chapters (it reads every chapter the files hold)."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][9]
    assert task["task_key"] == "usmca_claims_hts10" and "depends_on" not in task
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "usmca_claims_hts10.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]
    doc = import_module("tariffatlas.spark.usmca_claims_hts10").__doc__
    assert "census/usmca_monthly_hts10_all/" in doc and "census/usmca_claims_hts10_all.csv" in doc
    assert not any(d["task_key"] == "usmca_claims_hts10" for t in job["tasks"] for d in t.get("depends_on", []))
    for other in JOBS:
        if other != "usmca_claims_hts10":
            assert "usmca_claims_hts10_all.csv" not in import_module("tariffatlas.spark." + other).__doc__, other


def test_the_eleventh_task_reads_the_bound_lines_weights_and_rate_so_it_waits_for_none():
    """bound_unit_aves reads the bound lines, wto/us_exports_bound_weights.csv and wto/bound_exchange_rates.csv under
    the base path, which no task writes, and writes wto/bound_unit_aves.csv, which no other task reads (a dbt test
    reads it): it waits for no task and no task waits for it."""
    _, jobs = bundle()
    job, folder = jobs["trade_by_code"]
    task = job["tasks"][10]
    assert task["task_key"] == "bound_unit_aves" and "depends_on" not in task
    assert (folder / task["spark_python_task"]["python_file"]).resolve() == ROOT / "spark" / "jobs" / \
        "bound_unit_aves.py"
    assert task["spark_python_task"]["parameters"] == ["--base", "${var.base_path}", "--partners",
                                                       "{{job.parameters.partners}}"]
    doc = import_module("tariffatlas.spark.bound_unit_aves").__doc__
    assert "wto/us_exports_bound_weights.csv" in doc and "wto/bound_unit_aves.csv" in doc
    assert not any(d["task_key"] == "bound_unit_aves" for t in job["tasks"] for d in t.get("depends_on", []))
    for other in JOBS:
        if other != "bound_unit_aves":
            text = import_module("tariffatlas.spark." + other).__doc__
            assert "bound_unit_aves.csv" not in text and "us_exports_bound_weights.csv" not in text, other


def test_every_variable_used_is_declared():
    main, jobs = bundle()
    text = BUNDLE.read_text(encoding="utf-8") + "".join(
        p.read_text(encoding="utf-8") for pattern in main["include"] for p in ROOT.glob(pattern))
    used = set(re.findall(r"\$\{var\.([a-z_]+)\}", text))
    assert used and used <= set(main["variables"])
    assert main["variables"]["base_path"]["default"].startswith("/Volumes/")
    assert {name for name, t in main["targets"].items() if t.get("default")} == {"dev"}


def test_the_base_path_defaults_to_data_and_can_be_moved(monkeypatch, tmp_path):
    from tariffatlas.spark import BASE_VARIABLE, base_path
    monkeypatch.delenv(BASE_VARIABLE, raising=False)
    assert base_path([]) == DATA
    monkeypatch.setenv(BASE_VARIABLE, str(tmp_path))
    assert base_path([]) == tmp_path
    assert base_path(["--base", "/Volumes/main/tariffatlas/data"]) == Path("/Volumes/main/tariffatlas/data")


def test_an_entry_point_runs_as_a_plain_script_in_local_mode(tmp_path):
    """spark/jobs/unit_values.py, started from another folder with --base on a copy of data/comtrade, writes the
    committed unit_values.csv again, byte for byte."""
    from test_ordinary_rates import java_runs
    pytest.importorskip("pyspark")
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    shutil.copytree(DATA / "comtrade", tmp_path / "comtrade")
    (tmp_path / "comtrade" / "unit_values.csv").unlink()
    env = dict(os.environ, PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1")
    done = subprocess.run([sys.executable, str(ROOT / "spark" / "jobs" / "unit_values.py"), "--base", str(tmp_path)],
                          cwd=tmp_path, env=env, capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "27370 with an AVE" in done.stdout
    assert filecmp.cmp(tmp_path / "comtrade" / "unit_values.csv", DATA / "comtrade" / "unit_values.csv", shallow=False)


def test_the_covered_shares_entry_points_run_as_plain_scripts_in_local_mode(tmp_path):
    """spark/jobs/covered_shares.py and then spark/jobs/covered_shares_hts10.py, started from another folder with
    --base on a copy of Canada's and Mexico's trade and Census's 10-digit months and --partners CAN,MEX, write the
    committed covered_share_codes.csv again byte for byte, and the two partners' rows of covered_shares.csv as
    committed (each partner's 16 groups, every one now on '10-digit lines', since Census gives lines in every
    chapter)."""
    import csv
    from test_ordinary_rates import java_runs
    pytest.importorskip("pyspark")
    if not java_runs():
        if os.environ.get("CI"):
            pytest.fail("Spark needs Java 17 or 21 and CI must have it")
        pytest.skip("Spark needs Java 17 or 21: set JAVA_HOME")
    (tmp_path / "comtrade" / "partners").mkdir(parents=True)
    for iso3 in ("CAN", "MEX"):
        shutil.copy(DATA / "comtrade" / "partners" / ("%s.csv" % iso3), tmp_path / "comtrade" / "partners")
    shutil.copytree(DATA / "census" / "usmca_monthly_hts10_all", tmp_path / "census" / "usmca_monthly_hts10_all")
    env = dict(os.environ, PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1")
    for job in ("covered_shares", "covered_shares_hts10"):
        done = subprocess.run([sys.executable, str(ROOT / "spark" / "jobs" / ("%s.py" % job)), "--base", str(tmp_path),
                               "--partners", "CAN,MEX"], cwd=tmp_path, env=env, capture_output=True, text=True,
                              timeout=600)
        assert done.returncode == 0, done.stderr[-2000:]
    assert "7893 measured by 10-digit line in 97 chapters (2025-11 to 2026-10)" in done.stdout
    assert filecmp.cmp(tmp_path / "comtrade" / "covered_share_codes.csv", DATA / "comtrade" / "covered_share_codes.csv",
                       shallow=False)

    def rows(path):
        with path.open(newline="", encoding="utf-8") as handle:
            return [r for r in csv.DictReader(handle) if r["partner"] in ("CAN", "MEX")]
    fresh, committed = rows(tmp_path / "comtrade" / "covered_shares.csv"), rows(DATA / "comtrade" / "covered_shares.csv")
    assert len(fresh) == len(committed) == 32
    assert sum(r["basis"] == "10-digit lines" for r in fresh) == 32
    for a, b in zip(fresh, committed):
        assert [a[f] for f in ("partner", "product_group", "basis")] == [b[f] for f in ("partner", "product_group",
                                                                                     "basis")]
        for field in ("imports_usd", "listed_usd", "lines_usd", "covered_share"):
            assert float(a[field]) == pytest.approx(float(b[field]), abs=0.011), (a["partner"], a["product_group"])


def smaller_partners():
    """The 194 partners of data/comtrade/partner_codes.csv outside the 40 largest by 2025 US imports (the IMF's
    figures; a partner without one counts as smaller), as the Airflow run of every partner fetched them."""
    import csv
    with (DATA / "imf" / "us_imports.csv").open(newline="", encoding="utf-8") as handle:
        figures = [r for r in csv.DictReader(handle) if r["year"] == "2025" and r["partner"] != "WLD"]
    largest = {r["partner"] for r in sorted(figures, key=lambda r: -int(r["imports_usd"]))[:40]}
    with (DATA / "comtrade" / "partner_codes.csv").open(newline="", encoding="utf-8") as handle:
        return [r["iso3"] for r in csv.DictReader(handle) if r["iso3"] not in largest]


def test_the_job_parameter_takes_the_list_of_the_194_smaller_partners_unchanged(tmp_path):
    """The list of the run of every partner, 194 codes joined by commas (194 x 3 letters + 193 commas = 775
    characters), put where Databricks puts the parameter, reaches every task as the same 194 partners, and the
    jobs then read exactly the files of those of them that are stored."""
    from tariffatlas.spark import arguments, partner_files
    smaller = smaller_partners()
    value = ",".join(smaller)
    assert len(smaller) == 194 and len(value) == 775
    _, jobs = bundle()
    job, _ = jobs["trade_by_code"]
    for task in job["tasks"]:
        argv = [a.replace("{{job.parameters.partners}}", value) for a in task["spark_python_task"]["parameters"]]
        assert argv[argv.index("--partners") + 1] == value
        base, chosen = arguments([a.replace("${var.base_path}", str(tmp_path)) for a in argv])
        assert base == tmp_path and chosen == sorted(smaller)
    stored = partner_files(DATA / "comtrade" / "partners", sorted(smaller))
    assert {p.stem for p in stored} == {p.stem for p in partner_files(DATA / "comtrade" / "partners")} & set(smaller)


# The 66 partners gaps.csv listed before the run of 12 December 2026 (65 refused, VIR without a Comtrade code), the
# list that run's TRADE_PARTNERS and a Databricks run over the same partners take.
REFETCHED = ("ABW,AFG,AZE,BDI,BEN,BLR,BLZ,BMU,BRB,BWA,CUB,CUW,CYP,DJI,EST,ETH,FLK,FRO,GEO,GNQ,GRD,GRL,KEN,KGZ,KNA,"
             "LBR,LCA,LSO,MDA,MDG,MHL,MKD,MMR,MNE,MNG,MOZ,MWI,NCL,PAN,PCN,PNG,PRI,PYF,RWA,SDN,SEN,SGS,SHN,SLE,SMR,"
             "SPM,SUR,SWZ,SYR,TCA,TGO,TKM,TLS,UKR,UZB,VGB,VIR,VUT,WLF,WSM,YEM")


def test_the_job_parameter_takes_the_66_refetched_partners_and_reads_the_65_now_stored(tmp_path):
    """66 codes joined by commas (66 x 3 + 65 = 263 characters) as the bundle variable's value reach every task as
    the same 66; 65 of them now have a stored file, VIR has none (no Comtrade code), so the jobs read 65 files."""
    from tariffatlas.spark import arguments, partner_files
    assert len(REFETCHED) == 263 and len(REFETCHED.split(",")) == 66
    _, jobs = bundle()
    job, _ = jobs["trade_by_code"]
    value = job["parameters"][0]["default"].replace("${var.partners}", REFETCHED)
    for task in job["tasks"]:
        argv = [a.replace("{{job.parameters.partners}}", value).replace("${var.base_path}", str(tmp_path))
                for a in task["spark_python_task"]["parameters"]]
        assert arguments(argv) == (tmp_path, sorted(REFETCHED.split(",")))
    stored = partner_files(DATA / "comtrade" / "partners", REFETCHED.split(","))
    assert len(stored) == 65 and "VIR" not in {p.stem for p in stored}


def test_the_terraform_twin_takes_the_same_list():
    """infra/ sets the parameter's default from var.databricks_partners, whose validation takes the 263-character
    list as it is; terraform test plans it (infra/tests/plan.tftest.hcl, run in CI)."""
    tf = (ROOT / "infra" / "databricks.tf").read_text(encoding="utf-8")
    assert re.search(r'name\s*=\s*"partners"\s*\n\s*default\s*=\s*var\.databricks_partners', tf)
    test = (ROOT / "infra" / "tests" / "plan.tftest.hcl").read_text(encoding="utf-8")
    assert 'databricks_partners = "%s"' % REFETCHED in test
    assert re.fullmatch(r"([A-Z]{3}(,[A-Z]{3})*)?", REFETCHED)


def terraform_chapters():
    """The chapters of the Terraform local census_all_chapters (infra/snowflake.tf), read from its expression
    `[for n in range(A, B) : format("%02d", n)]`: A to B - 1, as Terraform's range gives them."""
    tf = (ROOT / "infra" / "snowflake.tf").read_text(encoding="utf-8")
    found = re.search(r'census_all_chapters\s*=\s*\[for n in range\((\d+), (\d+)\) : format\("%02d", n\)\]', tf)
    assert found, "census_all_chapters is no longer the range expression this test reads"
    return tuple("%02d" % n for n in range(int(found.group(1)), int(found.group(2))))


def test_the_bundle_and_terraform_name_the_same_chapters_for_the_line_step():
    """The bundle's variable line_chapters (the default of the job parameter covered_shares_hts10 reads), the
    Terraform local census_all_chapters (the Databricks twin's parameter and the Snowflake table's comment), the
    chapters the Census refresh reads and the Spark step's default are the same 97: 01 to 97."""
    from tariffatlas.sources import census
    main, _ = bundle()
    from_bundle = census.chapter_list(main["variables"]["line_chapters"]["default"])
    assert from_bundle == terraform_chapters() == census.ALL_CHAPTERS
    assert len(from_bundle) == 97 and (from_bundle[0], from_bundle[-1]) == ("01", "97")
    tf = (ROOT / "infra" / "databricks.tf").read_text(encoding="utf-8")
    assert re.search(r'name\s*=\s*"line_chapters"\s*\n\s*default\s*=\s*join\(",", local\.census_all_chapters\)', tf)
    assert '"--chapters", "{{job.parameters.line_chapters}}"' in tf


def test_the_chapter_parameter_reaches_the_line_step_and_no_other():
    """Databricks puts line_chapters in place of {{job.parameters.line_chapters}}; spark/jobs/task.py passes it to
    covered_shares_hts10's run() through its options(), a range or a list alike. The other jobs take no chapters."""
    from tariffatlas.spark import arguments, chapters_argument
    module = import_module("tariffatlas.spark.covered_shares_hts10")
    argv = ["--base", "/tmp/x", "--partners", "", "--chapters", "07,12,44-46"]
    assert module.options(argv) == {"chapters": ("07", "12", "44", "45", "46")}
    assert module.options(["--base", "/tmp/x", "--partners", "", "--chapters", ""]) == {}
    assert arguments(argv) == (Path("/tmp/x"), None) and chapters_argument(["--chapters", "01-97"]) == \
        tuple("%02d" % n for n in range(1, 98))
    with pytest.raises(ValueError):
        chapters_argument(["--chapters", "98"])
    for other in JOBS:
        if other != "covered_shares_hts10":
            assert not hasattr(import_module("tariffatlas.spark." + other), "options"), other
