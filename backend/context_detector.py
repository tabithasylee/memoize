"""Directory context detector -- DATA-02"""

from pathlib import Path

RULES = [
    ("git",       lambda d: (d / ".git").exists()),
    ("python",    lambda d: (d / "requirements.txt").exists() or (d / "pyproject.toml").exists()),
    ("docker",    lambda d: (d / "Dockerfile").exists()),
    ("node",      lambda d: (d / "package.json").exists()),
    ("terraform", lambda d: any(d.glob("*.tf"))),
]


def detect_context(cwd: "str | Path") -> "list[str]":
    d = Path(cwd)
    tags = [tag for tag, rule in RULES if rule(d)]
    return tags if tags else ["generic"]
