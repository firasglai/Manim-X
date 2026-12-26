from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import uuid4


class RenderMode(str, Enum):
    PREVIEW = "preview"
    FINAL = "final"


@dataclass(frozen=True)
class RenderPreset:
    width: int
    height: int
    frame_rate: int
    timeout_seconds: float


RENDER_PRESETS = {
    RenderMode.PREVIEW: RenderPreset(width=854, height=480, frame_rate=15, timeout_seconds=60),
    RenderMode.FINAL: RenderPreset(width=1920, height=1080, frame_rate=30, timeout_seconds=300),
}


@dataclass(frozen=True)
class RenderRequest:
    scene_path: Path
    class_name: str
    output_root: Path
    mode: RenderMode = RenderMode.PREVIEW
    timeout_seconds: float | None = None
    job_id: str = field(default_factory=lambda: f"job_{uuid4().hex}")
    width: int | None = None
    height: int | None = None
    frame_rate: int | None = None
    engine_kind: str = "manim"
    scene_id: str | None = None
    html_manifest: dict[str, Any] | None = None

    @property
    def preset(self) -> RenderPreset:
        base = RENDER_PRESETS[self.mode]
        return RenderPreset(self.width or base.width, self.height or base.height, self.frame_rate or base.frame_rate, base.timeout_seconds)

    @property
    def effective_timeout_seconds(self) -> float:
        return self.timeout_seconds if self.timeout_seconds is not None else self.preset.timeout_seconds


@dataclass(frozen=True)
class RenderError:
    category: str
    message: str
    details: str | None = None
    evidence: dict[str, Any] | None = None


@dataclass(frozen=True)
class RenderResult:
    job_id: str
    status: str
    mode: str
    duration_ms: int
    video_path: str | None
    render_hash: str | None
    stdout_path: str
    stderr_path: str
    error: RenderError | None = None

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["error"] = asdict(self.error) if self.error else None
        return value
