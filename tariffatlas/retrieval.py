"""Search over the stored texts: BM25, written out so it can be explained.

A passage scores higher when it contains the question's rarer words, more often,
in less space:  sum of idf(w) * tf * (k+1) / (tf + k * (1 - b + b * length/average)).
"""
import math
import re
from collections import Counter, defaultdict

K1, B = 1.4, 0.72
TITLE_WEIGHT = 2          # title words count as if they occurred this many extra times
PASSAGE_WORDS = 110

STOPWORDS = frozenset("""a about am an and any are as at be been by can could did do does for from get give had
has have how i in into is it its me my of on or our shall should show so such tell than that the their
them then there these they this to under up us was we were what when where which who why will with would
you your please explain still now current currently running today latest happening say says""".split())
# Words that mean the same in this subject. Applied to documents and questions alike.
SYNONYMS = {"tariffs": "tariff", "duties": "duty", "levies": "levy", "imports": "import", "exports": "export",
            "autos": "automobile", "auto": "automobile", "cars": "automobile", "car": "automobile",
            "automobiles": "automobile", "aluminium": "aluminum", "chips": "semiconductor",
            "chip": "semiconductor", "semiconductors": "semiconductor", "drones": "unmanned",
            "drone": "unmanned", "medicines": "pharmaceutical", "drugs": "drug",
            "pharmaceuticals": "pharmaceutical", "pharma": "pharmaceutical", "chinese": "china",
            "canadian": "canada", "mexican": "mexico", "brazilian": "brazil", "indian": "india",
            "japanese": "japan", "korean": "korea", "vietnamese": "vietnam", "russian": "russia",
            "lumber": "timber", "trucks": "truck", "robots": "robotics", "ended": "end", "ending": "end",
            "proposed": "propose", "proposal": "propose", "proposes": "propose", "rates": "rate",
            "products": "product", "goods": "product", "investigations": "investigation",
            "exemptions": "exemption", "exempt": "exemption", "exempted": "exemption"}
ABBREVIATIONS = r"(?<!U\.S\.)(?<!a\.m\.)(?<!p\.m\.)(?<!Sec\.)(?<!No\.)(?<!Nos\.)(?<!Reg\.)(?<!Fed\.)(?<!Inc\.)"


def tokens(text):
    out = []
    for word in re.findall(r"[a-z0-9]+(?:\.\d+)*", text.lower()):
        if word not in STOPWORDS:
            out.append(SYNONYMS.get(word, word))
    return out


def sentences(text):
    return [s.strip() for s in re.split(ABBREVIATIONS + r"(?<=[.;?!])\s+", text) if s.strip()]


def passages(text, size=PASSAGE_WORDS):
    """Whole paragraphs packed up to about `size` words; a long paragraph is cut at sentences."""
    chunks, current, count = [], [], 0
    for paragraph in text.split("\n"):
        pieces = [paragraph] if len(paragraph.split()) <= size else sentences(paragraph)
        for piece in pieces:
            words = len(piece.split())
            if current and count + words > size:
                chunks.append(" ".join(current))
                current, count = [], 0
            current.append(piece)
            count += words
    if current:
        chunks.append(" ".join(current))
    return chunks


class Index:
    """items: [{"title", "text", ...}]. Anything else on an item is passed through."""

    def __init__(self, items):
        self.items = items
        self.postings = defaultdict(list)
        self.lengths = []
        for i, item in enumerate(items):
            counts = Counter(tokens(item["text"]))
            for word in set(tokens(item["title"])):
                counts[word] += TITLE_WEIGHT
            self.lengths.append(sum(counts.values()))
            for word, n in counts.items():
                self.postings[word].append((i, n))
        self.average = sum(self.lengths) / len(items) if items else 1.0

    def idf(self, word):
        n = len(self.postings.get(word, ()))
        return math.log(1 + (len(self.items) - n + 0.5) / (n + 0.5))

    def search(self, question, limit=5):
        """[(score, coverage, item)]; coverage is the idf-weighted share of question words found."""
        words = set(tokens(question))
        if not words:
            return []
        scores, found = defaultdict(float), defaultdict(float)
        for word in words:
            idf = self.idf(word)
            for i, tf in self.postings.get(word, ()):
                norm = tf + K1 * (1 - B + B * self.lengths[i] / self.average)
                scores[i] += idf * tf * (K1 + 1) / norm
                found[i] += idf
        total = sum(self.idf(w) for w in words)
        ranked = sorted(scores, key=lambda i: (-scores[i], i))[:limit]
        return [(scores[i], found[i] / total, self.items[i]) for i in ranked]


def best_sentences(text, question, limit=2):
    """The sentences that share most question words, in their original order."""
    words = set(tokens(question))
    scored = []
    for position, sentence in enumerate(sentences(text)):
        hits = len(words & set(tokens(sentence)))
        if hits:
            scored.append((-hits, position, sentence))
    chosen = sorted(scored)[:limit]
    return [s for _, _, s in sorted(chosen, key=lambda item: item[1])]
