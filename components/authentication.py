import hmac
import streamlit as st

from config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME, get_config
from utils.ui import render_html


def is_authenticated() -> bool:
    """Returns True if the user is currently authenticated in this session."""
    return bool(st.session_state.get("authenticated", False))


def verify_credentials(username: str, password: str) -> bool:
    """Validates login credentials against Secrets/Env (with V1 initial fallback)."""
    expected_user = get_config("ADMIN_USERNAME", DEFAULT_ADMIN_USERNAME)
    expected_pass = get_config("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)

    user_ok = hmac.compare_digest(username.strip().encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = hmac.compare_digest(password.encode("utf-8"), expected_pass.encode("utf-8"))
    return user_ok and pass_ok


def logout() -> None:
    """Clears authentication state and returns user to login page."""
    st.session_state["authenticated"] = False
    st.session_state.pop("username", None)
    st.rerun()


def render_login_form_card() -> None:
    """Renders the glassmorphic Faculty & Admin sign-in card (shared with the public landing page)."""
    with st.container(border=True):
        st.markdown("### 🔐 Faculty & Admin Sign In")
        st.caption("Access student records, ingestion, AI assistant, and Admin API settings.")

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Department Username", placeholder="e.g. itdepartment_db")
            password = st.text_input("Password", type="password", placeholder="Enter faculty password")
            st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button("Sign In to Workspace →", use_container_width=True, type="primary")

            if submitted:
                if not username or not password:
                    st.error("Please enter both username and password.")
                elif verify_credentials(username, password):
                    st.session_state["authenticated"] = True
                    st.session_state["username"] = username.strip()
                    st.success("Authentication successful. Loading StudentGPT...")
                    st.rerun()
                else:
                    st.error("Invalid username or password. Please try again.")

        render_html(
            """
            <div style="text-align:center; margin-top:8px; color:#64748B; font-size:0.76rem;">
                Session-based faculty authentication • Strictly grounded RAG
            </div>
            """
        )


def render_login_page() -> None:
    """Renders the public home landing page with integrated Faculty Sign In."""
    from components.landing import render_public_landing_page

    render_public_landing_page()
