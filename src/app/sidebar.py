"""Workspace navigation and on-demand Gemini setup."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
from html import escape

import streamlit as st

from src.app.feedback import queue_toast
from src.app.static.icons import icon, outline_button

PROJECT_ROOT = Path(__file__).parent.parent.parent
_KEY_PLACEHOLDER = "your_gemini_api_key_here"

_NAV_ITEMS = (
    ("Ask", "ask", "message-square"),
    ("Sources", "materials", "layers"),
    ("Notes", "revision", "file-text"),
    ("Citations", "citations", "quote"),
    ("Study threads", "thread", "messages-square"),
    ("Saved", "saved", "bookmark"),
)


@st.cache_data(ttl=30, show_spinner=False)
def _chunk_count(user_id: str) -> int:
    try:
        from src.app.backend import get_vector_store
        return get_vector_store(user_id).collection_size()
    except Exception:
        return 0


@st.cache_data(ttl=30, show_spinner=False)
def _registered_docs(user_id: str) -> list[dict]:
    try:
        from src.app.backend import get_registry
        return get_registry(user_id).list_documents()
    except Exception:
        return []


def _active_key() -> str:
    from src.config import GEMINI_API_KEY
    key = (
        st.session_state.get("gemini_api_key")
        or os.environ.get("GEMINI_API_KEY")
        or GEMINI_API_KEY
    ).strip()
    return "" if key == _KEY_PLACEHOLDER else key


def _save_key_to_secrets(key: str) -> None:
    secrets_path = PROJECT_ROOT / ".streamlit" / "secrets.toml"
    secrets_path.parent.mkdir(parents=True, exist_ok=True)
    content = f"GEMINI_API_KEY = {json.dumps(key)}\n"
    if secrets_path.exists():
        original = secrets_path.read_text(encoding="utf-8")
        content = content + re.sub(r"(?m)^GEMINI_API_KEY\s*=.*(?:\n|$)", "", original)
    secrets_path.write_text(content, encoding="utf-8")
    try:
        os.chmod(secrets_path, 0o600)
    except OSError:
        pass


@st.dialog("Connect Gemini")
def _api_key_dialog(reason: str, resume: tuple[str, ...]) -> None:
    st.write(reason)
    st.markdown("[Get a Gemini API key](https://aistudio.google.com/app/apikey)")
    with st.form("gemini_key_form"):
        key = st.text_input("Gemini API key", type="password", placeholder="AIza…")
        save, cancel = st.columns(2, gap="small")
        saved = save.form_submit_button("Save key", type="primary")
        cancelled = cancel.form_submit_button("Cancel")
        if cancelled:
            st.rerun()
        if saved:
            key = key.strip()
            if not key or key == _KEY_PLACEHOLDER:
                st.error("Enter your Gemini API key.")
                return
            try:
                _save_key_to_secrets(key)
            except OSError as exc:
                st.error(f"Could not save the key on this server: {exc}")
                return
            st.session_state.gemini_api_key = key
            os.environ["GEMINI_API_KEY"] = key
            if resume:
                st.session_state["_gemini_resume"] = resume
            queue_toast("Gemini key saved")
            st.rerun()


def has_api_key() -> bool:
    return bool(_active_key())


def request_api_key(
    reason: str = "Add your API key to ask questions and transcribe scanned materials.",
    resume: tuple[str, ...] = (),
) -> None:
    st.session_state["_gemini_dialog"] = (reason, resume)


def ensure_api_key(reason: str, resume: tuple[str, ...]) -> bool:
    if has_api_key():
        return True
    request_api_key(reason, resume)
    return False


def maybe_render_api_key_dialog() -> None:
    request = st.session_state.pop("_gemini_dialog", None)
    if request is not None:
        _api_key_dialog(*request)


def _show_study_thread(page: str) -> None:
    from src.conversation.session import SessionManager

    st.session_state.session_mgr = SessionManager(st.session_state.memory)
    for key in ("example", "_gemini_resume", "_draft",
                "cc_composer_input", "cc_thread_composer_input"):
        st.session_state.pop(key, None)
    st.session_state.page = page


def switch_study_thread(session_id: str, page: str) -> None:
    st.session_state.memory.switch_session(session_id)
    _show_study_thread(page)


def start_study_thread(page: str) -> None:
    """Reuse the current empty thread or the unused draft from this browser session."""
    memory = st.session_state.memory
    if not any(turn["role"] == "user" for turn in memory.get_full_history()):
        st.session_state["_empty_thread_id"] = memory.session_id
        st.session_state.pop("example", None)
        st.session_state.page = page
        queue_toast("This thread is ready for your first question")
        return

    draft = st.session_state.get("_empty_thread_id")
    if draft and draft != memory.session_id:
        switch_study_thread(draft, page)
        queue_toast("Reopened your empty thread")
        return

    st.session_state["_empty_thread_id"] = memory.new_session()
    _show_study_thread(page)
    queue_toast("Study thread created")


def _render_recent_threads() -> None:
    try:
        sessions = [
            row for row in st.session_state.memory.list_sessions()
            if row.get("name") or row.get("topics") or row.get("docs_discussed")
        ][:3]
    except Exception:
        sessions = []

    st.html('<div class="tc-side-label">Recent threads</div>')
    if not sessions:
        st.caption("Your threads will appear here.")
        return

    with st.container(key="recent_threads"):
        for session in sessions:
            topics = session.get("topics") or []
            title = session.get("name") or (topics[0] if topics else "Untitled thread")
            label = title if len(title) < 27 else title[:25] + "…"
            if outline_button(label, "clock", key=f"t_{session['session_id']}",
                              help=title, use_container_width=True):
                switch_study_thread(session["session_id"], "thread")
                st.rerun()


def _render_library(docs: list[dict]) -> None:
    st.html('<div class="tc-side-label">Library</div>')
    if not docs:
        if outline_button("Add a source", "folder", key="sidebar_add_source",
                          use_container_width=True):
            st.session_state.page = "materials"
            st.rerun()
        return

    rows = "".join(
        f'<li>{icon("file-text", size=14)}<span>{escape(doc["source_file"])}</span></li>'
        for doc in docs[:2]
    )
    st.markdown(
        f'<ul class="tc-side-library" aria-label="Recent sources">{rows}</ul>',
        unsafe_allow_html=True,
    )


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            '<div class="tc-brand">'
            f'<span class="tc-brand-icon">{icon("book-open", size=22, stroke=1.8)}</span>'
            '<span>TrueCite</span></div>',
            unsafe_allow_html=True,
        )

        if outline_button("New study thread", "plus", key="sidebar_new_chat",
                          type="primary", use_container_width=True):
            start_study_thread("ask")
            st.rerun()

        st.html('<div class="tc-side-label">Workspace</div>')
        with st.container(key="workspace_nav"):
            for label, page, symbol in _NAV_ITEMS:
                active = st.session_state.page == page
                if outline_button(label, symbol, key=f"nav_{page}",
                                  type="primary" if active else "secondary", use_container_width=True):
                    st.session_state.page = page
                    st.rerun()

        user_id = st.session_state.get("user_id", "")
        docs = _registered_docs(user_id)
        _render_library(docs)
        _render_recent_threads()

        count = _chunk_count(user_id)
        label = f"{len(docs)} indexed {'file' if len(docs) == 1 else 'files'}" if count else "No sources indexed"
        state = "ready" if count else "empty"
        st.html(
            '<div class="tc-library-state">'
            f'<span class="tc-status-dot {state}"></span><span>{label}</span></div>'
        )

        connected = has_api_key()
        if outline_button("Gemini settings" if connected else "Connect Gemini", "settings",
                          key="gemini_settings", use_container_width=True):
            request_api_key()
