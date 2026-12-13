"""The passages the chatbot may answer from: stored documents, headings and reviewed statuses."""
from .retrieval import passages
from .sources import fedreg

PROPOSAL_WORDS = ("request for comment", "request for public comment", "proposed", "initiation of",
                  "public hearing", "comments on")


def stage(document):
    """"signed action", "proposed or under review", or "notice", from the document's own labels."""
    if document["type"] == "Presidential Document":
        return "signed action"
    label = (document["title"] + " " + (document.get("action") or "")).lower()
    if "notice of action" in label and "proposed" not in label:
        return "notice"
    if any(w in label for w in PROPOSAL_WORDS):
        return "proposed or under review"
    return "notice"


def document_citation(document, retrieved, part=None):
    """The citation of a document, naming the annex when the words cited are in one ("..., Annex I")."""
    annex = ", %s" % part if part and part != fedreg.BODY else ""
    return {"source": "Federal Register %s, %s%s" % (document["document_number"], document["title"], annex),
            "url": document["html_url"], "period": document["publication_date"], "retrieved": retrieved}


def searchable_parts(store, document):
    """(part name, text) of the body and each annex printed as text; annexes printed only as page images hold no
    words to search."""
    for part in store.document_parts[document["document_number"]]:
        if part["part"] != fedreg.IMAGE_ANNEX:
            yield part["part"], document["text"][part["char_start"]:part["char_end"]]


def where(quote):
    """" in Annex I" for a quote taken from an annex, "" for one from the body."""
    return " in %s" % quote["part"] if quote.get("part", fedreg.BODY) != fedreg.BODY else ""


def build(store):
    items = []
    retrieved = store.manifest["fedreg"]["retrieved"]
    for document in store.documents.values():
        for part, part_text in searchable_parts(store, document):
            citation = document_citation(document, retrieved, part)
            for text in passages(part_text):
                items.append({"title": document["title"], "text": text, "citation": citation,
                              "kind": "document", "stage": stage(document), "part": part,
                              "document": document["document_number"], "date": document["publication_date"]})
    for heading in store.headings:
        program = heading["program"]
        rate = heading["general"] or "no rate printed"
        items.append({"title": "%s %s" % (heading["htsno"], program["name"]),
                      "text": "HTS heading %s: %s. Rate: %s. Status: %s."
                              % (heading["htsno"], heading["description"].rstrip("."), rate.rstrip("."),
                                 program["status"]),
                      "citation": store.heading_citation(heading), "kind": "heading",
                      "stage": program["status"], "document": heading["htsno"], "date": ""})
    for program in store.programs:
        proof = program["evidence"][0]
        source = store.documents.get(proof["document"])
        if source is None:
            continue
        items.append({"title": program["name"],
                      "text": "%s (%s). Scope: %s. Status: %s. The document says%s: \"%s\". %s"
                              % (program["name"], program["authority"], program["scope"],
                                 program["status"], where(proof), proof["quote"], program["note"]),
                      "citation": document_citation(source, retrieved, proof.get("part")), "kind": "program",
                      "stage": program["status"], "document": program["id"], "date": source["publication_date"]})
    return items
