"""Shared pytest fixtures for Phase 2 data layer tests."""

import pytest


@pytest.fixture
def db_path(tmp_path):
    """Return a path for an SQLite DB that does not exist yet."""
    return tmp_path / "history.db"


@pytest.fixture
def tmp_pattern_dir(tmp_path):
    """Return a temporary directory for YAML pattern files."""
    pattern_dir = tmp_path / "patterns"
    pattern_dir.mkdir()
    return pattern_dir
