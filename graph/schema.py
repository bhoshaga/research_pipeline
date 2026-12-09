"""The graph's vocabulary. Agents may only use these labels and relationship types.

A fixed vocabulary keeps the graph queryable: when every agent invents its own
relationship names the graph turns into noise (the main failure of letting an LLM
build a knowledge graph freely, per Qdrant's GraphRAG guide). New types are added
here, by a person, with a one-line meaning.
"""

LABELS = {
    "Document": "A source: law, regulation, guide, code, standard, paper, report, dataset or web page. "
                "id = vector_db doc_id, or web:<hash> for a URL.",
    "Chunk": "One chunk of a document in the vector database. id = the Qdrant point id (chunk_id).",
    "Provision": "A clause, section, table or article of a document. id = <doc_id>#<ref>, e.g. aci-349-13#9.2.1.",
    "Entity": "A thing the research talks about: organization, concept, material, structure, project, "
              "place, quantity. id = entity:<kind>:<slug>.",
    "Claim": "A statement an agent believes and can source: a finding, a calculation result or a challenge. "
             "id = C-xxxxxxxx. Carries status and confidence.",
    "Question": "A question from the board. id = the board id, e.g. Q-0007.",
}

# relationship type -> (meaning, evidence required?)
RELATIONSHIPS = {
    # structure (no evidence needed: they follow from ingestion or from the claim itself)
    "PART_OF": ("Chunk or Provision belongs to a Document; Provision belongs to a parent Provision", False),
    "EVIDENCED_BY": ("Provision text is in this Chunk", False),
    "ISSUED_BY": ("Document is issued or administered by an Entity (organization)", False),
    "ABOUT": ("Claim concerns this node", False),
    "ANSWERS": ("Claim answers (part of) this Question", False),
    "DEPENDS_ON": ("Claim holds only if this other Claim holds", False),
    "DERIVED_FROM": ("Claim was calculated or inferred from this other Claim", False),
    # evidence links of a claim
    "SUPPORTED_BY": ("Claim is backed by this Chunk / Document / Provision (quote on the edge)", False),
    "CONTRADICTED_BY": ("Claim is contradicted by this Chunk / Document / Provision (quote on the edge)", False),
    "CHALLENGES": ("A challenge Claim disputes this Claim", False),
    # between documents
    "AMENDS": ("Document changes the text of another Document", True),
    "SUPERSEDES": ("Document replaces another Document (newer edition, repeal)", True),
    "ENDORSES": ("Document accepts another Document, possibly with conditions (e.g. a regulatory guide endorsing a code)", True),
    "ADOPTS": ("Document makes another Document binding or adopts it as national text", True),
    "IMPLEMENTS": ("Document implements another (decree implementing an act)", True),
    "REFERENCES": ("Document or Provision points to another for content", True),
    # between provisions (and provisions and entities)
    "REQUIRES": ("Provision makes something mandatory", True),
    "PERMITS": ("Provision allows something", True),
    "PROHIBITS": ("Provision forbids something", True),
    "EXCLUDES": ("Provision places something outside its scope", True),
    "MODIFIES": ("Provision changes how another Provision applies (exception, supplement, replacement)", True),
    "APPLIES_TO": ("Provision applies to an Entity (structure type, material, situation)", True),
    "COUNTERPART_OF": ("Provisions of two documents address the same subject", True),
    "EQUIVALENT_TO": ("Provisions give the same result for the stated conditions", True),
    "STRICTER_THAN": ("Provision is more demanding than another for the stated conditions", True),
    "LESS_STRICT_THAN": ("Provision is less demanding than another for the stated conditions", True),
    "CONFLICTS_WITH": ("Provisions cannot both be met", True),
    # escape hatch: needs a `label` property naming the relation; promote recurring labels to real types
    "RELATED_TO": ("Any other relation, named in the `label` property", True),
}

CLAIM_STATUSES = ["proposed", "supported", "challenged", "refuted", "accepted", "superseded"]
CONFIDENCE = ["high", "medium", "low"]
ENTITY_KINDS = ["organization", "concept", "material", "structure", "project", "place", "person", "quantity", "other"]
DOCUMENT_KINDS = ["law", "regulation", "guide", "code", "standard", "paper", "report", "web", "dataset", "other"]

CONSTRAINTS = [
    "CREATE CONSTRAINT node_id IF NOT EXISTS FOR (n:Node) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX chunk_doc IF NOT EXISTS FOR (n:Chunk) ON (n.doc_id)",
    "CREATE INDEX claim_status IF NOT EXISTS FOR (n:Claim) ON (n.status)",
    "CREATE FULLTEXT INDEX node_text IF NOT EXISTS FOR (n:Document|Provision|Entity|Claim|Question) "
    "ON EACH [n.title, n.name, n.ref, n.summary, n.statement, n.text]",
]
