# HTML scene composition contracts

H3 adds HTML composition on the existing reviewed-proposal loop. This note records the producer and evidence contracts used by `add-html-scene-composition`.

## Frozen engine

New scene tasks use `scene-task` schema version 6 and freeze `engineKind` (`manim` or `html`) before planning. Historical tasks 1–5 remain readable and are Manim. A later model response cannot change the saved scene engine.

HTML specifications identify `engineKind: html` and `entryPoint: BEATS`. They do not require a Python `sceneClass`.

## Technical citations versus educational citations

Educational citations (`citationIds` on planning artifacts) name approved sources. Technical HTML citations use the `API_HTML_` namespace and resolve only to a frozen `html-runtime-api` evidence bundle (`retrieval-evidence-api` schema version 3). ManimGX citations remain `API_MANIMGX_`. The two namespaces never substitute for each other.

Missing, stale or over-budget HTML API evidence fails before the composer child starts.

## Object IDs and timing

Generated HTML declares `objects` and optional `groups` in the `evs-scene` JSON block, plus the H2 beat/action timeline. Duplicate IDs, unresolved IDs and object sets that do not match the approved scene specification are rejected before proposal acceptance. Authored source cannot invent renderer identity fields; the application owns the HTML render manifest.

H4 later uses these stable IDs for selection and measurement. H3 does not add element selection.

See [HTML layout checks and bounded repairs](html-layout-checks.md) for H4 thresholds, coverage and repair limits.

## Producer identity

HTML proposals use `scene-code-proposal` schema version 3, `language: html`, `engineKind: html`, `entryPoint: BEATS` and prompt version `phase7-v24-html-runtime`. Manim CE remains v1 / `phase7-v22-neutral-style`; ManimGX remains v2 / `phase7-v23-gx-neutral-style`. Codex-native and Claude transports keep their existing Manim planning branches. The native storyboard schema does not gain `engineSuggestion`; the canonical storyboard schema may carry that optional suggestion for a not-yet-created scene, and the teacher still confirms the initial engine.

## Charter and API provenance

The HTML composer charter is `charters/08-html-scene-composer.md`, hashed as `a395211447a06122bac08941785115424a1b32b26bd9ad30ff47589a8236f3df` in `charters/scene-composer-manifest.json` under `htmlComposer`. The six specialist charters and charter 07 are unchanged.

Runtime API excerpts live outside the hashed Papermorph tree at `renderer/html_runtime/api-corpus/`, so H2 runtime identity stays `1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c` at revision `d4b436b81f733fcae8f7adf9214fd1df7b20b771`. The corpus `manifest.json` SHA-256 is `3fb95530f120dfcfb5597d8391077bd460fedcc3a3bf313625905a1d6f79f9cc`. File hashes:

- `authoring.md` `c0075e1f8fb678aaa292b352b2088c632a74c12714d9ca10d4f1ab9ea8d874d5`
- `engine-api.md` `0bca5773383755b0d1655db43a8f4de909cef53ffc575a594767ca62b9109dd3`
- `math-api.md` `4eba50d2701eaef3396a5be452d49d0ec0cb3f7091726a57357397758b169ad7`

Required HTML symbols reserved before the model call are `boot`, `T`, `panel` and `tw`. Retrieval uses an HTML-specific matcher for `function name(` signatures. Educational approval gates stay the same two human gates.
