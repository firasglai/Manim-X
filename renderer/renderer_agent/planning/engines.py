"""Application-owned agent engine identities. The model ID selects the engine."""
from __future__ import annotations

CODEX_ADAPTER = "codex-cli"
CLAUDE_CODE_ADAPTER = "claude-code-cli"

CODEX_MODELS = ("gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra")
# "claude-sonnet" / "claude-opus" are the legacy CLI aliases kept so saved settings and old tasks still load.
CLAUDE_CODE_MODELS = (
    "claude-sonnet", "claude-opus", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
)
PLANNING_MODELS = (*CODEX_MODELS, *CLAUDE_CODE_MODELS)
ENGINE_MODELS = {CODEX_ADAPTER: CODEX_MODELS, CLAUDE_CODE_ADAPTER: CLAUDE_CODE_MODELS}
# No model is currently unverified: gpt-6.1-sol is the host-confirmed Codex ID (Decision 0046).
UNVERIFIED_MODELS: tuple[str, ...] = ()

# Per-role allowlists. Planning is the cheap role; composition writes Manim code.
PLANNING_ROLE_MODELS = {
    CODEX_ADAPTER: ("gpt-5.6-terra", "gpt-5.6-sol", "gpt-6.1-sol"),
    CLAUDE_CODE_ADAPTER: ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-sonnet", "claude-opus"),
}
COMPOSITION_ROLE_MODELS = {
    CODEX_ADAPTER: ("gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra"),
    CLAUDE_CODE_ADAPTER: ("claude-sonnet-5-5", "claude-opus-5-5", "claude-sonnet", "claude-opus"),
}
DEFAULT_PLANNING_MODEL = {CODEX_ADAPTER: "gpt-5.6-terra", CLAUDE_CODE_ADAPTER: "claude-haiku-5-5"}
DEFAULT_COMPOSITION_MODEL = {CODEX_ADAPTER: "gpt-6.1-sol", CLAUDE_CODE_ADAPTER: "claude-sonnet-5-5"}


def adapter_for_model(model: str) -> str:
    return CLAUDE_CODE_ADAPTER if model in CLAUDE_CODE_MODELS else CODEX_ADAPTER


def model_allowed_for_role(model: str, role: str) -> bool:
    """True when `model` may serve `role` ("planning" or "composition") on its own engine."""
    table = COMPOSITION_ROLE_MODELS if role == "composition" else PLANNING_ROLE_MODELS
    return model in table[adapter_for_model(model)]
