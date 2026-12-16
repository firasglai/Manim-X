# Codex native planning-content spike — 2026-12-15

Follow-through on **2026-12-16**: the combined production contract has now passed bootstrap and explicit-session reuse probes and is enabled for Codex storyboard output in this checkout. See [Decision 0058](../../../docs/decisions/0058-native-storyboard-production-transport.md) and the implementation evidence below. The original A–F findings remain the historical spike record.

## A. Verdict: YES for storyboard; full Checkpoint 2 remains unproven

Codex CLI **0.177.4**, **gpt-6.1-sol / medium**, accepted an inline, nested `content` object through the existing `run_codex_json` launch path. Both a normal production-like prompt and a conflicting malformed-output prompt completed with exit **0** and schema-valid objects. No `allOf`, `$ref`, `anyOf`, `oneOf`, or conditional composition was used.

Scope: PRD §22.1–22.3, FR-060, FR-065–069, CH-05, NFR-05/09–11. This is an opt-in transport experiment, not a PRD cutover. The live `contentJson` schema, decoder, prompts, eight artifact types and educational/production approvals are unchanged. No scene code, render, project mutation, automatic approval, interview or Claude work ran.

Read first: `docs/agent-pipeline.md` (Checkpoint 2 / charters 5–6), Decision 0006, `planning-checkpoint-proposal.schema.json`, both storyboard/scene-spec content schemas, `sol.py`'s prompt/decoder/launcher, and the ledger's historical `invalid_json_schema` rejection of `allOf`. Storyboard is smaller: scene-spec also has an open-ended object `specification` and conditional phased requirements. This probe deliberately does not flatten that whole tree.

## B. Exact schema

The exact submitted bytes are in [storyboard.schema.json](storyboard.schema.json), SHA-256 `50780ea2d3bcbdff7cc8b3b483956f0c4bda37646350d52f5c78c1fc6de04323`.

All declared properties are required and all objects have `additionalProperties: false`. The storyboard subset keeps every authoritative required field, promotes `citationIds` to required, and omits optional `formulaId`; this example has no formula. `sceneId` at the artifact level is null; the actual scene ID is inside `content.scenes`. Singleton `artifacts` is intentional: this is not a complete production checkpoint.

## C. Exact probe and results

Run from the repository root using a Python environment with the renderer dependencies and an existing Codex login:

```powershell
python evals/spikes/codex-native-content/probe.py
python evals/spikes/codex-native-content/probe.py --adversarial
```

The system Python lacked `bm25s`; the successful runs used `C:\Users\Firas\Desktop\Projects\Manim-X\educational-video-studio\.venv\Scripts\python.exe`. The current checkout's renderer package is explicitly first on the script's import path.

Exact argument arrays, timestamps, hashes, CLI results and diagnostics: [normal](evidence/valid.json), [conflicting prompt](evidence/adversarial.json). Exact prompts: [normal](evidence/valid.prompt.json), [conflicting](evidence/adversarial.prompt.json). The CLI arguments for the normal run were:

```powershell
& 'C:\Users\Firas\AppData\Local\Programs\OpenAI\Codex\bin\codex.EXE' exec `
  --ignore-user-config --ignore-rules --skip-git-repo-check `
  --disable plugins --disable apps --config 'mcp_servers={}' `
  --config 'web_search="disabled"' --config 'model_reasoning_effort="medium"' `
  --model gpt-6.1-sol --json `
  --output-schema 'C:\Users\Firas\orca\workspaces\educational-video-studio\Engine-Fix\evals\spikes\codex-native-content\storyboard.schema.json' `
  --output-last-message 'C:\Users\Firas\orca\workspaces\educational-video-studio\Engine-Fix\.artifacts\codex-native-content\valid\last-message.json' `
  --sandbox read-only --ephemeral -
```

The adapter supplies the compact JSON prompt on stdin and uses its filtered environment and project-local working directory. The conflicting run changes only the prompt and output directory, with the same schema. It explicitly asks for string `content`, string `seconds`, and omitted `actNumbers`; Codex still emits the valid object below.

| Case | CLI result | Adapter wall time | CLI-reported input / cached / output tokens |
| --- | --- | --- | --- |
| Normal | PASS, exit 0; no provider schema error | 9.043 s | 12,352 / 0 / 145 |
| Conflicting prompt | PASS, exit 0; no provider schema error | 8.092 s | 12,476 / 0 / 197 |

Both runs emitted this proposal (formatting compacted only):

```json
{
  "schemaVersion": 1,
  "checkpoint": "production",
  "artifacts": [{
    "artifactType": "storyboard", "sceneId": null,
    "content": { "scenes": [{
      "sceneId": "scene_dot", "title": "Dot moves right", "actNumbers": [1],
      "shots": [
        { "shotId": "shot_1", "verb": "show", "description": "Show one bright dot on the left against the approved dark background.", "seconds": 4, "citationIds": ["SRC_NOTE"] },
        { "shotId": "shot_2", "verb": "transform", "description": "Move the dot horizontally to the right.", "seconds": 6, "citationIds": ["SRC_NOTE"] }
      ]
    }] }
  }],
  "limitations": [],
  "nextAction": "apply-scene-plan"
}
```

Verification: each result passes the submitted schema **and** the authoritative storyboard content contract; shots total 10 seconds. Directly retaining `item["content"]` preserves object identity and equals the current decoder's result after serializing the same content through `contentJson`. The unchanged live decoder intentionally rejects native input with the exact error:

```text
ARTIFACT_CONTENT_INVALID: Every artifact must contain JSON text in contentJson.
```

Local negative controls reject string content, missing scenes, string seconds and missing actNumbers (`'scenes' is a required property`, `'six' is not of type 'number'`, `'actNumbers' is a required property`). These are local validator errors, **not provider HTTP rejection messages**. The live conflicting prompt demonstrates schema-conforming generation, not an exhaustive guarantee of provider enforcement or semantic correctness. Citation resolution, duration sums, artifact coverage and approval checks remain application responsibilities.

The first launch inside the outer filesystem sandbox failed **before provider schema evaluation**. Exact evidence: [sandbox-blocked.json](evidence/sandbox-blocked.json). Final error line:

```text
Error: failed to initialize in-process app-server client: Accès refusé. (os error 5)
```

The approved outer-sandbox reruns passed while the Codex child retained `--sandbox read-only` and the existing secret-filtered environment. Neither run resumed a production session; resume, the mixed artifact envelope, bootstrap style and full scene-spec acceptance remain untested.

Offline final verification: exact schema/prompt hashes match both captured runs; every object is closed and all declared fields are required; no forbidden composition appears. Both authoritative contents and decode equivalence rechecked successfully. All **12/12** frozen charter cases pass with zero model calls; existing `renderer/tests/test_sol_planning.py` passes **54/54**. The first pytest launch was blocked at shared temporary-directory setup by the outer sandbox; its approved rerun passed. Probe syntax and `git diff --check` pass.

## D. Smallest recommended Checkpoint 2 change

Keep **one production call**. As the next increment, probe a production-only schema behind a host-owned, default-off flag: add a required typed `storyboard` field carrying this native artifact object; keep the existing `artifacts` array for style-charter/scene-spec using `contentJson`. This avoids a heterogeneous native-content union or a scene-spec redesign. Normalize the storyboard into the existing ordered artifact list before materialization. Preserve the existing bootstrap/reuse artifact-set checks. Do not feed today's homogeneous storyboard-only schema to the full checkpoint.

Only the production transport selector, the two encoding rules in `build_checkpoint_prompt`, and the corresponding decode branch need change. Sketch (not installed):

```python
# native_transport is selected by the host's frozen schema, never by model text.
if native_transport and item.get("artifactType") == "storyboard":
    content = item.get("content")
    if not isinstance(content, dict) or "contentJson" in item:
        raise SolFailure("ARTIFACT_CONTENT_INVALID", "Expected native storyboard content object.")
else:
    content = json.loads(item["contentJson"])  # retain current checks/errors
# Retain all authoritative content, chain, citation and approval validation.
```

First run the combined-schema probe with the real production prompt in both bootstrap and reuse modes. Until that evidence exists, the live default stays unchanged. An eventual native default requires updating PRD §22.3 and Decision 0006; this spike does not diverge from their current live contract.

If the combined schema fails, Plan B in order:

1. Keep `contentJson`; for Checkpoint 2 `ARTIFACT_CONTENT_INVALID`, feed back bounded parse/type diagnostics and allow **at most two** correction calls (three total attempts). Reuse frozen approved context, accumulate usage, honor cancellation, and commit only a fully validated checkpoint. Invalid canonical structure is separately `ARTIFACT_SCHEMA_INVALID` today; do not silently label every chain/schema failure as a parse error or retry infrastructure/auth failures.
2. Only if needed, split storyboard then scene-spec within the same production checkpoint and existing production approval; no extra interview or human gate.
3. Retry a smaller native schema or one-artifact-per-call later. Do not assume the current storyboard success proves scene-spec compatibility.

## E. Tokens / latency

Prefer same-call typed storyboard first: no additional round trip and no repeated educational/charter context. A split repeats some context and adds a serial call but may isolate complex scene-spec failures; it is not justified by these two successes. Bounded retry pays only on failures, with up to two extra calls. The measured inputs include Codex overhead and the tiny synthetic prompt; they are not a full production benchmark. No matched `contentJson` baseline, split-call benchmark, provider price estimate or token-saving claim was made.

## F. Explicit non-goals

Stage 0 question reduction is the **next ticket**: fewer questions only for genuinely missing intent/phases/areas/motion. Keep that interview behavior separate from a clean production output contract. No interview behavior or charter was changed. Claude adapter pricing/integration is later and untested here. No full product redesign, scene execution, model switch, forced cutover or ninth artifact.

Reference: OpenAI's [Codex non-interactive documentation](https://learn.chatgpt.com/docs/non-interactive-mode) describes `--output-schema`; its [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs) describes closed object schemas. The verdict above comes from the recorded local live probes, not documentation alone.

## 2026-12-16 implementation follow-through

Codex production now selects [planning-production-native-storyboard.schema.json](../../../schemas/planning-production-native-storyboard.schema.json) by default for full Checkpoint 2 and targeted storyboard regeneration. It keeps a required native `storyboard.content` object and legacy style/spec `artifacts` in one call. `formulaId` is required and nullable in the wire schema; null is removed before canonical artifact validation/hashing. The remaining public artifact format is unchanged. Educational/interview output, targeted style/spec output and Claude retain their prior route. The legacy decoder remains available via the agent-only `EVS_CODEX_NATIVE_STORYBOARD=0` rollback switch.

The choice is frozen for each job and bound to its invocation hash. Native execution records keep `production-native-storyboard-v1` on success, cancellation and failure; production artifacts record `phase5-v14-native-storyboard`. Explicit-session loss retries only through the existing fresh-context fallback, preserving the selected native schema and prompt. No new parse-retry loop or production split was introduced.

Run the opt-in combined transport probe using a dev Python with renderer dependencies and pytest:

```powershell
python evals/spikes/codex-native-content/production_probe.py
```

It uses the actual production prompt/charters with fixed synthetic regression contents, validates both raw wire proposals and canonical materialization, and stages evidence only. It never approves or commits real project artifacts and never runs scene code. Bootstrap starts a new session; reuse explicitly resumes that same session.

| Mode | Result | Resume mode | Wall time | Input / cached / output tokens |
| --- | --- | --- | --- | --- |
| Bootstrap | CLI exit 0; canonical style/storyboard/spec valid, all need review | new-session | 39.052 s | 23,158 / 0 / 1,630 |
| Reuse | CLI exit 0; canonical storyboard/spec valid, all need review | same-session | 17.831 s | 58,888 / 23,155 / 2,220 |

Exact CLI arguments, raw proposals, schema/prompt hashes and usage: [bootstrap](evidence/production-bootstrap.json), [reuse](evidence/production-reuse.json). Full exact stdin prompts and canonical checkpoints are retained under `.artifacts/codex-native-content/production-{bootstrap,reuse}/`. This is transport fixture acceptance, not a free-form planning-quality or measured savings benchmark. The initial outer-sandbox attempt was blocked before provider evaluation; approved reruns retained the read-only Codex child and existing isolation controls. No desktop installer was rebuilt.
