"""SQLite WAL history store — DATA-01"""

import os
import sqlite3
from pathlib import Path


def _db_path() -> Path:
    """Resolve the default DB path using XDG_DATA_HOME spec."""
    xdg = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    db_dir = xdg / "memoize"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "history.db"


_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS history (
    command     TEXT NOT NULL,
    cwd         TEXT NOT NULL,
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL,
    count       INTEGER NOT NULL DEFAULT 1,
    mastery     REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (command, cwd)
)
"""

_UPSERT = """
INSERT INTO history (command, cwd, first_seen, last_seen, count, mastery)
VALUES (:command, :cwd, :ts, :ts, 1, 0.0)
ON CONFLICT(command, cwd) DO UPDATE SET
    count     = count + 1,
    last_seen = excluded.last_seen
"""


class HistoryStore:
    """Persistent SQLite store for shell command history with WAL mode."""

    def __init__(self, db_path=None):
        self._path = Path(db_path) if db_path is not None else _db_path()
        self._con = self._connect()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        """Open connection, set WAL mode immediately, set row_factory."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(self._path), check_same_thread=False)
        con.row_factory = sqlite3.Row
        # WAL PRAGMA must be executed before any DML to avoid OperationalError
        con.execute("PRAGMA journal_mode=WAL")
        return con

    def _initialize(self) -> None:
        """Create the history table if it does not exist; handle corrupt DB."""
        try:
            self._con.execute(_CREATE_TABLE)
            self._con.commit()
        except sqlite3.DatabaseError:
            # DB is corrupt — unlink and recreate (history loss is acceptable)
            self._con.close()
            self._path.unlink(missing_ok=True)
            self._con = self._connect()
            self._con.execute(_CREATE_TABLE)
            self._con.commit()

    def record(self, command: str, cwd: str, timestamp: str) -> None:
        """Insert or increment count for a (command, cwd) pair."""
        self._con.execute(_UPSERT, {"command": command, "cwd": cwd, "ts": timestamp})
        self._con.commit()

    def get(self, command: str, cwd: str):
        """Return the row for (command, cwd) as a dict-like object, or None."""
        cursor = self._con.execute(
            "SELECT * FROM history WHERE command = :command AND cwd = :cwd",
            {"command": command, "cwd": cwd},
        )
        return cursor.fetchone()

    def all(self) -> list:
        """Return all rows as a list of dict-like objects."""
        cursor = self._con.execute("SELECT * FROM history")
        return cursor.fetchall()

    def set_mastery(self, command: str, mastery: float) -> None:
        """Set mastery level for all rows with the given command string."""
        with self._con:
            self._con.execute(
                "UPDATE history SET mastery = :mastery WHERE command = :command",
                {"mastery": mastery, "command": command},
            )
