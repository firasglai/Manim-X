# Graph paper · Dark mathematics

This is a reusable style definition, NOT an approved project artifact. Read
`manifest.json`, `style-charter.content.json`, `render-recipe.json` and
`ANALYSIS.md` together before planning a scene. Never mark a gate approved from
this package. Educational objectives come from the active project plan.

## Mandatory visual contract

- Use the exact package background asset; do not replace it with a flat fill or freshly designed grid.
- Keep a fixed frontal 16:9 stage. Resolve the preset manifest before scene planning.
- Use semantic colors consistently within each teaching comparison.
- Keep approved educational content authoritative; reference topic examples are not a curriculum.
- Use Times New Roman Regular upright digits; italicize algebraic letters only. Avoid Computer Modern as an unnoticed substitute.
- Compose large fractions with independent numerator, denominator and a thin white rule so each can change color separately.
- Use blue for multiplication steps, green for an established common denominator, red for the demonstrated relation or highlighted term, and yellow for introductory attention. Preserve meaning within a scene.
- Keep the stage sparse: two large compared operands, one relation, and optionally a smaller derivation beneath.

## Planning and composition

- Bind the chosen package ID/version/hash into the eventual project style
  revision. Freeze it with the production gate; reuse it in later scene tasks.
- Declare the background as a copied project-relative asset in scene resources.
  The host must resolve IDs and copy verified files; the frontend never gets
  unrestricted filesystem access. No absolute source Downloads path in code.
- Calibrate native text sizes against render-recipe pixel boxes. Charter sizes
  are starting values, NOT a guarantee of font metrics in either engine.
- Use the selected engine's verified API only. No plugin, package installation,
  network asset fetch or code execution in the persistent agent.
- Use source frame examples as visual evidence, not text or mathematical content
  to repeat verbatim in unrelated lessons. Do not insert a reference frame into
  the rendered foreground as a shortcut for editable scene content.
- Require a native rendered calibration comparison before calling the output
  an exact clone. Report missing fonts/assets or unsupported effects openly.

## Existing scenes

Changing a preset creates a new project-style revision. Preserve existing code,
accepted media and exact style lineage. Restyle existing scenes only through
reviewable one-scene Modify tasks. The project selection/activation adapter is
not implemented by this package-authoring increment.

## H1 binding authoring contract

Import only named constants from `evs_style`: `COLORS`, `TYPOGRAPHY`, `SAFE_MARGINS`, `LAYOUTS`, `ASSETS`. Reference named roles instead of copying color, font or margin values. Layout coordinates are normalized x-right/y-up; map x with `(x-0.5)*config.frame_width` and y with `(y-0.5)*config.frame_height`. Read the background from `ASSETS["presetBackground"]`. The application stages verified data and approved assets beside the isolated scene. Repairs and follow-ups keep the task's immutable style revision. Existing project copies remain unchanged.
