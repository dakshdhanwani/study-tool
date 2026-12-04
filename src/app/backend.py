"""
Backend indirection: picks the Supabase or local-disk implementation once,
based on whether `SUPABASE_URL` is configured, and exposes a single surface
to the UI (``get_memory`` / ``get_vector_store`` / ``get_registry`` /
``upload_file_backend`` / ``delete_file_backend``).

Prefer calling ``backend()`` directly where new code wants typed methods;
the free functions remain for existing call sites.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Protocol, Any


# ─── Protocol ────────────────────────────────────────────────────────────────

class Backend(Protocol):
    """A storage backend that scopes everything by ``user_id``."""

    is_local: bool

    def memory(self, user_id: str) -> Any: ...
    def vector_store(self, user_id: str) -> Any: ...
    def registry(self, user_id: str) -> Any: ...
    def upload_file(self, user_id: str, category: str, filename: str, data: bytes) -> str: ...
    def delete_file(self, storage_path: str) -> None: ...


# ─── Local (SQLite + Chroma + corpus/) ───────────────────────────────────────

class _LocalBackend:
    is_local = True

    def memory(self, user_id: str):
        from src.conversation.memory import ConversationMemory
        # Local memory ignores user_id and scopes by the current session.
        return ConversationMemory(session_id=None)

    def vector_store(self, user_id: str):
        from src.retrieval.vector_store import get_vector_store
        return get_vector_store()

    def registry(self, user_id: str):
        from src.ingestion.indexer import DocumentRegistry
        return DocumentRegistry()

    def upload_file(self, user_id: str, category: str, filename: str, data: bytes) -> str:
        corpus_dir = Path("corpus") / category
        corpus_dir.mkdir(parents=True, exist_ok=True)
        out_path = corpus_dir / filename
        out_path.write_bytes(data)
        return str(out_path)

    def delete_file(self, storage_path: str) -> None:
        if not storage_path:
            return
        try:
            Path(storage_path).unlink()
        except Exception:
            pass


# ─── Supabase (pgvector + Postgres + Storage) ────────────────────────────────

class _SupabaseBackend:
    is_local = False

    def memory(self, user_id: str):
        from src.storage.memory_supa import SupabaseConversationMemory
        return SupabaseConversationMemory(user_id)

    def vector_store(self, user_id: str):
        from src.storage.vector_store_supa import SupabaseVectorStore
        return SupabaseVectorStore(user_id)

    def registry(self, user_id: str):
        from src.storage.registry_supa import SupabaseDocumentRegistry
        return SupabaseDocumentRegistry(user_id)

    def upload_file(self, user_id: str, category: str, filename: str, data: bytes) -> str:
        from src.storage.file_store import upload_file
        return upload_file(user_id=user_id, category=category, filename=filename, data=data)

    def delete_file(self, storage_path: str) -> None:
        if not storage_path:
            return
        from src.storage.file_store import delete_file
        try:
            delete_file(storage_path)
        except Exception:
            pass


# ─── Selection ───────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def backend() -> Backend:
    """Return the configured backend singleton."""
    if os.environ.get("SUPABASE_URL"):
        return _SupabaseBackend()
    return _LocalBackend()


def is_local_mode() -> bool:
    return backend().is_local


# ─── Back-compat free functions ──────────────────────────────────────────────
# The UI still calls these by name; they delegate to the chosen backend.

def get_memory(user_id: str):            return backend().memory(user_id)
def get_vector_store(user_id: str):      return backend().vector_store(user_id)
def get_registry(user_id: str):          return backend().registry(user_id)

def upload_file_backend(user_id: str, category: str, filename: str, data: bytes) -> str:
    return backend().upload_file(user_id, category, filename, data)

def delete_file_backend(storage_path: str) -> None:
    backend().delete_file(storage_path)
