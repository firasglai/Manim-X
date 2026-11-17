# 0043: The renderer agent's stderr is drained, not discarded

Date: 2026-10-22

Status: Implemented; automated suites pass.

Affected requirements: RE-09 (structured errors — unchanged in its vocabulary; a failure the protocol could not carry now quotes what the agent said instead of carrying nothing), NFR-06 (observability of a local failure), NFR-05 (the boundary is unchanged: stderr is host-owned, and no path or handle reaches React). Settles something the PRD does not: where the renderer agent's stderr goes. Related: Decision [0041](0041-the-gate-never-imports-manim-in-the-agent.md), whose investigation is where the loss was noticed.

## Context

`agent_manager.rs` started the Python agent with `.stderr(Stdio::null())`. Everything the agent wrote there was discarded by the operating system: a traceback from a worker thread that no request was waiting on, an interpreter dying on `MemoryError`, a Manim logger line that escaped a redirect. The protocol carries failures the agent can attribute to a request; stderr is where everything else goes, and there was nothing on the other end of it.

What the user saw instead was "Renderer agent timed out waiting for renderScene." with no cause, and what an investigation had to work with was nothing at all. The hang fixed in Decision 0041 was diagnosed by attaching a debugger-grade probe to the agent, precisely because the ordinary path offered no evidence.

The reason it was null is real, though: stdout is the JSONL protocol stream, and a *piped* stream with no reader fills its buffer — 64 KiB on Windows — and blocks the writer. An undrained stderr pipe does not lose output; it stops the agent. Discarding was the safe thing to do without a reader.

## Decision

- **Stderr is piped and drained on its own thread.** The drain reads to end of file, which is what keeps the pipe from filling, so piping is only safe with it. The handle is taken unconditionally: a missing stderr handle fails the start rather than leaving an undrained pipe, because carrying on would reintroduce exactly the wedge this avoids.

- **Two sinks, both best-effort.** The last 200 lines are kept in memory, each bounded to 2 000 bytes, oldest dropped first. Everything is appended to `<app data>/runtime/logs/renderer-agent.log`, truncated once per agent run, beside the provisioning logs the existing `reveal_runtime_log` action already opens — so there is one folder to look in, and one file per run rather than one that grows for ever. A log that cannot be opened or written does not stop the agent.

- **The tail is quoted into a failure the protocol could not carry.** Two places ask: a request that timed out, and a request made when the agent is not running. Both now read "… Its last output was:" followed by the final 24 lines, bounded to 4 000 bytes. A silent agent adds nothing, and whitespace is not an explanation.

- **The tail survives the agent's death.** It is cleared when a new agent starts, not when the handles are cleared — `is_running` clears handles the moment the child is gone, which is exactly when the dead agent's last words are the only evidence there is.

Rejected alternatives:

- *Inherit the parent's stderr.* In a windowed build there is nowhere for it to go, and in a terminal build it would interleave with the host's own output. Neither is inspectable after the fact.
- *A log file only.* It would make a post-mortem possible but leave the user's error message as uninformative as before.
- *An in-memory tail only.* It would answer the current failure and lose everything after a restart, which is when a user reports what happened.
- *Forward every line as an event to the frontend.* It turns unstructured diagnostic text into a protocol, and the volume is unbounded.

## Consequences

- A request that times out, or one made against an agent that has died, now explains itself with the agent's own last output. That is where a traceback from a worker thread lands.
- Quoted stderr can contain absolute paths from a Python traceback. Render failures already carry paths in their RE-09 details and in their `stdoutPath` and `stderrPath`, so this is consistent with what the interface already shows; it is not a new class of disclosure. No path is passed *to* React as a handle, and nothing in the quoted text is interpreted — the architecture boundary is unchanged.
- One more thread per agent, and one file handle. The drain blocks only on its own read.
- The agent's stderr is no longer free. Anything written there is now kept, so a component that writes to stderr in a loop would fill the log for that run. The ring buffer bounds what a *failure* can quote; the file is bounded by being truncated per run.
- `keyword_surface.generate` redirects Manim's stdout to stderr so its logger cannot corrupt the protocol. After Decision 0041 that generation runs in a child process whose output is discarded, so nothing reaches this log on the normal path; the in-process fallback would now write its Manim logging here, which is an improvement on writing it nowhere.
