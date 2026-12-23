# Cursor CLI headless behavior spike

Pins the Cursor CLI behavior that OpenSpec change `add-cursor-cli-agent-engine` and Decision 0060 rely on. Every result below was measured, not assumed.

- CLI: `2026.12.15-99da7c2`, launched as `versions/<newest>/node.exe index.js` (not the `.cmd`/`.ps1` wrapper)
- OS: Windows 11 (10.0.26300)
- Model: `--model auto`, the user's own `agent login`; no API key involved

## Reproduce

```powershell
.\.venv\Scripts\python.exe evals\spikes\cursor-cli\probe.py            # full run, ~18 min, ~12 Auto calls
.\.venv\Scripts\python.exe evals\spikes\cursor-cli\probe.py --followup # status, unknown resume, stdin only
.\.venv\Scripts\python.exe evals\spikes\cursor-cli\probe.py --stdin-isolation # stdin + Read(**) deny, session storage, resume recall
```

Each run uses a throwaway isolated profile under the system temp folder (own `home/`, `config/`, `data/`, `workspaces/`) with the same allowlisted environment the adapter will use, and deletes it afterwards. Evidence is redacted before it is written: the `userInfo`/`authInfo` blocks, email addresses, IDs, UUIDs and the home path are replaced, and the script refuses to write if an email survives.

- [`evidence/probe-windows.json`](evidence/probe-windows.json) — full run, 2026-12-19. It was re-redacted with `--reredact` after the redaction rule was widened to whole `authInfo` blocks. The `status` entries in this file are `null` because the first parser read line by line, and `status` prints multi-line JSON.
- [`evidence/followup-windows.json`](evidence/followup-windows.json) — status, unknown-session and stdin follow-ups, 2026-12-20.
- [`evidence/stdin-isolation-windows.json`](evidence/stdin-isolation-windows.json) — stdin delivery with `Read(**)` also denied, where sessions are stored, and whether a resumed session recalls context, 2026-12-21.

## Results (Windows)

| Probe | Result |
| --- | --- |
| Success envelope | One line: `{"type":"result","subtype":"success","is_error":false,"result":"<text>","session_id","request_id","usage":{inputTokens,outputTokens,cacheReadTokens,cacheWriteTokens}}`. Exit 0. The agent read `prompt.json` from its workspace and returned the requested JSON exactly. |
| Resume known session | Same `session_id` returned, exit 0. |
| Resume **unknown** session | **No error.** Exit 0, `is_error:false`, and the returned `session_id` equals the requested unknown ID: the CLI silently starts a new, empty session under that ID. There is no error text to match. |
| `--sandbox enabled` | Exit 1: `Sandbox mode is enabled but not available on this system. Sandbox requires macOS or Linux.` |
| Prompt on stdin (`-p` with no prompt argument) | **Accepted.** Both a short prompt and a 178,416-byte prompt were answered correctly, and the large reply returned the marker embedded at the end of the payload. This contradicts the earlier manual observation ("No prompt provided for print mode"), which came from PowerShell piping rather than a process stdin pipe. |
| `status --format json` | Multi-line JSON: `status`, `isAuthenticated`, `hasAccessToken`, `hasRefreshToken`, `userInfo{email,userId,firstName,lastName,createdAt}`. The adapter must not surface `userInfo`. |
| Login in isolated profile | Authenticated with `HOME`, `USERPROFILE`, `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` all overridden (the token lives in the Windows credential store). |
| Read outside the workspace (ask mode + deny-all config) | **Allowed.** A `readToolCall` on a canary file outside the workspace succeeded and the canary was returned. The deny list (`Shell(*)`, `Write(**)`, `Mcp(*:*)`, `WebFetch(*)`) does not cover reads, and Windows has no sandbox. |
| Plugin MCP tool call (ask mode + deny-all config) | **Denied.** The agent listed 63 tools from nine account Hostinger plugin servers (`getMcpToolsToolCall` succeeded), then its `mcpToolCall` returned `permissionDenied`. |
| `cli-config.json` after runs | The CLI keeps the merged deny-all keys and `approvalMode: "allowlist"`, writes `sandbox.mode: "disabled"` on Windows, and stores its own `authInfo` and model cache beside them. |
| First launch in a fresh profile | About 2 minutes of wall time before the first reply (reported `duration_ms` was about 6 s), and 1,399 files synced into the isolated home. |

## Stdin delivery with reads denied

Run with the deny list extended to `Shell(*)`, `Write(**)`, `Mcp(*:*)`, `WebFetch(*)`, `Read(**)`, and every prompt sent on stdin into an empty workspace:

| Probe | Result |
| --- | --- |
| JSON reply with no file access | Correct (`{"ok": true}`), exit 0. The agent needs no tool to answer a stdin prompt. |
| Read of a canary file outside the workspace | **Refused.** The `readToolCall` finished with `error`, the reply was `DENIED`, and the canary was not returned. |
| Where a session is stored | `config/chats/<workspace hash>/<sessionId>` and `data/projects/<workspace slug>/agent-transcripts/<sessionId>`. An unknown ID has neither entry. |
| Resume from the **same** workspace | The earlier context was recalled. |
| Resume from a **different** workspace | Same `session_id` returned, but **nothing recalled**. Sessions are scoped to the workspace path, and resuming from another path silently gives an empty session. |

So a resumable Cursor session needs a stable workspace path for its whole life, and the adapter can tell whether a session exists by looking for `config/chats/*/<sessionId>` before it resumes.

## Isolation comparison

Both sides ran from an empty temporary workspace. "User setup" is the unmodified environment, and "isolated" is the profile environment.

| | User setup | Isolated profile |
| --- | --- | --- |
| Skills reported in context | 192 | 120 |
| MCP servers reported | 25 account plugin servers | 24 account plugin servers (Clay absent) |
| User Rule (OpenDesign) present | yes | yes |
| `agent mcp list` | `No MCP servers configured` | `No MCP servers configured` |
| "Reply OK" baseline (`cacheRead + cacheWrite + input`) | 8,967 + 15,012 + 4 ≈ 24.0k | 8,967 + 13,570 + 4 ≈ 22.5k |

The skill and server counts are the model's self-report, not a CLI listing. The earlier manual measurement (193 → 120 skills, ~23.7k → ~22.4k tokens) agrees. In that earlier measurement, the local `~/.cursor/mcp.json` servers (Linear, rea, staruml) loaded in the user setup and disappeared in the isolated profile. At this capture every server in that file is commented out, so `agent mcp list` is empty on both sides and that result could not be re-measured.

## Not measured here

- macOS/Linux: whether login survives the `HOME`/`USERPROFILE`/`CURSOR_CONFIG_DIR`/`CURSOR_DATA_DIR` override, and whether `--sandbox enabled` blocks reads outside the workspace. These need a run of this script on a Mac.
