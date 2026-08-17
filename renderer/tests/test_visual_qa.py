from __future__ import annotations

import io
import json
import os
import urllib.error
from pathlib import Path

import pytest

from renderer_agent.visual_qa import (
    VisualQaFailure,
    call_openrouter,
    extract_frames,
    frame_timestamps_ms,
    probe_openrouter_model,
    visual_critic_status,
)
from renderer_agent.planning.sol import build_codex_environment
from renderer_agent.planning.validation import validate


class Response:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def frames(project: Path) -> list[dict[str, object]]:
    values = []
    for index, timestamp in enumerate(frame_timestamps_ms(8000), start=1):
        relative = f"planning/tasks/task_one/visual-qa/visualqa_one/frames/frame_{index:02d}.png"
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"png")
        values.append({"frameId": f"frame_{index:02d}", "timestampMs": timestamp, "relativePath": relative, "sha256": "a" * 64})
    return values


def test_midpoint_frame_sampling_is_deterministic() -> None:
    assert frame_timestamps_ms(8000) == [500, 1500, 2500, 3500, 4500, 5500, 6500, 7500]
    assert frame_timestamps_ms(8000, 3200) == [500, 1500, 2500, 3200, 4500, 5500, 6500, 7500]
    with pytest.raises(VisualQaFailure, match="duration"):
        frame_timestamps_ms(0)
    with pytest.raises(VisualQaFailure, match="outside"):
        frame_timestamps_ms(8000, 8000)


def test_status_never_returns_the_environment_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "super-secret")
    status = visual_critic_status()
    assert status["configured"] is True
    assert "super-secret" not in json.dumps(status)


def test_openrouter_health_check_is_text_only_and_redacts_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def opener(request, timeout):
        captured["timeout"] = timeout
        captured["authorization"] = request.headers["Authorization"]
        captured["body"] = json.loads(request.data)
        return Response({"choices": [{"message": {"content": "OK secret-key"}}]})

    result = probe_openrouter_model("google/gemma-4-26b-a4b-it:free", opener=opener)
    assert result["ok"] is True
    assert result["replyPreview"] == "OK [redacted]"
    assert captured["timeout"] == 20
    assert captured["body"]["max_tokens"] == 8
    assert captured["body"]["reasoning"] == {"effort": "none"}
    assert captured["body"]["provider"] == {"data_collection": "deny"}
    assert "image_url" not in json.dumps(captured["body"])
    assert "secret-key" not in json.dumps(result)


def test_openrouter_health_check_rejects_unknown_models_without_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = 0

    def opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        raise AssertionError("unknown models must not be requested")

    result = probe_openrouter_model("openai/gpt-4o", opener=opener)
    assert result["ok"] is False
    assert result["category"] == "MODEL_HEALTH_UNSUPPORTED"
    assert calls == 0


def test_openrouter_health_check_skips_http_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    calls = 0

    def opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        raise AssertionError("unconfigured probes must not call OpenRouter")

    result = probe_openrouter_model("google/gemma-4-26b-a4b-it:free", opener=opener)
    assert result["ok"] is False
    assert result["category"] == "VISUAL_CRITIC_NOT_CONFIGURED"
    assert calls == 0


def test_openrouter_health_check_maps_http_failures_without_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = 0

    def opener(request, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(request.full_url, 401, "failure", {}, io.BytesIO())

    result = probe_openrouter_model("google/gemma-4-26b-a4b-it:free", opener=opener)
    assert result["ok"] is False
    assert result["category"] == "VISUAL_CRITIC_UNAUTHORIZED"
    assert calls == 1
    assert "secret-key" not in json.dumps(result)


def test_openrouter_request_is_private_schema_bound_and_grounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def opener(request, timeout):
        captured["authorization"] = request.headers["Authorization"]
        captured["timeout"] = timeout
        captured["body"] = json.loads(request.data)
        critique = {
            "verdict": "pass",
            "summary": "Visible overlap needs correction.",
            "issues": [{
                "issueId": "issue_overlap", "category": "overlap", "severity": "high",
                "confidence": "high", "frameIds": ["frame_03"],
                "description": "The equation covers the circle.", "suggestion": "Move the equation upward."
            }],
        }
        return Response({"choices": [{"message": {"content": json.dumps(critique)}}], "usage": {"total_tokens": 12}})

    critique, usage, _latency = call_openrouter(
        {"sceneId": "scene_1", "approvedStyle": {}, "approvedSceneSpec": {}, "focus": {"timestampMs": 2500, "instruction": "Move the label above the circle."}},
        frames(tmp_path), tmp_path, opener=opener,
    )
    assert critique["verdict"] == "needs_correction"
    assert usage["totalTokens"] == 12
    assert captured["timeout"] == 90
    assert captured["body"]["provider"] == {"require_parameters": True, "data_collection": "deny"}
    assert captured["body"]["reasoning"] == {"effort": "none"}
    assert captured["body"]["response_format"]["json_schema"]["strict"] is True
    assert "$schema" not in captured["body"]["response_format"]["json_schema"]["schema"]
    assert captured["body"]["max_tokens"] == 4000
    assert "Move the label above the circle." in json.dumps(captured["body"])
    assert "secret-key" not in json.dumps(captured["body"])


@pytest.mark.parametrize("status,category", [
    (401, "VISUAL_CRITIC_UNAUTHORIZED"),
    (403, "VISUAL_CRITIC_FORBIDDEN"),
    (404, "VISUAL_CRITIC_PRIVACY_ROUTE_UNAVAILABLE"),
    (429, "VISUAL_CRITIC_RATE_LIMITED"),
])
def test_openrouter_http_failures_are_not_retried(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int, category: str) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = 0

    def opener(request, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(request.full_url, status, "failure", {}, io.BytesIO())

    with pytest.raises(VisualQaFailure) as failure:
        call_openrouter({"sceneId": "scene_1"}, frames(tmp_path), tmp_path, opener=opener)
    assert failure.value.category == category
    assert calls == 1
    if status == 429:
        assert "eight-frame" in str(failure.value)
        assert "Settings ping" in str(failure.value)


def test_timeout_and_invalid_json_are_inconclusive_without_retry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = 0

    def timeout_opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        raise TimeoutError

    with pytest.raises(VisualQaFailure) as timeout:
        call_openrouter({"sceneId": "scene_1"}, frames(tmp_path), tmp_path, opener=timeout_opener)
    assert timeout.value.category == "VISUAL_CRITIC_TIMEOUT"
    assert calls == 1

    with pytest.raises(VisualQaFailure) as malformed:
        call_openrouter(
            {"sceneId": "scene_1"}, frames(tmp_path), tmp_path,
            opener=lambda *_args, **_kwargs: Response({"choices": [{"message": {"content": "not json"}}]}),
        )
    assert malformed.value.category == "VISUAL_CRITIC_RESPONSE_INVALID"


def test_openrouter_parses_gemma_reasoning_fenced_and_part_payloads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    critique = {
        "verdict": "pass",
        "summary": "The pinned label is readable.",
        "issues": [],
    }
    payloads = [
        {"choices": [{"message": {"content": "", "reasoning": json.dumps(critique)}}]},
        {"choices": [{"message": {"content": None, "reasoning": f"thinking...\n```json\n{json.dumps(critique)}\n```"}}]},
        {"choices": [{"message": {"content": [{"type": "text", "text": json.dumps(critique)}]}}]},
        {"choices": [{"message": {"content": "", "parsed": critique}}]},
        {"choices": [{"finish_reason": "stop", "message": {"content": "", "reasoning_details": [{"type": "reasoning.text", "reasoning": json.dumps(critique)}]}}]},
    ]
    for payload in payloads:
        result, _usage, _latency = call_openrouter(
            {"sceneId": "scene_1"}, frames(tmp_path), tmp_path,
            opener=lambda *_args, payload=payload, **_kwargs: Response(payload),
        )
        assert result["summary"] == "The pinned label is readable."


def test_unknown_frame_grounding_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    critique = {
        "verdict": "needs_correction", "summary": "Bad grounding", "issues": [{
            "issueId": "issue_bad", "category": "other", "severity": "high", "confidence": "high",
            "frameIds": ["frame_08"], "description": "Issue", "suggestion": "Fix it"
        }]
    }
    values = frames(tmp_path)
    values[-1]["frameId"] = "frame_07"
    with pytest.raises(VisualQaFailure):
        call_openrouter({"sceneId": "scene_1"}, values, tmp_path, opener=lambda *_args, **_kwargs: Response({"choices": [{"message": {"content": json.dumps(critique)}}]}))


@pytest.mark.parametrize("mutation", [
    {"issues": [{"issueId": "issue_bad", "category": "collision", "severity": "high", "confidence": "high", "frameIds": ["frame_01"], "description": "Bad", "suggestion": "Fix"}]},
    {"issues": [{"issueId": "issue_bad", "category": "overlap", "severity": "high", "confidence": "high", "frameIds": [], "description": "Bad", "suggestion": "Fix"}]},
    {"timestamp": "3.2s"},
])
def test_critique_schema_rejects_unknown_categories_missing_evidence_and_timestamps(mutation: dict[str, object]) -> None:
    critique = {"verdict": "needs_correction", "summary": "Bad", "issues": [], **mutation}
    assert validate("visual-critique.schema.json", critique)["valid"] is False


def test_frame_extraction_keeps_source_dimensions_and_emits_exactly_eight_project_frames(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    preview = project / "renders" / "previews" / "scene.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"video")
    commands: list[list[str]] = []

    class Process:
        returncode = 0
        stdout = "8.0"

    def fake_run(command, **_kwargs):
        commands.append(command)
        if command[0] == "ffmpeg":
            Path(command[-1]).write_bytes(b"png")
        return Process()

    monkeypatch.setattr("renderer_agent.visual_qa.subprocess.run", fake_run)
    result = extract_frames(preview, project / "visual-qa" / "frames", project, lambda: False, 3200)
    ffmpeg_commands = [command for command in commands if command[0] == "ffmpeg"]
    assert len(result) == len(ffmpeg_commands) == 8
    assert all("-vf" not in command and "-s" not in command for command in ffmpeg_commands)
    assert all((project / item["relativePath"]).is_file() for item in result)
    assert [(item["frameId"], item["timestampMs"]) for item in result if item.get("isFocus")] == [("frame_04", 3200)]


def test_renderer_environment_does_not_inherit_openrouter_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from renderer_agent.rendering.engine import build_render_environment

    environment = build_render_environment({"PATH": "bin", "OPENROUTER_API_KEY": "secret"})
    assert environment["PATH"] == "bin"
    assert "OPENROUTER_API_KEY" not in environment
    assert "OPENROUTER_API_KEY" not in build_codex_environment({"PATH": "bin", "OPENROUTER_API_KEY": "secret"})
