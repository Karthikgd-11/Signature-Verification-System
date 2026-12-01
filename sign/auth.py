import os
import streamlit as st

from .config import DEFAULT_ADMIN_PASSWORD


def require_admin() -> bool:
    """Prompt for an admin password and return True if correct.

    Uses Streamlit session_state to persist login per session.
    ADMIN_PASSWORD can be configured via environment variable; falls back to DEFAULT_ADMIN_PASSWORD.
    """
    if st.session_state.get("is_admin_authenticated"):
        return True

    configured = os.environ.get("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)
    with st.expander("Admin Login", expanded=True):
        pwd = st.text_input("Enter admin password", type="password")
        if st.button("Login"):
            if pwd == configured:
                st.session_state["is_admin_authenticated"] = True
                st.success("Admin authenticated")
                return True
            else:
                st.error("Invalid password")
    return False
