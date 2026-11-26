import os
import streamlit as st
from dotenv import load_dotenv

# Load local environment variables from .env
load_dotenv(override=True)


def _read_custom_env_fallback(target_keys: list[str]) -> str:
    """Fallback parser for .env files formatted with `Key : Value` instead of `KEY=VALUE`."""
    env_path = os.path.join(os.getcwd(), ".env")
    if not os.path.exists(env_path):
        return ""
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                for sep in ("=", ":"):
                    if sep in stripped:
                        k, v = stripped.split(sep, 1)
                        # Only split on ":" if left side doesn't look like a URL scheme
                        if sep == ":" and k.strip().lower() in ("http", "https"):
                            continue
                        if k.strip().lower() in [tk.lower() for tk in target_keys]:
                            val = v.strip().strip('"\'')
                            if val:
                                return val
                        break
    except Exception:
        pass
    return ""


def get_config(key: str, default: str = "") -> str:
    """
    Retrieve configuration value with priority:
    1. st.session_state (Dynamic Admin Panel override)
    2. Streamlit secrets (Streamlit Cloud deployment)
    3. Environment variables / .env
    4. Default value
    """
    # 1. Session state override (set via Admin UI)
    if "admin_config" in st.session_state and key in st.session_state["admin_config"]:
        val = st.session_state["admin_config"][key]
        if val:
            return str(val).strip()

    # 2. Streamlit Secrets
    try:
        if hasattr(st, "secrets") and key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass

    # 3. Environment Variables
    env_val = os.getenv(key)
    if env_val:
        return env_val.strip()

    # 4. Handle common variations in .env (including `Key : Value` format)
    env_mappings = {
        "QDRANT_URL": ["QDRANT_URL", "Cluster Endpoint", "ClusterEndpoint", "CLUSTER_ENDPOINT"],
        "QDRANT_API_KEY": ["QDRANT_API_KEY", "qdrantapikey", "ClusterEndpoint_apikey", "ClusterEndpoint_ApiKey", "CLUSTER_ENDPOINT_APIKEY"],
        "GROQ_API_KEY": ["GROQ_API_KEY", "groq_api_key"],
    }
    if key in env_mappings:
        for alt_key in env_mappings[key]:
            val = os.getenv(alt_key)
            if val:
                return val.strip()
        fallback_val = _read_custom_env_fallback(env_mappings[key])
        if fallback_val:
            return fallback_val

    return default

# ── Application Defaults ─────────────────────────────────────────
APP_NAME = "StudentGPT"
APP_DESCRIPTION = "AI-Powered University Student Information & Retrieval System"
COLLECTION_NAME = "studentGPT"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

# ── Chunking Settings ────────────────────────────────────────────
DEFAULT_CHUNK_SIZE = 700
DEFAULT_CHUNK_OVERLAP = 100

# ── Default Admin Credentials ────────────────────────────────────
DEFAULT_ADMIN_USERNAME = "itdepartment_db"
DEFAULT_ADMIN_PASSWORD = "itdept123456"

# ── Supported Models for Groq ───────────────────────────────────
GROQ_SUPPORTED_MODELS = [
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "allam-2-7b",
]
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
