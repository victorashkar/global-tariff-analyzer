"""The README and docs point only at files that exist, and the README has the sections a reader looks for."""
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
    for name in ("Problem", "Approach", "Architecture", "Results", "How to run", "Limitations"):
        assert name in headings
    assert re.search(r"!\[[^\]]+\]\(docs/screenshots/\w+\.png\)", readme)
