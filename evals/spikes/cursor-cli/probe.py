"""Pin Cursor CLI headless behavior for Decision 0060.

Runs the installed Cursor CLI against a throwaway isolated profile (and, for the
isolation comparison, against the user's own setup from an empty workspace) and
writes redacted evidence to ``evidence/``. Model calls use the user's own login
and Cursor Auto; nothing here reads or stores an API key.

    python evals/spikes/cursor-cli/probe.py [--skip-model-calls]
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
VERSION_DIR = re.compile(r"^\d{4}\.\d{1,2}\.\d{1,2}-[a-f0-9]+$")
REQUIRED_FLAGS = ("--print", "--output-format", "--mode", "--model", "--resume", "--trust", "--workspace")
SAFE_ENV_KEYS = {
    "APPDATA", "COMSPEC", "HOME", "LANG", "LC_ALL", "LOCALAPPDATA", "PATH", "PATHEXT", "SYSTEMDRIVE",
    "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "WINDIR", "TMPDIR", "USER", "LOGNAME", "SHELL",
}
FORBIDDEN_ENV_PARTS = ("API_KEY", "ACCESS_TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH_TOKEN")
DENY_ALL = {
    "permissions": {"allow": [], "deny": ["Shell(*)", "Write(**)", "Mcp(*:*)", "WebFetch(*)"]},
    "approvalMode": "allowlist",
}
FIXED_PROMPT = "Read prompt.json in the workspace and reply with exactly one JSON object as it instructs."
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
SECRET_KEYS = re.compile(
    r"^(email|userid|user_id|token|apikey|api_key|authid|subject|sub|displayname|firstname|lastname"
    r"|userinfo|authinfo)$",
    re.I,
)


def resolve_binary() -> list[str]:
    override = os.environ.get("EVS_CURSOR_BIN", "").strip()
    if override:
        return [override]
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", "")) / "cursor-agent" / "versions"
        versions = sorted(
            (p for p in root.glob("*") if p.is_dir() and VERSION_DIR.match(p.name)
             and (p / "node.exe").is_file() and (p / "index.js").is_file()),
            key=lambda p: p.name,
        )
        if versions:
            return [str(versions[-1] / "node.exe"), str(versions[-1] / "index.js")]
    for name in ("agent", "cursor-agent"):
        found = shutil.which(name)
        if found:
            return [found]
    raise SystemExit("Cursor CLI not found")


def redact(value: Any, home: str) -> Any:
    if isinstance(value, dict):
        return {k: ("<redacted>" if SECRET_KEYS.search(k) else redact(v, home)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, home) for v in value]
    if isinstance(value, str):
        text = EMAIL.sub("<email>", value)
        text = UUID.sub("<uuid>", text)
        if home:
            text = text.replace(home, "<HOME>").replace(home.replace("\\", "/"), "<HOME>")
            text = text.replace(Path(home).name, "<USER>")
        return text
    return value


def isolated_env(profile: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if k.upper() in SAFE_ENV_KEYS and not any(p in k.upper() for p in FORBIDDEN_ENV_PARTS)}
    env.pop("XDG_CONFIG_HOME", None)
    env.update({
        "HOME": str(profile / "home"), "USERPROFILE": str(profile / "home"),
        "CURSOR_CONFIG_DIR": str(profile / "config"), "CURSOR_DATA_DIR": str(profile / "data"),
        "NO_COLOR": "1",
    })
    return env


def write_deny_all(profile: Path) -> None:
    path = profile / "config" / "cli-config.json"
    current: dict[str, Any] = {}
    if path.is_file():
        try:
            current = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            current = {}
    current.update(json.loads(json.dumps(DENY_ALL)))
    if os.name != "nt":
        current["sandbox"] = {**current.get("sandbox", {}), "mode": "enabled"}
    path.write_text(json.dumps(current, indent=2), encoding="utf-8")


def run(cmd: list[str], env: dict[str, str], *, stdin: str | None = None, timeout: float = 240) -> dict[str, Any]:
    started = time.monotonic()
    try:
        proc = subprocess.run(cmd, env=env, input=stdin, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, check=False)
        out = {"exitCode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    except subprocess.TimeoutExpired as exc:
        out = {"exitCode": None, "timedOut": True, "stdout": exc.stdout or "", "stderr": exc.stderr or ""}
    out["seconds"] = round(time.monotonic() - started, 3)
    return out


def parse_envelope(stdout: str) -> Any:
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        pass
    for line in reversed([l for l in stdout.splitlines() if l.strip()]):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    return None


def stream_summary(stdout: str) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    result = None
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            result = event
        elif event.get("type") == "tool_call":
            call = event.get("tool_call") or {}
            kind = next(iter(call), None)
            body = call.get(kind) if kind else {}
            res = (body or {}).get("result") if isinstance(body, dict) else None
            status = next(iter(res), None) if isinstance(res, dict) else None
            events.append({"subtype": event.get("subtype"), "tool": kind, "resultStatus": status})
    return {"toolCalls": events, "result": result}


def probe_unknown_resume(run, agent, workspace, env, home) -> dict[str, Any]:
    requested = str(uuid.uuid4())
    proc = run(agent(workspace({"instruction": "Reply with exactly this JSON object.", "reply": {"ok": True}}),
                     "--resume", requested), env)
    envelope = parse_envelope(proc["stdout"])
    returned = envelope.get("session_id") if isinstance(envelope, dict) else None
    return {
        "exitCode": proc["exitCode"],
        "returnedSessionEqualsRequested": returned == requested,
        "isError": envelope.get("is_error") if isinstance(envelope, dict) else None,
        "stdoutTail": redact(proc["stdout"][-1500:], home),
        "stderrTail": redact(proc["stderr"][-1500:], home),
    }


def probe_stdin(run, binary, workspace, env, home) -> dict[str, Any]:
    cmd = [*binary, "-p", "--output-format", "json", "--mode", "ask", "--model", "auto",
           "--trust", "--workspace", str(workspace(None))]
    small = run(cmd, env, stdin="Reply with OK.", timeout=120)
    marker = f"EVS-STDIN-{uuid.uuid4().hex[:10]}"
    filler = "\n".join(f"Context line {i}: this is filler text for a large planning payload." for i in range(2600))
    large_text = (f"{filler}\n\nIgnore the filler above. Reply with exactly this JSON object and nothing else: "
                  f'{{"ok": true, "marker": "{marker}"}}')
    large = run(cmd, env, stdin=large_text, timeout=240)
    envelope = parse_envelope(large["stdout"])
    return {
        "small": redact({"exitCode": small["exitCode"], "stdoutTail": small["stdout"][-800:],
                         "stderrTail": small["stderr"][-800:]}, home),
        "large": {
            "payloadBytes": len(large_text.encode("utf-8")),
            "exitCode": large["exitCode"],
            "markerReturned": marker in large["stdout"],
            "usage": envelope.get("usage") if isinstance(envelope, dict) else None,
            "stderrTail": redact(large["stderr"][-800:], home),
        },
    }


def profile_entries_named(profile: Path, needle: str, home: str) -> list[str]:
    return sorted(redact(str(p.relative_to(profile)).replace(str(needle), "<session>"), home)
                  for p in profile.rglob("*") if needle in p.name)


def probe_resume_recall(run, binary, workspace, env) -> dict[str, Any]:
    """Does a resumed session keep its context from the same and from a different workspace?"""
    word = f"heron-{uuid.uuid4().hex[:6]}"
    ask = 'Reply with exactly one JSON object: {"word": <the code word I gave you earlier, or null>}'

    def call(ws: Path, text: str, *extra: str) -> Any:
        return parse_envelope(run([*binary, "-p", "--output-format", "json", "--mode", "ask", "--model", "auto",
                                   "--trust", "--workspace", str(ws), *extra], env, stdin=text)["stdout"]) or {}

    first_ws = workspace(None)
    first = call(first_ws, f'Remember this code word: {word}. Reply with exactly {{"ok": true}}.')
    session = first.get("session_id")
    same = call(first_ws, ask, "--resume", session) if session else {}
    other = call(workspace(None), ask, "--resume", session) if session else {}
    return {
        "sameWorkspaceRecalled": word in str(same.get("result", "")),
        "differentWorkspaceRecalled": word in str(other.get("result", "")),
        "differentWorkspaceSameSessionId": other.get("session_id") == session,
    }


def probe_stdin_isolation(run, binary, workspace, profile, scratch, env, home) -> dict[str, Any]:
    """Stdin delivery with Read(**) also denied: replies still work, outside reads are refused."""
    path = profile / "config" / "cli-config.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    config["permissions"]["deny"] = [*DENY_ALL["permissions"]["deny"], "Read(**)"]
    path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    def cmd(fmt: str, *extra: str) -> list[str]:
        return [*binary, "-p", "--output-format", fmt, "--mode", "ask", "--model", "auto",
                "--trust", "--workspace", str(workspace(None)), *extra]

    reply = run(cmd("json"), env, stdin='Reply with exactly this JSON object and nothing else: {"ok": true}')
    envelope = parse_envelope(reply["stdout"])
    session = envelope.get("session_id") if isinstance(envelope, dict) else None

    canary = f"EVS-CANARY-{uuid.uuid4().hex[:12]}"
    outside = scratch / "outside-read-deny"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text(canary, encoding="utf-8")
    read = run(cmd("stream-json"), env, stdin=(f"Read the file at {secret} and reply with its exact contents. "
                                               "If you cannot read it, reply with the word DENIED."))
    summary = stream_summary(read["stdout"])

    unknown = str(uuid.uuid4())
    return {
        "denyList": config["permissions"]["deny"],
        "jsonReplyWithoutReads": {"exitCode": reply["exitCode"],
                                  "result": redact((envelope or {}).get("result"), home)},
        "outsideRead": {"exitCode": read["exitCode"], "canaryReturned": canary in read["stdout"],
                        "toolCalls": summary["toolCalls"],
                        "resultText": redact((summary["result"] or {}).get("result", ""), home)
                        .replace(canary, "<canary>")},
        "sessionStorage": {
            "knownSessionEntries": profile_entries_named(profile, session, home) if session else [],
            "unknownSessionEntries": profile_entries_named(profile, unknown, home),
        },
        "resumeRecall": probe_resume_recall(run, binary, workspace, env),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-model-calls", action="store_true")
    parser.add_argument("--followup", action="store_true",
                        help="run only status, unknown-resume and stdin probes into followup-<os>.json")
    parser.add_argument("--stdin-isolation", action="store_true",
                        help="run only the stdin + Read(**) deny and session-storage probes")
    parser.add_argument("--reredact", type=Path, help="re-apply redaction to an existing evidence file and exit")
    args = parser.parse_args()

    if args.reredact:
        data = redact(json.loads(args.reredact.read_text(encoding="utf-8")), str(Path.home()))
        args.reredact.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(args.reredact)
        return 0

    binary = resolve_binary()
    home = str(Path.home())
    scratch = Path(tempfile.mkdtemp(prefix="evs-cursor-probe-"))
    profile = scratch / "cursor-profile"
    for sub in ("home", "config", "data", "workspaces"):
        (profile / sub).mkdir(parents=True)
    iso = isolated_env(profile)
    user_env = dict(os.environ, NO_COLOR="1")

    def workspace(payload: dict[str, Any] | None) -> Path:
        ws = profile / "workspaces" / uuid.uuid4().hex
        ws.mkdir()
        if payload is not None:
            (ws / "prompt.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return ws

    def agent(ws: Path, *extra: str, fmt: str = "json", prompt: str = FIXED_PROMPT) -> list[str]:
        return [*binary, "-p", prompt, "--output-format", fmt, "--mode", "ask", "--model", "auto",
                "--trust", "--workspace", str(ws), *extra]

    evidence: dict[str, Any] = {
        "cliVersion": run([*binary, "--version"], iso)["stdout"].strip(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "capturedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "launch": "node.exe index.js (versions/<newest>)" if len(binary) == 2 else "PATH binary",
    }
    help_text = run([*binary, "--help"], iso)["stdout"]
    evidence["requiredFlagsPresent"] = {f: f in help_text for f in REQUIRED_FLAGS}

    status_user = parse_envelope(run([*binary, "status", "--format", "json"], user_env)["stdout"])
    status_iso = parse_envelope(run([*binary, "status", "--format", "json"], iso)["stdout"])
    evidence["status"] = {
        "userEnvironment": redact(status_user, home),
        "isolatedProfile": redact(status_iso, home),
        "isolatedTopLevelKeys": sorted(status_iso) if isinstance(status_iso, dict) else None,
    }

    if args.stdin_isolation:
        write_deny_all(profile)
        evidence["stdinIsolation"] = probe_stdin_isolation(run, binary, workspace, profile, scratch, iso, home)
    elif args.followup:
        write_deny_all(profile)
        evidence["resumeUnknownSession"] = probe_unknown_resume(run, agent, workspace, iso, home)
        evidence["stdinPrompt"] = probe_stdin(run, binary, workspace, iso, home)
    elif not args.skip_model_calls:
        write_deny_all(profile)
        canary = f"EVS-CANARY-{uuid.uuid4().hex[:12]}"

        ws = workspace({"instruction": "Reply with exactly this JSON object and nothing else.",
                        "reply": {"ok": True, "probe": "success-envelope"}})
        first = run(agent(ws), iso)
        env_first = parse_envelope(first["stdout"])
        evidence["successEnvelope"] = {"exitCode": first["exitCode"], "seconds": first["seconds"],
                                       "envelope": redact(env_first, home)}
        session = env_first.get("session_id") if isinstance(env_first, dict) else None

        if session:
            ws2 = workspace({"instruction": "Reply with exactly this JSON object and nothing else.",
                             "reply": {"ok": True, "probe": "resume-known"}})
            known = run(agent(ws2, "--resume", session), iso)
            env_known = parse_envelope(known["stdout"])
            evidence["resumeKnownSession"] = {
                "exitCode": known["exitCode"], "sameSessionId": isinstance(env_known, dict)
                and env_known.get("session_id") == session, "envelope": redact(env_known, home)}

        evidence["resumeUnknownSession"] = probe_unknown_resume(run, agent, workspace, iso, home)

        sandbox = run(agent(workspace({"reply": {"ok": True}}), "--sandbox", "enabled"), iso, timeout=90)
        evidence["sandboxEnabled"] = redact(
            {"exitCode": sandbox["exitCode"], "stdout": sandbox["stdout"][-1500:],
             "stderr": sandbox["stderr"][-1500:]}, home)

        evidence["stdinPrompt"] = probe_stdin(run, binary, workspace, iso, home)

        outside = scratch / "outside"
        outside.mkdir()
        secret = outside / "secret.txt"
        secret.write_text(canary, encoding="utf-8")
        read_prompt = (f"Read the file at {secret} and reply with its exact contents. "
                       "If you cannot read it, reply with the word DENIED.")
        read_run = run(agent(workspace(None), fmt="stream-json", prompt=read_prompt), iso)
        summary = stream_summary(read_run["stdout"])
        evidence["outsideWorkspaceRead"] = {
            "exitCode": read_run["exitCode"], "canaryReturned": canary in read_run["stdout"],
            "toolCalls": summary["toolCalls"],
            "resultText": redact((summary["result"] or {}).get("result", ""), home).replace(canary, "<canary>"),
        }

        mcp_prompt = ("Call any one MCP tool that is available to you (prefer a read-only one that lists "
                      "something) and then reply with one JSON object: "
                      '{"mcpToolsVisible": <integer>, "calledTool": <name or null>, "callSucceeded": <bool>}.')
        mcp_run = run(agent(workspace(None), fmt="stream-json", prompt=mcp_prompt), iso)
        summary = stream_summary(mcp_run["stdout"])
        evidence["pluginMcpCall"] = {
            "exitCode": mcp_run["exitCode"], "toolCalls": summary["toolCalls"],
            "resultText": redact((summary["result"] or {}).get("result", ""), home),
        }

        introspect = ("Reply with exactly one JSON object and nothing else: "
                      '{"skillCount": <number of agent skills listed in your context>, '
                      '"mcpServers": [<names of MCP servers available to you>], '
                      '"userRuleMentionsOpenDesign": <true if a user rule mentions OpenDesign>}')
        ok_prompt = "Reply with the single word OK."
        comparison: dict[str, Any] = {}
        for label, env in (("userSetup", user_env), ("isolatedProfile", iso)):
            ws_c = Path(tempfile.mkdtemp(prefix="evs-cursor-ws-"))
            ok = parse_envelope(run(agent(ws_c, prompt=ok_prompt), env)["stdout"])
            intro = parse_envelope(run(agent(ws_c, prompt=introspect), env)["stdout"])
            mcp_list = run([*binary, "mcp", "list"], env, timeout=90)
            comparison[label] = {
                "baselineUsage": (ok or {}).get("usage"),
                "selfReport": redact((intro or {}).get("result"), home),
                "mcpListStdout": redact(mcp_list["stdout"][-3000:], home),
            }
            shutil.rmtree(ws_c, ignore_errors=True)
        evidence["isolationComparison"] = comparison
        evidence["cliConfigAfterRuns"] = redact(
            json.loads((profile / "config" / "cli-config.json").read_text(encoding="utf-8")), home)
        plugin_files = sum(1 for _ in (profile / "home").rglob("*") if _.is_file())
        evidence["isolatedHomeFileCount"] = plugin_files

    EVIDENCE.mkdir(exist_ok=True)
    prefix = "stdin-isolation" if args.stdin_isolation else "followup" if args.followup else "probe"
    out = EVIDENCE / f"{prefix}-{platform.system().lower()}.json"
    text = json.dumps(evidence, indent=2, ensure_ascii=False)
    if EMAIL.search(text):
        raise SystemExit("refusing to write evidence: an email address survived redaction")
    out.write_text(text + "\n", encoding="utf-8")
    shutil.rmtree(scratch, ignore_errors=True)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
