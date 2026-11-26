from typing import Any, Dict, List

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    from langchain.text_splitter import RecursiveCharacterTextSplitter

from config import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE


def chunk_document_text(
    text: str,
    metadata: Dict[str, Any],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> List[Dict[str, Any]]:
    """
    Splits cleaned document text into overlapping chunks and attaches
    complete structured student metadata to each chunk payload.
    """
    if not text or not text.strip():
        return []

    chunk_size = max(150, int(chunk_size))
    chunk_overlap = max(0, min(int(chunk_overlap), chunk_size // 2))

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " | ", " ", ""],
        length_function=len,
    )

    raw_chunks = splitter.split_text(text)
    chunk_records: List[Dict[str, Any]] = []

    # Prefix contextual header to each chunk so vector search retains student identity
    student_id = metadata.get("student_id", "UNKNOWN")
    student_name = metadata.get("student_name", "Unknown")
    department = metadata.get("department", "Unknown")
    semester = metadata.get("semester", "Unknown")
    header = f"[Student ID: {student_id} | Name: {student_name} | Dept: {department} | Sem: {semester}]\n"

    for idx, chunk_text in enumerate(raw_chunks):
        enriched_text = chunk_text if chunk_text.startswith("[Student ID:") else f"{header}{chunk_text}"
        payload = {
            **metadata,
            "chunk_index": idx,
            "total_chunks": len(raw_chunks),
            "extracted_content": enriched_text,
        }
        chunk_records.append(payload)

    return chunk_records
