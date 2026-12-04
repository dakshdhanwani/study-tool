"""Smoke tests for the backend selector in src/app/backend.py."""
import os
import importlib


def _reload_backend():
    """Reload the backend module so @lru_cache picks up the new env state."""
    import src.app.backend as backend
    importlib.reload(backend)
    return backend


def test_local_mode_when_supabase_url_absent(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    backend = _reload_backend()
    assert backend.is_local_mode() is True
    assert backend.backend().is_local is True


def test_supabase_mode_when_url_set(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    backend = _reload_backend()
    assert backend.is_local_mode() is False
    assert backend.backend().is_local is False


def test_local_upload_writes_to_corpus(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    backend = _reload_backend()

    out = backend.upload_file_backend(
        user_id="u1", category="notes",
        filename="hello.md", data=b"# hello",
    )
    saved = tmp_path / "corpus" / "notes" / "hello.md"
    assert saved.exists()
    assert saved.read_bytes() == b"# hello"
    # upload_file returns a path relative to the current working directory.
    assert (tmp_path / out).resolve() == saved.resolve()


def test_local_delete_file_is_tolerant_of_missing(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    backend = _reload_backend()
    # Should not raise on a non-existent path or empty string.
    backend.delete_file_backend("")
    backend.delete_file_backend(str(tmp_path / "does_not_exist.pdf"))
