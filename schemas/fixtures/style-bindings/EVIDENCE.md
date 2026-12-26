# H1 schema/binding worker evidence

Completed 2026-12-26 in the shared master-2 checkout. Scope: OpenSpec tasks
1.1, 1.2, 2.1 plus coordinator-authorized internal verification protocol and
composer proposal-schema discriminator additions. Requirements FR-083/086/087/088,
RE-11, NFR-08/09/10; Decision 0063. The coordinator owns the ledger and task checkboxes.

## Changes

- `schemas/style-charter.schema.json`: native tokenVersion=1/tokens branch and
  paired-field validation, retaining historical branches and envelope versions.
- `schemas/style-tokens.schema.json`: complete typography/semantic color/margin/
  normalized layout/asset data, bounded names/values/paths and Windows device-name rejection.
- `schemas/style-binding-manifest.schema.json`: closed frozen identity contract.
- `schemas/style-binding-request.schema.json`, `schemas/style-binding-result.schema.json`,
  `schemas/agent-message.schema.json`: bounded internal verifyStyleBinding request/result.
- `schemas/scene-code-proposal.schema.json`: phase7-v22-neutral-style and
  phase7-v23-gx-neutral-style; grounded GX v23 belongs to every existing GX-only
  discriminator, with historical identities retained.
- `renderer/renderer_agent/planning/style_bindings.py`: safe deterministic generators,
  in-memory legacy mapping, explicit unresolved roles, data-only module/CSS, verified
  realpath/content-hashed assets, frozen lineage, preflight staging and a read-only
  verifier. Baseline exported APIs remain compatible. Named style-only immutable-read
  verifier: `style-source-numbers-1`, using a private snapshot-checked provenance
  wrapper; plain caller dictionaries cannot claim verification authority.
- `renderer/renderer_agent/agent.py`: existing completed/failed JSONL conventions,
  bounded STYLE_BINDING_INVALID errors, no model/render-child work in verification.
- `renderer/tests/test_style_bindings.py`: schema/generator/integrity/protocol/
  Unicode/numeric/immutable-read/mutation and real subprocess regression coverage.
- `schemas/fixtures/style-bindings/`: legacy/native artifacts, invalid artifacts and
  expected schema/semantic outcomes, exact generated Manim/CSS bytes, manifests and
  identities, protocol requests/results, Python canonical and source-number artifacts,
  integrity-only test assets, rebuild.py, CONTRACT.md and this evidence.

## Actual verification

Final command:

```powershell
.venv/Scripts/python.exe -m pytest renderer/tests/test_style_bindings.py renderer/tests/test_agent.py -o addopts= -q
```

**139 passed in 34.42s**, exit 0, no warnings. Run elevated because sandboxed pytest
cannot access its Windows temporary directory. This includes Python consumption of
the independently Rust-generated `apps/desktop/src-tauri/fixtures/style-source-numbers.rust.json`
through immutable reads and binding generation for Manim and HTML, literal/escaped
Unicode and canonical numeric tokens. Cases include 1e-7, 1e-5, 1e16, 0.1, 0.15,
0.65, 1.0, negative zero, tampered content/refs, wrapper mutation, duplicate keys and
nonfinite/overflow rejection. Approved bytes and declared references stay unchanged.

`git diff --check -- schemas renderer/renderer_agent/agent.py renderer/renderer_agent/planning/style_bindings.py renderer/tests/test_style_bindings.py`
passed, exit 0. Fixture generation succeeded using
`.venv/Scripts/python.exe schemas/fixtures/style-bindings/rebuild.py`.

Earlier sandbox-only pytest failures concerned denied temporary-directory access,
not product assertions; elevated reruns passed. A sandbox probe with
`--basetemp=.pytest-h1-binding` also encountered denied access and can leave that
scratch directory for coordinator cleanup. No accepted media or approved project
files were used as test staging destinations.

## Concrete storage/protocol contract and limits

CONTRACT.md is authoritative beside the shared fixtures. Bindings are regenerated
from verified frozen charter/assets each time and staged only at job-owned
evs_style.py or evs_style.css, style-binding.json and assets/... paths. There is no
long-lived canonical binding-reference field or accepted persisted-binding input
whose corrupt bytes are ignored. Staging validates manifest, exact binding/asset
bytes and destination containment before writing. Invalid input leaves scratch and
retained media untouched; successful rebuilding replaces scratch data only.

Closed request: projectPath, sceneId, styleRef, engineKind. Closed result: manifest,
bindingUtf8, identity. Bounds: 8 MiB/document, 10,000 scenes, 64 assets, 32 MiB/asset,
64 MiB aggregate, 1 MiB UTF-8 binding. Manifest identity has no float-valued fields.
Actual Papermorph d4b436b8 book.css aliases are sourced and mapped in CONTRACT.md;
guessed bg/fg/accent aliases were removed.

No scoped implementation gaps remain. Coordinator-owned combined checks, Rust
acceptance/evidence, job-evidence integration, ledger, OpenSpec completion and archive
remain outside this worker's edits. These tests make no HTML runtime/device or rendered
typography/preset-fidelity acceptance claim; fixture font/background bytes are not
renderable assets. H0 Windows approval was verified in the current README, not inferred
from stale planning memory.
