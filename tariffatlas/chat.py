"""Answers questions about tariffs from the stored sources only, with a citation per statement.

There is no language model here. A question is either a lookup (a country, perhaps a
product group and a direction), answered from the tables, or a search over the stored
texts, answered with quoted sentences. If the sources do not cover enough of the
question, the answer is that they do not.
"""
from . import answers, corpus, retrieval
from .question import (ADVICE, DRAWBACK, PROPOSED, RATE_QUESTION, CountryNames, partner_charges_us, product_group,
                       program_id)

MIN_COVERAGE = 0.55         # share of the question's weighted words a passage must contain


class Chatbot:
    def __init__(self, store):
        self.store = store
        self.items = corpus.build(store)
        self.index = retrieval.Index(self.items)
        self.countries = CountryNames(store.countries)

    # -- reading the question (see question.py) -------------------------------
    def country(self, question):
        return self.countries.find(question)

    group = staticmethod(product_group)
    partner_charges_us = staticmethod(partner_charges_us)

    # -- answering ----------------------------------------------------------
    def ask(self, question):
        question = (question or "").strip()[:500]
        if not question:
            return self._refuse("Type a question about tariffs.")
        if ADVICE.search(question):
            return self._refuse("This tool does not give investment advice or predict prices. Ask about "
                                "tariff rates, tariff actions or proposals.")
        program = self.program(question)
        iso, name = self.country(question)
        if DRAWBACK.search(question) and (program or iso):
            programs = [program] if program else list({h["program"]["id"]: h["program"]
                                                       for h in self.store.country_wide(iso)}.values())
            if programs:
                return self._answer("drawback", [answers.drawback_line(self.store, p) for p in programs])
        if iso and PROPOSED.search(question):
            lines = answers.proposals(self.store, self.countries.pattern_for(iso, name))
            if lines:
                return self._answer("proposals", lines)
        elif iso and RATE_QUESTION.search(question):
            if self.partner_charges_us(question, name):
                return self._answer("rates", answers.their_rates(self.store, iso, self.group(question)))
            named = answers.program_lines(self.store, program, iso) if program else []
            return self._answer("rates", answers.us_rates(self.store, iso, self.group(question)) + named)
        if program and not PROPOSED.search(question):
            return self._answer("program", answers.program_lines(self.store, program))
        return self._search(question)

    def program(self, question):
        wanted = program_id(question)
        return next(p for p in self.store.programs if p["id"] == wanted) if wanted else None

    def _search(self, question):
        proposed = PROPOSED.search(question)
        lines, seen = [], set()
        for score, coverage, item in self.index.search(question, limit=12):
            if coverage < MIN_COVERAGE or item["document"] in seen:
                continue
            if proposed and item["stage"] != "proposed or under review":
                continue
            seen.add(item["document"])
            text = (" ".join(retrieval.best_sentences(item["text"], question))
                    if item["kind"] == "document" else item["text"])
            lines.append({"text": text or item["text"], "citation": item["citation"],
                          "stage": item["stage"], "document": item["document"]})
            if len(lines) == 3:
                break
        if not lines:
            return self._refuse("The stored sources do not answer that. They cover US tariff documents since "
                                "January 2025, HTS chapter 99 and WITS tariff averages.")
        return self._answer("search", lines)

    @staticmethod
    def _answer(intent, lines):
        return {"refused": False, "intent": intent, "lines": lines}

    @staticmethod
    def _refuse(message):
        return {"refused": True, "intent": "refused", "message": message, "lines": []}
