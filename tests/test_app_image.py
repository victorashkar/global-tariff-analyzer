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
    assert len(seeds) == 5
    assert seeds <= sources, sorted(seeds - sources)
    assert {"tariffatlas", "data"} <= sources
