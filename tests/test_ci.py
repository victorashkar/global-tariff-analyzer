"""The CI workflow survives one failed checkout, and the terraform job checks out only infra/, which needs nothing else.

On 18 December 2026 the terraform job on main failed before any check ran: the checkout's fetch of main died with
"RPC failed; curl 56" and "early EOF" on all three of actions/checkout's own tries (issue #181).
"""
import re

import pytest

yaml = pytest.importorskip("yaml")      # comes with dbt and with spark/requirements.txt

from tariffatlas.paths import ROOT     # noqa: E402

WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
INFRA = ROOT / "infra"
# A Terraform function that reads a file, a path relative to a module, a module block, or a path starting ./ or ../
READS = re.compile(r"\b(?:file|fileexists|fileset|filebase64|filemd5|filesha256|templatefile)\s*\(|"
                   r"\bpath\.(?:module|root|cwd)\b|^\s*module\s+\"|\"\.\.?/")


def workflow():
    parsed = yaml.safe_load(WORKFLOW.read_text())
    parsed["on"] = parsed.pop(True)     # YAML 1.1 reads the key `on` as true
    return parsed


def test_the_workflow_runs_on_push_and_pull_request():
    assert set(workflow()["on"]) == {"push", "pull_request"}


@pytest.mark.parametrize("job", ["test", "terraform", "docker", "browser-tests"])
def test_every_job_checks_out_a_second_time_a_minute_after_a_failed_checkout(job):
    steps = workflow()["jobs"][job]["steps"]
    first, wait, second = steps[:3]
    assert first["id"] == "checkout" and first["uses"] == "actions/checkout@v5" and first["continue-on-error"] is True
    assert wait["if"] == second["if"] == "steps.checkout.outcome == 'failure'"
    assert wait["run"] == "sleep 60" and wait["working-directory"] == "."
    assert second["uses"] == first["uses"] and second.get("with") == first.get("with")
    assert "continue-on-error" not in second     # a second failure fails the job
    assert not any("actions/checkout" in s.get("uses", "") for s in steps[3:])


def test_only_the_terraform_job_checks_out_part_of_the_repository():
    jobs = workflow()["jobs"]
    assert jobs["terraform"]["steps"][0]["with"] == {"sparse-checkout": "infra", "filter": "blob:none"}
    assert jobs["terraform"]["defaults"]["run"]["working-directory"] == "infra"
    for job in ("test", "docker", "browser-tests"):
        assert "with" not in jobs[job]["steps"][0]


def test_the_terraform_job_runs_only_in_infra():
    steps = workflow()["jobs"]["terraform"]["steps"][3:]
    runs = [s["run"] for s in steps if "run" in s]
    assert runs[:3] == ["terraform fmt -check -recursive -diff",
                        "terraform init -backend=false -input=false -lockfile=readonly", "terraform validate"]
    assert all("working-directory" not in s and ".." not in s["run"] for s in steps if "run" in s)


def test_nothing_in_infra_reads_a_file_outside_it():
    """A sparse checkout of infra/ is enough only while Terraform reads no file and calls no module elsewhere."""
    files = sorted(INFRA.glob("*.tf")) + sorted((INFRA / "tests").glob("*.tftest.hcl"))
    assert [p.name for p in files] == ["databricks.tf", "outputs.tf", "providers.tf", "snowflake.tf",
                                       "variables.tf", "versions.tf", "plan.tftest.hcl"]
    code = [(p.name, line) for p in files for line in p.read_text().splitlines()
            if not line.lstrip().startswith(("#", "//"))]
    assert len(code) > 300
    found = [(name, line) for name, line in code if READS.search(line)]
    assert found == []
    # The lock file init reads with -lockfile=readonly is inside infra/ and tracked.
    assert (INFRA / ".terraform.lock.hcl").is_file()


def test_the_pattern_catches_a_read_outside_infra():
    """The check above would fail on the ways Terraform can reach outside its directory."""
    for line in ['  content = file("../warehouse/dbt_project.yml")', 'module "x" {', '  source = "../modules/x"',
                 '  path = "${path.module}/schema.sql"']:
        assert READS.search(line), line
    for line in ['  python_file = "spark/jobs/bound_rates.py"', '  name = "TARIFF_WH"']:
        assert not READS.search(line), line
