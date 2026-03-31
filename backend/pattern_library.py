"""YAML pattern library with mtime hot-reload — DATA-03/04"""

import os
import yaml
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Pattern:
    detect: list
    improvement: str
    description: str
    tags: list
    example: str = ''
    flags: str = ''


class PatternLibrary:
    def __init__(self, bundled_dir: Path, user_dir: Path | None = None):
        self._bundled_dir = Path(bundled_dir)
        self._user_dir = Path(user_dir) if user_dir else None
        self._cache: list[Pattern] = []
        self._mtimes: dict[str, float] = {}

    def _files(self) -> list[Path]:
        bundled = sorted(self._bundled_dir.glob("*.yaml")) if self._bundled_dir.exists() else []
        user_dir = self._user_dir
        user = sorted(user_dir.glob("*.yaml")) if (user_dir and user_dir.exists()) else []
        return list(bundled) + list(user)

    def _needs_reload(self) -> bool:
        files = self._files()
        current_paths = {str(f) for f in files}
        cached_paths = set(self._mtimes.keys())
        if current_paths != cached_paths:
            return True
        for f in files:
            if os.path.getmtime(f) != self._mtimes.get(str(f)):
                return True
        return False

    def get_patterns(self) -> list[Pattern]:
        if not self._cache or self._needs_reload():
            self._load()
        return self._cache

    def _load(self) -> None:
        seen: dict[tuple, Pattern] = {}
        self._mtimes = {}
        for path in self._files():
            with open(path, encoding="utf-8") as f:
                entries = yaml.safe_load(f) or []
            self._mtimes[str(path)] = os.path.getmtime(path)
            for entry in entries:
                p = Pattern(
                    detect=entry["detect"],
                    improvement=entry["improvement"],
                    description=entry["description"],
                    tags=entry.get("tags", []),
                    example=entry.get("example", ""),
                    flags=entry.get("flags", ""),
                )
                key = tuple(sorted(p.detect))
                seen[key] = p
        self._cache = list(seen.values())
