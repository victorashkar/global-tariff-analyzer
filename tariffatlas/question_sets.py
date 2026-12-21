"""The two fixed question sets of the question box, kept as CSV files in tests/data.

questions_recorded.csv holds the questions the box was scored on before it could read two countries, with the
reading and the answer's key figures the reader gave then. It is a record: it is never rewritten to fit a later
reader, so a test against it shows any question whose reading or figures moved. questions_two_countries.csv is a
second, new set of hand-written questions that name two countries, each figure checked by hand against data/.
"""
import csv
import re

from .paths import ROOT
from .question import partner_charges_us, product_group, program_id

SETS = ROOT / "tests" / "data"
RECORDED = SETS / "questions_recorded.csv"
TWO_COUNTRIES = SETS / "questions_two_countries.csv"
RECORDED_FIELDS = ("question", "expect", "country", "words", "group", "program", "direction", "intent", "sources",
                   "key_figures")
FIGURE = re.compile(r"\d+(?:\.\d+)?(?:%| points)")


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def key_figures(answer):
    """The rates an answer states (numbers followed by % or "points"), in order, each once."""
    seen = []
    for line in answer["lines"]:
        for figure in FIGURE.findall(line["text"]):
            if figure not in seen:
                seen.append(figure)
    return "; ".join(seen)


def recorded_reading(bot, question):
    """One row of questions_recorded.csv as the reader gives it now: the first country named, the product group,
    the tariff action, the direction, which rule answered, its sources and key figures."""
    iso, words = bot.countries.find(question)
    answer = bot.ask(question)
    return {"question": question, "country": iso or "", "words": words or "",
            "group": product_group(question) or "", "program": program_id(question) or "",
            "direction": ("theirs" if partner_charges_us(question, words) else "us") if iso else "",
            "intent": answer["intent"], "sources": "|".join(line["document"] for line in answer["lines"]),
            "key_figures": key_figures(answer)}


TWO_COUNTRY_FIELDS = ("question", "first", "first_words", "second", "second_words", "group", "program", "direction",
                      "first_figures", "second_figures", "higher", "missing", "checked_against")


def two_country_reading(bot, question):
    """One row of questions_two_countries.csv as the reader and the comparison give it now (all but the column
    saying where each figure was checked by hand)."""
    pair = bot.countries.two(question) or [("", ""), ("", "")]
    answer = bot.ask(question)
    table = answer.get("comparison") or {"rows": [], "direction": "", "group": "", "missing": []}
    return {"question": question, "first": pair[0][0], "first_words": pair[0][1], "second": pair[1][0],
            "second_words": pair[1][1], "group": product_group(question) or "", "program": program_id(question) or "",
            "direction": table["direction"],
            "first_figures": " | ".join(row["cells"][0]["text"] for row in table["rows"]),
            "second_figures": " | ".join(row["cells"][1]["text"] for row in table["rows"]),
            "higher": " | ".join(row["higher"] or "" for row in table["rows"]), "missing": "|".join(table["missing"])}
