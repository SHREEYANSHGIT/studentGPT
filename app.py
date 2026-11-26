import os
import sys

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("USE_TORCH", "1")

if "torch" in sys.modules and hasattr(sys.modules["torch"], "classes"):
    try:
        sys.modules["torch"].classes.__path__ = []
    except Exception:
        pass

import streamlit as st

from components.authentication import is_authenticated, logout, render_login_page
from config import APP_NAME, DEFAULT_GROQ_MODEL, get_config
from utils.ui import render_html

st.set_page_config(
    page_title=f"{APP_NAME} — AI Student Information Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Modern AI SaaS Dark Theme Design System ──────────────────────
CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

    :root {
        --bg-canvas: #070B14;
        --bg-surface: rgba(15, 23, 42, 0.72);
        --bg-elevated: rgba(30, 41, 59, 0.60);
        --border-subtle: rgba(148, 163, 184, 0.14);
        --border-accent: rgba(99, 102, 241, 0.42);
        --text-primary: #F8FAFC;
        --text-muted: #94A3B8;
        --accent-blue: #3B82F6;
        --accent-violet: #8B5CF6;
        --accent-cyan: #06B6D4;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', system-ui, -apple-system, sans-serif;
    }

    h1, h2, h3, .page-title, .login-title, .sidebar-brand-title {
        font-family: 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif;
        letter-spacing: -0.02em;
    }

    code, pre {
        font-family: 'JetBrains Mono', monospace !important;
    }

    /* Ambient dark navy SaaS canvas with subtle dot-matrix grid */
    .stApp {
        background-color: #060913;
        background-image:
            radial-gradient(58% 45% at 10% 6%, rgba(59, 130, 246, 0.14) 0%, transparent 68%),
            radial-gradient(50% 42% at 90% 10%, rgba(139, 92, 246, 0.16) 0%, transparent 68%),
            radial-gradient(45% 40% at 50% 100%, rgba(6, 182, 212, 0.08) 0%, transparent 70%),
            radial-gradient(rgba(148, 163, 184, 0.10) 1px, transparent 1px);
        background-size: 100% 100%, 100% 100%, 100% 100%, 24px 24px;
        color: var(--text-primary);
    }

    /* Subtle animated pulse dot */
    @keyframes pulseGlow {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.55; transform: scale(0.85); }
    }
    .pulse-dot {
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #34D399;
        box-shadow: 0 0 8px rgba(52, 211, 153, 0.85);
        margin-right: 7px;
        animation: pulseGlow 2.2s infinite ease-in-out;
        vertical-align: middle;
    }

    /* Sleek custom scrollbars */
    ::-webkit-scrollbar { width: 7px; height: 7px; }
    ::-webkit-scrollbar-track { background: #070B14; }
    ::-webkit-scrollbar-thumb { background: rgba(99, 102, 241, 0.35); border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(139, 92, 246, 0.6); }

    /* Clean up default Streamlit chrome */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header[data-testid="stHeader"] {
        background: rgba(6, 9, 19, 0.65);
        backdrop-filter: blur(12px);
    }

    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1260px;
    }

    /* ── Sidebar Navigation Rail ─────────────────────────────── */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1120 0%, #070B14 100%);
        border-right: 1px solid var(--border-subtle);
    }

    /* Transform sidebar st.radio into modern SaaS nav pills */
    section[data-testid="stSidebar"] div[role="radiogroup"] {
        gap: 6px;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label {
        background: transparent;
        border: 1px solid transparent;
        border-radius: 12px;
        padding: 10px 14px !important;
        margin: 0 !important;
        transition: all 0.18s ease;
        cursor: pointer;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
        background: rgba(30, 41, 59, 0.72);
        border-color: rgba(148, 163, 184, 0.18);
        transform: translateX(2px);
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
        background: linear-gradient(135deg, rgba(59, 130, 246, 0.22) 0%, rgba(139, 92, 246, 0.24) 100%);
        border: 1px solid rgba(129, 140, 248, 0.45);
        box-shadow: 0 4px 16px rgba(59, 130, 246, 0.12);
    }
    /* Hide radio circle dot */
    section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child {
        display: none;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label p {
        font-size: 0.94rem !important;
        font-weight: 500 !important;
        color: #E2E8F0 !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p {
        font-weight: 600 !important;
        color: #FFFFFF !important;
    }

    /* Sidebar Brand & Status Card */
    .sidebar-brand {
        padding: 10px 6px 16px 6px;
        border-bottom: 1px solid var(--border-subtle);
        margin-bottom: 14px;
    }
    .sidebar-brand-row {
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .sidebar-logo-box {
        width: 38px;
        height: 38px;
        border-radius: 11px;
        background: linear-gradient(135deg, #3B82F6 0%, #8B5CF6 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.2rem;
        box-shadow: 0 6px 18px rgba(99, 102, 241, 0.35);
    }
    .sidebar-brand-title {
        font-size: 1.35rem;
        font-weight: 800;
        background: linear-gradient(90deg, #60A5FA, #C084FC);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        line-height: 1.1;
    }
    .sidebar-version-pill {
        font-size: 0.68rem;
        color: #A5B4FC;
        font-weight: 600;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-top: 2px;
    }
    .sidebar-status-card {
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 12px 14px;
        font-size: 0.80rem;
    }
    .status-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 4px 0;
        color: #CBD5E1;
    }
    .status-dot-ok {
        color: #34D399;
        font-weight: 600;
    }
    .status-dot-err {
        color: #F87171;
        font-weight: 600;
    }
    .user-pill-card {
        display: flex;
        align-items: center;
        gap: 10px;
        background: rgba(30, 41, 59, 0.55);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 10px 12px;
        margin-bottom: 10px;
    }
    .user-avatar {
        width: 32px;
        height: 32px;
        border-radius: 50%;
        background: linear-gradient(135deg, #2563EB, #7C3AED);
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.85rem;
        color: #FFFFFF;
        flex-shrink: 0;
    }

    /* ── Page Header Banner ──────────────────────────────────── */
    .page-header-card {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.86) 0%, rgba(30, 41, 59, 0.52) 100%);
        border: 1px solid rgba(99, 102, 241, 0.24);
        border-radius: 18px;
        padding: 20px 24px;
        margin-bottom: 20px;
        backdrop-filter: blur(12px);
        box-shadow: 0 8px 30px rgba(2, 6, 23, 0.45);
    }
    .page-header-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 8px;
    }
    .page-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #93C5FD;
        background: rgba(59, 130, 246, 0.14);
        border: 1px solid rgba(59, 130, 246, 0.35);
    }
    .page-header-pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-family: 'JetBrains Mono', monospace;
        color: #DDD6FE;
        background: rgba(139, 92, 246, 0.16);
        border: 1px solid rgba(139, 92, 246, 0.35);
    }
    .page-title {
        font-size: 1.75rem !important;
        font-weight: 800 !important;
        margin: 0 !important;
        padding: 0 !important;
        background: linear-gradient(90deg, #F8FAFC 0%, #CBD5E1 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .page-subtitle {
        color: var(--text-muted);
        font-size: 0.92rem;
        margin: 6px 0 0 0;
    }

    /* ── Glassmorphic KPI Grid ───────────────────────────────── */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
        gap: 14px;
        margin-bottom: 18px;
    }
    .kpi-card {
        background: linear-gradient(160deg, rgba(15, 23, 42, 0.90) 0%, rgba(15, 23, 42, 0.62) 100%);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        padding: 18px 20px;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 10px 26px rgba(2, 6, 23, 0.42);
        transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        position: relative;
        overflow: hidden;
    }
    .kpi-card::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 3px;
        background: linear-gradient(90deg, #3B82F6, #8B5CF6);
        opacity: 0.85;
    }
    .kpi-violet::before { background: linear-gradient(90deg, #8B5CF6, #EC4899); }
    .kpi-cyan::before { background: linear-gradient(90deg, #06B6D4, #3B82F6); }
    .kpi-emerald::before { background: linear-gradient(90deg, #10B981, #06B6D4); }
    .kpi-amber::before { background: linear-gradient(90deg, #F59E0B, #EF4444); }
    .kpi-card:hover {
        transform: translateY(-3px);
        border-color: var(--border-accent);
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.1), 0 14px 32px rgba(59, 130, 246, 0.18);
    }
    .kpi-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 10px;
    }
    .kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--text-muted);
    }
    .kpi-icon-badge {
        width: 34px;
        height: 34px;
        border-radius: 10px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.05rem;
        background: rgba(59, 130, 246, 0.16);
        border: 1px solid rgba(59, 130, 246, 0.30);
    }
    .kpi-badge-violet { background: rgba(139, 92, 246, 0.16); border-color: rgba(139, 92, 246, 0.32); }
    .kpi-badge-cyan { background: rgba(6, 182, 212, 0.16); border-color: rgba(6, 182, 212, 0.32); }
    .kpi-badge-emerald { background: rgba(16, 185, 129, 0.16); border-color: rgba(16, 185, 129, 0.32); }
    .kpi-badge-amber { background: rgba(245, 158, 11, 0.16); border-color: rgba(245, 158, 11, 0.32); }
    .kpi-value {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
        font-size: 2.05rem;
        font-weight: 800;
        color: #F8FAFC;
        line-height: 1.1;
    }
    .kpi-hint {
        font-size: 0.78rem;
        color: #94A3B8;
        margin-top: 6px;
    }

    /* Section row headers */
    .section-row-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin: 14px 0 10px 0;
    }
    .section-row-title {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
        font-size: 1.15rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    .micro-pill {
        font-size: 0.72rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 999px;
        color: #93C5FD;
        background: rgba(59, 130, 246, 0.12);
        border: 1px solid rgba(59, 130, 246, 0.28);
    }

    /* ── Standard Streamlit Metric Cards & Containers ────────── */
    div[data-testid="stMetric"] {
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(99, 102, 241, 0.22);
        border-radius: 14px;
        padding: 16px 18px;
        backdrop-filter: blur(8px);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: rgba(139, 92, 246, 0.55);
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 16px !important;
        border-color: rgba(148, 163, 184, 0.16) !important;
        background: rgba(15, 23, 42, 0.62) !important;
        backdrop-filter: blur(10px);
    }

    /* ── Buttons & Inputs ────────────────────────────────────── */
    .stButton > button, .stFormSubmitButton > button {
        border-radius: 11px !important;
        font-weight: 600 !important;
        border: 1px solid rgba(148, 163, 184, 0.2) !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button:hover {
        border-color: rgba(129, 140, 248, 0.6) !important;
        background: rgba(30, 41, 59, 0.9) !important;
        transform: translateY(-1px);
    }
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(135deg, #3B82F6 0%, #7C3AED 100%) !important;
        border: none !important;
        color: #FFFFFF !important;
        box-shadow: 0 4px 16px rgba(79, 70, 229, 0.32);
    }
    .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
        box-shadow: 0 6px 24px rgba(99, 102, 241, 0.52) !important;
        transform: translateY(-1px);
    }

    /* Inputs & Selectboxes */
    div[data-baseweb="input"] > div, div[data-baseweb="select"] > div {
        background-color: rgba(15, 23, 42, 0.85) !important;
        border-color: rgba(148, 163, 184, 0.22) !important;
        border-radius: 11px !important;
    }
    div[data-baseweb="input"] > div:focus-within, div[data-baseweb="select"] > div:focus-within {
        border-color: #6366F1 !important;
        box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.25) !important;
    }

    /* File Uploader Dropzone */
    section[data-testid="stFileUploaderDropzone"] {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.82), rgba(30, 41, 59, 0.45));
        border: 1.5px dashed rgba(99, 102, 241, 0.48) !important;
        border-radius: 16px !important;
        padding: 22px !important;
        transition: border-color 0.2s ease, background 0.2s ease;
    }
    section[data-testid="stFileUploaderDropzone"]:hover {
        border-color: #8B5CF6 !important;
        background: rgba(30, 41, 59, 0.65);
    }

    /* Chat Bubbles & Transparent Floating Chat Input Section */
    div[data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 16px;
        padding: 14px 18px;
        margin-bottom: 12px;
        backdrop-filter: blur(8px);
    }
    div[data-testid="stBottom"],
    div[data-testid="stBottom"] > div,
    div[data-testid="stBottomBlockContainer"],
    div[data-testid="stChatInput"] {
        background: transparent !important;
        background-color: transparent !important;
        border-top: none !important;
        box-shadow: none !important;
    }
    div[data-testid="stChatInput"] > div {
        border-radius: 14px !important;
        border: 1px solid rgba(99, 102, 241, 0.42) !important;
        background: rgba(15, 23, 42, 0.28) !important;
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        box-shadow: 0 8px 26px rgba(2, 6, 23, 0.35);
    }
    div[data-testid="stChatInput"] textarea,
    div[data-testid="stChatInput"] div[data-baseweb="textarea"],
    div[data-testid="stChatInput"] div[data-baseweb="base-input"] {
        background: transparent !important;
        background-color: transparent !important;
    }

    /* Student Profile Hero Card & Skill Pills */
    .student-hero {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.75) 0%, rgba(15, 23, 42, 0.9) 100%);
        border: 1px solid rgba(99, 102, 241, 0.3);
        border-radius: 16px;
        padding: 20px 22px;
        margin-bottom: 14px;
    }
    .student-hero-header {
        display: flex;
        align-items: center;
        gap: 16px;
        flex-wrap: wrap;
        margin-bottom: 14px;
    }
    .student-avatar {
        width: 52px;
        height: 52px;
        border-radius: 14px;
        background: linear-gradient(135deg, #3B82F6, #8B5CF6);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.3rem;
        font-weight: 800;
        color: #FFFFFF;
    }
    .pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
    }
    .tag-pill {
        display: inline-block;
        padding: 4px 11px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 500;
        color: #C7D2FE;
        background: rgba(99, 102, 241, 0.16);
        border: 1px solid rgba(99, 102, 241, 0.32);
    }
    .source-card {
        background: rgba(15, 23, 42, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 12px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }

    /* ── Login Page ──────────────────────────────────────────── */
    .login-hero {
        text-align: center;
        padding: 2.2rem 1rem 1.4rem 1rem;
    }
    .login-badge {
        display: inline-block;
        padding: 6px 16px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        letter-spacing: 0.08em;
        color: #A5B4FC;
        background: rgba(99, 102, 241, 0.14);
        border: 1px solid rgba(99, 102, 241, 0.38);
        margin-bottom: 14px;
    }
    .login-title {
        font-size: 3.1rem;
        font-weight: 800;
        background: linear-gradient(90deg, #60A5FA 0%, #A78BFA 50%, #38BDF8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
        line-height: 1.1;
    }
    .login-subtitle {
        color: #94A3B8;
        font-size: 1.04rem;
        margin-top: 10px;
    }
    .feature-pills {
        display: flex;
        justify-content: center;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
    }

    /* ── Public Home Landing Page ────────────────────────────── */
    .landing-navbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        padding: 12px 18px;
        background: rgba(15, 23, 42, 0.72);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        backdrop-filter: blur(12px);
        margin-bottom: 24px;
    }
    .landing-brand {
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .landing-brand-name {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
        font-size: 1.25rem;
        font-weight: 800;
        background: linear-gradient(90deg, #60A5FA, #C084FC);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .landing-version-chip {
        font-size: 0.68rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
        color: #A5B4FC;
        background: rgba(99, 102, 241, 0.16);
        border: 1px solid rgba(99, 102, 241, 0.35);
    }
    .landing-nav-pills {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
    }
    .landing-hero-box {
        padding: 16px 6px;
    }
    .landing-hero-title {
        font-size: 2.75rem !important;
        font-weight: 800 !important;
        line-height: 1.12 !important;
        margin: 8px 0 14px 0 !important;
        background: linear-gradient(95deg, #FFFFFF 0%, #93C5FD 50%, #C4B5FD 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .landing-hero-sub {
        color: #94A3B8;
        font-size: 1.02rem;
        line-height: 1.65;
        margin-bottom: 20px;
    }
    .landing-highlights {
        display: flex;
        flex-direction: column;
        gap: 10px;
    }
    .highlight-item {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 0.92rem;
        color: #CBD5E1;
    }
    .highlight-check {
        width: 22px;
        height: 22px;
        border-radius: 50%;
        background: rgba(16, 185, 129, 0.16);
        border: 1px solid rgba(16, 185, 129, 0.4);
        color: #34D399;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.76rem;
        font-weight: 700;
        flex-shrink: 0;
    }
    .section-heading-center {
        text-align: center;
        margin: 16px 0 20px 0;
    }
    .section-title {
        font-size: 1.65rem !important;
        font-weight: 800 !important;
        margin: 10px 0 0 0 !important;
        color: #F8FAFC;
    }
    .bento-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
        gap: 14px;
        margin-bottom: 22px;
    }
    .bento-card {
        background: linear-gradient(160deg, rgba(15, 23, 42, 0.86) 0%, rgba(30, 41, 59, 0.45) 100%);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        padding: 20px;
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .bento-card:hover {
        transform: translateY(-3px);
        border-color: var(--border-accent);
        box-shadow: 0 10px 26px rgba(59, 130, 246, 0.14);
    }
    .bento-icon {
        font-size: 1.5rem;
        margin-bottom: 10px;
    }
    .bento-title {
        font-weight: 700;
        font-size: 1.02rem;
        color: #F8FAFC;
        margin-bottom: 6px;
    }
    .bento-desc {
        font-size: 0.85rem;
        color: #94A3B8;
        line-height: 1.55;
    }
    .arch-strip {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 14px;
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(99, 102, 241, 0.26);
        border-radius: 16px;
        padding: 18px 22px;
        margin-bottom: 18px;
    }
    .arch-step {
        display: flex;
        align-items: center;
        gap: 12px;
        flex: 1 1 220px;
    }
    .arch-num {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.9rem;
        color: #93C5FD;
        background: rgba(59, 130, 246, 0.16);
        border: 1px solid rgba(59, 130, 246, 0.35);
        border-radius: 10px;
        padding: 8px 10px;
    }
    .arch-title {
        font-weight: 700;
        font-size: 0.92rem;
        color: #F8FAFC;
    }
    .arch-sub {
        font-size: 0.78rem;
        color: #94A3B8;
    }
    .arch-arrow {
        color: #818CF8;
        font-size: 1.3rem;
        font-weight: 700;
    }
    .landing-footer {
        text-align: center;
        color: #64748B;
        font-size: 0.80rem;
        padding: 14px 0 4px 0;
    }

    /* ── Live AI Preview Terminal & Modern Micro-Elements ─────── */
    .ai-preview-window {
        background: linear-gradient(165deg, rgba(15, 23, 42, 0.94) 0%, rgba(10, 15, 30, 0.92) 100%);
        border: 1px solid rgba(99, 102, 241, 0.32);
        border-radius: 16px;
        overflow: hidden;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08), 0 16px 38px rgba(2, 6, 23, 0.55);
        margin-top: 20px;
    }
    .ai-preview-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 16px;
        background: rgba(30, 41, 59, 0.55);
        border-bottom: 1px solid rgba(148, 163, 184, 0.14);
        font-size: 0.76rem;
        color: #94A3B8;
    }
    .win-dots { display: flex; gap: 6px; align-items: center; }
    .win-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
    .ai-preview-body { padding: 14px 16px; font-size: 0.84rem; }
    .preview-prompt-chip {
        display: inline-block;
        background: rgba(59, 130, 246, 0.14);
        border: 1px solid rgba(59, 130, 246, 0.35);
        color: #DBEAFE;
        padding: 7px 12px;
        border-radius: 10px;
        font-weight: 500;
        margin-bottom: 12px;
    }
    .preview-answer-box {
        background: rgba(30, 41, 59, 0.45);
        border: 1px solid rgba(148, 163, 184, 0.12);
        border-radius: 12px;
        padding: 12px 14px;
        color: #E2E8F0;
        line-height: 1.5;
    }
    .preview-mini-table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 8px;
        font-size: 0.78rem;
    }
    .preview-mini-table th {
        text-align: left;
        color: #94A3B8;
        padding: 5px 8px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.18);
    }
    .preview-mini-table td {
        padding: 5px 8px;
        color: #F1F5F9;
        border-bottom: 1px solid rgba(148, 163, 184, 0.08);
    }

    /* Bento icon tile & Hub tile */
    .bento-top-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 12px;
    }
    .icon-tile {
        width: 40px;
        height: 40px;
        border-radius: 11px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.2rem;
        background: linear-gradient(135deg, rgba(59, 130, 246, 0.22), rgba(139, 92, 246, 0.25));
        border: 1px solid rgba(129, 140, 248, 0.35);
    }
    .score-bar-track {
        width: 100%;
        height: 5px;
        background: rgba(148, 163, 184, 0.14);
        border-radius: 999px;
        overflow: hidden;
        margin: 6px 0 8px 0;
    }
    .score-bar-fill {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #3B82F6, #8B5CF6);
    }
    .stepper-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        flex-wrap: wrap;
        background: rgba(15, 23, 42, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 14px;
        padding: 12px 18px;
        margin-bottom: 16px;
    }
    .step-item {
        display: flex;
        align-items: center;
        gap: 9px;
        font-size: 0.85rem;
        font-weight: 600;
        color: #E2E8F0;
    }
    .step-badge {
        width: 24px;
        height: 24px;
        border-radius: 50%;
        background: linear-gradient(135deg, #3B82F6, #7C3AED);
        color: #FFFFFF;
        font-size: 0.75rem;
        font-weight: 700;
        display: inline-flex;
        align-items: center;
        justify-content: center;
    }
    .empty-chat-hero {
        text-align: center;
        background: linear-gradient(160deg, rgba(15, 23, 42, 0.84) 0%, rgba(30, 41, 59, 0.45) 100%);
        border: 1px solid rgba(99, 102, 241, 0.25);
        border-radius: 18px;
        padding: 26px 22px;
        margin: 8px 0 18px 0;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
    }
</style>
"""

render_html(CUSTOM_CSS)


def main() -> None:
    if not is_authenticated():
        render_login_page()
        return

    # ── Sidebar Navigation ───────────────────────────────────────────
    with st.sidebar:
        render_html(
            f"""
            <div class="sidebar-brand">
                <div class="sidebar-brand-row">
                    <div class="sidebar-logo-box">🎓</div>
                    <div>
                        <div class="sidebar-brand-title">{APP_NAME}</div>
                        <div class="sidebar-version-pill">Faculty AI Portal • V1.0</div>
                    </div>
                </div>
            </div>
            """
        )

        nav_options = [
            "🏠  Home",
            "🤖  AI Assistant",
            "📊  Overview",
            "🎓  Student Records",
            "📤  Upload Documents",
            "📈  Analytics",
            "⚙️  Admin Settings",
        ]
        if "nav_page" not in st.session_state:
            st.session_state["nav_page"] = "🏠  Home"

        selected_page = st.radio(
            "Navigation",
            options=nav_options,
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

        # Live system status indicators
        groq_ok = bool(get_config("GROQ_API_KEY"))
        qdrant_ok = bool(get_config("QDRANT_URL") and get_config("QDRANT_API_KEY"))
        active_model = get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL)

        groq_badge = '<span class="status-dot-ok">● Ready</span>' if groq_ok else '<span class="status-dot-err">● Missing</span>'
        qdrant_badge = '<span class="status-dot-ok">● Connected</span>' if qdrant_ok else '<span class="status-dot-err">● Missing</span>'

        render_html(
            f"""
            <div class="sidebar-status-card">
                <div style="font-weight:600; color:#F8FAFC; margin-bottom:6px; font-size:0.76rem; text-transform:uppercase; letter-spacing:0.06em;">System Health</div>
                <div class="status-row"><span>Groq Engine</span>{groq_badge}</div>
                <div class="status-row"><span>Qdrant Cloud</span>{qdrant_badge}</div>
                <div style="margin-top:8px; padding-top:8px; border-top:1px solid rgba(148,163,184,0.12); font-size:0.74rem; color:#94A3B8;">
                    Model: <code style="color:#C4B5FD;">{active_model}</code>
                </div>
            </div>
            """
        )

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

        logged_user = st.session_state.get("username", "Faculty")
        initial = logged_user[0].upper() if logged_user else "F"
        render_html(
            f"""
            <div class="user-pill-card">
                <div class="user-avatar">{initial}</div>
                <div>
                    <div style="font-size:0.86rem; font-weight:600; color:#F8FAFC;">{logged_user}</div>
                    <div style="font-size:0.72rem; color:#94A3B8;">Authorized Faculty / Admin</div>
                </div>
            </div>
            """
        )
        if st.button("🚪 Sign Out", use_container_width=True):
            logout()

    # ── Page Routing (lazy-imported for fast cold-start) ─────────────
    if selected_page == "🏠  Home":
        from components.landing import render_home_hub_page

        render_home_hub_page()
    elif selected_page == "🤖  AI Assistant":
        from components.chatbot import render_chatbot_page

        render_chatbot_page()
    elif selected_page == "📊  Overview":
        from components.dashboard import render_overview_page

        render_overview_page()
    elif selected_page == "🎓  Student Records":
        from components.dashboard import render_student_records_page

        render_student_records_page()
    elif selected_page == "📤  Upload Documents":
        from components.uploader import render_uploader_page

        render_uploader_page()
    elif selected_page == "📈  Analytics":
        from components.analytics import render_analytics_page

        render_analytics_page()
    elif selected_page == "⚙️  Admin Settings":
        from components.admin_settings import render_admin_settings

        render_admin_settings()


if __name__ == "__main__":
    main()
