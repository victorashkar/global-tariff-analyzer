"""The version the program reports is the latest release in CHANGELOG.md."""
import re
import subprocess
import sys
from pathlib import Path

import tariffatlas

ROOT = Path(__file__).resolve().parent.parent


def test_version_flag_prints_the_package_version():
    out = subprocess.run([sys.executable, "-m", "tariffatlas", "--version"], cwd=ROOT,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0
    assert out.stdout.strip() == "tariffatlas 1.0.0"
    assert tariffatlas.__version__ == "1.0.0"


def test_the_latest_release_in_the_changelog_is_this_version():
    changelog = (ROOT / "CHANGELOG.md").read_text()
    headings = re.findall(r"^## \[([^\]]+)\](?: - (\S+))?$", changelog, re.M)
    assert headings[0] == ("Unreleased", "")
    version, date = headings[1]
    assert version == tariffatlas.__version__
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)


def test_every_changelog_heading_is_a_version_with_a_date():
    changelog = (ROOT / "CHANGELOG.md").read_text()
    for line in re.findall(r"^## .+$", changelog, re.M):
        assert re.fullmatch(r"## \[(Unreleased|\d+\.\d+\.\d+)\]( - \d{4}-\d{2}-\d{2})?", line), line
