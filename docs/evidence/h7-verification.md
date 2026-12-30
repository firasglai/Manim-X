# H7 Fit to slot verification (2026-12-30)

Requirements: FR-070..081/108..118 (FR-111), RE-06/11/12, EX-04/07/08,
NFR-08/09/10 and Decision 0066. Transform: `evs-fit-1`.

Automated evidence recorded while implementing:

- Python 3.13.15 worktree environment, dependencies installed with
  `python -m pip install -e "./renderer[dev,render]"`; pinned Playwright is an
  additional native HTML verification dependency.
- `renderer/tests/test_scene_fitting.py`: 10 passed after the contract and
  deterministic transform increment. Legacy producer/manifests, invalid/stale
  inputs, 6-second scenes fitted to 4/6/8 seconds, action starts/durations,
  beat/pre/hold/lifecycle timing, tiny targets and one-frame tolerance.
- Initial `cargo check --tests`: passed. Initial TypeScript check found two
  nullable media-path type errors; corrected, subsequent verification pending.

Native Windows short/long HTML and Manim, final FPS, cancellation and unchanged
content evidence is pending. Mocked tests are not native evidence. Post-H6 lesson
ownership regression is pending downstream because H6 is not merged.

Full required check results and remaining acceptance limits will be added here.
