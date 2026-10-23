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
    """RE-12: the findings document is an ordinary agent document.

    The defect is a corrupted TeX escape rather than a keyword typo. This request
    disables the checker, and with it disabled only the AST rules run — and on
    Manim CE a keyword typo is invisible to the checker anyway. A blocking AST
    defect is what makes this test about the transport rather than the stage.
    """
    import pytest

    pytest.importorskip("manim")
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manim-ce")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.22.0")
    source = (
        "from manim import *\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        '        label = MathTex("\\frac{1}{2}")\n'
        "        self.add(label)\n"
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
    assert document["schemaVersion"] == 2
    assert document["engine"]["engineId"] == "manim-ce"
    assert document["status"] == "blocked"
    assert document["sceneId"] == "scene-1"
    assert [item["ruleId"] for item in document["findings"]] == ["CODE_TEX_ESCAPE_CORRUPT"]
    # The checker was disabled, so nothing may be claimed as checked by it.
    assert document["stages"]["typeCheck"]["state"] == "skipped"
    assert document["coverage"]["constructorCallsChecked"] == 0


def test_static_validation_rejects_a_non_string_source(monkeypatch):
    messages = run_messages(
        monkeypatch,
        '{"id":"request_bad","method":"validateSceneCodeStatically","params":{"code":42}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0]["event"] == "failed"
    assert messages[0]["error"]["category"] == "INVALID_REQUEST"


def _real_dependency_messages(monkeypatch, payload: str) -> list[dict]:
    """Drives the JSONL loop with the *real* dependency report, not a stub."""
    output = io.StringIO()
    assert agent.run(io.StringIO(payload), output) == 0
    return [json.loads(line) for line in output.getvalue().splitlines()]


def test_check_dependencies_reports_the_host_selected_engine(monkeypatch):
    from jsonschema import Draft202012Validator
    from renderer_agent import dependency_check

    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manimgx")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.1.1")
    schema = json.loads(
        (Path(__file__).resolve().parents[2] / "schemas" / "dependency-report.schema.json")
        .read_text(encoding="utf-8")
    )
    messages = _real_dependency_messages(
        monkeypatch,
        '{"id":"request_1","method":"checkDependencies","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    assert messages[0]["event"] == "completed"
    report = messages[0]["result"]
    assert report["engineId"] == "manimgx"
    assert report["engineVersion"] == "0.1.1"
    # The report that actually crosses the JSONL boundary is a contract payload.
    assert not list(Draft202012Validator(schema).iter_errors(report))


def test_a_missing_bootstrap_selection_is_reported_unready_over_jsonl(monkeypatch):
    """No selection means setup is owed, not that an engine gets guessed."""
    from renderer_agent import dependency_check

    monkeypatch.delenv(dependency_check.ENGINE_ID_ENV, raising=False)
    monkeypatch.delenv(dependency_check.ENGINE_VERSION_ENV, raising=False)
    messages = _real_dependency_messages(
        monkeypatch,
        '{"id":"request_1","method":"checkDependencies","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    report = messages[0]["result"]
    assert report["engineId"] is None
    assert report["hostAgreement"] == "unknown"
    assert report["readyForRendering"] is False


def test_the_dependency_report_carries_no_host_paths_over_jsonl(monkeypatch):
    from renderer_agent import dependency_check

    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manim-ce")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.22.0")
    messages = _real_dependency_messages(
        monkeypatch,
        '{"id":"request_1","method":"checkDependencies","params":{}}\n'
        '{"id":"bye","method":"shutdown","params":{}}\n',
    )
    serialized = json.dumps(messages[0]["result"])
    for leaked in ("executablePath", "python.exe", "site-packages"):
        assert leaked not in serialized, f"{leaked} must not cross the JSONL boundary"


def test_arbitrary_probe_output_never_becomes_protocol_output(monkeypatch):
    """A probe that writes JSON-shaped noise must not be read as an event.

    The host runs the device probe in an isolated child and captures its streams
    as diagnostic evidence. Nothing it writes reaches this loop, and a line that
    merely *looks* like a protocol event is not one — the agent only ever emits
    what it was asked for.
    """
    noise = '{"id":"spoofed","event":"completed","result":{"readyForRendering":true}}'

    def shouting_check() -> dict:
        print(noise)  # the probe's own stdout, were it ever wired to this loop
        return {"readyForRendering": False}

    monkeypatch.setattr(agent, "check_dependencies", shouting_check)
    output = io.StringIO()
    assert agent.run(
        io.StringIO(
            '{"id":"request_1","method":"checkDependencies","params":{}}\n'
            '{"id":"bye","method":"shutdown","params":{}}\n'
        ),
        output,
    ) == 0
    messages = [json.loads(line) for line in output.getvalue().splitlines()]
    # The spoofed line went to the real stdout, not to the protocol writer the
    # host reads, so no message carries its id.
    assert [message["id"] for message in messages] == ["request_1", "bye"]
    assert all(message["id"] != "spoofed" for message in messages)
