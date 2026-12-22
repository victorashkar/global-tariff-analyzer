"""Puts the pages together. Every figure on a page comes from the store with its citation."""
import os

from flask import Flask, render_template

from .. import analysis
from ..customs.sharepoint import library_link
from ..news import NewsDesk
from ..sources.french import NAMES
from ..store import default_store
from . import formatting
from .comparison_pages import comparison_pages
from .country_pages import country_pages
from .customs_pages import customs_pages
from .diversion_pages import diversion_pages
from .history_pages import history_pages
from .map_pages import map_pages
from .market_pages import market_pages
from .origin_pages import origin_pages
from .recorded_pages import recorded_pages
from .reference_pages import reference_pages
from .scenario_pages import scenario_pages
from .structure_pages import structure_pages
from .terms_pages import terms_pages

MAX_UPLOAD_BYTES = 1_000_000


def create_app(store=None, news=None, environ=None):
    """environ: where settings are read (the process environment by default); only the SharePoint library's
    address is read from it here."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    app.jinja_env.filters.update(money=formatting.money, dollars=formatting.dollars, pct=formatting.pct,
                                 fixed=formatting.fixed, day=formatting.day_text)
    app.jinja_env.globals.update(industry_names=NAMES, disclaimer=analysis.DISCLAIMER)
    store = store or default_store()
    for build in (map_pages, country_pages, comparison_pages, diversion_pages, structure_pages,
                  market_pages, recorded_pages, history_pages, scenario_pages):
        app.register_blueprint(build(store))
    app.register_blueprint(customs_pages(store, library_link(os.environ if environ is None else environ)))
    app.register_blueprint(origin_pages(store))
    app.register_blueprint(terms_pages())
    app.register_blueprint(reference_pages(store, news or NewsDesk()))

    @app.errorhandler(404)
    def not_found(_):
        return render_template("missing.html"), 404

    @app.errorhandler(413)
    def too_large(_):
        return render_template("too_large.html", limit=MAX_UPLOAD_BYTES), 413

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        return response

    return app
