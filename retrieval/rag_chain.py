import re
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from config import DEFAULT_GROQ_MODEL, get_config
from retrieval.query_processor import QueryAnalysis, analyze_query
from retrieval.retriever import get_student_catalog, retrieve_relevant_documents
from utils.prompts import SYSTEM_RAG_PROMPT


def _strip_reasoning_tags(text: str) -> str:
    """Removes <think>...</think> reasoning blocks emitted by Qwen3 models if present."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return cleaned.strip()


def get_groq_llm(temperature: float = 0.1) -> ChatGroq:
    """Instantiates ChatGroq using active Admin Panel, Secrets, or .env configuration."""
    api_key = get_config("GROQ_API_KEY")
    model_name = get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL) or DEFAULT_GROQ_MODEL

    if not api_key:
        raise ValueError(
            "Groq API Key is missing. Please configure it in the Admin Settings panel, .env, or Streamlit secrets."
        )

    return ChatGroq(
        groq_api_key=api_key,
        model_name=model_name,
        temperature=temperature,
        max_tokens=2048,
    )


def test_groq_connection(api_key: str, model_name: str) -> Tuple[bool, str]:
    """Tests Groq API connectivity and model availability (used in Admin Panel)."""
    if not api_key or not api_key.strip():
        return False, "Groq API Key is required."
    if not model_name or not model_name.strip():
        return False, "Model name is required."

    try:
        llm = ChatGroq(
            groq_api_key=api_key.strip(),
            model_name=model_name.strip(),
            temperature=0.0,
            max_tokens=16,
        )
        resp = llm.invoke([HumanMessage(content="Reply with OK.")])
        content = _strip_reasoning_tags(str(resp.content))
        return True, f"Connected to Groq model '{model_name.strip()}'! Response: {content[:40]}"
    except Exception as exc:
        return False, f"Groq connection failed: {exc}"


def _contextualize_query(
    question: str,
    chat_history: List[Dict[str, str]],
    llm: Optional[ChatGroq] = None,
) -> str:
    """
    Rewrites pronoun-heavy follow-up questions into standalone retrieval queries
    using the last few turns of conversation memory.
    """
    if not chat_history:
        return question

    follow_up_markers = [
        "his", "her", "their", "them", "they", "he", "she", "its",
        "that student", "both", "those", "same student", "more about", "what about",
    ]
    q_lower = question.lower()
    needs_rewrite = any(re.search(rf"\b{m}\b", q_lower) for m in follow_up_markers) or len(question.split()) <= 5

    if not needs_rewrite or llm is None:
        return question

    recent_turns = chat_history[-4:]
    history_str = "\n".join(
        f"{turn.get('role', 'user').capitalize()}: {turn.get('content', '')[:400]}"
        for turn in recent_turns
    )

    rewrite_prompt = (
        "Given the conversation history below and the faculty's follow-up question, "
        "rewrite the follow-up question as a concise, standalone search query that explicitly includes "
        "any student names or enrollment numbers referenced earlier. Return ONLY the rewritten query.\n\n"
        f"History:\n{history_str}\n\n"
        f"Follow-up question: {question}\n"
        "Standalone query:"
    )

    try:
        resp = llm.invoke([HumanMessage(content=rewrite_prompt)])
        rewritten = _strip_reasoning_tags(str(resp.content)).strip(' "\n')
        return rewritten if rewritten else question
    except Exception:
        return question


def _format_context(docs: List[Document]) -> str:
    """Formats retrieved documents into clearly delimited passive student data blocks."""
    blocks: List[str] = []
    for idx, doc in enumerate(docs, start=1):
        meta = doc.metadata or {}
        src = meta.get("source_filename", "Unknown File")
        sid = meta.get("student_id", "UNKNOWN")
        sname = meta.get("student_name", "Unknown")
        dept = meta.get("department", "Unknown")
        sem = meta.get("semester", "Unknown")
        doc_type = meta.get("document_type", "Document")
        cgpa = meta.get("cgpa")
        backlogs = meta.get("backlogs")

        header_parts = [
            f"Record #{idx}",
            f"Source: {src}",
            f"Student ID: {sid}",
            f"Name: {sname}",
            f"Department: {dept}",
            f"Semester: {sem}",
            f"Type: {doc_type}",
        ]
        if cgpa is not None:
            header_parts.append(f"CGPA: {cgpa}")
        if backlogs is not None:
            header_parts.append(f"Backlogs: {backlogs}")

        blocks.append(
            f"<student_data {' | '.join(header_parts)}>\n"
            f"{doc.page_content}\n"
            "</student_data>"
        )
    return "\n\n".join(blocks)


def _extract_source_references(docs: List[Document]) -> List[Dict[str, Any]]:
    """Extracts structured source references for UI display."""
    sources: List[Dict[str, Any]] = []
    for doc in docs:
        meta = doc.metadata or {}
        sources.append(
            {
                "filename": meta.get("source_filename", "Unknown"),
                "student_id": meta.get("student_id", "UNKNOWN"),
                "student_name": meta.get("student_name", "Unknown"),
                "department": meta.get("department", "Unknown"),
                "semester": meta.get("semester", "Unknown"),
                "document_type": meta.get("document_type", "Unknown"),
                "chunk_index": meta.get("chunk_index", 0),
                "score": meta.get("score", 0.0),
                "excerpt": doc.page_content[:400],
            }
        )
    return sources


def generate_rag_response(
    question: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    top_k: int = 5,
    filter_student_id: Optional[str] = None,
    filter_department: Optional[str] = None,
    filter_semester: Optional[str] = None,
    filter_doc_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    End-to-end conversational RAG pipeline:
    1. Initialize Groq LLM
    2. Contextualize follow-up query with chat memory
    3. Analyze query & run hybrid Qdrant retrieval
    4. Generate strictly grounded response via Qwen / Groq
    5. Return answer + source references
    """
    chat_history = chat_history or []

    try:
        llm = get_groq_llm(temperature=0.1)
    except Exception as exc:
        return {
            "answer": "",
            "sources": [],
            "error": str(exc),
        }

    # Contextualize follow-up questions
    effective_query = _contextualize_query(question, chat_history, llm=llm)

    # Analyze query against known student records
    try:
        catalog = get_student_catalog()
        analysis: QueryAnalysis = analyze_query(effective_query, known_students=catalog)
        docs = retrieve_relevant_documents(
            query=effective_query,
            analysis=analysis,
            top_k=top_k,
            filter_student_id=filter_student_id,
            filter_department=filter_department,
            filter_semester=filter_semester,
            filter_doc_type=filter_doc_type,
        )
    except Exception as exc:
        return {
            "answer": "",
            "sources": [],
            "error": f"Retrieval failure: {exc}",
        }

    if not docs:
        return {
            "answer": "Sorry, this information is not available in the uploaded student records.",
            "sources": [],
            "effective_query": effective_query,
            "error": None,
        }

    context_str = _format_context(docs)
    prompt_text = SYSTEM_RAG_PROMPT.format(context=context_str, question=question)

    # Include short conversation summary for conversational continuity
    messages = []
    if chat_history:
        history_snippet = "\n".join(
            f"{m['role'].capitalize()}: {m['content'][:300]}"
            for m in chat_history[-4:]
            if m.get("content")
        )
        if history_snippet:
            messages.append(
                SystemMessage(
                    content=(
                        "Recent conversation context for continuity (still obey strict grounding rules):\n"
                        + history_snippet
                    )
                )
            )
    messages.append(HumanMessage(content=prompt_text))

    try:
        response = llm.invoke(messages)
        answer_text = _strip_reasoning_tags(str(response.content))
        if not answer_text:
            answer_text = "Sorry, this information is not available in the uploaded student records."

        return {
            "answer": answer_text,
            "sources": _extract_source_references(docs),
            "effective_query": effective_query,
            "error": None,
        }
    except Exception as exc:
        return {
            "answer": "",
            "sources": [],
            "error": f"Groq LLM error: {exc}",
        }
