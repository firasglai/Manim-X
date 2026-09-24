from __future__ import annotations

from renderer_agent.model_health import HEALTH_CHECK_MODELS, probe_model_health


def test_codex_health_check_uses_the_doctor_and_keeps_the_selected_model(monkeypatch) -> None:
    monkeypatch.setattr(
        "renderer_agent.model_health.check_codex",
        lambda: {"ready": True, "authenticated": True, "message": "Codex CLI is ready for Phase 5 planning."},
    )
    result = probe_model_health({"model": "gpt-5.6-terra"})
    assert result["ok"] is True
    assert result["model"] == "gpt-5.6-terra"
    assert result["adapter"] == "codex-cli"
    assert result["replyPreview"] is None


def test_claude_code_health_check_uses_its_own_doctor(monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise AssertionError("Claude models must not probe Codex")

    monkeypatch.setattr("renderer_agent.model_health.check_codex", fail)
    monkeypatch.setattr(
        "renderer_agent.model_health.check_claude_code",
        lambda: {"ready": False, "authenticated": False, "message": "Claude Code is not authenticated."},
    )
    result = probe_model_health({"model": "claude-opus"})
    assert result["ok"] is False
    assert result["adapter"] == "claude-code-cli"
    assert result["configured"] is False
    assert "not authenticated" in result["message"]


def test_unsupported_health_check_model_does_not_call_adapters(monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise AssertionError("unsupported models must not reach adapters")

    monkeypatch.setattr("renderer_agent.model_health.check_codex", fail)
    monkeypatch.setattr("renderer_agent.model_health.check_claude_code", fail)
    monkeypatch.setattr("renderer_agent.model_health.probe_openrouter_model", fail)
    result = probe_model_health({"model": "arbitrary-model"})
    assert result["ok"] is False
    assert result["category"] == "MODEL_HEALTH_UNSUPPORTED"
    assert "gpt-5.6-sol" in HEALTH_CHECK_MODELS
    assert "google/gemma-4-26b-a4b-it:free" in HEALTH_CHECK_MODELS
