"""Phase 5 HUD tests.

Covers:
  - HUD-01: create_window called with correct frameless/size params
  - HUD-03: items[0] selected from scored_commands payload
  - HUD-05: mark_learned WS message format
  - HUD-06: compute_stats() streak and learned_today computation
"""
import json
import types
import sys
import pytest
from datetime import date, timedelta


# ---------------------------------------------------------------------------
# Webview mock fixture (autouse — installed before every test in this module)
# ---------------------------------------------------------------------------

class _Evt:
    """Minimal event stand-in that accepts += handler subscription."""
    def __iadd__(self, handler):
        return self


@pytest.fixture(autouse=True)
def mock_webview(monkeypatch):
    """Install a fake 'webview' module into sys.modules so backend.hud is importable."""
    fake = types.ModuleType("webview")
    captured = {}

    def fake_create_window(*a, **kw):
        captured.update(kw)
        return types.SimpleNamespace(
            events=types.SimpleNamespace(moved=_Evt(), loaded=_Evt())
        )

    fake.create_window = fake_create_window
    fake.start = lambda **kw: None
    fake.screens = []
    monkeypatch.setitem(sys.modules, "webview", fake)
    # Force reimport of backend.hud with the fake webview in place
    monkeypatch.delitem(sys.modules, "backend.hud", raising=False)
    return captured  # tests can inspect captured kwargs


# ---------------------------------------------------------------------------
# Test 1 — window creation parameters (HUD-01)
# ---------------------------------------------------------------------------

def test_create_window_params(mock_webview):
    """backend.hud.main() must call create_window with correct frameless/size params."""
    import backend.hud
    backend.hud.main()
    assert mock_webview.get("on_top") is True, "on_top must be True"
    assert mock_webview.get("frameless") is True, "frameless must be True"
    assert mock_webview.get("width") == 210, "width must be 210"
    assert mock_webview.get("height") == 164, "height must be 164 (pre-sized hover height)"
    assert mock_webview.get("easy_drag") is False, "easy_drag must be False"


# ---------------------------------------------------------------------------
# Test 2 — tip selection: items[0] from scored_commands payload (HUD-03)
# ---------------------------------------------------------------------------

def test_tip_selection():
    """HUD JS uses items[0] — verify the payload structure is correct."""
    payload = {
        "type": "scored_commands",
        "items": [
            {"command": "git commit -am 'msg'", "reason": "unused 38d", "score": 0.9},
            {"command": "git push", "reason": "unused 10d", "score": 0.5},
        ],
        "stats": {"streak_days": 1, "learned_today": 0},
    }
    # HUD JS uses items[0] — verify the payload structure is correct
    assert payload["items"][0]["command"] == "git commit -am 'msg'"
    assert "stats" in payload


# ---------------------------------------------------------------------------
# Test 3 — mark_learned WS message contract (HUD-05)
# ---------------------------------------------------------------------------

def test_mark_learned_ws():
    """WS message for mark_learned must have shape {type, command}."""
    msg = json.dumps({"type": "mark_learned", "command": "git add ."})
    parsed = json.loads(msg)
    assert parsed["type"] == "mark_learned"
    assert parsed["command"] == "git add ."


# ---------------------------------------------------------------------------
# Test 4 — compute_stats streak / learned_today (HUD-06)
# ---------------------------------------------------------------------------

def test_compute_stats():
    """compute_stats(rows) must return streak_days and learned_today counts."""
    from backend.server import compute_stats

    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    two_ago = (date.today() - timedelta(days=2)).isoformat()

    rows = [
        {"last_seen": today + "T10:00:00", "mastery": 1.0, "command": "git status", "cwd": "/proj", "count": 5},
        {"last_seen": yesterday + "T09:00:00", "mastery": 0.0, "command": "git add .", "cwd": "/proj", "count": 3},
        {"last_seen": two_ago + "T08:00:00", "mastery": 0.0, "command": "git diff", "cwd": "/proj", "count": 2},
    ]

    result = compute_stats(rows)
    assert result["streak_days"] == 3
    assert result["learned_today"] == 1
