from __future__ import annotations

import time
from typing import Any

from renderer_agent.planning.claude_code import check_claude_code
from renderer_agent.planning.engines import CLAUDE_CODE_ADAPTER, CLAUDE_CODE_MODELS, PLANNING_MODELS, adapter_for_model
from renderer_agent.planning.sol import check_codex
from renderer_agent.visual_qa import MODEL as VISUAL_QA_MODEL, probe_openrouter_model

HEALTH_CHECK_MODELS = (*PLANNING_MODELS, VISUAL_QA_MODEL)


def probe_model_health(params: Any) -> dict[str, Any]:
    model = params.get("model") if isinstance(params, dict) else params
    if not isinstance(model, str) or model not in HEALTH_CHECK_MODELS:
        return {
            "ok": False,
            "model": model if isinstance(model, str) else "",
            "adapter": "openrouter" if isinstance(model, str) and "/" in model else "codex-cli",
            "configured": False,
            "latencyMs": 0,
            "message": "Unsupported health-check model.",
            "category": "MODEL_HEALTH_UNSUPPORTED",
            "replyPreview": None,
        }
    if model in PLANNING_MODELS:
        started = time.monotonic()
        adapter = adapter_for_model(model)
        doctor = check_claude_code() if model in CLAUDE_CODE_MODELS else check_codex()
        label = "Claude Code" if adapter == CLAUDE_CODE_ADAPTER else "Codex"
        return {
            "ok": bool(doctor.get("ready")),
            "model": model,
            "adapter": adapter,
            "configured": bool(doctor.get("authenticated")),
            "latencyMs": round((time.monotonic() - started) * 1000),
            "message": str(doctor.get("message") or f"{label} health check finished."),
            "replyPreview": None,
        }
    return probe_openrouter_model(model)
