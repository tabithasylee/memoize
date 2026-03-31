"""asyncio entry point — wires all modules into the live IPC pipeline.

Provides:
  - Unix socket server that receives shell events (command/chpwd/precmd)
  - WebSocket server that pushes scored_commands to HUD clients
  - 150ms debounce on chpwd events (IPC-03)
  - Socket lifecycle management (IPC-04): unlink on start and SIGTERM/SIGINT
  - mark_learned inbound WS message (IPC-05): writes mastery, re-pushes scored commands
"""

import asyncio
import json
import os
import signal
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from websockets.asyncio.server import broadcast, serve

from backend.context_detector import detect_context
from backend.history_store import HistoryStore
from backend.pattern_library import PatternLibrary
from backend.scorer import rank

SOCK_PATH = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "memoize" / "memoize.sock"
WS_PORT = int(os.environ.get("MEMOIZE_WS_PORT", "8765"))
_BUNDLED_PATTERNS = Path(__file__).parent / "patterns"


# ---------------------------------------------------------------------------
# Stats computation (HUD-06)
# ---------------------------------------------------------------------------

def compute_stats(rows: list) -> dict:
    """Derive streak (consecutive active days) and learned_today count from history rows.

    Streak: count consecutive calendar days ending today where any command was recorded.
    Learned today: approximation — rows where mastery >= 1.0 AND last_seen date == today.
    Note: set_mastery() does not record mastery timestamp; last_seen reflects command
    execution time. This undercounts if command was run before today but learned today.
    Rows may be sqlite3.Row or plain dict — both support subscript access.
    """
    today = date.today()
    active_days = sorted(
        {date.fromisoformat(r["last_seen"][:10]) for r in rows},
        reverse=True,
    )
    streak = 0
    expected = today
    for d in active_days:
        if d == expected:
            streak += 1
            expected -= timedelta(days=1)
        elif d < expected:
            break

    learned_today = sum(
        1 for r in rows
        if float(r["mastery"]) >= 1.0 and r["last_seen"][:10] == str(today)
    )
    return {"streak_days": streak, "learned_today": learned_today}


# Module-level shared state — safe: single asyncio event loop; HistoryStore uses check_same_thread=False
_store: HistoryStore | None = None
_library: PatternLibrary | None = None
CLIENTS: set = set()
_debounce_task: asyncio.Task | None = None
_last_cwd: str = str(Path.home())


# ---------------------------------------------------------------------------
# WebSocket push
# ---------------------------------------------------------------------------

async def _push_scored_commands(cwd: str) -> None:
    """Detect context, run scorer, broadcast scored_commands to all WS clients."""
    if not CLIENTS:
        return  # no clients connected — skip scorer work
    context_tags = detect_context(cwd)
    items = rank(_store.all(), _library.get_patterns(), context_tags)
    payload = {
        "type": "scored_commands",
        "cwd": cwd,
        "context_tags": context_tags,
        "items": [
            {
                "command": i.command,
                "reason": i.reason,
                "score": round(i.score, 4),
                "description": i.description,
                "example": i.example,
                "flags": i.flags,
            }
            for i in items
        ],
        "stats": compute_stats(_store.all()),
    }
    broadcast(CLIENTS, json.dumps(payload))


# ---------------------------------------------------------------------------
# Event handlers
# ---------------------------------------------------------------------------

async def handle_command(event: dict) -> None:
    """Record command to history store and immediately push scored commands."""
    global _last_cwd
    _store.record(event["command"], event["cwd"], datetime.now(timezone.utc).isoformat())
    _last_cwd = event["cwd"]
    await _push_scored_commands(event["cwd"])


async def handle_chpwd(event: dict) -> None:
    """Update last cwd and debounce scorer push by 150ms (IPC-03)."""
    global _debounce_task, _last_cwd
    _last_cwd = event["cwd"]
    if _debounce_task and not _debounce_task.done():
        _debounce_task.cancel()
        try:
            await _debounce_task
        except asyncio.CancelledError:
            pass
    _debounce_task = asyncio.create_task(_run_scorer_after_delay(event["cwd"], 0.15))


async def handle_precmd(event: dict) -> None:
    """precmd events are no-ops — they do not trigger a scorer push (locked decision)."""


async def handle_mark_learned(command: str) -> None:
    """Write mastery=1.0 for all cwd variants and immediately re-push scored commands (IPC-05)."""
    _store.set_mastery(command, 1.0)
    await _push_scored_commands(_last_cwd)


async def _run_scorer_after_delay(cwd: str, delay: float) -> None:
    await asyncio.sleep(delay)
    await _push_scored_commands(cwd)


# ---------------------------------------------------------------------------
# Unix socket handler (IPC-01)
# ---------------------------------------------------------------------------

async def unix_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Receive newline-delimited JSON events from the shell plugin via Unix socket."""
    try:
        async for line in reader:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            etype = event.get("type")
            if etype == "command":
                await handle_command(event)
            elif etype == "chpwd":
                await handle_chpwd(event)
            elif etype == "precmd":
                await handle_precmd(event)
            # unknown types are silently ignored
    finally:
        writer.close()
        await writer.wait_closed()


# ---------------------------------------------------------------------------
# WebSocket handler (IPC-02, IPC-05)
# ---------------------------------------------------------------------------

async def ws_handler(websocket) -> None:
    """Manage WS client lifecycle and route inbound messages."""
    CLIENTS.add(websocket)
    try:
        async for raw in websocket:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            mtype = msg.get("type")
            if mtype == "mark_learned":
                await handle_mark_learned(msg["command"])
            # unknown inbound types are silently ignored
    finally:
        CLIENTS.discard(websocket)


# ---------------------------------------------------------------------------
# Entry point (IPC-04)
# ---------------------------------------------------------------------------

async def main() -> None:
    """Start WebSocket server and Unix socket server; block until shutdown signal."""
    global _store, _library

    _store = HistoryStore()
    _library = PatternLibrary(_BUNDLED_PATTERNS)

    SOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    SOCK_PATH.unlink(missing_ok=True)  # IPC-04: remove stale socket on startup

    loop = asyncio.get_running_loop()
    stop = loop.create_future()

    def _shutdown():
        if not stop.done():
            stop.set_result(None)

    # IPC-04: register signal handlers — Windows ProactorEventLoop does not support add_signal_handler
    if sys.platform != "win32":
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, _shutdown)
    else:
        signal.signal(signal.SIGINT, lambda *_: _shutdown())

    async with serve(ws_handler, "localhost", WS_PORT) as _ws_srv:
        if sys.platform != "win32":
            unix_server = await asyncio.start_unix_server(unix_handler, path=str(SOCK_PATH))
        else:
            # Unix sockets are not supported on Windows — WS-only mode
            unix_server = None

        print(
            f"memoize server started — socket: {SOCK_PATH}  ws://localhost:{WS_PORT}",
            file=sys.stderr,
        )

        if unix_server is not None:
            async with unix_server:
                await stop
        else:
            await stop

    # Cleanup pending debounce task
    if _debounce_task and not _debounce_task.done():
        _debounce_task.cancel()
        try:
            await _debounce_task
        except asyncio.CancelledError:
            pass

    # IPC-04: unlink socket on clean shutdown
    SOCK_PATH.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
