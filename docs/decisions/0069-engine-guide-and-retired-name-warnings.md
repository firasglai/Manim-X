# 0069: Every ManimGX prompt carries the engine's migration guide, and retired names warn

Date: 2026-12-30

Status: Accepted and implemented with `add-manimgx-api-retrieval-index` (A3).

Affected requirements: FR-070 to FR-074, FR-086, FR-127, RE-12, NFR-09, NFR-10. Extends Decision 0045.

## Context

The owner asked for the API index to be finished and for further ways to keep generated ManimGX code correct.
Measured on the pinned `manimgx==0.1.1` wheel with `ty==0.0.89`:

- The snapshot contains the engine's "Coming from Manim CE" page, but a prompt received it only when BM25 ranked it for
  that scene, and up to twelve required symbols can take every slot.
- A scene using ten retired ManimCE names renders with exit 0. `ty` reports each one as `deprecated` and names the
  replacement; the static gate discarded those diagnostics.
- The documentation URL is unversioned. Its text says the star import does not provide `np`, and its examples write
  `import numpy as np`. In 0.1.1 the star import does provide `np`, and FR-086 rejects `import numpy`. A model that
  followed the excerpts was therefore rejected.

## Decision

- **Engine guide.** The GX prompt carries four sections of that page, verbatim from the verified snapshot, with line
  locators. The limit is 6,000 characters and nothing is truncated. It is separate from the ranked evidence: the 12-chunk
  and 24,000-character limits, bundle identities and citation rules are unchanged, and the guide cannot be cited.
- **Retired names.** `deprecated` maps to `CODE_DEPRECATED_API`, a warning. The code renders, so RE-12's
  measured-severity rule does not allow it to block.
- **`np`.** The GX import rule states what the pinned wheel does and overrides the excerpts. The import allowlist is
  unchanged.
- **Snapshot.** The pinned snapshot is not refreshed from the live site, which already documents unreleased changes.
  Replace it only together with the engine pin.

## Consequences

- The prompt version is `phase7-v25-gx-engine-guide`. Earlier versions stay readable.
- When the engine pin moves, measure `np` again and recapture `deprecated_names.out`.
- Charter 07 still names Manim 0.22.0. The guide rule overrides it on the GX branch; rewriting it remains J1.
