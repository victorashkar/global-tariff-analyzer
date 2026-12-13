"""The README and docs point only at files that exist, and the README has the sections a reader looks for."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.name)
def test_local_links_and_images_exist(doc):
    targets = re.findall(r"\]\(([^)#\s]+)\)", doc.read_text())
    missing = [t for t in targets if "://" not in t and not (doc.parent / t).exists()]
    assert not missing


def test_the_readme_has_its_sections_and_a_screenshot():
    readme = (ROOT / "README.md").read_text()
    headings = re.findall(r"^## (.+)$", readme, re.M)
    for name in ("Problem", "Approach", "Architecture", "Results", "How to run", "Limitations",
                 "What I learned", "Next steps"):
        assert name in headings
    assert re.search(r"!\[[^\]]+\]\(docs/screenshots/\w+\.png\)", readme)


def test_data_doc_names_every_stored_file_with_its_retrieval_date():
    data_doc = (ROOT / "docs" / "DATA.md").read_text()
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text())
    for entry in manifest.values():
        for path in entry["files"]:
            assert "`%s`" % path in data_doc
        assert entry["retrieved"] in data_doc


def test_the_architecture_diagram_names_only_files_that_exist():
    readme = (ROOT / "README.md").read_text()
    architecture = readme.split("\n## Architecture\n", 1)[1].split("\n## ", 1)[0]
    diagram = re.search(r"```mermaid\n(.+?)```", architecture, re.S).group(1)
    named = set(re.findall(r"[\w/]+\.(?:py|json)|[a-z_]+/(?=<br>|\"|\))", diagram))
    assert {"store.py", "recorded.py", "model_check.py", "scripts/screenshots.py"} <= named
    places = [ROOT, ROOT / "tariffatlas", ROOT / "data"]
    missing = [name for name in named if not any((place / name).exists() for place in places)]
    assert not missing


def test_the_readme_opens_with_the_badge_of_the_ci_workflow_that_runs_on_push_and_pull_request():
    readme = (ROOT / "README.md").read_text().splitlines()
    badge = re.fullmatch(r"\[!\[CI\]\((\S+)/actions/workflows/([\w.]+)/badge\.svg\)\]\(\1/actions/workflows/\2\)",
                         readme[2])
    assert readme[0] == "# Global Tariff Analyzer" and badge
    assert badge.group(1) == "https://github.com/victorashkar/global-tariff-analyzer"
    workflow = (ROOT / ".github" / "workflows" / badge.group(2)).read_text()
    triggers = re.search(r"^on: \[(.+)\]$", workflow, re.M).group(1)
    assert {"push", "pull_request"} <= {t.strip() for t in triggers.split(",")}


def _section(readme, name):
    return readme.split("\n## %s\n" % name, 1)[1].split("\n## ", 1)[0]


def test_what_i_learned_quotes_the_stored_schedule_and_programs():
    from tariffatlas.store import default_store
    learned = _section((ROOT / "README.md").read_text(), "What I learned")
    store = default_store()
    headings = store.headings
    ieepa = [h for h in headings if h["htsno"].startswith(("9903.01", "9903.02"))]
    unread = [h for h in headings if h["kind"] == "unread"]
    assert "Of the %d chapter 99 headings in the stored schedule, %d sit in the IEEPA" % (len(headings), len(ieepa)) \
        in learned.replace("\n  ", " ")
    assert "(%d of %d headings today)" % (len(unread), len(headings)) in learned
    programs = json.loads((ROOT / "data" / "programs.json").read_text())
    statuses = [p["status"] for p in programs]
    counted = "%d tariff actions, each with a status (%d in force, %d ended, %d lapsed)" % (
        len(programs), statuses.count("in force"), statuses.count("ended"), statuses.count("lapsed"))
    assert counted in learned.replace("\n  ", " ")
    # The IEEPA range is the one action marked ended, so every heading counted above is a printed duty that has ended.
    assert [p["ranges"] for p in programs if p["status"] == "ended"] == [[["9903.01.01", "9903.02.91"]]]


def test_next_steps_point_at_the_roadmap_and_name_its_first_item():
    readme = (ROOT / "README.md").read_text()
    steps = _section(readme, "Next steps")
    assert "[docs/ROADMAP.md](docs/ROADMAP.md)" in steps
    assert re.findall(r"^(\d)\. ", steps, re.M) == [str(i) for i in range(1, 7)]
    roadmap = (ROOT / "docs" / "ROADMAP.md").read_text()
    first = roadmap.split("\n- ", 1)[1].split("\n- ", 1)[0]
    assert "24,000 characters" in first and "24,000 characters" in steps.split("\n2. ")[0]
    assert "notes 50 and 52" in roadmap.split("## Done", 1)[1]
