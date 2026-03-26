"""
rag_service.py — Retrieval-Augmented Generation service backed by Qdrant.

Architecture:
  - Two Qdrant collections:
      security_knowledge  — static knowledge base: OWASP, MITRE ATT&CK, CWE, NIST
      project_history     — dynamic: past threat analyses stored by the pipeline

  - Embeddings: sentence-transformers/all-MiniLM-L6-v2  (CPU-friendly, 384-dim)
    Falls back gracefully when sentence-transformers is not installed.

  - RAGService degrades gracefully when Qdrant is unavailable (returns empty
    context — pipeline continues without RAG augmentation).

  - Thread-safe: model is loaded once per process via module-level singleton.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("threat_analysis.rag")

# ─────────────────────────────────────────────────────────────────────────────
# Optional dependency guards
# ─────────────────────────────────────────────────────────────────────────────

HAS_QDRANT = False
try:
    from qdrant_client import QdrantClient  # type: ignore
    from qdrant_client.models import (  # type: ignore
        Distance,
        FieldCondition,
        Filter,
        MatchValue,
        PointStruct,
        VectorParams,
    )
    HAS_QDRANT = True
except ImportError:
    pass

HAS_SENTENCE_TRANSFORMERS = False
_embed_model = None  # module-level singleton

try:
    from sentence_transformers import SentenceTransformer  # type: ignore
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    pass

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

_DEFAULT_QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
_EMBED_MODEL_NAME = os.getenv("RAG_EMBED_MODEL", "all-MiniLM-L6-v2")
_EMBED_DIM = 384  # dimension for all-MiniLM-L6-v2
_COLLECTION_KNOWLEDGE = "security_knowledge"
_COLLECTION_HISTORY = "project_history"
_KB_DIR = Path(__file__).parent.parent / "knowledge"

# Lazy import to avoid circular deps — resolved at runtime
def _get_rag_sources():
    try:
        from app.core.rag_sources import (  # noqa: PLC0415
            get_all_sources, mark_ingested, reset_all_ingested_flags, get_source_by_id,
        )
        return get_all_sources, mark_ingested, reset_all_ingested_flags, get_source_by_id
    except ImportError:
        return None, None, None, None


# ─────────────────────────────────────────────────────────────────────────────
# Document model
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Document:
    """A retrievable knowledge chunk."""

    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    score: float = 0.0
    id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.id is None:
            self.id = hashlib.md5(self.text.encode()).hexdigest()


# ─────────────────────────────────────────────────────────────────────────────
# Embedding helper
# ─────────────────────────────────────────────────────────────────────────────

def _get_embed_model() -> Optional[Any]:
    """Lazy-load the sentence-transformers model (once per process)."""
    global _embed_model
    if _embed_model is not None:
        return _embed_model
    if not HAS_SENTENCE_TRANSFORMERS:
        logger.warning("[RAG] sentence-transformers not installed — RAG disabled")
        return None
    logger.info("[RAG] Loading embedding model: %s", _EMBED_MODEL_NAME)
    _embed_model = SentenceTransformer(_EMBED_MODEL_NAME)
    logger.info("[RAG] Embedding model loaded (%d-dim)", _EMBED_DIM)
    return _embed_model


def _embed(texts: List[str]) -> List[List[float]]:
    """Return embeddings as list-of-lists.  Returns empty if model unavailable."""
    model = _get_embed_model()
    if model is None:
        return [[] for _ in texts]
    vecs = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
    return vecs.tolist()


# ─────────────────────────────────────────────────────────────────────────────
# RAGService
# ─────────────────────────────────────────────────────────────────────────────


class RAGService:
    """
    Qdrant-backed RAG service.

    Usage::

        rag = RAGService()
        if rag.is_available():
            rag.ensure_collections()          # idempotent — call on startup
            rag.ingest_security_kb()           # one-time KB bootstrap
            docs = rag.query("SQL injection attack vector", top_k=5)
            context = rag.format_context(docs)
    """

    def __init__(self, qdrant_url: str = _DEFAULT_QDRANT_URL) -> None:
        self._url = qdrant_url
        self._client: Optional[Any] = None
        self._available: Optional[bool] = None
        logger.debug("[RAG] RAGService created, url=%s", qdrant_url)

    # ── Connectivity ──────────────────────────────────────────────────────

    def is_available(self) -> bool:
        """Return True if Qdrant is reachable and sentence-transformers loaded."""
        if not HAS_QDRANT or not HAS_SENTENCE_TRANSFORMERS:
            if self._available is not False:
                logger.warning(
                    "[RAG] Unavailable — qdrant_client=%s sentence_transformers=%s",
                    HAS_QDRANT, HAS_SENTENCE_TRANSFORMERS,
                )
            self._available = False
            return False

        if self._available is False:
            return False  # already confirmed down

        try:
            self._get_client().get_collections()
            self._available = True
            return True
        except Exception as exc:
            logger.warning("[RAG] Qdrant not reachable: %s", exc)
            self._available = False
            return False

    def _get_client(self) -> Any:
        if self._client is None:
            if not HAS_QDRANT:
                raise RuntimeError("qdrant-client package not installed")
            self._client = QdrantClient(url=self._url, timeout=10)
        return self._client

    # ── Collection management ─────────────────────────────────────────────

    def ensure_collections(self) -> None:
        """Create Qdrant collections if they don't already exist (idempotent)."""
        if not self.is_available():
            return
        client = self._get_client()
        existing = {c.name for c in client.get_collections().collections}

        for name in (_COLLECTION_KNOWLEDGE, _COLLECTION_HISTORY):
            if name not in existing:
                client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=_EMBED_DIM, distance=Distance.COSINE),
                )
                logger.info("[RAG] Created collection: %s", name)
            else:
                logger.debug("[RAG] Collection already exists: %s", name)

    def collection_count(self, collection: str) -> int:
        """Return point count for a collection, or 0 if unavailable."""
        if not self.is_available():
            return 0
        try:
            info = self._get_client().get_collection(collection)
            return info.points_count or 0
        except Exception:
            return 0

    # ── Ingestion ─────────────────────────────────────────────────────────

    def ingest_documents(
        self,
        documents: List[Document],
        collection: str = _COLLECTION_KNOWLEDGE,
        batch_size: int = 64,
    ) -> int:
        """
        Embed and upsert documents into `collection`.
        Returns number of documents ingested.
        """
        if not self.is_available():
            logger.warning("[RAG] ingest_documents: Qdrant not available — skip")
            return 0

        client = self._get_client()
        self.ensure_collections()

        ingested = 0
        for i in range(0, len(documents), batch_size):
            batch = documents[i : i + batch_size]
            texts = [d.text for d in batch]
            vectors = _embed(texts)
            if not vectors or not vectors[0]:
                logger.warning("[RAG] Embeddings unavailable — skipping batch")
                break

            points = [
                PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_DNS, doc.id or doc.text)),
                    vector=vec,
                    payload={"text": doc.text, **doc.metadata},
                )
                for doc, vec in zip(batch, vectors)
            ]
            client.upsert(collection_name=collection, points=points)
            ingested += len(batch)
            logger.debug("[RAG] Ingested batch %d — %d docs", i // batch_size, len(batch))

        logger.info("[RAG] ingest_documents: %d docs → %s", ingested, collection)
        return ingested

    def ingest_security_kb(self, force: bool = False) -> None:
        """
        Ingest enabled knowledge base sources into the `security_knowledge` collection.

        Behaviour:
          - Only ingests sources that are enabled in rag_sources_config.json.
          - Skips a source if it's already marked as ingested (unless force=True).
          - On first run (collection empty) all enabled sources are ingested.
          - Updates the ``ingested`` flag in rag_sources_config.json after success.
        """
        if not self.is_available():
            logger.warning("[RAG] ingest_security_kb: Qdrant not available — skip")
            return

        if not _KB_DIR.exists():
            logger.error("[RAG] Knowledge base directory not found: %s", _KB_DIR)
            return

        get_all_sources, mark_ingested, reset_all_ingested_flags, _ = _get_rag_sources()

        # Determine which sources to ingest
        if get_all_sources is not None:
            all_sources = get_all_sources()
            # On force, reset ingested flags so all enabled sources re-ingest
            if force and reset_all_ingested_flags is not None:
                reset_all_ingested_flags()
                all_sources = get_all_sources()  # reload after reset
            sources_to_ingest = [
                s for s in all_sources
                if s.get("enabled", False) and (force or not s.get("ingested", False))
            ]
        else:
            # Fallback: ingest all JSON files in KB dir (legacy behaviour)
            count = self.collection_count(_COLLECTION_KNOWLEDGE)
            if count > 0 and not force:
                logger.info("[RAG] security_knowledge already has %d docs — skip (force=False)", count)
                return
            sources_to_ingest = [
                {"id": p.stem, "filename": p.name}
                for p in sorted(_KB_DIR.glob("*.json"))
            ]

        if not sources_to_ingest:
            logger.info("[RAG] ingest_security_kb: no sources need ingestion (all up-to-date or disabled)")
            return

        total = 0
        for src in sources_to_ingest:
            kb_path = _KB_DIR / src["filename"]
            if src.get("type") == "folder":
                docs = _load_kb_folder(kb_path, src["id"])
            else:
                if not kb_path.exists():
                    logger.warning("[RAG] KB file not found, skipping: %s", src["filename"])
                    continue
                docs = _load_kb_file(kb_path)
            if not docs:
                logger.warning("[RAG] No docs loaded from %s", src["filename"])
                continue
            self.ingest_documents(docs, collection=_COLLECTION_KNOWLEDGE)
            total += len(docs)
            logger.info("[RAG] Ingested %d docs from %s (%s)", len(docs), src["filename"], src["id"])
            if mark_ingested is not None:
                mark_ingested(src["id"], True)

        logger.info("[RAG] Security KB ingestion complete — %d total docs ingested", total)

    def ingest_source(self, source_id: str) -> int:
        """
        Force-ingest a single knowledge source by ID into `security_knowledge`.
        Existing documents from this source are deleted first to avoid duplicates.
        Returns number of documents ingested.
        """
        if not self.is_available():
            logger.warning("[RAG] ingest_source: Qdrant not available")
            return 0

        _, mark_ingested, _, get_source_by_id = _get_rag_sources()
        if get_source_by_id is None:
            logger.error("[RAG] rag_sources module not available")
            return 0

        src = get_source_by_id(source_id)
        if src is None:
            logger.error("[RAG] ingest_source: unknown source_id %s", source_id)
            return 0

        kb_path = _KB_DIR / src["filename"]

        # Remove stale docs for this source to avoid duplicates
        self.delete_source_docs(source_id)

        if src.get("type") == "folder":
            docs = _load_kb_folder(kb_path, source_id)
        else:
            if not kb_path.exists():
                logger.error("[RAG] KB file not found: %s", src["filename"])
                return 0
            docs = _load_kb_file(kb_path)

        if not docs:
            logger.warning("[RAG] No docs loaded from %s", src["filename"])
            return 0

        n = self.ingest_documents(docs, collection=_COLLECTION_KNOWLEDGE)
        if mark_ingested is not None:
            mark_ingested(source_id, True)
        logger.info("[RAG] ingest_source: ingested %d docs for %s", n, source_id)
        return n

    def delete_source_docs(self, source_id: str) -> None:
        """
        Delete all Qdrant points whose ``source`` metadata field matches *source_id*.
        This enables clean re-ingestion without duplicate chunks.
        """
        if not self.is_available() or not HAS_QDRANT:
            return
        try:
            client = self._get_client()
            client.delete(
                collection_name=_COLLECTION_KNOWLEDGE,
                points_selector=Filter(
                    must=[FieldCondition(key="source", match=MatchValue(value=source_id))]
                ),
            )
            logger.info("[RAG] Deleted docs with source=%s from %s", source_id, _COLLECTION_KNOWLEDGE)
            # Reset the ingested flag so the source can be re-ingested
            _, _, _, _ = _get_rag_sources()
            try:
                from app.core.rag_sources import mark_ingested as _mi  # noqa: PLC0415
                _mi(source_id, False)
            except ImportError:
                pass
        except Exception as exc:
            logger.error("[RAG] delete_source_docs failed for %s: %s", source_id, exc)

    def ingest_threat_report(
        self,
        analysis_id: str,
        architecture_text: str,
        report_summary: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Index a completed threat analysis into `project_history` for
        future retrieval.  Called after analysis persistence.
        """
        if not self.is_available():
            return

        docs = [
            Document(
                text=f"Architecture:\n{architecture_text[:2000]}",
                metadata={"source": "project_history", "analysis_id": analysis_id, "chunk": "architecture", **(metadata or {})},
                id=f"{analysis_id}-arch",
            ),
            Document(
                text=f"Threat analysis summary:\n{report_summary[:2000]}",
                metadata={"source": "project_history", "analysis_id": analysis_id, "chunk": "summary", **(metadata or {})},
                id=f"{analysis_id}-summary",
            ),
        ]
        self.ingest_documents(docs, collection=_COLLECTION_HISTORY)
        logger.info("[RAG] Indexed analysis %s into project_history", analysis_id)

    # ── Project-scoped RAG ─────────────────────────────────────────────────

    def ingest_project_document(
        self,
        project_id: int,
        file_path: Path,
        label: str,
    ) -> int:
        """
        Load a file and ingest into project_history with project_id metadata.
        Returns the number of chunks ingested.
        """
        if not self.is_available():
            return 0

        source_id = f"project_{project_id}"
        docs = _load_file(file_path, source_id)
        if not docs:
            logger.warning("[RAG] No docs loaded from %s for project %d", file_path, project_id)
            return 0

        # Tag every chunk with project_id for filtering
        for doc in docs:
            doc.metadata["project_id"] = str(project_id)
            doc.metadata["doc_label"] = label

        n = self.ingest_documents(docs, collection=_COLLECTION_HISTORY)
        logger.info("[RAG] Ingested %d chunks from %s into project %d", n, label, project_id)
        return n

    def ingest_approved_analysis(
        self,
        project_id: int,
        analysis_id: str,
        architecture_text: str,
        report_summary: str,
    ) -> int:
        """
        Ingest an approved threat analysis into project-specific RAG.
        Returns number of chunks ingested.
        """
        if not self.is_available():
            return 0

        docs = [
            Document(
                text=f"Architecture:\n{architecture_text[:2000]}",
                metadata={
                    "source": "approved_analysis",
                    "project_id": str(project_id),
                    "analysis_id": analysis_id,
                    "doc_label": f"Threat Analysis: {analysis_id[:8]}",
                    "chunk": "architecture",
                },
                id=f"proj{project_id}-{analysis_id}-arch",
            ),
            Document(
                text=f"Threat analysis summary:\n{report_summary[:2000]}",
                metadata={
                    "source": "approved_analysis",
                    "project_id": str(project_id),
                    "analysis_id": analysis_id,
                    "doc_label": f"Threat Analysis: {analysis_id[:8]}",
                    "chunk": "summary",
                },
                id=f"proj{project_id}-{analysis_id}-summary",
            ),
        ]
        n = self.ingest_documents(docs, collection=_COLLECTION_HISTORY)
        logger.info("[RAG] Ingested approved analysis %s into project %d (%d chunks)", analysis_id, project_id, n)
        return n

    def ingest_approved_tc(
        self,
        project_id: int,
        tc_report_id: int,
        summary_text: str,
    ) -> int:
        """
        Ingest an approved test case report into project-specific RAG.
        Returns number of chunks ingested.
        """
        if not self.is_available():
            return 0

        chunks = _split_into_chunks(summary_text, _CHUNK_SIZE)
        docs = [
            Document(
                text=chunk,
                metadata={
                    "source": "approved_tc",
                    "project_id": str(project_id),
                    "tc_report_id": str(tc_report_id),
                    "doc_label": f"Test Cases: {tc_report_id}",
                    "chunk": f"tc-{i}",
                },
                id=f"proj{project_id}-tc{tc_report_id}-{i}",
            )
            for i, chunk in enumerate(chunks)
        ]
        n = self.ingest_documents(docs, collection=_COLLECTION_HISTORY)
        logger.info("[RAG] Ingested approved TC %d into project %d (%d chunks)", tc_report_id, project_id, n)
        return n

    def delete_project_docs(self, project_id: int) -> None:
        """Delete all Qdrant points for a project from project_history."""
        if not self.is_available() or not HAS_QDRANT:
            return
        try:
            client = self._get_client()
            client.delete(
                collection_name=_COLLECTION_HISTORY,
                points_selector=Filter(
                    must=[FieldCondition(key="project_id", match=MatchValue(value=str(project_id)))]
                ),
            )
            logger.info("[RAG] Deleted all docs for project %d from %s", project_id, _COLLECTION_HISTORY)
        except Exception as exc:
            logger.error("[RAG] delete_project_docs failed for project %d: %s", project_id, exc)

    def delete_single_project_doc(self, project_id: int, doc_label: str) -> None:
        """Delete Qdrant points for a specific document within a project."""
        if not self.is_available() or not HAS_QDRANT:
            return
        try:
            client = self._get_client()
            client.delete(
                collection_name=_COLLECTION_HISTORY,
                points_selector=Filter(
                    must=[
                        FieldCondition(key="project_id", match=MatchValue(value=str(project_id))),
                        FieldCondition(key="doc_label", match=MatchValue(value=doc_label)),
                    ]
                ),
            )
            logger.info("[RAG] Deleted doc '%s' for project %d", doc_label, project_id)
        except Exception as exc:
            logger.error("[RAG] delete_single_project_doc failed: %s", exc)

    def query_project(
        self,
        query_text: str,
        project_id: int,
        top_k: int = 5,
    ) -> List[Document]:
        """Query project_history filtered by project_id."""
        return self.query(
            query_text=query_text,
            collection=_COLLECTION_HISTORY,
            top_k=top_k,
            filter_metadata={"project_id": str(project_id)},
        )

    # ── Retrieval ─────────────────────────────────────────────────────────

    def query(
        self,
        query_text: str,
        collection: str = _COLLECTION_KNOWLEDGE,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, str]] = None,
    ) -> List[Document]:
        """
        Similarity search.  Returns up to `top_k` documents.
        Returns empty list if Qdrant unavailable.
        """
        if not self.is_available():
            logger.debug("[RAG] query: unavailable — returning empty")
            return []

        vectors = _embed([query_text])
        if not vectors or not vectors[0]:
            return []

        search_filter = None
        if filter_metadata:
            conditions = [
                FieldCondition(key=k, match=MatchValue(value=v))
                for k, v in filter_metadata.items()
            ]
            search_filter = Filter(must=conditions)

        try:
            results = self._get_client().search(
                collection_name=collection,
                query_vector=vectors[0],
                limit=top_k,
                query_filter=search_filter,
                with_payload=True,
            )
            docs = [
                Document(
                    text=hit.payload.get("text", ""),
                    metadata={k: v for k, v in hit.payload.items() if k != "text"},
                    score=hit.score,
                    id=str(hit.id),
                )
                for hit in results
            ]
            logger.debug("[RAG] query '%s…' → %d results", query_text[:50], len(docs))
            if len(docs) < 3:
                logger.warning("[RAG] Only %d results for query '%s…'", len(docs), query_text[:50])
            return docs
        except Exception as exc:
            logger.error("[RAG] query failed: %s", exc)
            return []

    def query_multi(
        self,
        queries: List[str],
        collection: str = _COLLECTION_KNOWLEDGE,
        top_k_per_query: int = 3,
    ) -> List[Document]:
        """
        Run multiple queries and return deduplicated results.
        Useful for pulling context from several component names / types.
        """
        seen_ids: set = set()
        all_docs: List[Document] = []

        for q in queries:
            for doc in self.query(q, collection=collection, top_k=top_k_per_query):
                if doc.id not in seen_ids:
                    seen_ids.add(doc.id)
                    all_docs.append(doc)

        # Sort by score descending
        all_docs.sort(key=lambda d: d.score, reverse=True)
        return all_docs

    # ── Formatting ────────────────────────────────────────────────────────

    @staticmethod
    def format_context(docs: List[Document], max_chars: int = 3000) -> str:
        """
        Format retrieved documents into a prompt-ready context block.
        Respects max_chars budget.
        """
        if not docs:
            return ""

        parts: List[str] = []
        total = 0
        for i, doc in enumerate(docs, start=1):
            source = doc.metadata.get("source", "")
            ref = doc.metadata.get("id", "")
            header = f"[{i}] {source} {ref}".strip()
            entry = f"{header}\n{doc.text}"
            if total + len(entry) > max_chars:
                remaining = max_chars - total
                if remaining > 100:
                    parts.append(entry[:remaining] + "…")
                break
            parts.append(entry)
            total += len(entry) + 1

        return "\n\n---\n\n".join(parts)


# ─────────────────────────────────────────────────────────────────────────────
# Knowledge-base file loader
# ─────────────────────────────────────────────────────────────────────────────

def _load_kb_file(path: Path) -> List[Document]:
    """
    Load a JSON knowledge base file into Document objects.

    Supported formats:
      - List of objects with "text" key (preferred)
      - List of objects with "title" + "description" (OWASP / CWE style)
      - Object with a key that maps to a list of the above
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("[RAG] Failed to load %s: %s", path, exc)
        return []

    items: List[Any] = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        # Try common wrapper keys
        for key in ("items", "entries", "data", "techniques", "weaknesses", "controls"):
            if key in data and isinstance(data[key], list):
                items = data[key]
                break
        if not items:
            # Fall back to all values
            items = list(data.values()) if data else []

    docs: List[Document] = []
    for item in items:
        if isinstance(item, str):
            docs.append(Document(text=item, metadata={"source": path.stem}))
            continue
        if not isinstance(item, dict):
            continue

        if "text" in item:
            text = item["text"]
        elif "title" in item and "description" in item:
            text = f"{item['title']}\n{item['description']}"
            if "mitigation" in item:
                text += f"\nMitigation: {item['mitigation']}"
            if "examples" in item:
                examples = item["examples"]
                if isinstance(examples, list):
                    text += "\nExamples: " + "; ".join(str(e) for e in examples[:3])
        elif "name" in item and "description" in item:
            text = f"{item['name']}\n{item['description']}"
        else:
            text = json.dumps(item)

        if not text.strip():
            continue

        metadata = {"source": path.stem}
        for meta_key in ("id", "cwe_id", "technique_id", "control_id", "category", "severity"):
            if meta_key in item:
                metadata[meta_key] = item[meta_key]

        docs.append(Document(text=text, metadata=metadata, id=item.get("id")))

    return docs


# ─────────────────────────────────────────────────────────────────────────────
# Multi-format document loaders (md, pdf, docx) + folder loader
# ─────────────────────────────────────────────────────────────────────────────

_CHUNK_SIZE = 1000  # target chars per chunk for non-JSON files


def _split_into_chunks(text: str, chunk_size: int = _CHUNK_SIZE) -> List[str]:
    """Split text into chunks at paragraph boundaries, respecting chunk_size."""
    paragraphs = text.split("\n\n")
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if current and len(current) + len(para) + 2 > chunk_size:
            chunks.append(current.strip())
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para

    if current.strip():
        chunks.append(current.strip())

    # Split any oversized chunks
    final: List[str] = []
    for chunk in chunks:
        while len(chunk) > chunk_size * 2:
            # Split at last space before limit
            split_at = chunk[:chunk_size].rfind(" ")
            if split_at <= 0:
                split_at = chunk_size
            final.append(chunk[:split_at].strip())
            chunk = chunk[split_at:].strip()
        if chunk:
            final.append(chunk)

    return final


def _load_markdown_file(path: Path, source_id: str) -> List[Document]:
    """Load a Markdown file into chunked Document objects."""
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:
        logger.error("[RAG] Failed to read markdown %s: %s", path, exc)
        return []

    if not text.strip():
        return []

    chunks = _split_into_chunks(text)
    return [
        Document(
            text=chunk,
            metadata={"source": source_id, "file": path.name, "chunk_index": i},
        )
        for i, chunk in enumerate(chunks)
    ]


def _load_pdf_file(path: Path, source_id: str) -> List[Document]:
    """Load a PDF file into Document objects (one per page, split if large)."""
    try:
        from pypdf import PdfReader  # noqa: PLC0415
    except ImportError:
        logger.error("[RAG] pypdf not installed — cannot load PDF files")
        return []

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        logger.error("[RAG] Failed to read PDF %s: %s", path, exc)
        return []

    docs: List[Document] = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = text.strip()
        if not text:
            continue

        if len(text) > _CHUNK_SIZE * 2:
            for i, chunk in enumerate(_split_into_chunks(text)):
                docs.append(Document(
                    text=chunk,
                    metadata={"source": source_id, "file": path.name, "page": page_num, "chunk_index": i},
                ))
        else:
            docs.append(Document(
                text=text,
                metadata={"source": source_id, "file": path.name, "page": page_num},
            ))

    return docs


def _load_docx_file(path: Path, source_id: str) -> List[Document]:
    """Load a DOCX file into chunked Document objects."""
    try:
        import docx  # noqa: PLC0415
    except ImportError:
        logger.error("[RAG] python-docx not installed — cannot load DOCX files")
        return []

    try:
        doc = docx.Document(str(path))
    except Exception as exc:
        logger.error("[RAG] Failed to read DOCX %s: %s", path, exc)
        return []

    text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
    if not text.strip():
        return []

    chunks = _split_into_chunks(text)
    return [
        Document(
            text=chunk,
            metadata={"source": source_id, "file": path.name, "chunk_index": i},
        )
        for i, chunk in enumerate(chunks)
    ]


_SUPPORTED_EXTENSIONS = {".json", ".md", ".pdf", ".docx"}


def _load_file(path: Path, source_id: str) -> List[Document]:
    """Dispatch to the correct loader based on file extension."""
    ext = path.suffix.lower()
    if ext == ".json":
        docs = _load_kb_file(path)
        # Ensure source metadata is set to the source_id (not just file stem)
        for doc in docs:
            doc.metadata["source"] = source_id
        return docs
    elif ext == ".md":
        return _load_markdown_file(path, source_id)
    elif ext == ".pdf":
        return _load_pdf_file(path, source_id)
    elif ext == ".docx":
        return _load_docx_file(path, source_id)
    else:
        logger.warning("[RAG] Unsupported file extension: %s", path)
        return []


def _load_kb_folder(folder_path: Path, source_id: str) -> List[Document]:
    """Load all supported files from a folder into Document objects."""
    if not folder_path.is_dir():
        logger.error("[RAG] Folder not found: %s", folder_path)
        return []

    all_docs: List[Document] = []
    for ext in sorted(_SUPPORTED_EXTENSIONS):
        for file_path in sorted(folder_path.glob(f"*{ext}")):
            docs = _load_file(file_path, source_id)
            if docs:
                logger.info("[RAG] Loaded %d docs from %s", len(docs), file_path.name)
                all_docs.extend(docs)

    return all_docs


# ─────────────────────────────────────────────────────────────────────────────
# Module-level singleton for production use
# ─────────────────────────────────────────────────────────────────────────────

_rag_service: Optional[RAGService] = None


def get_rag_service() -> RAGService:
    """Return the process-wide RAGService singleton (lazy-initialised)."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
