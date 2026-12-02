"""Answers questions about tariffs from the stored sources only, with a citation per statement.

There is no language model here. A question is either a lookup (a country, perhaps a
product group and a direction), answered from the tables, or a search over the stored
texts, answered with quoted sentences. If the sources do not cover enough of the
question, the answer is that they do not.
"""
import re

from . import corpus, retrieval
from .sources.hts import ALIASES
from .store import US, WORLD

MIN_COVERAGE = 0.55         # share of the question's weighted words a passage must contain
DEMONYMS = {"chinese": "CHN", "canadian": "CAN", "mexican": "MEX", "japanese": "JPN", "german": "DEU",
            "indian": "IND", "brazilian": "BRA", "korean": "KOR", "british": "GBR", "french": "FRA",
            "italian": "ITA", "vietnamese": "VNM", "swiss": "CHE", "taiwanese": "TWN", "uk": "GBR",
            "britain": "GBR", "uae": "ARE", "russian": "RUS", "turkish": "TUR", "thai": "THA",
            "indonesian": "IDN", "argentine": "ARG", "australian": "AUS", "spanish": "ESP"}
GROUP_WORDS = {
    "Animal": "animal meat beef fish dairy cheese", "Vegetable": "vegetable fruit coffee grain rice wheat",
    "Food Products": "food foods beverage wine sugar", "Minerals": "mineral ore salt cement",
    "Fuels": "fuel oil petroleum gas energy coal", "Chemicals": "chemical chemicals fertilizer",
    "Plastic or Rubber": "plastic plastics rubber tires", "Hides and Skins": "leather hides handbags",
    "Wood": "wood paper", "Textiles and Clothing": "textile textiles clothing apparel clothes garments",
    "Footwear": "footwear shoes", "Stone and Glass": "glass stone ceramics jewelry",
    "Metals": "metal metals steel iron aluminum copper",
    "Mach and Elec": "machinery machine machines electronics electrical computers phones",
    "Transportation": "car cars vehicle vehicles auto autos truck trucks aircraft transportation",
    "Miscellaneous": "furniture toys instruments"}
ADVICE = re.compile(r"\b(should i (buy|sell|invest|short)|which stocks?|stock picks?|good investment|"
                    r"will .*(stock|share price|s&p|market) (go|rise|fall|crash)|price target)\b", re.I)
PROPOSED = re.compile(r"\b(propos\w*|pending|planned|upcoming|under (review|investigation)|investigat\w*|"
                      r"might|could (be|change))\b", re.I)
DRAWBACK = re.compile(r"\b(drawbacks?|refund\w*)\b", re.I)
DRAWBACK_LAW = {"source": "19 U.S.C. 1313 (drawback)", "url": "https://www.law.cornell.edu/uscode/text/19/1313",
                "period": "current", "retrieved": ""}
RATE_QUESTION = re.compile(r"\b(tariffs?|dut(y|ies)|rates?|charges?|levy|levies|imposes?|mfn|tax(es|ed)?)\b", re.I)
# Words that point at one reviewed tariff action. Checked in this order.
PROGRAM_WORDS = (
    ("ieepa", r"ieepa|emergency economic powers|fentanyl|reciprocal tariffs?"),
    ("s122", r"section 122|import surcharge|surcharge"), ("s338-canada", r"section 338"),
    ("s301-forced-labor", r"forced[- ]labou?r"),
    ("s232-pharma", r"pharma\w*|medicines?|drugs?"), ("s232-uas", r"drones?|unmanned|uas"),
    ("s232-metals", r"steel|alumin(i)?um|copper|metals?"),
    ("s232-trucks", r"(heavy|medium)\S* (duty )?(vehicles?|trucks?)|trucks?|bus(es)?"),
    ("s232-autos", r"cars?|autos?|automobiles?|passenger vehicles?"),
    ("s232-wood", r"timber|lumber|kitchen cabinets?|vanities|upholstered"),
    ("s232-chips", r"semiconductors?|chips?"), ("s301-nicaragua", r"nicaragua\w*"))
US_NAMES = r"(?:the )?(?:united states|u\.s\.a?\.?|usa|us|america|american)(?: goods| products| exports)?"


class Chatbot:
    def __init__(self, store):
        self.store = store
        self.items = corpus.build(store)
        self.index = retrieval.Index(self.items)
        self.names = {r["name"].lower(): iso for iso, r in store.countries.items()}
        self.names.update({k.lower(): v for k, v in ALIASES.items()})
        self.names.update(DEMONYMS)
        self.names = {k: v for k, v in self.names.items() if v != US}
        ordered = sorted(self.names, key=len, reverse=True)
        self.name_pattern = re.compile(r"(?<![\w-])(%s)(?![\w-])" % "|".join(map(re.escape, ordered)), re.I)

    # -- reading the question -----------------------------------------------
    def country(self, question):
        match = self.name_pattern.search(question)
        return (self.names[match.group(1).lower()], match.group(1)) if match else (None, None)

    @staticmethod
    def group(question):
        words = set(re.findall(r"[a-z]+", question.lower()))
        for group, names in GROUP_WORDS.items():
            if words & set(names.split()):
                return group
        return None

    @staticmethod
    def partner_charges_us(question, name):
        """True when the question is about the other country's tariff on US goods."""
        q, n = question.lower(), re.escape(name.lower())
        if re.search(r"\b(on|from|against|for|to) (?:goods |products |imports )?(?:from |of )?(?:the )?%s\b" % n, q) \
                and not re.search(r"\bby (?:the )?%s\b" % n, q):
            return False
        return bool(re.search(r"\b%s(?:'s)?\b.*\b(charge|charges|impose|imposes|apply|applies|levy|put|puts|tax|taxes|"
                              r"tariffs?|dut(?:y|ies)|rates?)\b.*\b(?:(?:on|for|to|from) )?%s\b" % (n, US_NAMES), q)
                    or re.search(r"\bon %s.*\bby (?:the )?%s\b" % (US_NAMES, n), q)
                    or re.search(r"\bdo(?:es)? (?:the )?%s (?:charge|impose|apply|levy|put|tax)\b" % n, q))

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
                return self._answer("drawback", [self._drawback_line(p) for p in programs])
        if iso and PROPOSED.search(question):
            lines = self._proposals(iso, name)
            if lines:
                return self._answer("proposals", lines)
        elif iso and RATE_QUESTION.search(question):
            if self.partner_charges_us(question, name):
                return self._answer("rates", self._their_rates(iso, self.group(question)))
            named = self._program_lines(program, iso) if program else []
            return self._answer("rates", self._us_rates(iso, self.group(question)) + named)
        if program and not PROPOSED.search(question):
            return self._answer("program", self._program_lines(program))
        return self._search(question)

    def program(self, question):
        for program_id, words in PROGRAM_WORDS:
            if re.search(r"\b(?:%s)\b" % words, question, re.I):
                return next(p for p in self.store.programs if p["id"] == program_id)
        return None

    def _program_lines(self, program, iso=None):
        """Status with its evidence, then the headings that set a rate (for one country if given)."""
        proof = program["evidence"][0]
        lines = []
        if iso is None:
            lines.append({"text": "%s (%s): %s. Scope: %s. The document says: \"%s\". %s"
                          % (program["name"], program["authority"], program["status"], program["scope"],
                             proof["quote"], program["note"]),
                          "citation": corpus.document_citation(self.store.documents[proof["document"]],
                                                               self.store.manifest["fedreg"]["retrieved"]),
                          "stage": program["status"], "document": program["id"]})
        rated = [h for h in self.store.headings if h["program"]["id"] == program["id"]
                 and h["kind"] in ("additive", "total") and h["program"]["status"] == "in force"
                 and (iso is None or self.store.applies_to(h, iso) or h["countries"] in ([], ["*"]))]
        for h in rated[:4]:
            text = h["description"] if len(h["description"]) < 260 else h["description"][:260] + "..."
            lines.append({"text": "Heading %s: %s. Rate: %s." % (h["htsno"], text.rstrip("."), h["general"].rstrip(".")),
                          "citation": self.store.heading_citation(h), "stage": h["program"]["status"],
                          "document": h["htsno"]})
        return lines

    def _drawback_line(self, program):
        """Whether the action's duties can be refunded on export, in the words of its document."""
        rule = program.get("drawback")
        if rule is None:
            return {"text": "The stored documents of %s state no drawback rule. The general drawback law then "
                            "applies: 99%% of duty on goods exported again can be refunded." % program["name"],
                    "citation": DRAWBACK_LAW, "stage": program["status"], "document": program["id"]}
        meaning = {"all": "Drawback is available", "manufacturing": "Only manufacturing drawback is available",
                   "none": "No drawback is available"}[rule["rule"]]
        return {"text": "%s for the duties of %s. The document says: \"%s\"." % (meaning, program["name"], rule["quote"]),
                "citation": corpus.document_citation(self.store.documents[rule["document"]],
                                                     self.store.manifest["fedreg"]["retrieved"]),
                "stage": program["status"], "document": rule["document"]}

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

    def _us_rates(self, iso, group):
        store, lines = self.store, []
        wide = store.country_wide(iso)
        for h in wide:
            rule = ("%g points on top of the ordinary rate" % h["points"] if h["kind"] == "additive"
                    else "%g%% in total, absorbing the ordinary rate" % h["points"])
            lines.append({"text": "US duty on goods of %s: %s under heading %s, %s (%s). Exemption lists apply."
                          % (store.name(iso), rule, h["htsno"], h["program"]["name"], h["program"]["status"]),
                          "citation": store.heading_citation(h), "stage": h["program"]["status"],
                          "document": h["htsno"]})
        if not wide:
            cite = {"source": "USITC HTS chapter 99, %s" % store.release["title"],
                    "url": "https://hts.usitc.gov/", "period": store.release["title"],
                    "retrieved": store.manifest["hts"]["retrieved"]}
            lines.append({"text": "No live country-wide chapter 99 heading in the stored schedule names %s. "
                                  "Product-list duties can still apply." % store.name(iso),
                          "citation": cite, "stage": "in force", "document": "hts"})
        lines.append(self._wits_line(US, iso, group))
        others = [h for h in store.headings_for(iso) if h not in wide and h["program"]["status"] == "in force"]
        if others:
            lines.append({"text": "%d more live headings name %s for listed products, for example %s (%s: %s)."
                          % (len(others), store.name(iso), others[0]["htsno"], others[0]["program"]["name"],
                             others[0]["general"]),
                          "citation": store.heading_citation(others[0]), "stage": "in force",
                          "document": others[0]["htsno"]})
        return lines

    def _their_rates(self, iso, group):
        return [self._wits_line(iso, US, group), self._wits_line(iso, WORLD, group)]

    def _wits_line(self, reporter, partner, group):
        store = self.store
        table = store.table(reporter, partner)
        who = "%s tariff on goods from %s" % (store.name(reporter), store.name(partner))
        wanted = group or "All Products"
        row = table.rows.get(wanted) if table else None
        if row is None or (row["ahs_weighted"] is None and row["mfn_weighted"] is None):
            reason = store.gap(reporter, partner) or "no average is published for %s" % wanted
            return {"text": "%s, %s: no figure. %s." % (who, wanted, reason[:1].upper() + reason[1:]),
                    "citation": {"source": "World Bank WITS", "url": "https://wits.worldbank.org",
                                 "period": "", "retrieved": store.manifest["wits"]["retrieved"]},
                    "stage": "gap", "document": "wits"}
        parts = ["%s %.2f%%" % (label, row[f]) for label, f in
                 (("applied (trade-weighted)", "ahs_weighted"), ("MFN (trade-weighted)", "mfn_weighted"))
                 if row[f] is not None]
        tail = (" Ordinary rates only; chapter 99 duties are extra." if reporter == US else
                " Duties announced after %d, including retaliation, are not in it." % table.year)
        return {"text": "%s, %s, %d: %s.%s" % (who, wanted, table.year, ", ".join(parts), tail),
                "citation": store.citation(table), "stage": "statistics", "document": "wits"}

    def _proposals(self, iso, name):
        names = {k for k, v in self.names.items() if v == iso} | {name.lower()}
        pattern = re.compile(r"(?<![\w-])(%s)(?![\w-])" % "|".join(map(re.escape, names)), re.I)
        retrieved = self.store.manifest["fedreg"]["retrieved"]
        lines = []
        for document in sorted(self.store.documents.values(), key=lambda d: d["publication_date"], reverse=True):
            if corpus.stage(document) != "proposed or under review" or not pattern.search(document["title"]):
                continue
            closes = document.get("comments_close_on")
            lines.append({"text": "%s: %s%s" % (document["publication_date"], document["title"],
                                               " Comments close %s." % closes if closes else ""),
                          "citation": corpus.document_citation(document, retrieved),
                          "stage": "proposed or under review", "document": document["document_number"]})
        return lines[:4]

    @staticmethod
    def _answer(intent, lines):
        return {"refused": False, "intent": intent, "lines": lines}

    @staticmethod
    def _refuse(message):
        return {"refused": True, "intent": "refused", "message": message, "lines": []}
