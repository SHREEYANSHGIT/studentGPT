from typing import Any, Dict, List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import Field

from retrieval.query_processor import QueryAnalysis, analyze_query
from retrieval.vector_store import (
    LocalSentenceTransformerEmbeddings,
    build_qdrant_filter,
    scroll_records,
    semantic_search,
)


def get_student_catalog(limit: int = 2000) -> List[Dict[str, Any]]:
    """
    Aggregates distinct student profiles from Qdrant payloads for query resolution,
    student record views, and dashboard analytics.
    """
    try:
        payloads = scroll_records(limit=limit)
    except Exception:
        return []

    students_map: Dict[str, Dict[str, Any]] = {}
    for p in payloads:
        sid = str(p.get("student_id", "UNKNOWN")).strip()
        key = sid if sid != "UNKNOWN" else f"NAME:{p.get('student_name', 'Unknown')}_{p.get('source_filename', '')}"

        if key not in students_map:
            students_map[key] = {
                "student_id": sid,
                "student_name": p.get("student_name", "Unknown"),
                "department": p.get("department", "Unknown"),
                "semester": p.get("semester", "Unknown"),
                "course": p.get("course", "Unknown"),
                "cgpa": p.get("cgpa"),
                "backlogs": p.get("backlogs"),
                "attendance": p.get("attendance"),
                "skills": set(p.get("skills") or []),
                "documents": set(),
                "document_types": set(),
                "last_upload": p.get("upload_timestamp", ""),
                "chunk_count": 0,
            }

        entry = students_map[key]
        entry["chunk_count"] += 1
        if p.get("source_filename"):
            entry["documents"].add(p["source_filename"])
        if p.get("document_type"):
            entry["document_types"].add(p["document_type"])
        if entry["student_name"] == "Unknown" and p.get("student_name", "Unknown") != "Unknown":
            entry["student_name"] = p["student_name"]
        if entry["department"] == "Unknown" and p.get("department", "Unknown") != "Unknown":
            entry["department"] = p["department"]
        if entry["semester"] == "Unknown" and p.get("semester", "Unknown") != "Unknown":
            entry["semester"] = p["semester"]
        if entry["cgpa"] is None and p.get("cgpa") is not None:
            entry["cgpa"] = p["cgpa"]
        if entry["backlogs"] is None and p.get("backlogs") is not None:
            entry["backlogs"] = p["backlogs"]
        if entry["attendance"] is None and p.get("attendance") is not None:
            entry["attendance"] = p["attendance"]
        if p.get("skills"):
            entry["skills"].update(p["skills"])
        if p.get("upload_timestamp", "") > entry["last_upload"]:
            entry["last_upload"] = p["upload_timestamp"]

    result = []
    for entry in students_map.values():
        entry["skills"] = sorted(entry["skills"])
        entry["documents"] = sorted(entry["documents"])
        entry["document_types"] = sorted(entry["document_types"])
        result.append(entry)

    return result


def _payload_to_document(payload: Dict[str, Any], score: float = 1.0) -> Document:
    content = payload.get("extracted_content", "")
    metadata = {k: v for k, v in payload.items() if k != "extracted_content"}
    metadata["score"] = round(float(score), 4)
    return Document(page_content=content, metadata=metadata)


def _matches_cgpa(val: Optional[float], op: Optional[str], threshold: Optional[float]) -> bool:
    if val is None or op is None or threshold is None:
        return False
    if op == "gt":
        return val > threshold
    if op == "gte":
        return val >= threshold
    if op == "lt":
        return val < threshold
    if op == "lte":
        return val <= threshold
    return False


def retrieve_relevant_documents(
    query: str,
    analysis: Optional[QueryAnalysis] = None,
    top_k: int = 5,
    filter_student_id: Optional[str] = None,
    filter_department: Optional[str] = None,
    filter_semester: Optional[str] = None,
    filter_doc_type: Optional[str] = None,
) -> List[Document]:
    """
    Hybrid RAG retriever combining:
    1. Structured metadata filtering & aggregation for numerical/ranking queries (CGPA, backlogs).
    2. Per-student targeted retrieval for specific IDs or multi-student comparisons.
    3. Semantic vector search with Qdrant payload filters.
    """
    if analysis is None:
        catalog = get_student_catalog()
        analysis = analyze_query(query, known_students=catalog)

    eff_dept = filter_department if (filter_department and filter_department != "ALL") else analysis.department
    eff_sem = filter_semester if (filter_semester and filter_semester != "ALL") else analysis.semester
    eff_doc_type = filter_doc_type if (filter_doc_type and filter_doc_type != "ALL") else None

    collected_docs: List[Document] = []
    seen_keys = set()

    def add_doc(payload: Dict[str, Any], score: float = 1.0) -> None:
        key = (
            payload.get("file_hash", ""),
            payload.get("student_id", ""),
            payload.get("row_index", 0),
            payload.get("chunk_index", 0),
            payload.get("extracted_content", "")[:60],
        )
        if key not in seen_keys:
            seen_keys.add(key)
            collected_docs.append(_payload_to_document(payload, score))

    embeddings_client = LocalSentenceTransformerEmbeddings()

    # ── Path 1: Structured Numerical / Ranking / Backlog Queries ─────────────
    if analysis.is_structured_query:
        q_filter = build_qdrant_filter(
            student_id=filter_student_id,
            department=eff_dept,
            semester=eff_sem,
            document_type=eff_doc_type,
        )
        all_payloads = scroll_records(qdrant_filter=q_filter, limit=2000)

        # Group payloads by student so each matching student is evaluated fairly
        student_chunks: Dict[str, List[Dict[str, Any]]] = {}
        for p in all_payloads:
            sid = str(p.get("student_id", "UNKNOWN"))
            student_chunks.setdefault(sid, []).append(p)

        matching_students: List[tuple[float, List[Dict[str, Any]]]] = []

        for sid, chunks in student_chunks.items():
            # Aggregate numeric attributes across chunks for this student
            cgpa_val = next((c.get("cgpa") for c in chunks if c.get("cgpa") is not None), None)
            backlog_val = next((c.get("backlogs") for c in chunks if c.get("backlogs") is not None), None)

            matched = True
            if analysis.cgpa_op and analysis.cgpa_threshold is not None:
                matched = _matches_cgpa(cgpa_val, analysis.cgpa_op, analysis.cgpa_threshold)

            if matched and analysis.has_backlogs is not None:
                if analysis.has_backlogs:
                    matched = (backlog_val is not None and backlog_val > 0)
                else:
                    matched = (backlog_val is not None and backlog_val == 0)

            if matched and analysis.sort_by_cgpa_desc:
                matched = cgpa_val is not None

            if matched:
                sort_key = float(cgpa_val) if cgpa_val is not None else -1.0
                matching_students.append((sort_key, chunks))

        if analysis.sort_by_cgpa_desc:
            matching_students.sort(key=lambda item: item[0], reverse=True)
            matching_students = matching_students[: max(top_k, 10)]

        for _, chunks in matching_students:
            # Include up to 2 chunks per matching student to keep context clean
            for ch in chunks[:2]:
                add_doc(ch, score=1.0)

        # If backlog query found nothing via integer field, also try semantic search for backlog mentions
        if analysis.has_backlogs is not None and not collected_docs:
            hits = semantic_search(
                query,
                top_k=max(top_k, 10),
                qdrant_filter=q_filter,
                embeddings_client=embeddings_client,
            )
            for p, sc in hits:
                add_doc(p, sc)

        if collected_docs:
            return collected_docs

    # ── Path 2: Specific Student(s) Identified (Single or Comparison) ────────
    target_ids = list(analysis.matched_student_ids)
    if filter_student_id and filter_student_id != "ALL" and filter_student_id not in target_ids:
        target_ids.insert(0, filter_student_id)

    if target_ids:
        per_student_limit = 15 if analysis.is_profile_summary else max(top_k, 6)
        for sid in target_ids:
            q_filter = build_qdrant_filter(
                student_id=sid,
                department=eff_dept,
                semester=eff_sem,
                document_type=eff_doc_type,
            )
            hits = semantic_search(
                query,
                top_k=per_student_limit,
                qdrant_filter=q_filter,
                embeddings_client=embeddings_client,
            )
            for p, sc in hits:
                add_doc(p, sc)

            # Ensure all chunks of that student are checked if semantic hits are few
            if len(hits) < 3:
                scrolled = scroll_records(qdrant_filter=q_filter, limit=per_student_limit)
                for p in scrolled:
                    add_doc(p, score=0.85)

        if collected_docs:
            return collected_docs

    # ── Path 3: General Semantic Similarity Search ───────────────────────────
    search_k = max(top_k, 12) if analysis.is_multi_student_discovery else top_k
    q_filter = build_qdrant_filter(
        student_id=filter_student_id,
        department=eff_dept,
        semester=eff_sem,
        document_type=eff_doc_type,
    )
    hits = semantic_search(
        query,
        top_k=search_k,
        qdrant_filter=q_filter,
        embeddings_client=embeddings_client,
    )
    for p, sc in hits:
        add_doc(p, sc)

    return collected_docs


class StudentQdrantRetriever(BaseRetriever):
    """LangChain BaseRetriever wrapping StudentGPT's hybrid Qdrant retrieval."""

    top_k: int = Field(default=5)
    filter_student_id: Optional[str] = Field(default=None)
    filter_department: Optional[str] = Field(default=None)
    filter_semester: Optional[str] = Field(default=None)
    filter_doc_type: Optional[str] = Field(default=None)

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        return retrieve_relevant_documents(
            query=query,
            top_k=self.top_k,
            filter_student_id=self.filter_student_id,
            filter_department=self.filter_department,
            filter_semester=self.filter_semester,
            filter_doc_type=self.filter_doc_type,
        )
