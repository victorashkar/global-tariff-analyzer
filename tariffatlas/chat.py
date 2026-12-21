"""Answers questions about tariffs from the stored sources only, with a citation per statement.

There is no language model here. A question is either a lookup (a country, perhaps a
product group and a direction), answered from the tables, or a search over the stored
texts, answered with quoted sentences. If the sources do not cover enough of the
question, the answer is that they do not.
"""
from . import answers, corpus, retrieval
from .question import (ADVICE, COMPARE, DRAWBACK, PROPOSED, RATE_QUESTION, CountryNames, partner_charges_us,
                       product_group, program_id)

MIN_COVERAGE = 0.55         # share of the question's weighted words a passage must contain


class Asked:
    """What a question names: its text, a tariff action, a country and the words used for it, and the first two
    countries in order when it names two."""

    def __init__(self, text, program, iso, name, pair=None):
        self.text, self.program, self.iso, self.name, self.pair = text, program, iso, name, pair
        self.proposed = bool(PROPOSED.search(text))


class Chatbot:
    def __init__(self, store):
        self.store = store
        self.items = corpus.build(store)
        self.index = retrieval.Index(self.items)
        self.countries = CountryNames(store.countries)

    # -- reading the question (see question.py) -------------------------------
    def country(self, question):
        return self.countries.find(question)

    def two_countries(self, question):
        return self.countries.two(question)

    group = staticmethod(product_group)
    partner_charges_us = staticmethod(partner_charges_us)

    def program(self, question):
        wanted = program_id(question)
        return next(p for p in self.store.programs if p["id"] == wanted) if wanted else None

    # -- answering ----------------------------------------------------------
    def ask(self, question):
        """Refusals first, then the first rule that answers, then a search of the stored passages."""
        question = (question or "").strip()[:500]
        if not question:
            return self._refuse("Type a question about tariffs.")
        if ADVICE.search(question):
            return self._refuse("This tool does not give investment advice or predict prices. Ask about "
                                "tariff rates, tariff actions or proposals.")
        asked = Asked(question, self.program(question), *self.country(question), pair=self.two_countries(question))
        for rule in (self._drawback, self._proposals, self._compare, self._rates, self._program):
            answer = rule(asked)
            if answer:
                return answer
        return self._search(question)

    # Each rule returns an answer, or None to let the next rule try.
    def _drawback(self, asked):
        """Drawback on a named action, or on every country-wide action naming the country."""
        if not (DRAWBACK.search(asked.text) and (asked.program or asked.iso)):
            return None
        programs = [asked.program] if asked.program else list(
            {h["program"]["id"]: h["program"] for h in self.store.country_wide(asked.iso)}.values())
        return programs and self._answer("drawback", [answers.drawback_line(self.store, p) for p in programs])

    def _proposals(self, asked):
        if not (asked.iso and asked.proposed):
            return None
        lines = answers.proposals(self.store, self.countries.pattern_for(asked.iso, asked.name))
        return lines and self._answer("proposals", lines)

    def _compare(self, asked):
        """Two countries side by side, in the order named, when the question asks about rates, an action, a product
        group or a comparison. Drawback and proposals keep to the first country, as before."""
        if not (asked.pair and not asked.proposed):
            return None
        group = product_group(asked.text)
        if not (RATE_QUESTION.search(asked.text) or COMPARE.search(asked.text) or asked.program or group):
            return None
        theirs = any(partner_charges_us(asked.text, name) for _, name in asked.pair)
        lines, table = answers.comparison(self.store, asked.pair, group, None if theirs else asked.program, theirs)
        return dict(self._answer("compare", lines), comparison=table)

    def _rates(self, asked):
        """Their duty on US goods, or the US duty on theirs plus the lines of any action named."""
        if not (asked.iso and not asked.proposed and RATE_QUESTION.search(asked.text)):
            return None
        group = product_group(asked.text)
        if partner_charges_us(asked.text, asked.name):
            return self._answer("rates", answers.their_rates(self.store, asked.iso, group))
        named = answers.program_lines(self.store, asked.program, asked.iso) if asked.program else []
        return self._answer("rates", answers.us_rates(self.store, asked.iso, group) + named)

    def _program(self, asked):
        if not (asked.program and not asked.proposed):
            return None
        return self._answer("program", answers.program_lines(self.store, asked.program))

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
