import csv
import io

import pytest

from tariffatlas.news import NewsDesk
from tariffatlas.sources.http import FetchError
from tariffatlas.store import default_store
from tariffatlas.web import create_app


@pytest.fixture(scope="session")
def store():
    """The data actually committed to the repository."""
    return default_store()


def offline(url):
    raise FetchError("no network in tests")


class Browser:
    """A test client that checks the status of every response it returns."""

    def __init__(self, client):
        self.client = client

    def text(self, url, status=200, **post):
        response = self.client.post(url, **post) if post else self.client.get(url)
        assert response.status_code == status, url
        return response.get_data(as_text=True)

    def rows(self, url, **post):
        response = self.client.post(url, **post) if post else self.client.get(url)
        assert response.status_code == 200 and response.mimetype == "text/csv", url
        assert "attachment" in response.headers["Content-Disposition"]
        return list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))


@pytest.fixture(scope="session")
def client():
    app = create_app(news=NewsDesk(fetch=offline), environ={})
    app.testing = True
    return app.test_client()


@pytest.fixture(scope="session")
def browser(client):
    return Browser(client)
