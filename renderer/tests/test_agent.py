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


# ---------------------------------------------------------------------------------------------
# A3 tasks 2.2 / 3.4: the internal `prepareApiRetrieval` method.
# ---------------------------------------------------------------------------------------------
import copy  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402
from api_grounding_fixtures import make_project, make_resource, query_inputs  # noqa: E402
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure  # noqa: E402
from renderer_agent.planning.validation import validate  # noqa: E402


def api_request(tmp_path: Path, **overrides) -> dict:
    project = make_project(tmp_path)
    resource = make_resource(tmp_path)
    value = {
        "schemaVersion": 1, "taskId": "task_agent", "projectPath": str(project), "resourceRoot": str(resource),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": "0.1.1"}, "queryInputs": query_inputs(),
    }
    value.update(overrides)
    return value


def envelope(request_id: str, params: dict) -> str:
    return json.dumps({"id": request_id, "method": "prepareApiRetrieval", "params": params}, ensure_ascii=False) + "\n"


SHUTDOWN = json.dumps({"id": "bye", "method": "shutdown", "params": {}}) + "\n"


def run_api(monkeypatch, request_id: str, params: dict) -> list[dict]:
    """Send one prepareApiRetrieval, wait for its answer (as the host does), then shut down."""
    monkeypatch.setattr(agent, "check_dependencies", lambda: {"readyForRendering": False})
    output = io.StringIO()

    def lines():
        yield envelope(request_id, params)
        deadline = time.monotonic() + 60
        while f'"id":"{request_id}"' not in output.getvalue() and time.monotonic() < deadline:
            time.sleep(0.01)
        yield SHUTDOWN

    assert agent.run(lines(), output) == 0
    return [json.loads(line) for line in output.getvalue().splitlines()]


def test_agent_message_schema_registers_prepare_api_retrieval_with_its_parameter_condition(tmp_path) -> None:
    good = {"id": "r1", "method": "prepareApiRetrieval", "params": api_request(tmp_path)}
    assert validate("agent-message.schema.json", good)["valid"]
    for mutate in (
        lambda m: m["params"].__setitem__("url", "https://manimgx.academa.ai/llms-full.txt"),
        lambda m: m["params"].__setitem__("sourcePath", "C:/x/llms-full.txt"),
        lambda m: m["params"]["queryInputs"]["operation"].__setitem__("text", "x" * 8001),
        lambda m: m["params"].__delitem__("resourceRoot"),
        lambda m: m["params"].__setitem__("engineIdentity", {"engineId": "manim-ce", "engineVersion": "0.22.0"}),
        lambda m: m.__setitem__("params", {}),
    ):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert not validate("agent-message.schema.json", bad)["valid"]
    # Existing methods and requests stay valid and unconstrained by the new condition.
    assert validate("agent-message.schema.json", {"id": "r2", "method": "checkDependencies", "params": {}})["valid"]
    assert validate("agent-message.schema.json", {"id": "r3", "method": "cancelJob", "params": {"jobId": "j"}})["valid"]
    assert not validate("agent-message.schema.json", {"id": "r4", "method": "prepareApiRetrievalX", "params": {}})["valid"]


def test_prepare_api_retrieval_completes_over_jsonl_without_any_child(monkeypatch, tmp_path) -> None:
    def forbidden(*args, **kwargs):
        raise AssertionError("API preparation must start no model or scene child")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(agent.PlanningJobManager, "submit", forbidden)
    monkeypatch.setattr(agent.RenderJobManager, "submit", forbidden)
    messages = run_api(monkeypatch, "api1", api_request(tmp_path))
    assert [m["event"] for m in messages] == ["completed", "completed"]
    result = messages[0]["result"]
    assert messages[0]["id"] == "api1" and result["taskId"] == "task_agent"
    assert validate("api-retrieval-result.schema.json", result)["valid"]
    assert result["evidence"]["sourceKind"] == "engine-api" and result["modelContext"]
    assert messages[1]["result"]["stopped"] is True


@pytest.mark.parametrize("mutate,category", [
    (lambda r: r.__setitem__("url", "https://example.invalid/x"), "API_REQUEST_INVALID"),
    (lambda r: r["queryInputs"]["operation"].__setitem__("text", "x" * 9000), "API_REQUEST_INVALID"),
    (lambda r: r["queryInputs"]["objectives"].extend(["o"] * 40), "API_REQUEST_INVALID"),
    (lambda r: r["queryInputs"].__setitem__("objectives", ["zzzqqq"]) or r["queryInputs"].__setitem__("objectTypes", []), "API_CONTEXT_UNAVAILABLE"),
])
def test_malformed_or_zero_hit_requests_fail_structurally_without_stdout_pollution(monkeypatch, tmp_path, mutate, category, capsys) -> None:
    request = api_request(tmp_path)
    mutate(request)
    messages = run_api(monkeypatch, "api2", request)
    assert messages[0]["event"] == "failed" and messages[0]["id"] == "api2" and messages[0]["error"]["category"] == category
    assert messages[-1]["result"]["stopped"] is True
    assert capsys.readouterr().out == ""  # nothing but the protocol stream (a StringIO here) was written to stdout


def test_a_changed_source_is_rejected_as_a_checksum_failure(monkeypatch, tmp_path) -> None:
    request = api_request(tmp_path)
    source = Path(request["resourceRoot"]) / "llms-full.txt"
    source.write_bytes(source.read_bytes() + b"\nappended after verification\n")
    messages = run_api(monkeypatch, "api3", request)
    assert messages[0]["event"] == "failed" and messages[0]["error"]["category"] == "API_SNAPSHOT_CHECKSUM_MISMATCH"


def test_the_preparation_deadline_produces_a_timeout_failure(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(agent, "API_PREPARATION_DEADLINE_SECONDS", 0.0)
    messages = run_api(monkeypatch, "api4", api_request(tmp_path))
    assert messages[0]["event"] == "failed" and messages[0]["error"]["category"] == "API_RETRIEVAL_TIMEOUT"
    assert agent.PREPARATION_DEADLINE_SECONDS == 60  # the production deadline is the specified 60 seconds


def test_shutdown_cancels_an_in_flight_preparation_and_a_second_start_is_refused(monkeypatch, tmp_path) -> None:
    started = threading.Event()

    def slow(params, *, deadline_seconds, cancelled):
        started.set()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if cancelled():
                raise ApiRetrievalFailure("API_RETRIEVAL_CANCELLED", "API preparation was cancelled.")
            time.sleep(0.01)
        raise AssertionError("never cancelled")

    monkeypatch.setattr(agent, "prepare_api_retrieval", slow)
    monkeypatch.setattr(agent, "check_dependencies", lambda: {"readyForRendering": False})

    first = envelope("api5", api_request(tmp_path))
    second = envelope("api6", json.loads(first.strip())["params"])

    class Lines:
        def __iter__(self):
            yield first
            assert started.wait(5)
            yield second
            time.sleep(0.05)
            yield SHUTDOWN

    output = io.StringIO()
    began = time.monotonic()
    assert agent.run(Lines(), output) == 0
    assert time.monotonic() - began < 10  # cancelled promptly, not after its deadline
    messages = [json.loads(line) for line in output.getvalue().splitlines()]
    by_id = {m["id"]: m for m in messages}
    assert by_id["api6"]["error"]["category"] == "API_RETRIEVAL_BUSY"
    assert by_id["api5"]["event"] == "failed" and by_id["api5"]["error"]["category"] == "API_RETRIEVAL_CANCELLED"
    assert messages.index(by_id["api5"]) < messages.index(by_id["bye"])  # answered before the shutdown acknowledgement


def test_persistent_agent_prepares_api_context_over_strict_utf8_jsonl(tmp_path) -> None:
    renderer_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(renderer_root)
    environment["PYTHONIOENCODING"] = "cp1252:surrogateescape"
    environment["PYTHONUTF8"] = "0"
    request = api_request(tmp_path)
    request["queryInputs"]["objectives"] = ["transform a square into a circle with path_arc \u2014 \u0394x \u2192 0"]
    process = subprocess.Popen(
        [sys.executable, "-m", "renderer_agent"], cwd=renderer_root, env=environment,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    process.stdin.write(envelope("api7", request).encode("utf-8"))
    process.stdin.flush()
    first_line = process.stdout.readline()  # the host awaits the answer before shutting the agent down
    rest, stderr = process.communicate(SHUTDOWN.encode("utf-8"), timeout=60)
    assert process.returncode == 0, stderr.decode("utf-8", errors="replace")
    lines = (first_line + rest).decode("utf-8").splitlines()
    messages = [json.loads(line) for line in lines]  # every stdout line is a protocol message
    assert [m["event"] for m in messages] == ["completed", "completed"]
    result = messages[0]["result"]
    assert validate("api-retrieval-result.schema.json", result)["valid"]
    assert "\u0394x \u2192 0" in result["evidence"]["query"]  # Unicode survived the strict UTF-8 transport
