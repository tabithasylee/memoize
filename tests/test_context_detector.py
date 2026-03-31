from pathlib import Path
from backend.context_detector import detect_context


def test_detects_git(tmp_path):
    (tmp_path / ".git").mkdir()
    result = detect_context(tmp_path)
    assert "git" in result


def test_detects_docker(tmp_path):
    (tmp_path / "Dockerfile").write_text("FROM ubuntu")
    result = detect_context(tmp_path)
    assert "docker" in result


def test_detects_multiple_tags(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "Dockerfile").write_text("FROM ubuntu")
    result = detect_context(tmp_path)
    assert "git" in result
    assert "docker" in result


def test_fallback_to_generic(tmp_path):
    result = detect_context(tmp_path)
    assert result == ["generic"]


def test_detects_terraform(tmp_path):
    (tmp_path / "main.tf").write_text("# terraform")
    result = detect_context(tmp_path)
    assert "terraform" in result


def test_detects_node(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    result = detect_context(tmp_path)
    assert "node" in result
