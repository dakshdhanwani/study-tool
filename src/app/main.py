"""
TrueCite — main entry point.

Run with:
    streamlit run src/app/main.py
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from src.app.static.icons import outline_styles

st.set_page_config(
    page_title="TrueCite",
    page_icon=":material/book_2:",
    layout="wide",
    initial_sidebar_state="auto",
)

# ── Load .env ─────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except Exception:
    pass


theme_path = Path(__file__).parent / "static" / "theme.css"
st.html(f"<style>{theme_path.read_text(encoding='utf-8')}\n{outline_styles()}</style>")


# ── Session state bootstrap ───────────────────────────────────────────────────
_SESSION_DEFAULTS = {"bm25": None, "page": "ask"}

if "user_id" not in st.session_state:
    st.session_state["user_id"] = str(uuid.uuid4())

for _k, _v in _SESSION_DEFAULTS.items():
    st.session_state.setdefault(_k, _v)

user_id = st.session_state["user_id"]

if "memory" not in st.session_state:
    from src.app.backend import get_memory
    st.session_state.memory = get_memory(user_id)
    st.session_state["_empty_thread_id"] = st.session_state.memory.session_id

if "session_mgr" not in st.session_state:
    from src.conversation.session import SessionManager
    st.session_state.session_mgr = SessionManager(st.session_state.memory)


# ── Render app ────────────────────────────────────────────────────────────────
from src.app.feedback import render_toasts
from src.app.sidebar import render_sidebar, maybe_render_api_key_dialog
from src.app.page_ask import render_ask_page

render_toasts()
render_sidebar()
render_ask_page()
render_toasts()

# The modal fires here when an earlier action (ask/upload/index) requested
# an API key. The app is otherwise fully browsable without one.
maybe_render_api_key_dialog()
