# 0041: The pre-render gate never imports ManimCE in the agent's process

Date: 2026-10-21

Status: Implemented; automated suites pass, including the real render smoke test that now runs by default.

Affected requirements: **RE-12** and **FR-127** (the pre-render static validation gate — unchanged in what it checks, changed in where it gets two facts from), RE-01 (one isolated Manim subprocess per render), RE-09 (structured render errors — a timed-out checker still degrades rather than failing a render), NFR-01 (the studio stays responsive). **Amends Decision [0034](0034-pre-render-static-validation-gate.md)**, which introduced the gate and its keyword surface. Related: Decision 0031 (the ManimCE 0.22.0 / Python 3.13 floor the surface is generated against).

## Context

A render driven through the persistent agent produced `queued`, then `started`, then `progress` forever. It was found while verifying ladder step C1 and recorded there as a pre-existing defect: it reproduces on commit `6b4d8e6`, before C1, and the same scene rendered in 4.5 seconds through `render_cli`, which does not go through the agent.

Measured, on the render-worker thread inside the agent:

| step | before | after |
|---|---|---|
| the gate's type-checker stage | **45.0 s** — its entire budget, on every render | 1.4 s |
| the gate's Mobject check | **98.3 s** | 0.0 s |
| a fresh agent's first render, warm caches | never completed (observed past 20 minutes) | **8.0 s** |
| a fresh agent's first render, cold keyword surface | never completed | **24.6 s** |
| a second render in the same agent | 50.3 s | 5.9 s |

Two independent causes, both in `static_gate.py`.

**The type-checker stage captured mypy through pipes.** `subprocess.run(capture_output=True)` drains the child's pipes on reader threads and waits for end-of-file. `sys.executable` inside a virtual environment is a launcher that re-executes the real interpreter, so the process the gate can see and kill is not the process holding the pipe. On the worker thread that cost the stage its whole 45-second budget on every render. Worse, a run that *crossed* the budget never returned at all: CPython collects a timed-out Windows child with a second, unbounded `communicate()` after `process.kill()`, and that kill reaches only the launcher. That is the path that produced an endless `progress` stream.

**`_mobject_variables` imported ManimCE to ask which classes are Mobjects.** Inside the agent that import cost about 98 seconds per render, against under 2 seconds in an ordinary process. The same import also sat behind `installed_manim_version()`, so every keyword-surface *cache hit* paid for it before the cache was even consulted, and behind `type_checker_version()`. ManimCE's own import pulls scipy in behind it, and its logger writes through a console attached to stdout, which in the agent is the JSONL protocol stream — `keyword_surface.generate` already had to redirect stdout for exactly that reason.

The gate is advisory about this stage by design — "a missing checker never refuses a render" — so none of this ever produced a wrong answer. It produced a render that looked hung.

## Decision

- **The gate imports no ManimCE, and asserts it.** `KeywordSurface` records which surveyed names are `Mobject` subclasses, in `mobject_classes`, and `_mobject_variables` reads that instead of importing ManimCE to ask. The generator already walks `dir(manim)` and already tests `issubclass(candidate, (Mobject, Animation))`, so the membership is free where it is computed. `SURFACE_VERSION` goes 3 → 4, so an older cached surface is regenerated rather than misread. A surface with no recorded membership keeps the old permissive behaviour, which is what the first run after an upgrade sees.

- **A cold surface is generated in a child interpreter.** `keyword_surface` already had an operator entry point that generates and writes the cache, so a cold load runs `python -m renderer_agent.keyword_surface` with output discarded, then reads the file it left behind. `EVS_SURFACE_CHILD=1` marks the child so it generates in-process instead of recursing. If the child cannot produce a surface, the caller generates in-process exactly as before: slower, never broken. Generation is the one step that genuinely needs the import, and it now happens where the import cannot stall a render or reach the protocol stream.

- **Version strings come from distribution metadata.** `installed_manim_version()` and `type_checker_version()` read `importlib.metadata`, which imports nothing and answers in about a quarter of a second. Both keep their import as a fallback for an installation with no metadata, such as a source tree on `PYTHONPATH`.

- **The type-checker stage writes to files, not pipes, and kills the process tree.** No reader threads, no end-of-file to wait for, and no second unbounded `communicate()`. On timeout it runs the same `taskkill /T /F` tree kill the render engine uses, so the interpreter doing the work dies with its launcher. The degradation contract is unchanged: a checker that is absent, internally broken or over budget is skipped, `engine.typeCheckerVersion` is omitted, and the render proceeds.

- **The warmup's budget is a parameter, not module state.** `warm()` used to raise the module-global `_TYPE_CHECKER_TIMEOUT_SECONDS` from 45 to 180 seconds for the duration of its own probe, on a background thread, which silently gave any render running at that moment the warmup's budget. The budget is now an argument.

- **The real render smoke test runs by default.** `test_persistent_agent_e2e.py` is the only test that drives a render through the agent, and it was opt-in behind `EVS_RUN_MANIM_E2E=1`. That is precisely where this defect hid: no suite that ran by default could see it. It now runs wherever the renderer extra and FFmpeg are actually present, with `EVS_SKIP_MANIM_E2E=1` as the opt-out.

Rejected alternatives:

- *Raise the type-checker budget.* It was being consumed by the capture mechanism, not by mypy, which finishes in about 1.4 seconds warm. A larger budget would have made the stall longer.
- *Drop the Mobject refinement and treat every known surface class as a Mobject.* Cheap, but it changes what `CODE_PLAY_ARGUMENT_NOT_ANIMATION` and `SCENE_MOBJECT_NEVER_ADDED` fire on. The surface can carry the fact exactly, so there is no reason to approximate it.
- *Pre-import ManimCE on the agent's main thread at startup.* It would hide the symptom for the first render and still leave the agent holding an imported ManimCE, whose logger writes to the protocol stream. The agent should not import it at all.
- *Disable the gate on the render path.* It is the check that stops a blocking defect from costing a render (FR-127). Making it fast is the fix; removing it is not.

## Consequences

- A fresh agent's first render is now about 8 seconds with a warm surface cache and about 25 seconds with a cold one, where it previously did not complete. The cold case pays once per pinned ManimCE and Python version, in a child process.
- `SURFACE_VERSION` 4 means every machine regenerates its surface once after this change. That is a ~20-second child process, triggered by the warmup rather than by a user's render.
- The agent's own process no longer has ManimCE in `sys.modules` at any point, so no Manim logger can reach the JSONL stream from it. `keyword_surface.generate`'s stdout redirect stays as a guard for the child.
- The mechanism behind the in-process import being ~50× slower *inside the agent* than in an ordinary process is not explained by this record. What is established is that it is specific to work done on a non-main thread while the agent serves requests, that it is not CPU starvation (a CPU-bound worker thread runs at full speed under the same conditions), and that removing the import removes the symptom. If another in-process import is ever needed on that path, this is the trap to measure first.
- Two further findings from the same investigation are recorded in the ledger and left alone here: a project root long enough to push Manim's `partial_movie_files` path past MAX_PATH fails with an unbounded `WinError 206`, and `agent_manager.rs` sends the agent's stderr to `Stdio::null()`, so nothing the agent writes there is ever seen.
