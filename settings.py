"""Shared configuration for every module, read from the .env file at the project root.

Variables already set in the shell win over the .env file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)


def env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip()


# Vector database (Qdrant). Leave QDRANT_URL empty to use an embedded local
# database stored on disk at QDRANT_LOCAL_PATH (no server, no account needed).
QDRANT_URL = env("QDRANT_URL")
QDRANT_API_KEY = env("QDRANT_API_KEY")
QDRANT_LOCAL_PATH = ROOT / env("QDRANT_LOCAL_PATH", "vector_db/.qdrant_local")
QDRANT_COLLECTION = env("QDRANT_COLLECTION", "research_docs")

# Embeddings (Voyage AI)
VOYAGE_API_KEY = env("VOYAGE_API_KEY")
VOYAGE_MODEL = env("VOYAGE_MODEL", "voyage-4-large")
VOYAGE_DIMENSION = int(env("VOYAGE_DIMENSION", "1024"))

# Knowledge graph (Neo4j)
NEO4J_URI = env("NEO4J_URI")
NEO4J_USERNAME = env("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = env("NEO4J_PASSWORD")
NEO4J_DATABASE = env("NEO4J_DATABASE", "neo4j")

# Web search (Tavily)
TAVILY_API_KEY = env("TAVILY_API_KEY")

# Files shared by the modules
DOC_LEDGER = ROOT / "vector_db" / "documents.json"
BOARD_FILE = ROOT / "pipeline" / "board.md"
NOTES_DIR = ROOT / "pipeline" / "notes"
WEB_LOG = NOTES_DIR / "web_log.jsonl"


def graph_configured() -> bool:
    return bool(NEO4J_URI and NEO4J_PASSWORD)
