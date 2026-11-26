import html
import streamlit as st

from config import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE, get_config
from ingestion.ingestion_pipeline import ingest_uploaded_file
from utils.ui import render_html, render_page_header
from utils.validators import validate_student_id


def render_uploader_page() -> None:
    """Renders the drag-and-drop Student Document Upload & Ingestion module."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    render_page_header(
        badge="RAG Ingestion Pipeline",
        title="Upload Student Documents",
        subtitle="Drop PDF, DOCX, TXT, CSV, or XLSX student records. Documents are cleaned, chunked, embedded locally (all-MiniLM-L6-v2), and indexed in Qdrant Cloud.",
        right_pill="Max 25 MB / file",
    )

    render_html(
        """
        <div class="stepper-row">
            <div class="step-item"><span class="step-badge">1</span><span>Drop Student Files</span></div>
            <span style="color:#6366F1; font-weight:700;">→</span>
            <div class="step-item"><span class="step-badge">2</span><span>Verify / Auto-Detect Metadata</span></div>
            <span style="color:#6366F1; font-weight:700;">→</span>
            <div class="step-item"><span class="step-badge">3</span><span>Embed &amp; Store in Qdrant</span></div>
        </div>
        """
    )

    col_upload, col_meta = st.columns([1.15, 1.0], gap="large")

    with col_upload:
        with st.container(border=True):
            st.markdown("### 📂 Select Files")
            uploaded_files = st.file_uploader(
                "Drag and drop student files here",
                type=["pdf", "docx", "txt", "csv", "xlsx"],
                accept_multiple_files=True,
                help="Supported formats: PDF, DOCX, TXT, CSV, XLSX (Max 25 MB per file).",
            )

            if uploaded_files:
                st.markdown(f"**Queued Files ({len(uploaded_files)}):**")
                chips = []
                for f in uploaded_files:
                    ext = html.escape(f.name.rsplit(".", 1)[-1].upper() if "." in f.name else "FILE")
                    fname = html.escape(f.name)
                    size_kb = round(f.size / 1024, 1)
                    chips.append(
                        f'<div class="source-card" style="padding:8px 12px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center;">'
                        f'<span><span class="micro-pill" style="margin-right:8px;">{ext}</span><strong style="color:#F8FAFC; font-size:0.86rem;">{fname}</strong></span>'
                        f'<span style="color:#94A3B8; font-size:0.78rem;">{size_kb} KB</span>'
                        f"</div>"
                    )
                render_html("".join(chips))
            else:
                st.caption("Supports single student resumes/marksheets as well as multi-student CSV/XLSX class sheets.")

    with col_meta:
        with st.container(border=True):
            st.markdown("### 🏷️ Metadata Verification (Optional)")
            st.caption("Leave blank / Auto-detect to extract student details automatically.")

            c1, c2 = st.columns(2)
            with c1:
                override_student_id = st.text_input(
                    "Enrollment / Roll ID",
                    placeholder="Auto-detect (e.g. 1024)",
                    help="Applies to single documents; fallback for tabular rows.",
                )
            with c2:
                override_student_name = st.text_input(
                    "Student Name",
                    placeholder="Auto-detect",
                )

            c3, c4 = st.columns(2)
            with c3:
                override_dept = st.selectbox(
                    "Department",
                    options=["Auto-detect", "IT", "CSE", "ECE", "EEE", "ME", "CE", "AIDS"],
                )
            with c4:
                override_sem = st.selectbox(
                    "Semester",
                    options=["Auto-detect", "1", "2", "3", "4", "5", "6", "7", "8"],
                )

            override_doc_type = st.selectbox(
                "Document Type",
                options=[
                    "Auto-detect",
                    "Academic Record",
                    "Resume / Biodata",
                    "Certificate",
                    "Internship Record",
                    "Achievement",
                    "Tabular Student Record",
                    "General Student Document",
                ],
            )
            skip_duplicates = st.checkbox(
                "Prevent Duplicate Uploads (SHA-256 hash check)",
                value=True,
                help="Skips files whose exact content hash already exists in Qdrant.",
            )

            if override_student_id.strip():
                ok_id, id_msg = validate_student_id(override_student_id)
                if not ok_id:
                    st.warning(id_msg)

    if uploaded_files:
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        if st.button("🚀 Start Ingestion Pipeline", type="primary", use_container_width=True):
            if override_student_id.strip():
                ok_id, id_msg = validate_student_id(override_student_id)
                if not ok_id:
                    st.error(id_msg)
                    return

            chunk_size = int(get_config("CHUNK_SIZE", str(DEFAULT_CHUNK_SIZE)) or DEFAULT_CHUNK_SIZE)
            chunk_overlap = int(get_config("CHUNK_OVERLAP", str(DEFAULT_CHUNK_OVERLAP)) or DEFAULT_CHUNK_OVERLAP)

            overall_progress = st.progress(0.0, text="Initializing ingestion pipeline...")
            results_container = st.container()

            total_files = len(uploaded_files)
            success_count = 0

            for idx, file_obj in enumerate(uploaded_files):
                def on_progress(msg: str, frac: float, file_idx=idx, label=file_obj.name):
                    combined_pct = (file_idx + frac) / total_files
                    overall_progress.progress(
                        min(combined_pct, 1.0),
                        text=f"[{file_idx + 1}/{total_files}] {label}: {msg}",
                    )

                res = ingest_uploaded_file(
                    uploaded_file=file_obj,
                    override_student_id=override_student_id.strip() or None,
                    override_student_name=override_student_name.strip() or None,
                    override_department=None if override_dept == "Auto-detect" else override_dept,
                    override_semester=None if override_sem == "Auto-detect" else override_sem,
                    override_doc_type=None if override_doc_type == "Auto-detect" else override_doc_type,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    skip_duplicates=skip_duplicates,
                    progress_callback=on_progress,
                )

                with results_container:
                    if res.success:
                        success_count += 1
                        meta = res.extracted_metadata
                        st.success(
                            f"✅ **{res.filename}** ingested successfully! "
                            f"({res.students_processed} student(s), {res.chunks_created} chunks stored)"
                        )
                        with st.expander(f"Extracted Metadata Preview — {res.filename}"):
                            st.json(
                                {
                                    "student_id": meta.get("student_id"),
                                    "student_name": meta.get("student_name"),
                                    "department": meta.get("department"),
                                    "semester": meta.get("semester"),
                                    "document_type": meta.get("document_type"),
                                    "cgpa": meta.get("cgpa"),
                                    "backlogs": meta.get("backlogs"),
                                    "skills": meta.get("skills"),
                                    "file_hash": res.file_hash[:16] + "...",
                                }
                            )
                    elif res.is_duplicate:
                        st.warning(f"⚠️ **{res.filename}** skipped: {res.error}")
                    else:
                        st.error(f"❌ **{res.filename}** failed: {res.error}")

                    for w in res.warnings:
                        st.caption(f"⚠️ Note for {res.filename}: {w}")

            overall_progress.progress(1.0, text=f"Ingestion complete: {success_count}/{total_files} file(s) succeeded.")
