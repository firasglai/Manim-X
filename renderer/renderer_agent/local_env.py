from __future__ import annotations

import os
import re
from pathlib import Path

_ENV_LINE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$")


def repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def local_env_files(start: Path | None = None) -> list[Path]:
    root = start or repository_root()
    return [root / ".env", root / "renderer" / ".env"]


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _ENV_LINE.match(line)
        if match is None:
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if value:
            values[key] = value
    return values


def load_local_env(start: Path | None = None, environ: dict[str, str] | None = None) -> None:
    target = os.environ if environ is None else environ
    for path in local_env_files(start):
        if not path.is_file():
            continue
        for key, value in parse_env_file(path).items():
            target[key] = value
        return
