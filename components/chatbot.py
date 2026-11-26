import html
import streamlit as st

from config import DEFAULT_GROQ_MODEL, get_config
from retrieval.rag_chain import generate_rag_response
from retrieval.retriever import get_student_catalog
from utils.ui import render_html, render_page_header

SUGGESTED_CARDS = [
    ("📊 CGPA Filter", "Which students have a CGPA above 8.0?"),
    ("🏆 Top Performers", "Show students with the highest CGPA."),
    ("💻 Certifications", "Find students who have completed Python-related certifications."),
    ("💼 Internships", "Show the details of students who have participated in internships."),
    ("⚠️ Backlogs Check", "Find students who have backlogs."),
    ("🔍 Student Lookup", "What is the CGPA of enrollment number 1024?"),
]


def _init_chat_state() -> None:
    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []
    if "total_queries" not in st.session_state:
        st.session_state["total_queries"] = 0
    if "pending_prompt" not in st.session_state:
        st.session_state["pending_prompt"] = None


def _render_sources(sources: list) -> None:
    if not sources:
        return
    with st.expander(f"📚 Source References ({len(sources)} retrieved chunk(s))"):
        for idx, src in enumerate(sources, start=1):
            fname = html.escape(str(src.get("filename", "Unknown")))
            sid = html.escape(str(src.get("student_id", "UNKNOWN")))
            sname = html.escape(str(src.get("student_name", "Unknown")))
            dept = html.escape(str(src.get("department", "Unknown")))
            score_pct = max(0, min(100, int(round(float(src.get("score", 0.0)) * 100))))
            excerpt = html.escape(str(src.get("excerpt", "")))
            ellipsis = "..." if len(src.get("excerpt", "")) >= 400 else ""

            render_html(
                f"""
                <div class="source-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                        <span style="font-weight:600; color:#F8FAFC;">{idx}. {fname}</span>
                        <span class="tag-pill">{score_pct}% relevance</span>
                    </div>
                    <div class="score-bar-track"><div class="score-bar-fill" style="width:{score_pct}%;"></div></div>
                    <div style="font-size:0.78rem; color:#94A3B8; margin-bottom:8px;">
                        ID: <code style="color:#93C5FD;">{sid}</code> &nbsp;•&nbsp;
                        Name: <strong style="color:#E2E8F0;">{sname}</strong> &nbsp;•&nbsp;
                        Dept: <code style="color:#C4B5FD;">{dept}</code>
                    </div>
                    <div style="font-size:0.82rem; color:#CBD5E1; line-height:1.45; white-space:pre-wrap;">{excerpt}{ellipsis}</div>
                </div>
                """
            )


def render_chatbot_page() -> None:
    """Renders the main conversational AI Assistant interface."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    _init_chat_state()
    active_model = get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL)

    render_page_header(
        badge="Conversational RAG Assistant",
        title="StudentGPT AI Assistant",
        subtitle="Ask natural-language questions about student biodata, CGPAs, marks, skills, internships, or comparisons.",
        right_pill=f"{active_model}",
    )

    # ── Retrieval Filter Bar & Clear Chat ────────────────────────────
    ctrl_col1, ctrl_col2 = st.columns([5, 1])
    with ctrl_col1:
        with st.expander("🎯 Filter Retrieval Scope (Student ID, Department, Semester, Doc Type)", expanded=False):
            try:
                catalog = get_student_catalog(limit=1000)
            except Exception:
                catalog = []

            student_ids = ["ALL"] + sorted({s["student_id"] for s in catalog if s.get("student_id") and s["student_id"] != "UNKNOWN"})
            depts = ["ALL"] + sorted({s["department"] for s in catalog if s.get("department") and s["department"] != "Unknown"})
            sems = ["ALL"] + sorted({str(s["semester"]) for s in catalog if s.get("semester") and s["semester"] != "Unknown"})
            doc_types = [
                "ALL",
                "Academic Record",
                "Resume / Biodata",
                "Certificate",
                "Internship Record",
                "Achievement",
                "Tabular Student Record",
            ]

            fc1, fc2, fc3, fc4, fc5 = st.columns(5)
            with fc1:
                filter_sid = st.selectbox("Student ID", options=student_ids)
            with fc2:
                filter_dept = st.selectbox("Department", options=depts)
            with fc3:
                filter_sem = st.selectbox("Semester", options=sems)
            with fc4:
                filter_doc = st.selectbox("Doc Type", options=doc_types)
            with fc5:
                default_k = int(get_config("TOP_K", "5") or 5)
                top_k = st.number_input("Top-K", min_value=1, max_value=20, value=default_k)
    with ctrl_col2:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state["chat_messages"] = []
            st.rerun()

    # ── Empty State Hero + Suggested Prompt Starter Grid ─────────────
    if not st.session_state["chat_messages"]:
        render_html(
            """
            <div class="empty-chat-hero">
                <div style="font-size:2rem; margin-bottom:6px;">🤖</div>
                <div style="font-family:'Plus Jakarta Sans',sans-serif; font-size:1.25rem; font-weight:700; color:#F8FAFC;">
                    Ask anything about your uploaded student records
                </div>
                <div style="color:#94A3B8; font-size:0.88rem; margin:6px 0 14px 0;">
                    Answers are strictly grounded in Qdrant Cloud vectors &amp; structured student metadata.
                </div>
                <div style="display:flex; justify-content:center; flex-wrap:wrap; gap:8px;">
                    <span class="tag-pill">✓ Exact CGPA &amp; Backlog Math</span>
                    <span class="tag-pill">✓ Multi-Student Table Comparisons</span>
                    <span class="tag-pill">✓ Session Follow-up Memory</span>
                </div>
            </div>
            """
        )
        st.markdown("#### 💡 Quick Prompt Starters")
        q_cols = st.columns(2)
        for idx, (category, suggestion) in enumerate(SUGGESTED_CARDS):
            with q_cols[idx % 2]:
                if st.button(f"{category} — {suggestion}", key=f"sugg_{idx}", use_container_width=True):
                    st.session_state["pending_prompt"] = suggestion
                    st.rerun()

    # ── Render Conversation History ──────────────────────────────────
    for msg in st.session_state["chat_messages"]:
        avatar = "🧑‍🏫" if msg["role"] == "user" else "🤖"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("sources"):
                _render_sources(msg["sources"])

    # ── Handle Input ─────────────────────────────────────────────────
    user_input = st.chat_input("Ask about student CGPA, marks, skills, internships, backlogs, or comparisons...")
    prompt = st.session_state.pop("pending_prompt", None) or user_input

    if prompt:
        st.session_state["chat_messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑‍🏫"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Searching student records & generating grounded answer..."):
                result = generate_rag_response(
                    question=prompt,
                    chat_history=st.session_state["chat_messages"][:-1],
                    top_k=int(top_k),
                    filter_student_id=None if filter_sid == "ALL" else filter_sid,
                    filter_department=None if filter_dept == "ALL" else filter_dept,
                    filter_semester=None if filter_sem == "ALL" else filter_sem,
                    filter_doc_type=None if filter_doc == "ALL" else filter_doc,
                )

            if result.get("error"):
                error_msg = f"⚠️ **Error:** {result['error']}\n\nPlease check your API keys and connection in **Admin Settings**."
                st.error(error_msg)
                st.session_state["chat_messages"].append({"role": "assistant", "content": error_msg, "sources": []})
            else:
                answer = result["answer"]
                sources = result.get("sources", [])
                st.markdown(answer)
                _render_sources(sources)
                st.session_state["total_queries"] += 1
                st.session_state["chat_messages"].append(
                    {"role": "assistant", "content": answer, "sources": sources}
                )
