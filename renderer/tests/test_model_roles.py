import pytest

from renderer_agent.planning.claude_code import CLI_MODEL_ALIASES, build_claude_args
from renderer_agent.planning.engines import (
    CLAUDE_CODE_ADAPTER,
    CODEX_ADAPTER,
    COMPOSITION_ROLE_MODELS,
    DEFAULT_COMPOSITION_MODEL,
    DEFAULT_PLANNING_MODEL,
    PLANNING_ROLE_MODELS,
    adapter_for_model,
    model_allowed_for_role,
)
from renderer_agent.planning.sol import SolFailure, build_codex_args, resolve_generation_config


def test_defaults_are_inside_their_role_allowlists_and_planning_is_cheap():
    for adapter in (CODEX_ADAPTER, CLAUDE_CODE_ADAPTER):
        assert DEFAULT_PLANNING_MODEL[adapter] in PLANNING_ROLE_MODELS[adapter]
        assert DEFAULT_COMPOSITION_MODEL[adapter] in COMPOSITION_ROLE_MODELS[adapter]
    assert DEFAULT_PLANNING_MODEL[CLAUDE_CODE_ADAPTER] == "claude-haiku-5-5"
    assert DEFAULT_COMPOSITION_MODEL[CODEX_ADAPTER] == "gpt-6.1-sol"
    assert DEFAULT_PLANNING_MODEL[CODEX_ADAPTER] == "gpt-5.6-terra"


def test_role_allowlists_split_haiku_and_opus():
    assert model_allowed_for_role("claude-haiku-5-5", "planning")
    assert not model_allowed_for_role("claude-haiku-5-5", "composition")
    assert model_allowed_for_role("claude-opus-5-5", "composition")
    assert not model_allowed_for_role("claude-opus-5-5", "planning")
    assert model_allowed_for_role("claude-sonnet-5-5", "planning")
    assert model_allowed_for_role("claude-sonnet-5-5", "composition")
    assert model_allowed_for_role("gpt-6.1-sol", "composition")
    assert not model_allowed_for_role("gpt-6.1", "composition")


def test_resolve_generation_config_enforces_role_by_checkpoint():
    assert resolve_generation_config({"model": "claude-haiku-5-5", "checkpoint": "educational"})[0] == "claude-haiku-5-5"
    assert resolve_generation_config({"model": "claude-opus-5-5", "checkpoint": "code"})[0] == "claude-opus-5-5"
    with pytest.raises(SolFailure):
        resolve_generation_config({"model": "claude-haiku-5-5", "checkpoint": "code"})
    with pytest.raises(SolFailure):
        resolve_generation_config({"model": "gpt-6.1", "checkpoint": "production"})
    with pytest.raises(SolFailure):
        resolve_generation_config({"model": "claude-made-up", "checkpoint": "code"})


def test_new_models_reach_the_cli_unchanged(tmp_path):
    for model in ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"):
        assert adapter_for_model(model) == CLAUDE_CODE_ADAPTER
        args = build_claude_args("claude", "{}", model, "low", new_session_id="s")
        assert args[args.index("--model") + 1] == CLI_MODEL_ALIASES[model] == model
    args = build_codex_args("codex", tmp_path / "s.json", tmp_path / "o.txt", model="gpt-6.1-sol")
    assert args[args.index("--model") + 1] == "gpt-6.1-sol"
