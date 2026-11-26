import os
import streamlit as st

from config import (
    COLLECTION_NAME,
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_GROQ_MODEL,
    GROQ_SUPPORTED_MODELS,
    get_config,
)
from retrieval.rag_chain import test_groq_connection
from retrieval.vector_store import test_qdrant_connection
from utils.ui import render_kpi_cards, render_page_header


def _save_to_local_env(values: dict) -> tuple[bool, str]:
    """Persists configuration keys to local .env file when running in a local writable environment."""
    env_path = os.path.join(os.getcwd(), ".env")
    try:
        existing_lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                existing_lines = f.read().splitlines()

        updated_keys = set()
        new_lines = []
        for line in existing_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                new_lines.append(line)
                continue
            sep = "=" if "=" in line else (":" if ":" in line else None)
            if sep:
                key_part = line.split(sep, 1)[0].strip()
                if key_part in values:
                    new_lines.append(f"{key_part}={values[key_part]}")
                    updated_keys.add(key_part)
                    continue
            new_lines.append(line)

        for k, v in values.items():
            if k not in updated_keys and v:
                new_lines.append(f"{k}={v}")

        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")

        return True, "Saved configuration to local `.env` file as well."
    except Exception as exc:
        return False, f"Applied to current session (could not write `.env`: {exc})."


def render_admin_settings() -> None:
    """
    Renders the Admin Panel / System Settings page where authorized faculty/admin
    can configure Groq API Key, LLM Model selection, Qdrant URL/API Key, and RAG settings directly from UI.
    """
    if not st.session_state.get("authenticated", False):
        st.error("Unauthorized access.")
        return

    render_page_header(
        badge="Admin Control Panel",
        title="System & API Configuration",
        subtitle="Manage Groq API credentials, LLM model selection, Qdrant Cloud endpoint, and RAG retrieval tuning.",
        right_pill="Session Override Ready",
    )

    if "admin_config" not in st.session_state:
        st.session_state["admin_config"] = {}

    if "admin_flash_msg" in st.session_state:
        level, msg = st.session_state.pop("admin_flash_msg")
        if level == "success":
            st.success(msg)
        elif level == "warning":
            st.warning(msg)
        else:
            st.info(msg)

    curr_groq_key = get_config("GROQ_API_KEY")
    curr_groq_model = get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    curr_qdrant_url = get_config("QDRANT_URL")
    curr_qdrant_key = get_config("QDRANT_API_KEY")
    curr_collection = get_config("QDRANT_COLLECTION", COLLECTION_NAME)
    curr_chunk_size = int(get_config("CHUNK_SIZE", str(DEFAULT_CHUNK_SIZE)) or DEFAULT_CHUNK_SIZE)
    curr_chunk_overlap = int(get_config("CHUNK_OVERLAP", str(DEFAULT_CHUNK_OVERLAP)) or DEFAULT_CHUNK_OVERLAP)
    curr_top_k = int(get_config("TOP_K", "5") or 5)

    override_active = bool(st.session_state["admin_config"])
    render_kpi_cards(
        [
            {
                "label": "Groq LLM Key",
                "value": "Ready" if curr_groq_key else "Missing",
                "hint": f"Model: {curr_groq_model}",
                "icon": "⚡",
                "accent": "blue" if curr_groq_key else "amber",
            },
            {
                "label": "Qdrant Cloud",
                "value": "Ready" if (curr_qdrant_url and curr_qdrant_key) else "Missing",
                "hint": f"Collection: {curr_collection}",
                "icon": "🗄️",
                "accent": "emerald" if (curr_qdrant_url and curr_qdrant_key) else "amber",
            },
            {
                "label": "Config Source",
                "value": "Admin UI" if override_active else "Secrets / .env",
                "hint": f"Top-K: {curr_top_k} | Chunk: {curr_chunk_size}",
                "icon": "🎛️",
                "accent": "violet",
            },
        ]
    )

    with st.form("admin_settings_form"):
        with st.container(border=True):
            st.markdown("### 🤖 Groq LLM Configuration")
            c1, c2 = st.columns(2)
            with c1:
                groq_api_key = st.text_input(
                    "Groq API Key",
                    value=curr_groq_key,
                    type="password",
                    placeholder="gsk_...",
                    help="Obtain from console.groq.com",
                )
            with c2:
                model_options = GROQ_SUPPORTED_MODELS + ["Custom Model ID..."]
                default_idx = (
                    model_options.index(curr_groq_model)
                    if curr_groq_model in GROQ_SUPPORTED_MODELS
                    else len(model_options) - 1
                )
                selected_model_opt = st.selectbox(
                    "Groq LLM Model",
                    options=model_options,
                    index=default_idx,
                    help="Select a supported Groq model or choose Custom Model ID.",
                )

            custom_model_id = st.text_input(
                "Custom Model Identifier (optional — overrides dropdown if filled)",
                value=curr_groq_model if curr_groq_model not in GROQ_SUPPORTED_MODELS else "",
                placeholder="e.g., qwen/qwen3.8-27b or openai/gpt-oss-120b",
            )

        with st.container(border=True):
            st.markdown("### 🗄️ Qdrant Cloud Vector Database")
            q1, q2 = st.columns(2)
            with q1:
                qdrant_url = st.text_input(
                    "Qdrant Cluster Endpoint URL",
                    value=curr_qdrant_url,
                    placeholder="https://xxxx.cloud.qdrant.io",
                )
            with q2:
                qdrant_api_key = st.text_input(
                    "Qdrant API Key",
                    value=curr_qdrant_key,
                    type="password",
                    placeholder="Enter Qdrant Cloud API key",
                )

            qdrant_collection = st.text_input(
                "Qdrant Collection Name",
                value=curr_collection,
                help="Default: studentGPT",
            )

        with st.container(border=True):
            st.markdown("### 🧩 RAG & Chunking Parameters")
            r1, r2, r3 = st.columns(3)
            with r1:
                chunk_size = st.number_input("Chunk Size (chars)", min_value=200, max_value=2000, value=curr_chunk_size, step=50)
            with r2:
                chunk_overlap = st.number_input("Chunk Overlap (chars)", min_value=0, max_value=500, value=curr_chunk_overlap, step=25)
            with r3:
                top_k = st.number_input("Default Top-K Retrieval", min_value=1, max_value=20, value=curr_top_k, step=1)

            save_local_env = st.checkbox(
                "Also write keys to local `.env` file (recommended for local dev; leave unchecked on Streamlit Cloud)",
                value=False,
            )

        btn_col1, btn_col2 = st.columns([2, 1])
        with btn_col1:
            submitted = st.form_submit_button("💾 Save & Apply Settings", type="primary", use_container_width=True)
        with btn_col2:
            reset_clicked = st.form_submit_button("🔄 Reset UI Overrides", use_container_width=True)

        if reset_clicked:
            st.session_state["admin_config"] = {}
            st.session_state["admin_flash_msg"] = ("info", "Session overrides cleared. Reverted to `.env` / Streamlit Secrets values.")
            st.rerun()

        if submitted:
            chosen_model = (
                custom_model_id.strip()
                if custom_model_id.strip()
                else (DEFAULT_GROQ_MODEL if selected_model_opt == "Custom Model ID..." else selected_model_opt)
            )
            new_cfg = {
                "GROQ_API_KEY": groq_api_key.strip(),
                "GROQ_MODEL": chosen_model,
                "QDRANT_URL": qdrant_url.strip(),
                "QDRANT_API_KEY": qdrant_api_key.strip(),
                "QDRANT_COLLECTION": qdrant_collection.strip() or COLLECTION_NAME,
                "CHUNK_SIZE": str(int(chunk_size)),
                "CHUNK_OVERLAP": str(int(chunk_overlap)),
                "TOP_K": str(int(top_k)),
            }
            st.session_state["admin_config"] = new_cfg
            flash_msg = "Configuration applied to active session!"
            flash_level = "success"

            if save_local_env:
                ok, env_msg = _save_to_local_env(
                    {
                        "GROQ_API_KEY": new_cfg["GROQ_API_KEY"],
                        "GROQ_MODEL": new_cfg["GROQ_MODEL"],
                        "QDRANT_URL": new_cfg["QDRANT_URL"],
                        "QDRANT_API_KEY": new_cfg["QDRANT_API_KEY"],
                        "QDRANT_COLLECTION": new_cfg["QDRANT_COLLECTION"],
                    }
                )
                flash_msg = f"{flash_msg} {env_msg}"
                if not ok:
                    flash_level = "warning"

            st.session_state["admin_flash_msg"] = (flash_level, flash_msg)
            st.rerun()

    with st.container(border=True):
        st.markdown("### 🔌 Live Connection Diagnostics")
        t1, t2 = st.columns(2)
        with t1:
            if st.button("Test Qdrant Cloud Connection", use_container_width=True):
                with st.spinner("Testing Qdrant Cloud..."):
                    ok, msg = test_qdrant_connection(
                        get_config("QDRANT_URL"),
                        get_config("QDRANT_API_KEY"),
                        get_config("QDRANT_COLLECTION", COLLECTION_NAME),
                    )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

        with t2:
            if st.button("Test Groq LLM Connection", use_container_width=True):
                with st.spinner("Testing Groq API..."):
                    ok, msg = test_groq_connection(
                        get_config("GROQ_API_KEY"),
                        get_config("GROQ_MODEL", DEFAULT_GROQ_MODEL),
                    )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    st.info(
        "**Security Scope (Version 1):** This panel is restricted to the department-level faculty/admin account. "
        "Multi-faculty role-based access control and audit logging are planned for future releases."
    )
