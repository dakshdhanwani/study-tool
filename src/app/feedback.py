"""Short action confirmations that can survive a Streamlit rerun."""
from __future__ import annotations

import streamlit as st


def queue_toast(message: str) -> None:
    st.session_state.setdefault("_action_toasts", []).append(message)


def render_toasts() -> None:
    for message in st.session_state.pop("_action_toasts", []):
        st.toast(message)
