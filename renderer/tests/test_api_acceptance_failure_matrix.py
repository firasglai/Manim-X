"""A3 task 8.3: failure matrix across the native/agent boundary for local API grounding.

What this module is. A cross-cutting matrix over the REAL bundled snapshot copied into an installed-style
`engine-api/manimgx/0.1.1` layout. It adds only what no focused test already proves: a single persistent
agent session that keeps serving after every preparation failure over strict UTF-8 JSONL, a no-child /
no-network / no-collateral-damage guard around each failure, and a coverage map that pins the existing
focused tests this matrix deliberately does not duplicate.

What it is not. Everything here is mocked or process-level evidence. It is NOT native desktop or installed
bundle acceptance (the Tauri host, the installer resource copy and a live Codex child are exercised by the
Rust unit tests and by the manual/live runs recorded in the ledger, not here).
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from renderer_agent.planning import api_retrieval as api
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
BUNDLED = ROOT / "resources" / "engine-api" / "manimgx" / "0.1.1"
RENDERER_ROOT = ROOT / "renderer"
TESTS = Path(__file__).parent


def installed_layout(tmp_path: Path, name: str = "install") -> Path:
    """Copy the real snapshot into <name>/resources/engine-api/manimgx/0.1.1, as an installer would."""
    root = tmp_path / name / "resources" / "engine-api" / "manimgx" / "0.1.1"
    root.mkdir(parents=True)
    for source in BUNDLED.iterdir():
        shutil.copyfile(source, root / source.name)
    return root


def project_with_accepted_work(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """A project holding accepted source and media that no preparation failure may touch."""
    project = tmp_path / "project"
    (project / "scenes").mkdir(parents=True)
    (project / "media").mkdir()
    (project / "project.json").write_text('{"id":"project_matrix"}', encoding="utf-8")
    (project / "scenes" / "accepted.py").write_text("from manimgx import *\n\nclass Accepted(Scene):\n    def construct(self):\n        self.wait(1)\n", encoding="utf-8")
    (project / "media" / "preview.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42accepted-preview")
    return project, tree_hashes(project)


def tree_hashes(project: Path) -> dict[str, str]:
    return {
        path.relative_to(project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(project.rglob("*")) if path.is_file() and ".cache" not in path.parts
    }


def request(project: Path, resource: Path, *, objectives=("transform a square into a circle",), version: str = "0.1.1") -> dict[str, Any]:
    return {
        "schemaVersion": 1, "taskId": "task_matrix", "projectPath": str(project), "resourceRoot": str(resource),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": version},
        "queryInputs": {"objectives": list(objectives), "objectTypes": [], "motionResources": [], "engineIdentifiers": [], "operation": {"kind": "generate", "text": ""}},
    }


# --------------------------------------------------------------- the matrix: mocked process-level failures

def _absent(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    params["resourceRoot"] = str(tmp_path / "nowhere" / "engine-api" / "manimgx" / "0.1.1")


def _wrong_directory(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    moved = tmp_path / "moved" / "engine-api" / "manimgx" / "0.2.0"
    moved.parent.mkdir(parents=True)
    shutil.copytree(resource, moved)
    params["resourceRoot"] = str(moved)
    params["engineIdentity"]["engineVersion"] = "0.2.0"  # directory and request agree; the manifest does not


def _foreign_root(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    params["resourceRoot"] = str(resource.parent)  # not engine-api/<engine>/<version>


def _corrupt_manifest(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    (resource / "manifest.json").write_bytes(b"{ not json")


def _tampered_bytes(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    source = resource / "llms-full.txt"
    source.write_bytes(source.read_bytes().replace(b"ReplacementTransform", b"ReplacementTransfarm", 1))


def _zero_hits(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    params["queryInputs"]["objectives"] = ["zzzqqq xxyyzz"]


def _extra_url_field(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    params["url"] = "https://example.invalid/llms-full.txt"


def _symlinked_source(tmp_path: Path, resource: Path, params: dict[str, Any]) -> None:
    target = tmp_path / "elsewhere.txt"
    target.write_bytes((resource / "llms-full.txt").read_bytes())
    (resource / "llms-full.txt").unlink()
    try:
        (resource / "llms-full.txt").symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this host")


MATRIX = [
    ("absent-snapshot", _absent, "API_SNAPSHOT_MISSING"),
    ("manifest-for-another-version", _wrong_directory, "API_ENGINE_MISMATCH"),
    ("resource-root-not-owned-layout", _foreign_root, "API_RESOURCE_ROOT_INVALID"),
    ("corrupt-manifest", _corrupt_manifest, "API_MANIFEST_INVALID"),
    ("tampered-snapshot-bytes", _tampered_bytes, "API_SNAPSHOT_CHECKSUM_MISMATCH"),
    ("zero-hit-query", _zero_hits, "API_CONTEXT_UNAVAILABLE"),
    ("extra-url-field", _extra_url_field, "API_REQUEST_INVALID"),
    ("symlinked-source", _symlinked_source, "API_SNAPSHOT_MISSING"),
]


@pytest.mark.parametrize("name,mutate,code", MATRIX, ids=[row[0] for row in MATRIX])
def test_every_preparation_failure_is_structured_launches_nothing_and_preserves_accepted_work(tmp_path, monkeypatch, name, mutate, code) -> None:
    resource = installed_layout(tmp_path)
    project, before = project_with_accepted_work(tmp_path)
    params = request(project, resource)
    mutate(tmp_path, resource, params)

    def forbidden(*args, **kwargs):
        raise AssertionError("a failed preparation must start no child process and open no network connection")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.prepare_api_retrieval(params)
    assert caught.value.code == code, (name, caught.value.code)
    assert tree_hashes(project) == before  # accepted source and media are byte-identical
    assert not (project / ".cache" / "rag" / "api").exists() or not any((project / ".cache" / "rag" / "api").glob("*.tmp"))  # no stray partial index


def test_a_failure_leaves_a_previously_committed_evidence_bundle_resolvable(tmp_path) -> None:
    """Evidence bundles are immutable and independent of the derived index and of later failures."""
    resource = installed_layout(tmp_path)
    project, _before = project_with_accepted_work(tmp_path)
    good = api.prepare_api_retrieval(request(project, resource))
    saved = project / "retrieval-evidence" / f"{good['evidence']['bundleId']}.json"
    saved.parent.mkdir()
    saved.write_text(json.dumps(good["evidence"], ensure_ascii=False, sort_keys=True), encoding="utf-8")
    (resource / "llms-full.txt").write_bytes(b"corrupted")
    with pytest.raises(ApiRetrievalFailure):
        api.prepare_api_retrieval(request(project, resource))
    shutil.rmtree(project / ".cache")
    restored = json.loads(saved.read_text(encoding="utf-8"))
    assert restored == good["evidence"]
    pristine = api.load_snapshot(BUNDLED, "manimgx", "0.1.1")
    api.verify_api_evidence(restored, pristine)  # still verifies against the genuine snapshot after the install was damaged


def test_a_corrupt_derived_index_is_rebuilt_not_trusted(tmp_path) -> None:
    resource = installed_layout(tmp_path)
    project, _before = project_with_accepted_work(tmp_path)
    first = api.prepare_api_retrieval(request(project, resource))
    cache = next((project / ".cache" / "rag" / "api").iterdir())
    for victim in (cache / "chunks.json", cache / "manifest.json"):
        original = victim.read_bytes()
        victim.write_bytes(original[: len(original) // 2])
        rebuilt = api.prepare_api_retrieval(request(project, resource))
        assert rebuilt["cacheHit"] is False and rebuilt["evidence"] == first["evidence"]


def test_cancellation_and_timeout_raise_before_any_result_and_leave_no_cache_dir(tmp_path) -> None:
    resource = installed_layout(tmp_path)
    project, before = project_with_accepted_work(tmp_path)
    with pytest.raises(ApiRetrievalFailure) as cancelled:
        api.prepare_api_retrieval(request(project, resource), cancelled=lambda: True)
    assert cancelled.value.code == "API_RETRIEVAL_CANCELLED"
    with pytest.raises(ApiRetrievalFailure) as timed_out:
        api.prepare_api_retrieval(request(project, resource), deadline_seconds=0.0)
    assert timed_out.value.code == "API_RETRIEVAL_TIMEOUT"
    assert tree_hashes(project) == before and not (project / ".cache" / "rag" / "api").exists()


def test_the_retrieval_module_imports_no_network_or_process_facility() -> None:
    forbidden = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "subprocess", "ssl", "webbrowser"}
    tree = ast.parse((RENDERER_ROOT / "renderer_agent" / "planning" / "api_retrieval.py").read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & forbidden, imported & forbidden


# ------------------------------------------- one persistent agent: strict UTF-8, no pollution, survives every failure

def test_one_persistent_agent_answers_every_failure_then_still_serves_over_strict_utf8(tmp_path) -> None:
    resource = installed_layout(tmp_path)
    project, before = project_with_accepted_work(tmp_path)
    damaged = installed_layout(tmp_path, "damaged")
    (damaged / "llms-full.txt").write_bytes(b"\xff\xfe broken")
    unicode_objective = "transform a square into a circle — Δx → 0 définition"
    steps: list[tuple[str, dict[str, Any], str | None]] = [
        ("m1", request(project, tmp_path / "missing" / "engine-api" / "manimgx" / "0.1.1"), "API_SNAPSHOT_MISSING"),
        ("m2", request(project, damaged), "API_SNAPSHOT_CHECKSUM_MISMATCH"),
        ("m3", request(project, resource, objectives=("zzzqqq xxyyzz",)), "API_CONTEXT_UNAVAILABLE"),
        ("m4", {**request(project, resource), "url": "https://example.invalid"}, "API_REQUEST_INVALID"),
        ("m5", request(project, resource, objectives=(unicode_objective,)), None),
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(RENDERER_ROOT)
    environment["PYTHONIOENCODING"] = "cp1252:surrogateescape"  # a hostile locale; the agent must still speak strict UTF-8
    environment["PYTHONUTF8"] = "0"
    process = subprocess.Popen(
        [sys.executable, "-m", "renderer_agent"], cwd=RENDERER_ROOT, env=environment,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    answers: dict[str, dict[str, Any]] = {}
    try:
        for request_id, params, _expected in steps:
            process.stdin.write((json.dumps({"id": request_id, "method": "prepareApiRetrieval", "params": params}, ensure_ascii=False) + "\n").encode("utf-8"))
            process.stdin.flush()
            line = process.stdout.readline()  # the host awaits each answer, as the real host does
            assert line, process.stderr.read().decode("utf-8", errors="replace")  # an exited agent explains itself on stderr
            message = json.loads(line.decode("utf-8"))
            answers[message["id"]] = message
        rest, stderr = process.communicate(json.dumps({"id": "bye", "method": "shutdown", "params": {}}).encode("utf-8") + b"\n", timeout=60)
    finally:
        if process.poll() is None:
            process.kill()
    assert process.returncode == 0, stderr.decode("utf-8", errors="replace")
    trailing = [json.loads(line) for line in rest.decode("utf-8").splitlines()]  # every remaining stdout line is a protocol message
    assert [m["event"] for m in trailing] == ["completed"]
    for request_id, _params, expected in steps:
        message = answers[request_id]
        if expected is None:
            assert message["event"] == "completed" and validate("api-retrieval-result.schema.json", message["result"])["valid"]
            assert unicode_objective.split(" — ")[1] in message["result"]["evidence"]["query"]
        else:
            assert message["event"] == "failed" and message["error"]["category"] == expected, (request_id, message)
    assert tree_hashes(project) == before


# ---------------------------------------- coverage map: failures proved elsewhere, pinned so they cannot silently vanish

COVERED_ELSEWHERE: dict[str, list[tuple[str, str]]] = {
    "mismatched snapshot / engine, rejected frontend overrides (native)": [
        ("apps/desktop/src-tauri/src/engine_api.rs", "mismatched_engine_missing_snapshot_and_path_overrides_are_rejected"),
        ("apps/desktop/src-tauri/src/engine_api.rs", "installed_layout_resolves_without_the_checkout"),
        ("apps/desktop/src-tauri/src/engine_api.rs", "corrupt_bytes_or_manifest_never_verify"),
    ],
    "engine change and CE/manual controls skip GX preparation (native)": [
        ("apps/desktop/src-tauri/src/project_manager.rs", "gx_engine_mismatch_and_ce_projects_are_handled_by_engine_identity"),
    ],
    "stale/forged/foreign/unowned evidence cannot commit, accepted work survives (native)": [
        ("apps/desktop/src-tauri/src/project_manager.rs", "gx_commit_rejects_forged_stale_foreign_and_unowned_evidence_without_writing"),
        ("apps/desktop/src-tauri/src/project_manager.rs", "a_repair_gets_its_own_bundle_and_old_evidence_survives"),
    ],
    "restart/reopen: citations and engine binding re-verified from persisted bytes (native)": [
        ("apps/desktop/src-tauri/src/project_manager.rs", "proposal_citations_and_engine_binding_are_verified_on_the_host"),
        ("renderer/tests/test_api_retrieval.py", "test_evidence_files_are_not_derived_state"),
        ("renderer/tests/test_sol_planning.py", "test_resume_of_one_attempt_uses_its_frozen_context_and_a_lost_snapshot_fails_resume"),
    ],
    "invalid citations fail before materialization": [
        ("renderer/tests/test_scene_composer.py", "test_missing_unknown_foreign_omitted_and_duplicate_citations_fail_before_materialization"),
        ("renderer/tests/test_scene_composer.py", "test_a_blocked_grounded_proposal_never_replaces_accepted_source"),
    ],
    "evidence revalidated before launch; GX never falls back to CE; CE jobs unchanged": [
        ("renderer/tests/test_sol_planning.py", "test_unverifiable_evidence_blocks_launch_and_is_recorded_without_a_child"),
        ("renderer/tests/test_sol_planning.py", "test_a_missing_or_foreign_engine_never_falls_back_to_a_ce_prompt"),
        ("renderer/tests/test_sol_planning.py", "test_ce_code_jobs_are_unchanged_and_carry_no_api_fields"),
        ("renderer/tests/test_scene_composer.py", "test_gx_never_falls_back_to_a_ce_prompt_and_ce_never_receives_gx_evidence"),
    ],
    "agent boundary: timeout, shutdown cancellation, busy refusal, malformed requests": [
        ("renderer/tests/test_agent.py", "test_the_preparation_deadline_produces_a_timeout_failure"),
        ("renderer/tests/test_agent.py", "test_shutdown_cancels_an_in_flight_preparation_and_a_second_start_is_refused"),
        ("renderer/tests/test_agent.py", "test_malformed_or_zero_hit_requests_fail_structurally_without_stdout_pollution"),
        ("renderer/tests/test_agent.py", "test_prepare_api_retrieval_completes_over_jsonl_without_any_child"),
    ],
    "network never touched by preparation failures": [
        ("renderer/tests/test_api_retrieval.py", "test_preparation_failures_never_touch_the_network_or_other_projects"),
    ],
}


def test_the_failures_this_matrix_does_not_repeat_are_still_proved_by_named_tests() -> None:
    missing = [
        f"{relative}::{name}"
        for rows in COVERED_ELSEWHERE.values()
        for relative, name in rows
        if f"def {name}(" not in (ROOT / relative).read_text(encoding="utf-8") and f"fn {name}(" not in (ROOT / relative).read_text(encoding="utf-8")
    ]
    assert not missing, missing
