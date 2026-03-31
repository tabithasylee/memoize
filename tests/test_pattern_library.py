"""Tests for PatternLibrary — DATA-03 (schema) and DATA-04 (mtime hot-reload)."""

from pathlib import Path

import pytest

from backend.pattern_library import Pattern, PatternLibrary

BUNDLED_DIR = Path(__file__).parent.parent / "data" / "patterns"


def test_loads_bundled_patterns(tmp_path):
    lib = PatternLibrary(bundled_dir=BUNDLED_DIR)
    patterns = lib.get_patterns()
    assert len(patterns) > 0


def test_pattern_schema(tmp_path):
    lib = PatternLibrary(bundled_dir=BUNDLED_DIR)
    for p in lib.get_patterns():
        assert isinstance(p.detect, list)
        assert isinstance(p.improvement, str)
        assert isinstance(p.description, str)
        assert isinstance(p.tags, list)


def test_user_override_wins(tmp_pattern_dir):
    # Write a bundled-style pattern and a user override with same detect key
    bundled = tmp_pattern_dir / "bundled"
    bundled.mkdir()
    user = tmp_pattern_dir / "user"
    user.mkdir()
    (bundled / "git.yaml").write_text("""
- detect: [git status]
  improvement: git status -s
  description: Bundled version
  tags: [git]
""")
    (user / "git.yaml").write_text("""
- detect: [git status]
  improvement: git status --short
  description: User override version
  tags: [git]
""")
    lib = PatternLibrary(bundled_dir=bundled, user_dir=user)
    patterns = lib.get_patterns()
    improvements = [p.improvement for p in patterns]
    assert "git status --short" in improvements
    assert "git status -s" not in improvements


def test_hot_reload_on_mtime_change(tmp_pattern_dir):
    import time
    (tmp_pattern_dir / "git.yaml").write_text("""
- detect: [git log]
  improvement: git log --oneline
  description: Compact log
  tags: [git]
""")
    lib = PatternLibrary(bundled_dir=tmp_pattern_dir)
    first = lib.get_patterns()
    # Ensure mtime will differ
    time.sleep(0.05)
    (tmp_pattern_dir / "git.yaml").write_text("""
- detect: [git log]
  improvement: git log --graph
  description: Graph log
  tags: [git]
""")
    second = lib.get_patterns()
    assert second[0].improvement == "git log --graph"


def test_no_reload_when_unchanged(tmp_pattern_dir):
    (tmp_pattern_dir / "git.yaml").write_text("""
- detect: [git diff]
  improvement: git diff --stat
  description: Stat view
  tags: [git]
""")
    lib = PatternLibrary(bundled_dir=tmp_pattern_dir)
    first = lib.get_patterns()
    # Patch _load to detect if it's called again
    call_count = [0]
    original_load = lib._load
    def counting_load():
        call_count[0] += 1
        original_load()
    lib._load = counting_load
    second = lib.get_patterns()
    assert call_count[0] == 0, "Should not reload when files unchanged"
    assert first == second
