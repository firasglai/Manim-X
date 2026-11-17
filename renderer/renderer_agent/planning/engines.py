"""Application-owned agent engine identities. The model ID selects the engine."""
from __future__ import annotations

CODEX_ADAPTER = "codex-cli"
CLAUDE_CODE_ADAPTER = "claude-code-cli"
CODEX_MODELS = ("gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra")
CLAUDE_CODE_MODELS = ("claude-sonnet", "claude-opus")
PLANNING_MODELS = (*CODEX_MODELS, *CLAUDE_CODE_MODELS)
ENGINE_MODELS = {CODEX_ADAPTER: CODEX_MODELS, CLAUDE_CODE_ADAPTER: CLAUDE_CODE_MODELS}


def adapter_for_model(model: str) -> str:
    return CLAUDE_CODE_ADAPTER if model in CLAUDE_CODE_MODELS else CODEX_ADAPTER
