"""Tests for HistoryStore — DATA-01."""

import pytest
from backend.history_store import HistoryStore


def test_db_created_on_first_record(db_path):
    """Calling record() should create the DB file at the given path."""
    store = HistoryStore(db_path=db_path)
    store.record(command="git status", cwd="/repo", timestamp="2026-01-01T00:00:00Z")
    assert db_path.exists(), "DB file should be created after first record()"


def test_upsert_increments_count(db_path):
    """Calling record() twice with the same command+cwd should increment count to 2."""
    store = HistoryStore(db_path=db_path)
    store.record(command="git status", cwd="/repo", timestamp="2026-01-01T00:00:00Z")
    store.record(command="git status", cwd="/repo", timestamp="2026-01-01T00:01:00Z")
    row = store.get(command="git status", cwd="/repo")
    assert row["count"] == 2


def test_wal_mode_enabled(db_path):
    """After initialize(), PRAGMA journal_mode query should return 'wal'."""
    store = HistoryStore(db_path=db_path)
    store.record(command="ls", cwd="/", timestamp="2026-01-01T00:00:00Z")
    import sqlite3
    con = sqlite3.connect(str(db_path))
    row = con.execute("PRAGMA journal_mode").fetchone()
    con.close()
    assert row[0] == "wal", f"Expected WAL mode, got: {row[0]}"


def test_mastery_default(db_path):
    """get() on a freshly recorded row should return mastery == 0.0."""
    store = HistoryStore(db_path=db_path)
    store.record(command="docker ps", cwd="/project", timestamp="2026-01-01T00:00:00Z")
    row = store.get(command="docker ps", cwd="/project")
    assert row["mastery"] == 0.0


def test_set_mastery_single_row(db_path):
    """set_mastery() should update the mastery field for the given command."""
    store = HistoryStore(db_path=db_path)
    store.record(command="git status", cwd="/a", timestamp="2026-01-01T00:00:00Z")
    store.set_mastery("git status", 1.0)
    rows = store.all()
    assert len(rows) == 1
    assert rows[0]["mastery"] == 1.0


def test_set_mastery_all_cwd_variants(db_path):
    """set_mastery() with no cwd filter should update all rows with the given command."""
    store = HistoryStore(db_path=db_path)
    store.record(command="git status", cwd="/a", timestamp="2026-01-01T00:00:00Z")
    store.record(command="git status", cwd="/b", timestamp="2026-01-01T00:00:00Z")
    store.set_mastery("git status", 1.0)
    rows = store.all()
    assert all(row["mastery"] == 1.0 for row in rows), "All cwd variants should have mastery=1.0"


def test_set_mastery_unknown_command(db_path):
    """set_mastery() on an unknown command should not raise an error."""
    store = HistoryStore(db_path=db_path)
    store.set_mastery("nonexistent command", 1.0)  # 0 rows affected — no error
