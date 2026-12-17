"""A headless Chromium for the map tests, and the app's address (APP_URL; the compose service sets http://atlas:5000)."""
import os

import pytest
from playwright.sync_api import sync_playwright

APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:5000").rstrip("/")


@pytest.fixture(scope="session")
def app_url():
    return APP_URL


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


def _open(browser, **options):
    options.setdefault("viewport", {"width": 1280, "height": 900})
    context = browser.new_context(**options)
    page = context.new_page()
    page.errors = []
    page.on("pageerror", lambda error: page.errors.append(str(error)))
    page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
    return context, page


@pytest.fixture
def page(browser):
    context, page = _open(browser)
    yield page
    assert page.errors == []
    context.close()


@pytest.fixture
def open_page(browser):
    """Pages with their own context options (colour scheme, reduced motion, viewport); each closed after the test."""
    opened = []

    def opener(**options):
        context, page = _open(browser, **options)
        opened.append((context, page))
        return page

    yield opener
    for context, page in opened:
        assert page.errors == []
        context.close()


@pytest.fixture
def touch_page(browser):
    context, page = _open(browser, has_touch=True)
    yield page
    assert page.errors == []
    context.close()
