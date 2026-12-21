"""Reading a question for the chatbot: which country, product group, tariff action and direction it asks about.

Nothing here looks up an answer. Each function takes the question text and returns what it names, or None.
"""
import re

from .sources.hts import ALIASES
from .store import US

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
# Words that ask to set two countries side by side, beyond naming a rate.
COMPARE = re.compile(r"\b(compar\w*|versus|vs\.?|higher|lower|more|less|cheaper|dearer|differ\w*|between)\b", re.I)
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


def whole_words(names):
    """A pattern matching any of the names as whole words, longest first, so "south korea" wins over "korea"."""
    ordered = sorted(names, key=len, reverse=True)
    return re.compile(r"(?<![\w-])(%s)(?![\w-])" % "|".join(map(re.escape, ordered)), re.I)


class CountryNames:
    """Every name a question may use for a partner country: stored names, schedule aliases and demonyms.

    The United States is never a partner, so none of its names are kept.
    """

    def __init__(self, countries):
        names = {r["name"].lower(): iso for iso, r in countries.items()}
        names.update({k.lower(): v for k, v in ALIASES.items()})
        names.update(DEMONYMS)
        self.names = {k: v for k, v in names.items() if v != US}
        self.pattern = whole_words(self.names)

    def find(self, question):
        """(ISO code, the words used) of the first country named, or (None, None)."""
        match = self.pattern.search(question)
        return (self.names[match.group(1).lower()], match.group(1)) if match else (None, None)

    def find_all(self, question):
        """[(ISO code, the words used)] of every country named, in the order of the question, each country once.

        "the UK" and "Britain" are one country; the first words used for it are kept.
        """
        found = []
        for match in self.pattern.finditer(question):
            iso = self.names[match.group(1).lower()]
            if iso not in [f[0] for f in found]:
                found.append((iso, match.group(1)))
        return found

    def two(self, question):
        """The first two different countries named, in order, or None when fewer than two are named."""
        found = self.find_all(question)
        return found[:2] if len(found) >= 2 else None

    def pattern_for(self, iso, name):
        """A pattern matching any name of one country, including the words the question used."""
        return whole_words({k for k, v in self.names.items() if v == iso} | {name.lower()})


def product_group(question):
    """The WITS product group a question's words point at, or None."""
    words = set(re.findall(r"[a-z]+", question.lower()))
    for group, names in GROUP_WORDS.items():
        if words & set(names.split()):
            return group
    return None


def program_id(question):
    """The id of the first reviewed tariff action whose words appear in the question, or None."""
    for program, words in PROGRAM_WORDS:
        if re.search(r"\b(?:%s)\b" % words, question, re.I):
            return program
    return None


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
