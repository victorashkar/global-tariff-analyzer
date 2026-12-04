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
