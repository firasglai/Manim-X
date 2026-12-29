# scene-rendering Specification

## Purpose
Let users preview and export saved scenes through the verified local render engine while
preserving process isolation, readable diagnostics and earlier successful media on failure.

## Requirements

### Requirement: Preview and final renders honor the verified engine and output settings

The application SHALL dispatch on the scene's immutable Manim/HTML kind and render using that kind's host-verified runtime and version. The host-selected Manim runtime continues to govern only Manim scenes.
ManimGX and HTML preview SHALL produce 854 × 480 video at 15 FPS; final rendering SHALL honor the
project's validated resolution and exact 24, 30 or 60 FPS selection. Engine selection SHALL
NOT change implicitly because a job fails. A verified CE fallback SHALL retain its existing
render/export behavior for compatible CE source; source conversion SHALL NOT be automatic.

#### Scenario: A ManimGX scene is previewed and exported

- **WHEN** a compatible saved scene is rendered with verified ManimGX 0.1.1, first as a
  preview and then for a 1920 × 1080, 60 FPS export
- **THEN** the preview is playable at 854 × 480, 15 FPS and the final scene video has the
  requested 1920 × 1080, 60 FPS format, and any failed attempt leaves earlier media intact

#### Scenario: Selected engine identity is missing or mismatched

- **WHEN** the active engine/version cannot be verified against the running agent runtime
- **THEN** rendering fails with `MISSING_DEPENDENCY` and actionable readiness guidance,
  starts no scene subprocess and reuses no cache entry as if that engine were verified

#### Scenario: A verified CE fallback renders a compatible existing scene

- **WHEN** the host has activated verified `manim-ce` 0.22.0 and a compatible CE scene is
  previewed or exported
- **THEN** that job uses CE and its requested mode, while incompatible GX imports fail
  explicitly without switching engines, rewriting source or replacing retained media

#### Scenario: HTML runtime identity is verified
- **WHEN** a saved HTML scene is previewed and exported
- **THEN** the job uses its verified runtime and browser, produces the requested preview/final settings and never infers a Manim scene from the host's Manim runtime selection

### Requirement: Each render owns isolated execution and one validated result

Scene code SHALL execute only in the isolated render subprocess after static validation (Python AST or HTML/JavaScript policy) in the
persistent agent. Each job SHALL own its source copy, temporary output and stdout/stderr
logs. Only that job's expected valid MP4 SHALL become its successful result. Frontend
requests SHALL remain bounded to application-owned IDs/settings; arbitrary executable,
shell command, source path and output-root selection SHALL NOT be exposed to React.
Rendering SHALL remain local and SHALL NOT transmit project content.

#### Scenario: Render output lands beside the job's scene copy

- **WHEN** ManimGX produces its named MP4 beside the copied scene in the isolated job
- **THEN** the application validates and installs that exact result, and leaves the user's
  source directory and unrelated MP4 files untouched even if a newer unrelated file exists

#### Scenario: Successful process exit produces no valid expected video

- **WHEN** the Manim child exits 0 but the expected MP4 is missing, empty, invalid or escapes the
  canonical job directory
- **THEN** the job fails with `MANIM_RUNTIME_ERROR`, retains output-validation evidence and
  does not install another file or overwrite the previous successful output

#### Scenario: Successful HTML process exit produces no valid expected video

- **WHEN** the HTML worker exits 0 but the expected MP4 is missing, empty, invalid or escapes
  the canonical job directory
- **THEN** the job fails with `UNKNOWN_ERROR` at stage `html-output-validation`, retains
  output-validation evidence and does not install another file or overwrite the previous successful output

#### Scenario: Scene source contains a banned construct

- **WHEN** AST validation finds an existing RE-07 forbidden execution, network or destructive
  operation before rendering
- **THEN** the application rejects it through the existing policy failure path, executes
  none of the scene in the persistent agent and preserves the last successful preview

For HTML, an isolated render worker SHALL own browser children and encoding under the same job lifecycle. Generated JavaScript SHALL never execute in the persistent agent or the desktop main origin. Only approved job resources and the bundled runtime SHALL be available to render content; required containment failure SHALL refuse execution.

#### Scenario: An HTML render tries to escape its resource set
- **WHEN** render content requests a resource outside its approved manifest or an unexpected output is produced
- **THEN** that resource is denied or output rejected, bounded evidence is retained and previous successful media is preserved

### Requirement: Child diagnostics preserve UTF-8 protocol integrity

Render stdout/stderr and their retained evidence SHALL preserve UTF-8 text, including
accented labels, symbols and paths. Child output SHALL NOT be copied unframed into the
persistent agent's strict UTF-8 JSONL stream. Render children SHALL receive only the
approved minimal environment, without provider credentials or application secrets.

#### Scenario: Windows diagnostics contain accented and mathematical text

- **WHEN** a render emits `Réels`, a degree sign and a non-ASCII scene path on Windows
- **THEN** local logs and framed JSON evidence preserve those characters, every protocol
  line decodes as UTF-8 JSON, and a subsequent agent request succeeds

#### Scenario: A child fails while printing diagnostics

- **WHEN** a child fails with Unicode output or writes unexpected non-JSON console text
- **THEN** that text remains in the job's logs or framed bounded evidence, no raw console
  text reaches protocol stdout, and failure reporting does not crash the persistent agent

#### Scenario: The parent environment contains credentials

- **WHEN** a render starts while the parent process holds provider keys or application secrets
- **THEN** those variables are absent from the child environment and retained diagnostics,
  while explicit UTF-8 operation is retained even if the parent configured another encoding

### Requirement: Layout problems remain post-render advisory evidence

Layout findings available from ManimGX's render diagnostics SHALL be retained as advisory
post-render evidence with the job's logs, source locations and author object names when
provided. A layout problem alone SHALL NOT turn a successful valid video into a failed
render, block export or erase a retained preview. Normal rendering SHALL NOT require an
additional inspection invocation. For Manim, no new layout-checker UI or repair loop is introduced.
HTML scenes with an approved semantic-object registry SHALL expose versioned semantic layout
measurements, overlays and selected-object follow-ups for mapped objects in a sandboxed live
authoring preview. HTML scenes without that registry SHALL remain renderable and report incomplete
layout coverage. HTML visual findings remain advisory and do not disable Export.
Teacher-requested correction runs retain the two-automatic-attempt bound and can be followed by
later teacher prompts.

#### Scenario: A rendered scene contains a reported collision

- **WHEN** ManimGX render exits 0, produces a valid video and reports intersecting objects
- **THEN** the job completes, retains the collision text and any produced storyboard under
  its job evidence, and does not interpret the collision as a runtime failure

#### Scenario: Diagnostic parsing cannot recognize a layout report

- **WHEN** a successful valid render produces layout text the application cannot interpret
- **THEN** it retains the original UTF-8 log, does not claim a clean inspection and does not
  reject the video or rerun the scene just to interpret the report

#### Scenario: An inspection fixture exits 1 because of layout

- **WHEN** acceptance testing runs an isolated inspection that exits 1 with a measured
  layout finding while the corresponding render exits 0 with a valid video
- **THEN** the render remains a success and the inspection result is classified as advisory
  layout evidence rather than a RE-09 runtime failure

#### Scenario: HTML layout warnings remain after a correction
- **WHEN** an accepted HTML scene has a valid video and unresolved visual findings
- **THEN** the teacher can review those findings, submit another ordinary follow-up, or export without treating the findings as a render failure. Selected-object follow-ups are available for objects mapped in the approved registry.

### Requirement: Render failures keep structured categories and bounded lifecycle

Render failures SHALL preserve RE-09's `SYNTAX_ERROR`, `SCENE_CLASS_NOT_FOUND`,
`INVALID_SCENE_CLASS`, `MISSING_DEPENDENCY`, `MISSING_ASSET`, `LATEX_ERROR`,
`MANIM_RUNTIME_ERROR`, `PYTHON_RUNTIME_ERROR`, `TIMEOUT`, `CANCELLED`, `FFMPEG_ERROR`
and `UNKNOWN_ERROR` vocabulary with useful job evidence. Engine-specific errors SHALL be
mapped according to demonstrated causes; unfamiliar diagnostics SHALL retain their raw
evidence without an invented cause. Preview and final deadlines SHALL retain their existing
configurable model unchanged: a preview deadline scaled to the scene's known duration and
clamped to a 60-second floor and a 300-second ceiling, 60 seconds when the duration is
unknown, and a 300-second final-render default. A flat 60-second preview deadline SHALL NOT
be reintroduced. Cancellation and timeout SHALL terminate the child/process tree where
possible and prevent partial outputs from becoming success.

#### Scenario: ManimGX cannot start or the scene references a missing asset

- **WHEN** the selected GX executable/module is unavailable, or a scene fails to load a
  project-local asset
- **THEN** the first condition reports `MISSING_DEPENDENCY` and the second `MISSING_ASSET`,
  with bounded local evidence, while no partial result replaces successful media

#### Scenario: GX typesetting fails without requiring system LaTeX

- **WHEN** a measured GX math/typesetting failure occurs
- **THEN** the application preserves the typesetting evidence in the compatible
  `LATEX_ERROR` category without claiming that installing system LaTeX is the remedy

#### Scenario: A long scene previews under the duration-scaled deadline

- **WHEN** a preview is requested for a scene whose recorded duration is 30 seconds, and
  again for a scene whose duration is unknown
- **THEN** the first receives the duration-scaled deadline rather than 60 seconds, the second
  receives the 60-second unknown-duration default, and neither a valid long render nor a
  retry of it is reported as `TIMEOUT` for using the larger budget

#### Scenario: The user cancels or the deadline expires

- **WHEN** the user cancels an active job or its configured deadline expires
- **THEN** child execution is stopped, the terminal outcome reports `CANCELLED` or `TIMEOUT`
  respectively, logs remain inspectable and no partial media or hash becomes successful

#### Scenario: An unrecognized engine failure occurs

- **WHEN** a Manim child fails with diagnostics that match no measured category-specific cause
- **THEN** the application reports `MANIM_RUNTIME_ERROR` for a known engine execution failure
  or `UNKNOWN_ERROR` when even the failure source is unknown, retains bounded evidence and
  remains available for the next request

HTML capture/JavaScript failures SHALL retain the existing vocabulary: a known browser execution failure uses UNKNOWN_ERROR with an HTML/browser stage and original diagnostic, a missing runtime uses MISSING_DEPENDENCY, and a failed encode uses FFMPEG_ERROR. An invalid or missing expected MP4 after an HTML worker exits 0 SHALL use UNKNOWN_ERROR at stage `html-output-validation`, without inventing a Manim or encoder cause. Manim failure mappings and duration-scaled deadlines SHALL remain unchanged.

#### Scenario: HTML code fails during frame capture
- **WHEN** an isolated browser reports a JavaScript or capture failure
- **THEN** the job records its HTML stage, source evidence and compatible error category without inventing a Manim cause or changing the scene engine

### Requirement: Selected-engine final renders preserve the existing export contract

Export SHALL use saved source in visible scene order, require successful final renders,
normalize media to consistent resolution/FPS/codec/pixel format and produce the existing
H.264, yuv420p MP4 with recorded duration, dimensions, size, timestamp, ordered scene IDs and
content hash. Dirty-buffer preflight, soundtrack and duration-neutral transition behavior
SHALL remain unchanged. A failed export SHALL preserve the previous export and history.

#### Scenario: Multiple scenes export through ManimGX

- **WHEN** all saved scenes pass final-render validation for the requested project format
- **THEN** export concatenates their normalized media in visible order and atomically records
  the successful MP4/history, while any normalization or recording failure leaves the last
  successful export accessible

#### Scenario: One scene or encoding stage fails

- **WHEN** any scene final render or FFmpeg normalization/concatenation stage fails
- **THEN** export stops with the relevant structured scene error or `FFMPEG_ERROR`, does
  not record a partial project export as success and retains the preceding successful file

#### Scenario: Consecutive final clips use different scene engines
- **WHEN** a lesson contains saved Manim and HTML scenes whose final renders all pass validation
- **THEN** their MP4s are normalized and assembled in visible order with unchanged soundtrack, slot and transition semantics and any failure preserves the prior export
