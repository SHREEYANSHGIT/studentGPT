import os
import uuid
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import streamlit as st
from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    Range,
    VectorParams,
)

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

from config import COLLECTION_NAME, EMBEDDING_DIM, EMBEDDING_MODEL_NAME, get_config


@st.cache_resource(show_spinner="Loading local embedding model (all-MiniLM-L6-v2)...")
def load_sentence_transformer(model_name: str = EMBEDDING_MODEL_NAME) -> "SentenceTransformer":
    """Loads and caches the local SentenceTransformer model in memory (lazy-loaded to avoid startup watcher issues)."""
    os.environ.setdefault("USE_TF", "0")
    os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
    os.environ.setdefault("USE_TORCH", "1")
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name, device="cpu")


class LocalSentenceTransformerEmbeddings(Embeddings):
    """LangChain-compatible Embeddings wrapper around the single cached SentenceTransformer."""

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME):
        self.model = load_sentence_transformer(model_name)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        vectors = self.model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]

    def embed_query(self, text: str) -> List[float]:
        vec = self.model.encode(text, show_progress_bar=False, normalize_embeddings=True)
        return vec.tolist()


@st.cache_resource(show_spinner=False)
def _cached_qdrant_client(url: str, api_key: str) -> QdrantClient:
    """Caches QdrantClient keyed by (url, api_key) so Admin Panel changes take effect immediately."""
    return QdrantClient(url=url, api_key=api_key, timeout=30, check_compatibility=False)


def get_qdrant_credentials() -> Tuple[str, str, str]:
    """Returns (qdrant_url, qdrant_api_key, collection_name) from active config."""
    url = get_config("QDRANT_URL")
    api_key = get_config("QDRANT_API_KEY")
    collection = get_config("QDRANT_COLLECTION", COLLECTION_NAME) or COLLECTION_NAME
    return url, api_key, collection


def get_qdrant_client() -> QdrantClient:
    """Returns an authenticated QdrantClient instance or raises a clear ValueError."""
    url, api_key, _ = get_qdrant_credentials()
    if not url or not api_key:
        raise ValueError(
            "Qdrant URL or API Key is missing. Configure them in the Admin Settings panel, .env, or Streamlit secrets."
        )
    return _cached_qdrant_client(url, api_key)


def ensure_collection_exists(
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
) -> str:
    """
    Ensures the Qdrant collection and required payload indexes exist.
    Payload indexes are required on Qdrant Cloud for metadata and numeric filtering.
    """
    if client is None:
        client = get_qdrant_client()
    if collection_name is None:
        _, _, collection_name = get_qdrant_credentials()

    existing = [c.name for c in client.get_collections().collections]
    if collection_name not in existing:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )

    # Ensure payload indexes exist for filtering & numerical queries
    index_specs = [
        ("student_id", PayloadSchemaType.KEYWORD),
        ("student_name", PayloadSchemaType.TEXT),
        ("department", PayloadSchemaType.KEYWORD),
        ("semester", PayloadSchemaType.KEYWORD),
        ("document_type", PayloadSchemaType.KEYWORD),
        ("source_filename", PayloadSchemaType.KEYWORD),
        ("file_hash", PayloadSchemaType.KEYWORD),
        ("cgpa", PayloadSchemaType.FLOAT),
        ("backlogs", PayloadSchemaType.INTEGER),
        ("attendance", PayloadSchemaType.FLOAT),
    ]
    for field_name, schema_type in index_specs:
        try:
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=schema_type,
            )
        except Exception:
            # Index likely already exists; safe to proceed
            pass

    return collection_name


def check_duplicate_file(
    file_hash: str,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
) -> bool:
    """Checks if a document with the exact SHA-256 hash already exists in Qdrant."""
    if not file_hash:
        return False
    if client is None:
        client = get_qdrant_client()
    if collection_name is None:
        _, _, collection_name = get_qdrant_credentials()

    existing = [c.name for c in client.get_collections().collections]
    if collection_name not in existing:
        return False

    points, _ = client.scroll(
        collection_name=collection_name,
        scroll_filter=Filter(
            must=[FieldCondition(key="file_hash", match=MatchValue(value=file_hash))]
        ),
        limit=1,
        with_payload=False,
        with_vectors=False,
    )
    return len(points) > 0


def upsert_chunk_records(
    chunks: List[Dict[str, Any]],
    embeddings_client: Optional[LocalSentenceTransformerEmbeddings] = None,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
    batch_size: int = 64,
) -> int:
    """Generates embeddings for chunks and upserts them into Qdrant in batches."""
    if not chunks:
        return 0

    if client is None:
        client = get_qdrant_client()
    collection_name = ensure_collection_exists(client, collection_name)

    if embeddings_client is None:
        embeddings_client = LocalSentenceTransformerEmbeddings()

    texts = [c["extracted_content"] for c in chunks]
    vectors = embeddings_client.embed_documents(texts)

    points: List[PointStruct] = []
    for chunk, vector in zip(chunks, vectors):
        unique_key = (
            f"{chunk.get('file_hash', '')}_"
            f"{chunk.get('student_id', 'UNKNOWN')}_"
            f"{chunk.get('row_index', 0)}_"
            f"{chunk.get('chunk_index', 0)}"
        )
        point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, unique_key))
        points.append(PointStruct(id=point_id, vector=vector, payload=chunk))

    for start in range(0, len(points), batch_size):
        batch = points[start : start + batch_size]
        client.upsert(collection_name=collection_name, points=batch, wait=True)

    return len(points)


def scroll_records(
    qdrant_filter: Optional[Filter] = None,
    limit: int = 2000,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Scrolls stored chunk payloads from Qdrant (without vectors)."""
    if client is None:
        client = get_qdrant_client()
    if collection_name is None:
        _, _, collection_name = get_qdrant_credentials()

    existing = [c.name for c in client.get_collections().collections]
    if collection_name not in existing:
        return []

    collected: List[Dict[str, Any]] = []
    offset = None

    while len(collected) < limit:
        batch_limit = min(200, limit - len(collected))
        points, next_offset = client.scroll(
            collection_name=collection_name,
            scroll_filter=qdrant_filter,
            limit=batch_limit,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for pt in points:
            if pt.payload:
                collected.append(pt.payload)
        if next_offset is None or not points:
            break
        offset = next_offset

    return collected


def semantic_search(
    query_text: str,
    top_k: int = 5,
    qdrant_filter: Optional[Filter] = None,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
    embeddings_client: Optional[LocalSentenceTransformerEmbeddings] = None,
) -> List[Tuple[Dict[str, Any], float]]:
    """Performs semantic vector search in Qdrant and returns (payload, score) tuples."""
    if client is None:
        client = get_qdrant_client()
    if collection_name is None:
        _, _, collection_name = get_qdrant_credentials()

    existing = [c.name for c in client.get_collections().collections]
    if collection_name not in existing:
        return []

    if embeddings_client is None:
        embeddings_client = LocalSentenceTransformerEmbeddings()

    query_vector = embeddings_client.embed_query(query_text)

    if hasattr(client, "query_points"):
        response = client.query_points(
            collection_name=collection_name,
            query=query_vector,
            query_filter=qdrant_filter,
            limit=top_k,
            with_payload=True,
        )
        hits = response.points
    else:
        hits = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            query_filter=qdrant_filter,
            limit=top_k,
            with_payload=True,
        )

    results: List[Tuple[Dict[str, Any], float]] = []
    for hit in hits:
        payload = hit.payload or {}
        score = float(getattr(hit, "score", 0.0) or 0.0)
        results.append((payload, score))
    return results


def build_qdrant_filter(
    student_id: Optional[str] = None,
    department: Optional[str] = None,
    semester: Optional[str] = None,
    document_type: Optional[str] = None,
    min_cgpa: Optional[float] = None,
    max_cgpa: Optional[float] = None,
    min_backlogs: Optional[int] = None,
    exact_backlogs: Optional[int] = None,
) -> Optional[Filter]:
    """Builds a Qdrant Filter object from provided metadata and numeric constraints."""
    conditions: List[FieldCondition] = []

    if student_id and student_id not in ("ALL", "UNKNOWN"):
        conditions.append(FieldCondition(key="student_id", match=MatchValue(value=str(student_id).strip())))
    if department and department not in ("ALL", "Unknown"):
        conditions.append(FieldCondition(key="department", match=MatchValue(value=str(department).strip())))
    if semester and semester not in ("ALL", "Unknown"):
        conditions.append(FieldCondition(key="semester", match=MatchValue(value=str(semester).strip())))
    if document_type and document_type not in ("ALL", "All"):
        conditions.append(FieldCondition(key="document_type", match=MatchValue(value=str(document_type).strip())))

    if min_cgpa is not None or max_cgpa is not None:
        conditions.append(
            FieldCondition(
                key="cgpa",
                range=Range(
                    gte=min_cgpa if min_cgpa is not None else None,
                    lte=max_cgpa if max_cgpa is not None else None,
                ),
            )
        )

    if min_backlogs is not None:
        conditions.append(FieldCondition(key="backlogs", range=Range(gte=min_backlogs)))
    if exact_backlogs is not None:
        conditions.append(FieldCondition(key="backlogs", match=MatchValue(value=exact_backlogs)))

    return Filter(must=conditions) if conditions else None


def delete_records_by_file_hash(file_hash: str) -> bool:
    """Deletes all vector chunks associated with a specific uploaded file hash."""
    client = get_qdrant_client()
    _, _, collection_name = get_qdrant_credentials()
    client.delete(
        collection_name=collection_name,
        points_selector=Filter(
            must=[FieldCondition(key="file_hash", match=MatchValue(value=file_hash))]
        ),
        wait=True,
    )
    return True


def test_qdrant_connection(url: str, api_key: str, collection_name: str) -> Tuple[bool, str]:
    """Tests Qdrant connectivity and reports collection status (used in Admin Panel)."""
    if not url or not api_key:
        return False, "Qdrant URL and API Key are required."
    try:
        client = QdrantClient(url=url.strip(), api_key=api_key.strip(), timeout=15, check_compatibility=False)
        collections = client.get_collections().collections
        names = [c.name for c in collections]
        if collection_name in names:
            info = client.get_collection(collection_name)
            count = getattr(info, "points_count", 0)
            return True, f"Connected! Collection '{collection_name}' is ready ({count} vectors)."
        return True, f"Connected to Qdrant Cloud! Collection '{collection_name}' will be created on first upload."
    except Exception as exc:
        return False, f"Qdrant connection failed: {exc}"
