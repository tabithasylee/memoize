"""Scorer module — ranks command history using spaced repetition signals — SCOR-01 through SCOR-05"""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from backend.pattern_library import Pattern

# --- Tuning constants (Wave 1 will calibrate these values) ---
LAMBDA = 0.02               # Decay rate for recency signal (inverted: higher = older = higher score)
FREQ_MEAN = 6.0             # Sweet-spot centre (uses) — Gaussian peak
FREQ_STD = 4.0              # Width of sweet-spot bell curve
CONTEXT_BOOST = 1.5         # Multiplier when context tags overlap
PATTERN_BASE_SCORE = 1.0    # Base score injected for pattern improvements
MASTERY_THRESHOLD = 1.0     # Commands at or above this mastery are excluded
PATTERN_SUPPRESS_COUNT = 10 # Pattern suppressed if improvement already used >= N times
RECENT_WINDOW = 20          # Number of most-recent history rows used for pattern detect


@dataclass
class ScoredItem:
    command: str
    reason: str
    score: float
    description: str = ''
    example: str = ''
    flags: str = ''


def _recency_score(last_seen_iso: str, today: date) -> float:
    """Inverted exponential: score grows as idle time increases (spaced repetition).

    1.0 - exp(-lambda * days) grows from ~0 toward 1.0 as days increases.
    With lambda=0.02: 1 day -> ~0.020, 45 days -> ~0.593.
    """
    last = date.fromisoformat(last_seen_iso[:10])
    days = (today - last).days
    return 1.0 - math.exp(-LAMBDA * days)


def _freq_score(count: int) -> float:
    """Inline Gaussian peaked at FREQ_MEAN. Near-zero at extremes (under-used or habitual)."""
    z = (count - FREQ_MEAN) / FREQ_STD
    return math.exp(-0.5 * z * z)


def _context_multiplier(command_tags: list, context_tags: list) -> float:
    """Return CONTEXT_BOOST if tags overlap, else 1.0. Empty command_tags = universal (no boost)."""
    if not command_tags:
        return 1.0
    if set(command_tags) & set(context_tags):
        return CONTEXT_BOOST
    return 1.0


def _build_reason(days: int, count: int, context_match: bool) -> str:
    """Compose human-readable reason string for a history-derived scored item."""
    parts = [f"idle {days}d", f"used {count}x"]
    if context_match:
        parts.append("context match")
    return ", ".join(parts)


def _score_history(history: list, context_tags: list, today: date) -> list:
    """Score history rows, skipping mastered commands. Returns list of ScoredItem."""
    results = []
    for row in history:
        if row["mastery"] >= MASTERY_THRESHOLD:
            continue  # Exclude fully learned commands
        last = date.fromisoformat(row["last_seen"][:10])
        days = (today - last).days
        rec = _recency_score(row["last_seen"], today)
        freq = _freq_score(row["count"])
        base = rec * freq
        reason = _build_reason(days, row["count"], context_match=False)
        results.append(ScoredItem(
            command=row["command"],
            reason=reason,
            score=base,
        ))
    return results


def _recent_window(history: list, n: int) -> list:
    """Return the N most-recently-used rows, sorted by last_seen descending."""
    sorted_hist = sorted(history, key=lambda r: r["last_seen"], reverse=True)
    return sorted_hist[:n]


def _detect_patterns(history: list, patterns: list, context_tags: list) -> list:
    """Detect triggered patterns and inject improvement ScoredItems.

    A pattern fires when:
    - All detect[] commands appear in the recent window
    - Context tags overlap (or pattern.tags is empty — universal)
    - The improvement command hasn't been habitually used (count <= PATTERN_SUPPRESS_COUNT)
    """
    recent_commands = {row["command"] for row in _recent_window(history, RECENT_WINDOW)}

    # Sum counts across all cwds for same command string
    cmd_counts: dict = defaultdict(int)
    for row in history:
        cmd_counts[row["command"]] += row["count"]

    results = []
    for pattern in patterns:
        # Context filter: empty tags = fires everywhere; non-empty = requires overlap
        if pattern.tags and not (set(pattern.tags) & set(context_tags)):
            continue
        # Detect: ALL detect strings must be in recent window (order-independent)
        if not set(pattern.detect) <= recent_commands:
            continue
        # Dedup: suppress if user already habitually uses the improvement
        if cmd_counts.get(pattern.improvement, 0) > PATTERN_SUPPRESS_COUNT:
            continue
        results.append(ScoredItem(
            command=pattern.improvement,
            reason=f"Pattern: {pattern.description}",
            score=PATTERN_BASE_SCORE,
            description=pattern.description,
            example=pattern.example,
            flags=pattern.flags,
        ))
    return results


def _cold_start(patterns: list, context_tags: list, top_n: int) -> list:
    """Return context-filtered pattern improvements when history is empty."""
    context_set = set(context_tags)
    matched = [
        p for p in patterns
        if not p.tags or set(p.tags) & context_set
    ]
    return [
        ScoredItem(
            command=p.improvement,
            reason=p.description,
            score=PATTERN_BASE_SCORE,
            description=p.description,
            example=p.example,
            flags=p.flags,
        )
        for p in matched[:top_n]
    ]


def rank(
    history: list,
    patterns: list,
    context_tags: list,
    top_n: int = 7,
    _today: date | None = None,
) -> list[ScoredItem]:
    """Return the top-N scored commands from history plus any triggered pattern improvements.

    Parameters
    ----------
    history:       List of history row dicts (see interfaces in plan).
    patterns:      Pattern objects from PatternLibrary.get_patterns().
    context_tags:  Active context tags (e.g. ["git"]).
    top_n:         Maximum number of results to return.
    _today:        Injected reference date for test isolation. Defaults to date.today().
    """
    today = _today or date.today()

    # Cold-start: no history, return context-filtered pattern items
    if not history:
        return _cold_start(patterns, context_tags, top_n)

    # Score history rows (mastery filter inside)
    history_items = _score_history(history, context_tags, today)

    # Detect and inject pattern improvements
    pattern_items = _detect_patterns(history, patterns, context_tags)

    # Blend and sort descending by score
    all_items = history_items + pattern_items
    all_items.sort(key=lambda item: item.score, reverse=True)

    return all_items[:top_n]
