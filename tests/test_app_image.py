"""The app's Docker image against the files the app reads outside tariffatlas/ and data/.

The Dockerfile copies the code, data/ and powerbi/ whole, but only the dbt seeds the app reads, one by one. A seed
named in tariffatlas/paths.py and left out of the image makes the app start without it: the origin page then has no
automotive thresholds, which CI's container smoke test catches only after the image is built.
"""
from tariffatlas import paths
from tariffatlas.paths import ROOT


def copied(dockerfile):
    """The sources of the Dockerfile's COPY lines, as repository paths."""
    return {line.split()[1].rstrip("/") for line in dockerfile.splitlines() if line.startswith("COPY ")}


def test_the_image_copies_every_seed_the_app_reads():
    sources = copied((ROOT / "Dockerfile").read_text())
    seeds = {str(p.relative_to(ROOT)) for p in vars(paths).values()
             if hasattr(p, "relative_to") and p.parent == ROOT / "warehouse" / "seeds"}
    assert len(seeds) == 11
    assert seeds <= sources, sorted(seeds - sources)
    assert {"tariffatlas", "data"} <= sources


def test_the_browser_tests_run_on_a_pinned_image_with_no_way_out_but_the_app():
    yaml = __import__("pytest").importorskip("yaml")                  # spark/requirements.txt
    dockerfile = (ROOT / "browser_tests" / "Dockerfile").read_text()
    base = [line.split()[1] for line in dockerfile.splitlines() if line.startswith("FROM ")]
    assert len(base) == 1
    image, digest = base[0].split("@")
    assert image == "mcr.microsoft.com/playwright/python:v1.66.0-noble"
    assert digest.startswith("sha256:") and len(digest) == len("sha256:") + 64
    # The Python package must be the release of the image's browsers.
    assert "playwright==1.66.0" in (ROOT / "browser_tests" / "requirements.txt").read_text().splitlines()

    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    tests, app = compose["services"]["browser-tests"], compose["services"]["app"]
    assert tests["build"]["dockerfile"] == "browser_tests/Dockerfile" and tests["profiles"] == ["test"]
    assert tests["networks"] == ["tests"] and compose["networks"]["tests"] == {"internal": True}
    assert tests["depends_on"] == {"app": {"condition": "service_healthy"}}
    assert tests["environment"]["APP_URL"] == "http://atlas:5000"
    assert app["networks"]["tests"]["aliases"] == ["atlas"] and "default" in app["networks"]
