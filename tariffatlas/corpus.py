"""The passages the chatbot may answer from: stored documents, headings and reviewed statuses."""
from .retrieval import passages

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


def document_citation(document, retrieved):
    return {"source": "Federal Register %s, %s" % (document["document_number"], document["title"]),
            "url": document["html_url"], "period": document["publication_date"], "retrieved": retrieved}


def build(store):
    items = []
    retrieved = store.manifest["fedreg"]["retrieved"]
    for document in store.documents.values():
        citation = document_citation(document, retrieved)
        for text in passages(document["text"]):
            items.append({"title": document["title"], "text": text, "citation": citation,
                          "kind": "document", "stage": stage(document),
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
                      "text": "%s (%s). Scope: %s. Status: %s. The document says: \"%s\". %s"
                              % (program["name"], program["authority"], program["scope"],
                                 program["status"], proof["quote"], program["note"]),
                      "citation": document_citation(source, retrieved), "kind": "program",
                      "stage": program["status"], "document": program["id"], "date": source["publication_date"]})
    return items
