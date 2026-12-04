"""The TrueCite study workspace and its Streamlit views."""
from __future__ import annotations

from html import escape
from pathlib import Path
import re

import streamlit as st

from src.app.feedback import queue_toast
from src.app.sidebar import (
    _active_key, _chunk_count, _registered_docs, ensure_api_key,
    has_api_key, request_api_key, start_study_thread, switch_study_thread,
)
from src.app.static.icons import icon, outline_button, outline_control
from src.app.study_examples import EXAMPLE_CHUNKS, SOURCE_NAME, STUDY_PROMPTS
from src.generation.citation_parser import Citation, get_refusal_reason, parse_citations

_CITATION = re.compile(r"\[([^\[\]]+?):(\d+|[A-Za-z][\w\-]*)\]")
_PAGE_NAMES = {
    "ask": "Ask", "materials": "Sources", "thread": "Study threads",
    "saved": "Saved", "revision": "Notes", "citations": "Citations",
}
_UPLOAD_TYPES = {
    "Lecture PDF": (["pdf"], "lectures"),
    "Slide PDF": (["pdf"], "slides"),
    "Notes": (["md", "txt"], "notes"),
    "Handwritten photo": (["png", "jpg", "jpeg"], "handwritten"),
}
_FORMAT_LABELS = {
    "pdf-lecture": "Lecture PDF", "pdf-slide": "Slide PDF", "markdown": "Markdown",
    "text": "Text", "handwritten": "Handwritten", "image-ocr": "Scan",
}


def _go(page: str) -> None:
    st.session_state.page = page
    st.rerun()


def _workspace_header(page: str) -> None:
    from src.app.backend import is_local_mode

    label = _PAGE_NAMES[page]
    mode = "Local workspace" if is_local_mode() else "Cloud workspace"
    st.markdown(
        '<div class="tc-topbar"><div class="tc-breadcrumb">'
        f'{icon("folder", size=16)}<span>Workspace</span><span class="tc-slash">/</span>'
        f'<strong>{label}</strong></div>'
        f'<div class="tc-mode"><span class="tc-status-dot ready"></span>{mode}</div></div>',
        unsafe_allow_html=True,
    )


def _page_heading(title: str, description: str) -> None:
    st.html(
        f'<header class="tc-page-heading"><h1>{escape(title)}</h1>'
        f'<p>{escape(description)}</p></header>'
    )


def _gemini_notice() -> None:
    if has_api_key():
        return
    with st.container(key="gemini_notice"):
        st.html(
            '<div class="tc-gemini-notice" role="status">'
            f'{icon("alert-triangle", size=17)}'
            '<div class="tc-gemini-copy"><strong>Gemini API key not set</strong>'
            '<p>Connect Gemini to ask questions and read scanned materials.</p></div></div>'
        )
        if outline_button("Add API key", "key", key="gemini_notice_setup"):
            request_api_key()


def _blank_state(symbol: str, title: str, description: str) -> None:
    st.markdown(
        '<div class="tc-blank">'
        f'<span class="tc-blank-icon">{icon(symbol, size=23)}</span>'
        f'<h2>{escape(title)}</h2><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )


def render_ask_page() -> None:
    page = st.session_state.get("page", "ask")
    pending = st.session_state.get("_gemini_resume", ())
    if pending[:1] == ("query",) and page in ("ask", "thread"):
        st.session_state.pop("_gemini_resume")
        if _run_query(pending[1]):
            st.session_state.page = page = "ask"
    _workspace_header(page)
    _gemini_notice()
    {
        "ask": _ask, "materials": _materials, "thread": _thread,
        "saved": _saved, "revision": _revision, "citations": _citations,
    }[page]()


def _run_query(question: str) -> bool:
    if not ensure_api_key("Add a Gemini API key to answer this question.", ("query", question)):
        return False

    try:
        from src.app.backend import get_vector_store
        from src.conversation.query_expander import expand_query
        from src.generation.generator import configure_gemini, generate_answer
        from src.retrieval.bm25_index import BM25Index
        from src.retrieval.hybrid_search import hybrid_search
        from src.retrieval.reranker import get_reranker

        with st.spinner("Searching your materials…"):
            store = get_vector_store(st.session_state.user_id)
            if not store.collection_size():
                st.warning("Add and index materials before asking a question.")
                return False

            st.toast("Question submitted")
            if st.session_state.bm25 is None:
                keyword_index = BM25Index()
                keyword_index.build(store.get_all_chunks())
                st.session_state.bm25 = keyword_index

            memory = st.session_state.memory
            manager = st.session_state.session_mgr
            history = memory.get_history()
            expanded = expand_query(question, history, manager.state)
            configure_gemini(api_key=_active_key())
            candidates = hybrid_search(expanded, store, st.session_state.bm25, top_k=14)
            chunks = get_reranker().rerank(expanded, candidates, top_k=6)
            result = generate_answer(expanded, chunks, conversation_history=history)

            if result.answer.startswith("ERROR:"):
                st.toast("Gemini couldn’t answer this question")
                st.error("Gemini couldn’t complete this request. Try again in a moment.")
                with st.expander("Error details"):
                    st.text(result.answer)
                return False

            memory.add_turn("user", question)
            if st.session_state.get("_empty_thread_id") == memory.session_id:
                st.session_state.pop("_empty_thread_id")
            turn_id = memory.add_turn(
                "assistant", result.answer,
                citations=[{"source": item.source_file, "page": item.page_number}
                           for item in result.citations],
            )
            manager.update_from_answer(question, result.answer, chunks, result.citations)
            st.session_state.setdefault("turn_chunks", {})[turn_id] = chunks
        st.session_state["_draft"] = ""
        queue_toast("Response ready" if result.is_refusal else "Answer ready")
        return True
    except Exception as exc:
        st.toast("Couldn’t search your materials")
        st.error("TrueCite couldn’t search your materials.")
        with st.expander("Error details"):
            st.text(str(exc))
        return False


def _history() -> list[dict]:
    memory = st.session_state.memory
    try:
        return memory.get_full_history()
    except Exception:
        return memory.get_history()


# Source links use exact filename and page matches and never imply claim verification.
def _source_key(source: str, page: str | int) -> tuple[str, str]:
    return source.strip().casefold(), str(page).strip().casefold()


def _sources(text: str, chunks: list[dict]) -> list[tuple[Citation, dict | None]]:
    pages = {}
    for chunk in chunks:
        meta = chunk.get("metadata", chunk)
        key = _source_key(meta.get("source_file", ""), meta.get("page_number", ""))
        pages.setdefault(key, chunk)
    return [(ref, pages.get(_source_key(ref.source_file, ref.page_number)))
            for ref in parse_citations(text)]


def _thread_citations(turns: list[dict]) -> list[tuple[Citation, dict | None]]:
    """List distinct source pages in newest-first order for the current thread."""
    by_page = {}
    turn_chunks = st.session_state.get("turn_chunks", {})
    for turn in reversed(turns):
        if turn["role"] != "assistant":
            continue
        for ref, chunk in _sources(turn["content"], turn_chunks.get(turn.get("id"), [])):
            key = _source_key(ref.source_file, ref.page_number)
            if key not in by_page or (by_page[key][1] is None and chunk is not None):
                by_page[key] = (ref, chunk)
    return list(by_page.values())


def _citations() -> None:
    _page_heading("Citations", "Review the source pages cited in this study thread.")
    references = _thread_citations(_history())
    if not references:
        _blank_state("quote", "No citations in this thread", "Source references appear here after a cited answer.")
        if outline_button("Try an example", "arrow-up-right", key="citations_example"):
            st.session_state.example = 1
            _go("ask")
        return

    with st.container(key="evidence_panel"):
        _render_evidence(references, "thread-citation")


def _answer_markdown(text: str, sources: list[tuple], scope: str = "") -> str:
    links = {_source_key(ref.source_file, ref.page_number): (index, chunk)
             for index, (ref, chunk) in enumerate(sources, 1)}
    parts = []
    start = 0
    for match in _CITATION.finditer(text):
        parts.append(escape(text[start:match.start()], quote=False))
        source, page = match.groups()
        index, chunk = links[_source_key(source, page)]
        label = escape(f"{source}, page {page}")
        if scope and chunk is not None:
            parts.append(
                f'<a class="tc-cite" href="#{scope}-{index}" title="{label}" '
                f'aria-label="Source {index}, {label}">{index}</a>'
            )
        else:
            parts.append(f'<span class="tc-cite" title="{label}">{escape(match[0])}</span>')
        start = match.end()
    parts.append(escape(text[start:], quote=False))
    return "".join(parts)


def _render_evidence(sources: list[tuple], scope: str) -> None:
    linked = sum(chunk is not None for _, chunk in sources)
    count = f"{linked} of {len(sources)} linked" if sources else "No citations"
    st.markdown(
        '<div class="tc-evidence-heading"><h2>'
        f'{icon("quote", size=17)} Evidence</h2><span>{count}</span></div>',
        unsafe_allow_html=True,
    )
    if not sources:
        st.caption("This answer contains no source references.")
        return

    for index, (ref, chunk) in enumerate(sources, 1):
        source = escape(ref.source_file)
        page = escape(ref.page_number)
        if chunk is None:
            excerpt = '<p class="tc-source-unavailable">Passage unavailable in this view.</p>'
        else:
            text = escape(chunk.get("text", "").strip())
            excerpt = f'<blockquote>{text}</blockquote>' if text else ""
        st.html(
            f'<article class="tc-source" id="{scope}-{index}">'
            f'<div class="tc-source-head"><span class="tc-cite">{index}</span>'
            f'<div><h3>{source}</h3><p>Page {page}</p></div></div>{excerpt}</article>'
        )
        if chunk is not None:
            meta = chunk.get("metadata", chunk)
            if float(meta.get("ocr_confidence", 1)) < 0.7:
                st.caption("Low-confidence transcription. Check the original page when available.")
            image = meta.get("page_image_path") or chunk.get("page_image_path")
            if image and Path(image).is_file():
                with st.expander(f"View page {ref.page_number} of {ref.source_file}"):
                    st.image(image, caption=f"{ref.source_file} · Page {ref.page_number}")


def _render_question(text: str) -> None:
    st.html(
        '<div class="tc-question"><span>Your question</span>'
        f'<p>{escape(text)}</p></div>'
    )


def _render_answer(text: str, sources: list[tuple], scope: str = "") -> None:
    st.markdown(
        '<div class="tc-answer-byline">'
        f'<span>{icon("sparkles", size=16)}</span><strong>TrueCite</strong></div>',
        unsafe_allow_html=True,
    )
    if text.strip().startswith("NOT_IN_MATERIALS:"):
        st.warning("The retrieved materials don’t contain enough evidence to answer this question.")
        reason = get_refusal_reason(text)
        if reason:
            st.caption(reason)
        return

    st.markdown(_answer_markdown(text, sources, scope), unsafe_allow_html=True)


def _render_comparison(question: str, answer: str) -> None:
    """Keep the study table for comparisons with identifiable concepts."""
    match = re.search(r"(?:compare|comparing|difference between)\s+(.{3,48}?)\s+and\s+"
                      r"((?:[\w'-]+\s*){1,4})", question, re.IGNORECASE)
    if not match:
        return
    left, right = (name.strip() for name in match.groups())
    aspects = {
        "Approach": r"\b(?:approach|greedy|dynamic|partition|merge|relax)",
        "Time complexity": r"\bO\(",
        "Space": r"\b(?:space|memory)\b",
        "Stability": r"\b(?:stable|unstable)\b",
        "Edge weights": r"\b(?:negative|weights?)\b",
        "Use cases": r"\b(?:applications?|use cases?)\b",
    }
    sentences = re.split(r"(?<=[.!?])\s+|\n+", answer)
    rows = []
    for aspect, pattern in aspects.items():
        matches = (
            next((sentence for sentence in sentences if name.casefold() in sentence.casefold()
                  and re.search(pattern, sentence, re.IGNORECASE)), "")
            for name in (left, right)
        )
        left_excerpt, right_excerpt = matches
        if left_excerpt or right_excerpt:
            rows.append({"Aspect": aspect, left: left_excerpt or "—", right: right_excerpt or "—"})
    if rows:
        with st.expander("Comparison table"):
            st.table(rows)


def _pin_action(turn: dict) -> None:
    turn_id = turn.get("id")
    if not turn_id:
        return
    pinned = turn.get("is_pinned", False)
    label = "Unpin answer" if pinned else "Pin answer"
    if outline_button(label, "bookmark", key=f"pin_{turn_id}"):
        memory = st.session_state.memory
        if pinned:
            memory.unpin_turn(turn_id)
        else:
            memory.pin_turn(turn_id)
        queue_toast("Answer unpinned" if pinned else "Answer pinned")
        st.rerun()


def _render_thread_turn(turn: dict) -> None:
    content = turn["content"]
    if turn["role"] == "user":
        _render_question(content)
        return

    chunks = st.session_state.get("turn_chunks", {}).get(turn.get("id"), [])
    sources = _sources(content, chunks)
    _render_answer(content, sources)
    if sources:
        with st.expander("Source references"):
            _render_evidence(sources, f"ref-{turn.get('id')}")
    _pin_action(turn)


# Ask and the interactive example
def _composer(key: str, ready: bool, placeholder: str = "Ask about your materials…") -> str:
    input_key = f"{key}_input"
    if key == "cc_composer" and "_draft" in st.session_state:
        st.session_state[input_key] = st.session_state.pop("_draft")

    with st.container(key=f"{key}_surface"):
        with st.form(key):
            question_col, button_col = st.columns([5, 1], gap="small", vertical_alignment="bottom")
            with question_col:
                with outline_control("search", input_key):
                    question = st.text_input(
                        "Your question", key=input_key, label_visibility="collapsed",
                        placeholder=placeholder if ready else "Add a source to ask a question",
                        disabled=not ready,
                    )
            with button_col:
                with outline_control("arrow-right", key):
                    sent = st.form_submit_button(
                        "Ask", type="primary", use_container_width=True, disabled=not ready,
                    )
        if ready and sent and not question.strip():
            st.caption("Enter a question to continue.")
        if key == "cc_composer":
            with st.container(key="composer_actions"):
                shortcuts, example = st.columns(2, gap="small", vertical_alignment="center")
                with shortcuts:
                    _render_shortcuts(ready, "ask_shortcut")
                with example:
                    if outline_button("Try an example", "arrow-up-right", key="ask_try_example",
                                      type="tertiary"):
                        st.session_state.example = 1
                        st.rerun()
        elif not ready:
            st.caption("PDFs, text notes, and handwritten scans")
    return question.strip() if sent else ""


def _choose_shortcut(key: str, ready: bool) -> None:
    index = st.session_state[key]
    st.session_state[key] = None
    if index is None:
        return
    if ready:
        st.session_state._draft = STUDY_PROMPTS[index][1]
    else:
        st.session_state.example = index


def _render_shortcuts(ready: bool, key: str) -> None:
    with st.container(key=f"{key}_menu"):
        st.selectbox(
            "Study shortcuts",
            range(len(STUDY_PROMPTS)),
            index=None,
            placeholder="Study shortcuts",
            format_func=lambda index: STUDY_PROMPTS[index][0],
            label_visibility="collapsed",
            key=key,
            on_change=_choose_shortcut,
            args=(key, ready),
        )


def _workspace_card(label: str, symbol: str, page: str, title: str, detail: str, *, example: bool) -> None:
    badge = '<span class="tc-example-badge">Example</span>' if example else ""
    description = escape(detail)
    if example and page == "revision":
        description = 'Divide the list, sort each half, then <mark>merge the two sorted halves.</mark>'
    with st.container(key=f"overview_{page}"):
        st.markdown(
            '<article class="tc-overview-card">'
            f'<header>{icon(symbol, size=17)}<h2>{label}</h2>{badge}</header>'
            f'<h3>{escape(title)}</h3><p>{description}</p></article>',
            unsafe_allow_html=True,
        )
        if outline_button(f"Open {label.lower()}", "arrow-up-right", key=f"overview_open_{page}",
                          type="tertiary"):
            _go(page)


def _recent_workspace(docs: list[dict], note: dict | None, citation: Citation | None) -> None:
    rows = [
        ("file-text", doc["source_file"], _FORMAT_LABELS.get(doc.get("format"), "Document"),
         f'{doc["page_count"]} pages' if doc.get("page_count") else "Indexed")
        for doc in docs[:3]
    ]
    if note:
        rows.insert(1, ("file-text", note["title"], "Note", "Current thread"))
    if citation:
        rows.insert(2, ("quote", citation.source_file, "Citation", f"Page {citation.page_number}"))
    if not rows:
        rows = [
            ("file-text", SOURCE_NAME, "PDF", "Example"),
            ("file-text", "Merge sort", "Note", "Example"),
            ("quote", "Sorting algorithms", "Citation", "Example"),
        ]

    table_rows = "".join(
        f'<tr><th scope="row">{icon(symbol, size=15)}<span>{escape(name)}</span></th>'
        f'<td><span class="tc-recent-type">{escape(kind)}</span></td><td>{escape(info)}</td></tr>'
        for symbol, name, kind, info in rows[:3]
    )
    with st.container(key="recent_workspace"):
        heading, action = st.columns([4, 1.65], gap="small", vertical_alignment="center")
        with heading:
            st.markdown(
                f'<h2 class="tc-recent-heading">{icon("clock", size=20)} Recent workspace</h2>',
                unsafe_allow_html=True,
            )
        with action:
            if outline_button("View sources" if docs else "Add a source", "upload",
                              key="ask_add_materials", type="tertiary"):
                _go("materials")
        st.markdown(
            '<table class="tc-recent-table" aria-label="Recent workspace items">'
            '<thead><tr><th scope="col">Name</th><th scope="col">Type</th>'
            f'<th scope="col">Details</th></tr></thead><tbody>{table_rows}</tbody></table>',
            unsafe_allow_html=True,
        )


def _render_welcome(ready: bool, turns: list[dict]) -> str:
    docs = _registered_docs(st.session_state.user_id)
    doc = docs[0] if docs else None
    notes = st.session_state.session_mgr.state.concept_cards
    note = notes[-1] if notes else None
    citations = _thread_citations(turns)
    citation = citations[0][0] if citations else None

    with st.container(key="ask_landing"):
        with st.container(key="research_hero"):
            st.html('<div class="tc-hero-copy"><h1>Unlock knowledge from your sources</h1></div>')
            question = _composer("cc_composer", ready)
        with st.container(key="workspace_overview"):
            note_col, citation_col, source_col = st.columns(3, gap="small")
        with note_col:
            _workspace_card(
                "Notes", "file-text", "revision", note["title"] if note else "Merge sort",
                note.get("definition", "") if note else "", example=not note,
            )
        with citation_col:
            _workspace_card(
                "Citations", "quote", "citations", citation.source_file if citation else "Sorting algorithms",
                f"Page {citation.page_number}" if citation else f"{SOURCE_NAME} · Page 4", example=not citation,
            )
        with source_col:
            _workspace_card(
                "Sources", "layers", "materials", doc["source_file"] if doc else SOURCE_NAME,
                f'{_FORMAT_LABELS.get(doc.get("format"), "Document")} · {doc.get("page_count") or 0} pages'
                if doc else "PDF · Lecture notes", example=not doc,
            )
        _recent_workspace(docs, note, citation)
    return question


def _render_example(index: int) -> None:
    label, _, question, answer = STUDY_PROMPTS[index]
    with st.container(key="example_tools"):
        back, shortcuts = st.columns(2, gap="small")
        with back:
            if outline_button("Back to workspace", "arrow-left", key="close_example"):
                st.session_state.pop("example", None)
                st.rerun()
        with shortcuts:
            _render_shortcuts(False, "example_shortcut")
    _page_heading(label, "Example using sample material")
    with st.container(key="answer_layout"):
        conversation, evidence = st.columns([1.55, 1], gap="large")
        sources = _sources(answer, EXAMPLE_CHUNKS)
        with conversation:
            _render_question(question)
            with st.container(key="answer_card"):
                _render_answer(answer, sources, "sample")
        with evidence:
            with st.container(key="evidence_panel"):
                _render_evidence(sources, "sample")


def _ask() -> None:
    if "example" in st.session_state:
        _render_example(st.session_state.example)
        return

    ready = _chunk_count(st.session_state.user_id) > 0
    history = _history()
    turns = [turn for turn in history if not (
        turn["role"] == "assistant" and turn["content"].startswith("**Concept Card – ")
    )]
    if not turns:
        question = _render_welcome(ready, history)
    else:
        latest = next((i for i in range(len(turns) - 1, -1, -1)
                       if turns[i]["role"] == "assistant"), None)
        _page_heading("Ask your materials", "Follow citations to review the passages behind an answer.")
        with st.container(key="answer_layout"):
            conversation, evidence = st.columns([1.55, 1], gap="large")
            sources = []
            last_question = ""
            with conversation:
                for index, turn in enumerate(turns):
                    if turn["role"] == "user":
                        last_question = turn["content"]
                    if index != latest:
                        _render_thread_turn(turn)
                        continue
                    chunks = st.session_state.get("turn_chunks", {}).get(turn.get("id"), [])
                    sources = _sources(turn["content"], chunks)
                    with st.container(key="answer_card"):
                        _render_answer(turn["content"], sources, "answer")
                        _render_comparison(last_question, turn["content"])
                        _pin_action(turn)
            with evidence:
                with st.container(key="evidence_panel"):
                    _render_evidence(sources, "answer")
        question = _composer("cc_composer", ready)

    if question:
        if _run_query(question):
            st.rerun()


# Materials
def _refresh_library() -> None:
    _chunk_count.clear()
    _registered_docs.clear()
    st.session_state.bm25 = None


def _upload_materials(user_id: str) -> None:
    from src.app.backend import is_local_mode, upload_file_backend

    st.html(
        '<div class="tc-section-heading"><h2>Upload materials</h2></div>'
    )
    file_type = st.selectbox("Material type", list(_UPLOAD_TYPES))
    allowed, category = _UPLOAD_TYPES[file_type]
    uploads = st.file_uploader("Choose files", type=allowed, accept_multiple_files=True)
    clicked = outline_button("Index files", "plus", key="mat_index_btn",
                             type="primary", disabled=not uploads)
    pending = st.session_state.get("_gemini_resume", ())
    if pending[:1] == ("index",):
        st.session_state.pop("_gemini_resume")
    upload_action = ("index", category, *(upload.file_id for upload in uploads))
    if not uploads or (not clicked and pending != upload_action):
        return

    if not has_api_key():
        needs_ocr = category == "handwritten"
        if "pdf" in allowed:
            from src.ingestion.pdf_preflight import pdf_needs_ocr

            needs_ocr = any(pdf_needs_ocr(upload.getvalue()) for upload in uploads)
        if needs_ocr and not ensure_api_key(
            "Add a Gemini API key to read the scanned pages in these files.", upload_action,
        ):
            return

    st.toast("Indexing materials")
    successful = []
    for upload in uploads:
        try:
            path = upload_file_backend(user_id, category, upload.name, upload.getvalue())
            successful.append((upload, path))
        except Exception as exc:
            st.error(f"Could not upload {upload.name}: {exc}")

    if not successful:
        st.toast("No files were uploaded")
        return
    if is_local_mode():
        _ingest_files([Path(path) for _, path in successful], category)
    else:
        _ingest_files_cloud(user_id, successful, category)
    _refresh_library()


def _materials() -> None:
    _page_heading("Sources", "Add the documents TrueCite should search when you ask a question.")
    user_id = st.session_state.user_id
    with st.container(key="materials_layout"):
        upload, library = st.columns([1, 1.45], gap="large")
        with upload:
            with st.container(key="materials_upload"):
                _upload_materials(user_id)

        docs = _registered_docs(user_id)
        with library:
            with st.container(key="materials_library"):
                st.html(
                    '<div class="tc-section-heading"><h2>Indexed library</h2>'
                    f'<span>{len(docs)} {"file" if len(docs) == 1 else "files"}</span></div>'
                )
                if not docs:
                    _blank_state("folder", "Your library is empty", "Index your first file to start asking questions.")
                for doc in docs:
                    _material_row(user_id, doc)
                if docs and outline_button("Ask about these materials", "arrow-right",
                                           key="materials_open_ask"):
                    _go("ask")


def _material_row(user_id: str, doc: dict) -> None:
    filename = doc["source_file"]
    kind = _FORMAT_LABELS.get(doc.get("format"), "Document")
    with st.container(border=True):
        st.markdown(
            '<div class="tc-document">'
            f'<span class="tc-document-icon">{icon("file-text", size=19)}</span>'
            f'<div><h3>{escape(filename)}</h3><p>{kind} · {int(doc.get("page_count") or 0)} pages · '
            f'{int(doc.get("chunk_count") or 0)} chunks</p></div></div>',
            unsafe_allow_html=True,
        )
        with st.popover("Remove file"):
            st.write(f"Remove {filename} from your library?")
            if outline_button("Remove", "trash-2", key=f"del_{filename}"):
                _delete_document(user_id, filename, doc.get("storage_path") or doc.get("file_path") or "")
                _refresh_library()
                st.rerun()


# Study Thread, Saved, and Revision
def _thread() -> None:
    _page_heading("Study threads", "Revisit the questions and answers in your current thread.")
    memory = st.session_state.memory
    with st.expander("Manage threads"):
        sessions = memory.list_sessions()
        names = {row["session_id"]: row.get("name") or "Untitled thread" for row in sessions}
        if names:
            selected = st.selectbox(
                "Switch to a thread", list(names),
                format_func=lambda session_id: f"{names[session_id]} · {session_id[:6]}",
            )
            if st.button("Open thread", key="thread_switch_btn"):
                switch_study_thread(selected, "thread")
                st.rerun()
        with st.form("thread_rename"):
            name = st.text_input("Rename current thread", key="thread_rename_input")
            if st.form_submit_button("Rename") and name.strip():
                memory.rename_session(name.strip())
                queue_toast("Thread renamed")
                st.rerun()
        if outline_button("New thread", "plus", key="thread_new"):
            start_study_thread("thread")
            st.rerun()

    turns = _history()
    if not turns:
        _blank_state("messages-square", "Start a study thread",
                     "Questions and answers from this thread will appear here.")
    else:
        for turn in turns:
            _render_thread_turn(turn)

    ready = _chunk_count(st.session_state.user_id) > 0
    if question := _composer("cc_thread_composer", ready, "Ask a follow-up question…"):
        if _run_query(question):
            _go("ask")


def _saved() -> None:
    _page_heading("Saved answers", "Review the answers you pinned in this study thread.")
    pinned = st.session_state.memory.get_pinned()
    if not pinned:
        _blank_state("bookmark", "No pinned answers yet", "Pin an answer from Ask or Study Thread to save it here.")
        if outline_button("Go to Ask", "arrow-right", key="saved_open_ask"):
            _go("ask")
        return

    for turn in pinned:
        with st.container(border=True):
            _render_answer(turn["content"], _sources(turn["content"], []))
            _pin_action({"id": turn["id"], "is_pinned": True})
    if outline_button("Open study thread", "arrow-right", key="saved_open_thread"):
        _go("thread")


def _revision() -> None:
    _page_heading("Notes", "Collect definitions and key ideas in concept cards.")
    manager = st.session_state.session_mgr
    if outline_button("New concept card", "plus", key="rev_new_btn", type="primary"):
        st.session_state.rev_show_form = True

    if st.session_state.get("rev_show_form"):
        with st.form("cc_new_card"):
            title = st.text_input("Concept name")
            definition = st.text_area("Definition or key points", height=100)
            sources = st.text_input("Sources (comma-separated)")
            submit, close = st.columns([1, 1])
            if submit.form_submit_button("Save card", type="primary"):
                if title.strip() and definition.strip():
                    manager.save_concept_card(
                        title.strip(), definition.strip(),
                        [source.strip() for source in sources.split(",") if source.strip()],
                    )
                    st.session_state.rev_show_form = False
                    queue_toast("Concept card saved")
                    st.rerun()
                st.error("Enter a concept name and a definition.")
            if close.form_submit_button("Cancel"):
                st.session_state.rev_show_form = False
                st.rerun()

    cards = manager.state.concept_cards
    if not cards:
        _blank_state("clipboard-list", "Your revision board is empty",
                     "Create a card for a concept you want to remember.")
        return

    for card in cards:
        with st.container(border=True):
            title = escape(card["title"])
            body = escape(card.get("definition", ""))
            sources = escape(", ".join(card.get("sources", [])))
            st.html(f'<div class="tc-concept"><h2>{title}</h2><p>{body}</p><small>{sources}</small></div>')

def _delete_document(user_id: str, source_file: str, storage_path: str = "") -> None:
    complete = True
    try:
        from src.app.backend import get_vector_store
        get_vector_store(user_id).delete_chunks_for_document(source_file)
    except Exception as exc:
        complete = False
        st.warning(f"Could not remove vectors: {exc}")

    try:
        from src.app.backend import get_registry
        get_registry(user_id).delete_document(source_file)
    except Exception as exc:
        complete = False
        st.warning(f"Could not remove registry entry: {exc}")

    if storage_path:
        from src.app.backend import delete_file_backend
        delete_file_backend(storage_path)

    queue_toast("Material removed" if complete else "Material removal was incomplete")


def _ingest_files_cloud(user_id: str, files: list, category: str) -> None:
    from src.ingestion.indexer import ingest_single_file_cloud

    status  = st.status("Indexing files…", expanded=True)
    results = []

    with status:
        for f, storage_path in files:
            st.write(f"**{f.name}** — parsing…")
            result = ingest_single_file_cloud(
                user_id=user_id, storage_path=storage_path,
                category=category, filename=f.name,
                file_bytes=f.getvalue(),
            )
            results.append(result)

            if result.get("error") is None:
                st.write(
                    f"  ✓ {result['page_count']} pages · "
                    f"{result['chunk_count']} chunks indexed"
                )
            else:
                st.write(f"  ✗ Error: {result['error']}")

        if any(r.get("error") is None for r in results):
            status.update(label="Indexing complete", state="complete")
        else:
            status.update(label="Indexing failed — see errors above", state="error")

    count = sum(r.get("error") is None for r in results)
    _notify_indexing_result(count, len(results))


def _ingest_files(paths: list[Path], category: str) -> None:
    from src.ingestion.indexer import DocumentRegistry, BM25_PICKLE_PATH
    from src.retrieval.vector_store import VectorStore
    from src.retrieval.bm25_index import BM25Index
    from src.ingestion.chunker import chunk_all
    from src.config import PAGE_IMAGES_DIR

    registry = DocumentRegistry()
    vs       = VectorStore()
    bm25     = BM25Index()
    if BM25_PICKLE_PATH.exists():
        try:
            bm25.load(BM25_PICKLE_PATH)
        except Exception:
            pass

    progress   = st.progress(0)
    results    = []
    new_chunks: list = []

    for i, fpath in enumerate(paths):
        progress.progress((i + 1) / len(paths), text=f"Processing {fpath.name}...")
        try:
            pages, fmt = _parse_by_category(fpath, category, PAGE_IMAGES_DIR)
            if not pages:
                results.append((fpath.name, "No pages extracted", False))
                continue

            chunks = chunk_all(pages, source=fpath.name)
            if not chunks:
                results.append((fpath.name, "No chunks produced", False))
                continue

            vs.add_chunks(chunks)
            new_chunks.extend(chunks)
            registry.register(
                source_file=fpath.name,
                format=fmt,
                page_count=len(pages),
                chunk_count=len(chunks),
                file_path=str(fpath),
            )
            results.append((fpath.name, f"{len(pages)} pages, {len(chunks)} chunks", True))
        except Exception as exc:
            results.append((fpath.name, f"Error: {exc}", False))

    if new_chunks:
        bm25.add_chunks(new_chunks)
        BM25_PICKLE_PATH.parent.mkdir(parents=True, exist_ok=True)
        bm25.save(BM25_PICKLE_PATH)

    progress.empty()

    for name, msg, ok in results:
        badge = "cc-badge-ok" if ok else "cc-badge-err"
        label = "Indexed" if ok else "Failed"
        st.markdown(
            f'<div class="cc-mat-row">'
            f'<span class="cc-mat-name">{escape(name)}</span>'
            f'<span class="cc-mat-meta">{escape(msg)}</span>'
            f'<span class="{badge}">{label}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
    count = sum(ok for _, _, ok in results)
    _notify_indexing_result(count, len(results))


def _notify_indexing_result(indexed: int, total: int) -> None:
    if not indexed:
        st.toast("No files were indexed")
    elif indexed == total:
        st.toast("Material indexed" if indexed == 1 else f"{indexed} files indexed")
    else:
        st.toast(f"{indexed} of {total} files indexed")


def _parse_by_category(fpath: Path, category: str, images_dir) -> tuple[list, str]:
    if category == "lectures":
        from src.ingestion.pdf_parser import extract_pdf_pages
        return extract_pdf_pages(fpath, output_image_dir=images_dir), "pdf-lecture"
    if category == "slides":
        from src.ingestion.pdf_parser import extract_slide_pages
        return extract_slide_pages(fpath, output_image_dir=images_dir), "pdf-slide"
    if category == "notes":
        if fpath.suffix.lower() == ".md":
            from src.ingestion.text_loader import load_markdown_file
            return load_markdown_file(fpath), "markdown"
        from src.ingestion.text_loader import load_text_file
        return load_text_file(fpath), "text"
    if category == "handwritten":
        from src.ingestion.ocr_pipeline import process_handwritten_image
        return process_handwritten_image(fpath, output_image_dir=images_dir), "handwritten"
    return [], "unknown"
