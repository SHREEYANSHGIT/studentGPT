import html
import streamlit as st

from components.authentication import render_login_form_card
from config import APP_DESCRIPTION, APP_NAME, DEFAULT_GROQ_MODEL, get_config
from utils.ui import render_html, render_kpi_cards, render_page_header, render_section_header


def _navigate_to(page_label: str) -> None:
    """Callback to switch sidebar navigation cleanly before the next rerun."""
    st.session_state["nav_page"] = page_label


def render_public_landing_page() -> None:
    """Renders the modern AI SaaS public Home Landing Page before authentication."""
    # Top Navbar
    render_html(
        f"""
        <div class="landing-navbar">
            <div class="landing-brand">
                <div class="sidebar-logo-box" style="width:36px; height:36px; font-size:1.1rem;">🎓</div>
                <span class="landing-brand-name">{APP_NAME}</span>
                <span class="landing-version-chip">RAG V1.0</span>
            </div>
            <div class="landing-nav-pills">
                <span class="tag-pill"><span class="pulse-dot"></span>Groq Qwen3.8-27B</span>
                <span class="tag-pill">🗄️ Qdrant Cloud</span>
                <span class="tag-pill">🧠 Local MiniLM</span>
            </div>
        </div>
        """
    )

    # Split Hero + Live AI Preview + Sign-In Card
    hero_col, auth_col = st.columns([1.4, 1.0], gap="large")

    with hero_col:
        render_html(
            f"""
            <div class="landing-hero-box">
                <div class="login-badge">✨ DEPARTMENT ACADEMIC INTELLIGENCE PLATFORM</div>
                <h1 class="landing-hero-title">
                    Turn Student Records Into Instant, Grounded Answers.
                </h1>
                <p class="landing-hero-sub">
                    {APP_DESCRIPTION}. Upload student biodata, marksheets, resumes, certificates, and Excel/CSV rosters —
                    then query CGPAs, technical skills, internships, and comparisons in seconds with cited sources.
                </p>
                <div class="landing-highlights">
                    <div class="highlight-item">
                        <span class="highlight-check">✓</span>
                        <span>Zero-hallucination strict grounding with cited source documents</span>
                    </div>
                    <div class="highlight-item">
                        <span class="highlight-check">✓</span>
                        <span>Hybrid retrieval: semantic vectors + exact CGPA &amp; backlog filters</span>
                    </div>
                    <div class="highlight-item">
                        <span class="highlight-check">✓</span>
                        <span>In-app Admin Panel to manage Groq models, API keys &amp; Qdrant live</span>
                    </div>
                </div>
                <div class="ai-preview-window">
                    <div class="ai-preview-bar">
                        <div class="win-dots">
                            <span class="win-dot" style="background:#EF4444;"></span>
                            <span class="win-dot" style="background:#F59E0B;"></span>
                            <span class="win-dot" style="background:#10B981;"></span>
                        </div>
                        <span>StudentGPT Assistant Preview • Grounded RAG</span>
                        <span style="color:#34D399;">● Live Ready</span>
                    </div>
                    <div class="ai-preview-body">
                        <div class="preview-prompt-chip">🧑‍🏫 "Which IT students have CGPA above 8.5 with Python skills?"</div>
                        <div class="preview-answer-box">
                            <div style="font-size:0.78rem; color:#93C5FD; margin-bottom:6px; font-weight:600;">🤖 Verified from 2 uploaded student records</div>
                            <table class="preview-mini-table">
                                <thead>
                                    <tr><th>ID</th><th>Name</th><th>Dept</th><th>CGPA</th><th>Top Skills</th></tr>
                                </thead>
                                <tbody>
                                    <tr><td>1024</td><td>Rahul Sharma</td><td>IT</td><td>8.90</td><td>Python, AWS, Docker</td></tr>
                                    <tr><td>1031</td><td>Meera Joshi</td><td>IT</td><td>9.15</td><td>Python, ML, FastAPI</td></tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
            """
        )

    with auth_col:
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
        render_login_form_card()

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

    # Capabilities Bento Grid with Gradient Icon Tiles & Micro-Badges
    render_html(
        """
        <div class="section-heading-center">
            <span class="page-badge">Core Capabilities</span>
            <h2 class="section-title">Everything Faculty Need in One AI Workspace</h2>
        </div>
        <div class="bento-grid">
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">🤖</span><span class="micro-pill">Conversational</span></div>
                <div class="bento-title">Conversational AI Assistant</div>
                <div class="bento-desc">Ask natural questions, compare students side-by-side in tables, and follow up smoothly with session memory.</div>
            </div>
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">📊</span><span class="micro-pill">Hybrid Filter</span></div>
                <div class="bento-title">Exact Numerical Filtering</div>
                <div class="bento-desc">Structured metadata filters accurately resolve queries like <code>CGPA &gt; 8.0</code>, highest toppers, and active backlogs.</div>
            </div>
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">📤</span><span class="micro-pill">5 Formats</span></div>
                <div class="bento-title">Multi-Format Ingestion</div>
                <div class="bento-desc">Drag &amp; drop PDF, DOCX, TXT, CSV, and XLSX files with automatic ID detection and SHA-256 duplicate protection.</div>
            </div>
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">📈</span><span class="micro-pill">Plotly Charts</span></div>
                <div class="bento-title">Live Academic Analytics</div>
                <div class="bento-desc">Interactive dark charts showing CGPA distribution, department stats, semester trends, and skill breakdowns.</div>
            </div>
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">🛡️</span><span class="micro-pill">Zero Trust</span></div>
                <div class="bento-title">Prompt-Injection Guard</div>
                <div class="bento-desc">Treats uploaded documents strictly as untrusted passive student data with directive sanitization and prompt boundaries.</div>
            </div>
            <div class="bento-card">
                <div class="bento-top-row"><span class="icon-tile">⚙️</span><span class="micro-pill">Live Config</span></div>
                <div class="bento-title">Dynamic Admin Settings</div>
                <div class="bento-desc">Switch Groq LLM models, update Qdrant credentials, tune chunk sizes, and run live connection diagnostics in-app.</div>
            </div>
        </div>
        """
    )

    # 3-Step Architecture Flow
    render_html(
        """
        <div class="arch-strip">
            <div class="arch-step">
                <div class="arch-num">01</div>
                <div>
                    <div class="arch-title">Upload &amp; Extract</div>
                    <div class="arch-sub">Parse PDF, DOCX, TXT, CSV &amp; XLSX, clean text, and tag student metadata.</div>
                </div>
            </div>
            <div class="arch-arrow">→</div>
            <div class="arch-step">
                <div class="arch-num">02</div>
                <div>
                    <div class="arch-title">Embed &amp; Index</div>
                    <div class="arch-sub">Generate 384-dim vectors locally with all-MiniLM-L6-v2 and store in Qdrant Cloud.</div>
                </div>
            </div>
            <div class="arch-arrow">→</div>
            <div class="arch-step">
                <div class="arch-num">03</div>
                <div>
                    <div class="arch-title">Retrieve &amp; Ground</div>
                    <div class="arch-sub">Hybrid vector + metadata filtering delivers cited answers via Groq Qwen.</div>
                </div>
            </div>
        </div>
        <div class="landing-footer">
            StudentGPT V1.0 • Powered by Streamlit, LangChain, Qdrant Cloud, Sentence Transformers &amp; Groq
        </div>
        """
    )


def render_home_hub_page() -> None:
    """Renders the authenticated Faculty Home Launchpad with quick actions and live stats."""
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    username = html.escape(str(st.session_state.get("username", "Faculty")))
    active_model = get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL)

    render_page_header(
        badge="Faculty Workspace Home",
        title=f"Welcome back, {username}",
        subtitle="Launch the AI Assistant, ingest new student files, inspect academic records, or configure system settings.",
        right_pill=f"{active_model}",
    )

    total_students = "—"
    total_docs = "—"
    total_chunks = "—"
    try:
        from retrieval.retriever import get_student_catalog
        from retrieval.vector_store import scroll_records

        payloads = scroll_records(limit=2000)
        students = get_student_catalog(limit=2000)
        unique_docs = {p.get("file_hash") or p.get("source_filename") for p in payloads if p.get("source_filename")}
        total_students = len([s for s in students if s["student_id"] != "UNKNOWN"]) or len(students)
        total_docs = len(unique_docs)
        total_chunks = len(payloads)
    except Exception:
        pass

    render_kpi_cards(
        [
            {"label": "Students Indexed", "value": total_students, "hint": "In Qdrant knowledge base", "icon": "🎓", "accent": "blue"},
            {"label": "Uploaded Files", "value": total_docs, "hint": "Deduplicated via SHA-256", "icon": "📁", "accent": "violet"},
            {"label": "Vector Chunks", "value": total_chunks, "hint": "384-dim MiniLM embeddings", "icon": "🧩", "accent": "cyan"},
            {"label": "Session Queries", "value": st.session_state.get("total_queries", 0), "hint": "Grounded Groq responses", "icon": "⚡", "accent": "emerald"},
        ]
    )

    render_section_header("🚀 Workspace Launchpad", "6 Modules Ready")

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">🤖</span><span class="micro-pill">Primary</span></div>')
            st.markdown("#### AI Assistant")
            st.caption("Query student CGPAs, backlogs, internships, certifications, and side-by-side comparisons.")
            st.button(
                "Open AI Assistant →",
                key="home_go_chat",
                type="primary",
                use_container_width=True,
                on_click=_navigate_to,
                args=("🤖  AI Assistant",),
            )

    with c2:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">📤</span><span class="micro-pill">Ingestion</span></div>')
            st.markdown("#### Upload Documents")
            st.caption("Ingest PDF, DOCX, TXT, CSV, or XLSX student records directly into Qdrant Cloud.")
            st.button(
                "Upload Student Files →",
                key="home_go_upload",
                use_container_width=True,
                on_click=_navigate_to,
                args=("📤  Upload Documents",),
            )

    with c3:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">🎓</span><span class="micro-pill">Directory</span></div>')
            st.markdown("#### Student Records")
            st.caption("Browse the student directory, filter by department/semester, and inspect extracted chunks.")
            st.button(
                "Browse Directory →",
                key="home_go_records",
                use_container_width=True,
                on_click=_navigate_to,
                args=("🎓  Student Records",),
            )

    c4, c5, c6 = st.columns(3, gap="medium")
    with c4:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">📊</span><span class="micro-pill">Metrics</span></div>')
            st.markdown("#### Overview")
            st.caption("View department ingestion totals, recent uploads, and manage stored documents.")
            st.button(
                "Open Overview →",
                key="home_go_overview",
                use_container_width=True,
                on_click=_navigate_to,
                args=("📊  Overview",),
            )

    with c5:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">📈</span><span class="micro-pill">Visuals</span></div>')
            st.markdown("#### Analytics")
            st.caption("Explore interactive Plotly charts for CGPA spread, semesters, and top technical skills.")
            st.button(
                "View Analytics →",
                key="home_go_analytics",
                use_container_width=True,
                on_click=_navigate_to,
                args=("📈  Analytics",),
            )

    with c6:
        with st.container(border=True):
            render_html('<div class="bento-top-row"><span class="icon-tile">⚙️</span><span class="micro-pill">Config</span></div>')
            st.markdown("#### Admin Settings")
            st.caption("Configure Groq API key, switch LLM models, update Qdrant Cloud keys, and test connections.")
            st.button(
                "Open Admin Panel →",
                key="home_go_admin",
                use_container_width=True,
                on_click=_navigate_to,
                args=("⚙️  Admin Settings",),
            )
