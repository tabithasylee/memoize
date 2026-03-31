"""TDD RED phase — 5 failing tests for scorer requirements SCOR-01 through SCOR-05.

All tests must fail with NotImplementedError until Wave 1 implements rank().
Do NOT add pytest.mark.xfail or pass stubs — every test must be a real assertion.
"""

from datetime import date

from backend.scorer import rank, ScoredItem
from backend.pattern_library import Pattern


def make_row(command, last_seen, count=1, mastery=0.0, cwd="/repo"):
    return {
        "command": command,
        "cwd": cwd,
        "first_seen": "2026-01-01T00:00:00Z",
        "last_seen": last_seen,
        "count": count,
        "mastery": mastery,
    }


TODAY = date(2026, 3, 16)  # Fixed reference date — all tests use this


def test_recency_decay_rewards_idle_commands():
    # SCOR-01: A command used once 45 days ago must score higher than one used once yesterday.
    # Uses inverted decay: score grows as days_since_last_use increases.
    idle_45 = make_row("git log --oneline", "2026-01-30T00:00:00Z", count=3)
    idle_1  = make_row("git status",        "2026-03-15T00:00:00Z", count=3)
    results = rank([idle_45, idle_1], patterns=[], context_tags=[], top_n=10, _today=TODAY)
    by_cmd = {r.command: r.score for r in results}
    assert by_cmd["git log --oneline"] > by_cmd["git status"], (
        "45-day idle command must score higher than 1-day idle command"
    )


def test_frequency_sweet_spot_penalizes_habitual():
    # SCOR-02: A command used 6 times (sweet-spot) must score higher than one used 25 times (habitual).
    # Both have identical recency so freq_score is the deciding factor.
    sweet    = make_row("git diff --staged", "2026-02-14T00:00:00Z", count=6)
    habitual = make_row("git status",        "2026-02-14T00:00:00Z", count=25)
    results = rank([sweet, habitual], patterns=[], context_tags=[], top_n=10, _today=TODAY)
    by_cmd = {r.command: r.score for r in results}
    assert by_cmd["git diff --staged"] > by_cmd["git status"], (
        "6-use sweet-spot command must score higher than 25-use habitual command"
    )


def test_pattern_detection_injects_improvement():
    # SCOR-03: When detect[] commands appear in recent history and context tags overlap,
    # the improvement is injected into results.
    history = [
        make_row("git add .",      "2026-03-15T00:00:00Z", count=2),
        make_row("git commit -m",  "2026-03-15T00:00:00Z", count=2),
    ]
    pattern = Pattern(
        detect=["git add .", "git commit -m"],
        improvement="git commit -am",
        description="Use git commit -am to stage and commit in one step",
        tags=["git"],
    )
    results = rank(history, patterns=[pattern], context_tags=["git"], top_n=10, _today=TODAY)
    commands = [r.command for r in results]
    assert "git commit -am" in commands, "Pattern improvement must appear in results"


def test_all_items_have_reason():
    # SCOR-04: Every item in ranked output must have a non-empty reason string.
    history = [
        make_row("git log --oneline", "2026-01-30T00:00:00Z", count=3),
        make_row("git status",        "2026-02-14T00:00:00Z", count=6),
    ]
    results = rank(history, patterns=[], context_tags=["git"], top_n=10, _today=TODAY)
    assert results, "Expected non-empty results"
    for item in results:
        assert item.reason and item.reason.strip(), (
            f"Item {item.command!r} has empty reason"
        )


def test_mastery_exclusion_and_cold_start():
    # SCOR-05 Part A: commands with mastery >= 1.0 must not appear in output.
    learned     = make_row("git rebase -i",    "2026-01-01T00:00:00Z", count=5, mastery=1.0)
    not_learned = make_row("git log --oneline", "2026-01-30T00:00:00Z", count=3, mastery=0.0)
    results = rank([learned, not_learned], patterns=[], context_tags=[], top_n=10, _today=TODAY)
    commands = [r.command for r in results]
    assert "git rebase -i" not in commands, "Mastered command must be excluded"
    assert "git log --oneline" in commands, "Non-mastered command must be present"

    # SCOR-05 Part B: empty history returns context-filtered pattern improvements (cold-start).
    pattern = Pattern(
        detect=["git add ."],
        improvement="git commit -am",
        description="Stage and commit in one step",
        tags=["git"],
    )
    cold_results = rank([], patterns=[pattern], context_tags=["git"], top_n=10, _today=TODAY)
    assert cold_results, "Cold-start must return non-empty results"
    assert cold_results[0].command == "git commit -am"
