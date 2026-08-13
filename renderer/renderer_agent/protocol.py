from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class AgentError:
    category: str
    message: str
    details: str | None = None
    file: str | None = None
    line: int | None = None
    stdout: str | None = None
    stderr: str | None = None
    evidence: dict[str, Any] | None = None


def completed(request_id: str, result: dict[str, Any]) -> dict[str, Any]:
    return {"id": request_id, "event": "completed", "result": result}


def event(request_id: str, name: str, result: dict[str, Any]) -> dict[str, Any]:
    return {"id": request_id, "event": name, "result": result}


def failed(request_id: str, error: AgentError) -> dict[str, Any]:
    return {"id": request_id, "event": "failed", "error": asdict(error)}

