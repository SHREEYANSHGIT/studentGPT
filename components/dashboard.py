import html
import pandas as pd
import streamlit as st

from retrieval.retriever import get_student_catalog
from retrieval.vector_store import build_qdrant_filter, delete_records_by_file_hash, scroll_records
from utils.ui import render_html, render_kpi_cards, render_page_header, render_section_header


def render_overview_page() -> None:
    """Renders the Overview dashboard with live Qdrant stats and recent uploads."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    render_page_header(
        badge="Knowledge Base Overview",
        title="Department Data Hub",
        subtitle="Live metrics computed directly from uploaded student records stored in Qdrant Cloud.",
    )

    try:
        payloads = scroll_records(limit=2000)
        students = get_student_catalog(limit=2000)
    except Exception as exc:
        st.warning(f"Could not fetch live records from Qdrant Cloud: {exc}")
        st.info("Visit **⚙️ Admin Settings** in the sidebar to verify your Qdrant URL and API Key.")
        return

    docs_map = {}
    for p in payloads:
        fhash = p.get("file_hash") or p.get("source_filename", "unknown")
        if fhash not in docs_map:
            docs_map[fhash] = {
                "Filename": p.get("source_filename", "Unknown"),
                "Document Type": p.get("document_type", "Unknown"),
                "Upload Timestamp": p.get("upload_timestamp", ""),
                "Students": set(),
                "Chunks": 0,
                "file_hash": fhash,
            }
        docs_map[fhash]["Chunks"] += 1
        sid = p.get("student_id", "UNKNOWN")
        if sid != "UNKNOWN":
            docs_map[fhash]["Students"].add(sid)

    total_students = len([s for s in students if s["student_id"] != "UNKNOWN"]) or len(students)
    total_docs = len(docs_map)
    total_records = len(payloads)
    total_queries = st.session_state.get("total_queries", 0)

    render_kpi_cards(
        [
            {"label": "Total Students", "value": total_students, "hint": "Distinct profiles indexed", "icon": "🎓", "accent": "blue"},
            {"label": "Documents", "value": total_docs, "hint": "Unique files ingested", "icon": "📁", "accent": "violet"},
            {"label": "Vector Records", "value": total_records, "hint": "Semantic chunks in Qdrant", "icon": "🧩", "accent": "cyan"},
            {"label": "Session Queries", "value": total_queries, "hint": "AI questions answered", "icon": "⚡", "accent": "emerald"},
        ]
    )

    with st.container(border=True):
        st.markdown("### 📁 Recently Uploaded Documents")

        if not docs_map:
            st.info("No documents uploaded yet. Go to **📤 Upload Documents** in the sidebar to ingest student records.")
            return

        doc_rows = []
        for item in docs_map.values():
            doc_rows.append(
                {
                    "Filename": item["Filename"],
                    "Document Type": item["Document Type"],
                    "Students Linked": len(item["Students"]) if item["Students"] else 1,
                    "Chunks Stored": item["Chunks"],
                    "Uploaded At": item["Upload Timestamp"],
                    "File Hash": item["file_hash"],
                }
            )

        df_docs = pd.DataFrame(doc_rows).sort_values(by="Uploaded At", ascending=False)
        st.dataframe(
            df_docs[["Filename", "Document Type", "Students Linked", "Chunks Stored", "Uploaded At"]],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("🗑️ Manage / Remove Uploaded Document"):
            selected_doc = st.selectbox(
                "Select a document to remove from Qdrant:",
                options=df_docs["Filename"].tolist(),
            )
            if selected_doc:
                match_row = df_docs[df_docs["Filename"] == selected_doc].iloc[0]
                target_hash = match_row["File Hash"]
                if st.button(f"Delete '{selected_doc}' from Knowledge Base", type="secondary"):
                    try:
                        delete_records_by_file_hash(target_hash)
                        st.success(f"Removed '{selected_doc}' from Qdrant Cloud.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Deletion failed: {exc}")


def render_student_records_page() -> None:
    """Renders the Student Records browser, search filter, and detailed student profile viewer."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    render_page_header(
        badge="Student Directory",
        title="Student Records & Profiles",
        subtitle="Search, filter, and inspect structured academic metrics, skills, and source chunks.",
    )

    try:
        students = get_student_catalog(limit=2000)
    except Exception as exc:
        st.warning(f"Unable to connect to Qdrant Cloud: {exc}")
        return

    if not students:
        st.info("No student records found yet. Upload student PDFs, DOCX, CSV, or XLSX files to populate this directory.")
        return

    # Filters Bar
    with st.container(border=True):
        f1, f2, f3 = st.columns([2.2, 1, 1])
        with f1:
            search_q = st.text_input("🔍 Search by Student ID, Name, or Skill", placeholder="e.g., 1024, Rahul, Python...")
        with f2:
            depts = ["ALL"] + sorted({s["department"] for s in students if s.get("department")})
            sel_dept = st.selectbox("Department", options=depts)
        with f3:
            sems = ["ALL"] + sorted({str(s["semester"]) for s in students if s.get("semester")})
            sel_sem = st.selectbox("Semester", options=sems)

    filtered = []
    for s in students:
        if sel_dept != "ALL" and s.get("department") != sel_dept:
            continue
        if sel_sem != "ALL" and str(s.get("semester")) != sel_sem:
            continue
        if search_q.strip():
            q = search_q.strip().lower()
            haystack = " ".join(
                [
                    str(s.get("student_id", "")),
                    str(s.get("student_name", "")),
                    str(s.get("department", "")),
                    " ".join(s.get("skills", [])),
                    " ".join(s.get("documents", [])),
                ]
            ).lower()
            if q not in haystack:
                continue
        filtered.append(s)

    st.caption(f"Showing **{len(filtered)}** matching student record(s)")
    if not filtered:
        st.info("No matching students found for the selected filters.")
        return

    table_data = [
        {
            "Enrollment ID": s["student_id"],
            "Student Name": s["student_name"],
            "Department": s["department"],
            "Semester": s["semester"],
            "CGPA": s["cgpa"] if s["cgpa"] is not None else "N/A",
            "Backlogs": s["backlogs"] if s["backlogs"] is not None else "N/A",
            "Documents": len(s["documents"]),
            "Skills": ", ".join(s["skills"][:5]) if s["skills"] else "—",
        }
        for s in filtered
    ]
    st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)

    render_section_header("🪪 Student Profile Inspector", "Live Qdrant Profile")
    label_map = {f"{s['student_id']} — {s['student_name']} ({s['department']})": s for s in filtered}
    selected_label = st.selectbox("Select Student to Inspect", options=list(label_map.keys()))

    if selected_label:
        stu = label_map[selected_label]
        name_safe = html.escape(str(stu.get("student_name", "Unknown")))
        sid_safe = html.escape(str(stu.get("student_id", "UNKNOWN")))
        dept_safe = html.escape(str(stu.get("department", "Unknown")))
        sem_safe = html.escape(str(stu.get("semester", "Unknown")))
        course_safe = html.escape(str(stu.get("course", "Unknown")))
        initials = "".join(w[0].upper() for w in stu.get("student_name", "S").split()[:2]) or "S"

        cgpa_val = stu.get("cgpa")
        cgpa_badge = (
            f'<span class="tag-pill" style="background:rgba(16,185,129,0.16); border-color:rgba(16,185,129,0.4); color:#6EE7B7;">CGPA {cgpa_val}</span>'
            if cgpa_val is not None
            else '<span class="tag-pill">CGPA N/A</span>'
        )
        bk_val = stu.get("backlogs")
        if bk_val is None:
            bk_badge = '<span class="tag-pill">Backlogs N/A</span>'
        elif bk_val == 0:
            bk_badge = '<span class="tag-pill" style="background:rgba(16,185,129,0.14); border-color:rgba(16,185,129,0.35); color:#6EE7B7;">✓ 0 Backlogs</span>'
        else:
            bk_badge = f'<span class="tag-pill" style="background:rgba(245,158,11,0.16); border-color:rgba(245,158,11,0.45); color:#FCD34D;">⚠ {bk_val} Backlog(s)</span>'

        skills_html = "".join(f'<span class="tag-pill">{html.escape(sk)}</span>' for sk in stu.get("skills", []))
        docs_html = ", ".join(html.escape(d) for d in stu.get("documents", []))

        render_html(
            f"""
            <div class="student-hero">
                <div class="student-hero-header" style="justify-content:space-between;">
                    <div style="display:flex; align-items:center; gap:16px;">
                        <div class="student-avatar">{html.escape(initials)}</div>
                        <div>
                            <div style="font-size:1.25rem; font-weight:700; color:#F8FAFC;">{name_safe}</div>
                            <div style="font-size:0.84rem; color:#94A3B8;">
                                Enrollment: <code style="color:#93C5FD;">{sid_safe}</code> &nbsp;•&nbsp;
                                {course_safe} &nbsp;•&nbsp; {dept_safe} (Sem {sem_safe})
                            </div>
                        </div>
                    </div>
                    <div style="display:flex; gap:8px; flex-wrap:wrap;">{cgpa_badge}{bk_badge}</div>
                </div>
                <div style="font-size:0.82rem; color:#94A3B8;">
                    <strong style="color:#E2E8F0;">Source Files:</strong> {docs_html or 'None'}
                </div>
                {f'<div class="pill-row">{skills_html}</div>' if skills_html else ''}
            </div>
            """
        )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Enrollment ID", stu["student_id"])
        c2.metric("Current CGPA", stu["cgpa"] if stu["cgpa"] is not None else "N/A")
        c3.metric("Backlogs", stu["backlogs"] if stu["backlogs"] is not None else "N/A")
        c4.metric("Attendance", f"{stu['attendance']}%" if stu.get("attendance") is not None else "N/A")

        with st.expander("📄 View Extracted Knowledge Chunks for this Student"):
            q_filter = build_qdrant_filter(student_id=stu["student_id"]) if stu["student_id"] != "UNKNOWN" else None
            chunk_limit = 30 if q_filter is not None else 500
            chunks = scroll_records(qdrant_filter=q_filter, limit=chunk_limit)
            for idx, ch in enumerate(chunks, start=1):
                if stu["student_id"] == "UNKNOWN" and ch.get("source_filename") not in stu["documents"]:
                    continue
                st.markdown(
                    f"**Chunk #{idx}** — *{ch.get('source_filename', 'Unknown')}* ({ch.get('document_type', '')})"
                )
                st.code(ch.get("extracted_content", ""), language="text")
