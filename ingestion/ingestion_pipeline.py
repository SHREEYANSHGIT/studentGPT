from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from config import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE
from ingestion.chunking import chunk_document_text
from ingestion.document_loader import load_document
from ingestion.metadata_extractor import extract_metadata_from_row, extract_metadata_from_text
from ingestion.text_cleaner import clean_text
from retrieval.vector_store import (
    LocalSentenceTransformerEmbeddings,
    check_duplicate_file,
    ensure_collection_exists,
    get_qdrant_client,
    upsert_chunk_records,
)
from utils.helpers import compute_file_hash, get_current_timestamp
from utils.validators import validate_uploaded_file


@dataclass
class IngestionResult:
    success: bool
    filename: str
    file_hash: str = ""
    is_duplicate: bool = False
    students_processed: int = 0
    chunks_created: int = 0
    extracted_metadata: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    error: str = ""


def ingest_uploaded_file(
    uploaded_file,
    override_student_id: Optional[str] = None,
    override_student_name: Optional[str] = None,
    override_department: Optional[str] = None,
    override_semester: Optional[str] = None,
    override_doc_type: Optional[str] = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    skip_duplicates: bool = True,
    progress_callback: Optional[Callable[[str, float], None]] = None,
) -> IngestionResult:
    """
    Full RAG ingestion pipeline:
    Validate -> Hash & Duplicate Check -> Extract Text -> Clean -> Extract Metadata -> Chunk -> Embed -> Upsert to Qdrant.
    """
    filename = getattr(uploaded_file, "name", "unknown_file")

    def notify(msg: str, pct: float) -> None:
        if progress_callback:
            progress_callback(msg, pct)

    # 1. File validation
    notify("Validating file...", 0.1)
    is_valid, val_msg = validate_uploaded_file(uploaded_file)
    if not is_valid:
        return IngestionResult(success=False, filename=filename, error=val_msg)

    try:
        file_bytes = uploaded_file.getvalue()
        file_hash = compute_file_hash(file_bytes)
    except Exception as exc:
        return IngestionResult(success=False, filename=filename, error=f"Failed to read file bytes: {exc}")

    # 2. Check Qdrant connection & duplicate hash
    notify("Connecting to Qdrant & checking duplicates...", 0.2)
    try:
        client = get_qdrant_client()
        collection_name = ensure_collection_exists(client)
        if skip_duplicates and check_duplicate_file(file_hash, client=client, collection_name=collection_name):
            return IngestionResult(
                success=False,
                filename=filename,
                file_hash=file_hash,
                is_duplicate=True,
                error="Duplicate document detected (same content hash already exists in Qdrant).",
            )
    except Exception as exc:
        return IngestionResult(success=False, filename=filename, file_hash=file_hash, error=f"Qdrant error: {exc}")

    # 3. Document extraction
    notify("Extracting text and records...", 0.35)
    try:
        loaded = load_document(filename, file_bytes)
    except Exception as exc:
        return IngestionResult(success=False, filename=filename, file_hash=file_hash, error=f"Extraction failed: {exc}")

    if not loaded.raw_text.strip():
        return IngestionResult(
            success=False,
            filename=filename,
            file_hash=file_hash,
            warnings=loaded.warnings,
            error="No readable text could be extracted from the uploaded document.",
        )

    # 4. Text cleaning, metadata extraction & chunking
    notify("Cleaning text, extracting student metadata & chunking...", 0.55)
    upload_ts = get_current_timestamp()
    all_chunks: List[Dict[str, Any]] = []
    student_ids_seen = set()
    primary_meta: Dict[str, Any] = {}

    # Tabular files (CSV/XLSX) with multiple rows are split per student row when no single student override forces single mode,
    # or even with rows: each row preserves individual student metadata while inheriting fallback dept/sem if missing.
    if loaded.is_tabular and len(loaded.rows) > 1:
        for row_idx, row in enumerate(loaded.rows):
            row_text, row_meta = extract_metadata_from_row(
                row=row,
                filename=filename,
                fallback_student_id=override_student_id,
                fallback_department=override_department,
                fallback_semester=override_semester,
                fallback_doc_type=override_doc_type,
            )
            cleaned_row = clean_text(row_text)
            if not cleaned_row:
                continue

            full_meta = {
                **row_meta,
                "source_filename": filename,
                "upload_timestamp": upload_ts,
                "file_hash": file_hash,
                "row_index": row_idx,
            }
            if not primary_meta:
                primary_meta = full_meta
            student_ids_seen.add(full_meta.get("student_id", "UNKNOWN"))

            row_chunks = chunk_document_text(
                cleaned_row,
                metadata=full_meta,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
            all_chunks.extend(row_chunks)
    else:
        cleaned_text = clean_text(loaded.raw_text)
        meta = extract_metadata_from_text(
            text=cleaned_text,
            filename=filename,
            override_student_id=override_student_id,
            override_student_name=override_student_name,
            override_department=override_department,
            override_semester=override_semester,
            override_doc_type=override_doc_type,
        )
        full_meta = {
            **meta,
            "source_filename": filename,
            "upload_timestamp": upload_ts,
            "file_hash": file_hash,
            "row_index": 0,
        }
        primary_meta = full_meta
        student_ids_seen.add(full_meta.get("student_id", "UNKNOWN"))
        all_chunks = chunk_document_text(
            cleaned_text,
            metadata=full_meta,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    if not all_chunks:
        return IngestionResult(
            success=False,
            filename=filename,
            file_hash=file_hash,
            warnings=loaded.warnings,
            error="Document produced 0 text chunks after cleaning.",
        )

    # 5. Generate local embeddings & upsert to Qdrant
    notify("Generating local embeddings & uploading to Qdrant...", 0.8)
    try:
        embeddings_client = LocalSentenceTransformerEmbeddings()
        uploaded_count = upsert_chunk_records(
            chunks=all_chunks,
            embeddings_client=embeddings_client,
            client=client,
            collection_name=collection_name,
        )
    except Exception as exc:
        return IngestionResult(
            success=False,
            filename=filename,
            file_hash=file_hash,
            warnings=loaded.warnings,
            error=f"Vector storage error: {exc}",
        )

    notify("Completed!", 1.0)
    return IngestionResult(
        success=True,
        filename=filename,
        file_hash=file_hash,
        students_processed=len(student_ids_seen),
        chunks_created=uploaded_count,
        extracted_metadata=primary_meta,
        warnings=loaded.warnings,
    )
