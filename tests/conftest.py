import pytest

from tariffatlas.store import default_store


@pytest.fixture(scope="session")
def store():
    """The data actually committed to the repository."""
    return default_store()
