from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys

from renderer_agent import agent


def run_messages(monkeypatch, payload: str) -> list[dict]:
    monkeypatch.setattr(agent, "check_dependencies", lambda: {"readyForRendering": False})
    output = io.StringIO()
    assert agent.run(io.StringIO(payload), output) == 0
    return [json.loads(line) for line in output.getvalue().splitlines()]


def test_health_request_returns_completed(monkeypatch):
    messages = run_messages(
        monkeypatch,
        '{"id":"request_1","method":"checkDependencies","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0] == {
        "id": "request_1",
        "event": "completed",
        "result": {"readyForRendering": False},
    }


def test_unknown_method_is_structured_failure(monkeypatch):
    messages = run_messages(
        monkeypatch,
        '{"id":"request_2","method":"unknown","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0]["event"] == "failed"
    assert messages[0]["error"]["category"] == "METHOD_NOT_FOUND"


def test_probe_model_health_request_returns_completed(monkeypatch):
    monkeypatch.setattr(
        agent,
        "probe_model_health",
        lambda params: {"ok": True, "model": params["model"], "adapter": "codex-cli"},
    )
    messages = run_messages(
        monkeypatch,
        '{"id":"health","method":"probeModelHealth","params":{"model":"gpt-5.6-sol"}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0] == {
        "id": "health",
        "event": "completed",
        "result": {"ok": True, "model": "gpt-5.6-sol", "adapter": "codex-cli"},
    }


def test_jsonl_loop_recovers_after_malformed_json(monkeypatch):
    messages = run_messages(
        monkeypatch,
        '{bad json}\n{"id":"ok","method":"checkDependencies","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert [message["event"] for message in messages] == ["failed", "completed", "completed"]
    assert messages[0]["error"]["category"] == "INVALID_JSON"
    assert messages[-1]["result"]["stopped"] is True

def test_subprocess_jsonl_is_utf8_on_windows():
    renderer_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(renderer_root)
    environment["PYTHONIOENCODING"] = "cp1252:surrogateescape"
    environment["PYTHONUTF8"] = "0"
    source = "# ══ H⁺ → OH⁻\nclass IonicBonding(Scene):\n    pass\n"
    payload = (
        json.dumps(
            {"id": "unicode", "method": "detectSceneClasses", "params": {"code": source}},
            ensure_ascii=False,
        )
        + "\n"
        + json.dumps({"id": "bye", "method": "shutdown", "params": {}})
        + "\n"
    ).encode("utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "renderer_agent"],
        cwd=renderer_root,
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    stdout, stderr = process.communicate(payload, timeout=15)
    assert process.returncode == 0, stderr.decode("utf-8", errors="replace")
    messages = [json.loads(line) for line in stdout.decode("utf-8").splitlines()]
    assert messages[0]["event"] == "completed"
    assert messages[0]["result"] == {"classes": ["IonicBonding"], "syntaxError": None}


def test_static_validation_travels_over_jsonl(monkeypatch):
    """RE-12: the findings document is an ordinary agent document."""
    import pytest

    pytest.importorskip("manim")
    source = (
        "from manim import *\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(fill_colour=BLUE)\n"
        "        self.add(circle)\n"
        "        self.wait(1)\n"
    )
    request = json.dumps({
        "id": "request_gate",
        "method": "validateSceneCodeStatically",
        "params": {"code": source, "className": "Demo", "typeCheck": False, "sceneId": "scene-1"},
    })
    messages = run_messages(
        monkeypatch,
        request + "\n" + '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0]["event"] == "completed"
    document = messages[0]["result"]
    assert document["schemaVersion"] == 1
    assert document["status"] == "blocked"
    assert document["sceneId"] == "scene-1"
    assert [item["ruleId"] for item in document["findings"]] == ["CODE_UNKNOWN_KEYWORD"]
    assert document["coverage"]["constructorCallsChecked"] == 1


def test_static_validation_rejects_a_non_string_source(monkeypatch):
    messages = run_messages(
        monkeypatch,
        '{"id":"request_bad","method":"validateSceneCodeStatically","params":{"code":42}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0]["event"] == "failed"
    assert messages[0]["error"]["category"] == "INVALID_REQUEST"
