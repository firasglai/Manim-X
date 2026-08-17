from __future__ import annotations

import time
from typing import Any

from renderer_agent.planning.sol import ALLOWED_MODELS, check_codex
from renderer_agent.visual_qa import MODEL as VISUAL_QA_MODEL, probe_openrouter_model

HEALTH_CHECK_MODELS = (*ALLOWED_MODELS, VISUAL_QA_MODEL)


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
    if model in ALLOWED_MODELS:
        started = time.monotonic()
        doctor = check_codex()
        return {
            "ok": bool(doctor.get("ready")),
            "model": model,
            "adapter": "codex-cli",
            "configured": bool(doctor.get("authenticated")),
            "latencyMs": round((time.monotonic() - started) * 1000),
            "message": str(doctor.get("message") or "Codex health check finished."),
            "replyPreview": None,
        }
    return probe_openrouter_model(model)
