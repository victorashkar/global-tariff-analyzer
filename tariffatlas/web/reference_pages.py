"""Questions, news, sources and method."""
from flask import Blueprint, jsonify, render_template, request

from .. import impact
from ..chat import Chatbot
from ..customs.fees import FISCAL_2027
from ..news import STUBS


def reference_pages(store, news):
    pages = Blueprint("reference", __name__)
    bot = Chatbot(store)

    @pages.get("/ask")
    def ask():
        question = request.args.get("q", "")
        return render_template("ask.html", question=question,
                               answer=bot.ask(question) if question.strip() else None)

    @pages.get("/api/ask")
    def api_ask():
        return jsonify(bot.ask(request.args.get("q", "")))

    @pages.get("/news")
    def news_page():
        return render_template("news.html")

    @pages.get("/api/news")
    def api_news():
        return jsonify(news.read_all())

    @pages.get("/sources")
    def sources():
        missing = sorted(store.gaps.items())
        return render_template("sources.html", manifest=store.manifest, missing=missing, store=store,
                               programs=store.programs, stubs=STUBS, fees=FISCAL_2027)

    @pages.get("/method")
    def method():
        return render_template("method.html", us=impact.describe(impact.US_IMPORTS),
                               foreign=impact.describe(impact.US_EXPORTS))

    return pages
