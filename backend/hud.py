"""HUD entry point — starts asyncio server on daemon thread then launches pywebview window.

Entry point: memoize (see pyproject.toml [project.scripts])
Threading model (locked decision):
  - asyncio server runs on a daemon thread (background)
  - webview.start() runs on the MAIN thread (pywebview requirement on macOS Cocoa/GTK)
Window: 210×164px pre-sized (hover height); bottom section hidden via CSS display:none
  initially. No window resize API needed for hover expansion (avoids Pitfall 5).
Drag: easy_drag=False — use pywebview-drag-region CSS class on ascii-bg div (Pitfall 7).
Position: saved to ~/.local/share/memoize/window.json on window.events.moved signal.
"""

import asyncio
import json
import threading
from pathlib import Path

import webview

from backend.server import main as _server_main

_HUD_DIR = Path(__file__).parent.parent / "hud"
_POS_FILE = Path.home() / ".local" / "share" / "memoize" / "window.json"
_WINDOW_W = 210
_WINDOW_H = 164   # pre-sized at full hover height; avoids OS window resize on hover


# ---------------------------------------------------------------------------
# Position persistence
# ---------------------------------------------------------------------------

def _save_position(x: int, y: int) -> None:
    """Write window position to config file after drag."""
    _POS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _POS_FILE.write_text(json.dumps({"x": x, "y": y}))


def _load_position() -> tuple[int, int] | None:
    """Read saved position from config file. Returns None if absent or malformed."""
    try:
        data = json.loads(_POS_FILE.read_text())
        return int(data["x"]), int(data["y"])
    except (FileNotFoundError, KeyError, ValueError, json.JSONDecodeError):
        return None


def _default_position() -> tuple[int, int]:
    """Hardcoded top-right fallback for 1920px wide screen.

    pywebview.screens is not accessible before webview.start().
    Users on other resolutions can drag the window once; position is saved.
    Safe default: 1920 - 210 (width) - 20 (margin) = 1690, y=20.
    """
    return (1690, 20)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Launch memoize: asyncio backend on daemon thread + pywebview on main thread."""
    saved = _load_position()
    x, y = saved if saved is not None else _default_position()

    # Start asyncio backend server on a daemon thread.
    # Daemon=True: thread exits automatically when main thread (webview) exits.
    t = threading.Thread(
        target=lambda: asyncio.run(_server_main()),
        daemon=True,
    )
    t.start()

    window = webview.create_window(
        title="memoize",
        url=str(_HUD_DIR / "index.html"),
        width=_WINDOW_W,
        height=_WINDOW_H,
        x=x,
        y=y,
        on_top=True,
        frameless=True,
        easy_drag=False,     # pywebview-drag-region CSS class used on ascii-bg instead
        resizable=False,
        background_color="#0f1315",  # prevents white flash before page loads
        transparent=False,
    )
    # Subscribe to window move events — fires with (x, y) after each drag
    window.events.moved += lambda x, y: _save_position(x, y)

    webview.start()
