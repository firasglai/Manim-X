# Source-derived visual presets

Two versioned, local authoring packages:

- `fractions-dark`: black vignetted grid, Times-style mathematics.
- `matter-light`: light graph paper, serif headings, colored glows and example panels.

Open [index.html](index.html) for reference/title-calibration/new-composition
comparisons. Each folder contains a manifest, background PNG, existing-schema
style-charter **content**, detailed render recipe, generation instructions,
analysis, preview images and timestamped evidence. Manifests hash every package
file; `catalog.json` hashes each manifest. The full source MP4s stay in Downloads.

**Status:** preset packages authored and locally verified. Decision 0049 now
connects selection and activation through Project plan, scene inheritance and
isolated background staging. Native/live rendered fidelity remains unverified.
These are not approved planning artifacts. No existing project or scene changes.
Fonts are installed-machine requirements, not redistributed binaries. Neither
original font provenance nor all effect/keyframe settings are available from MP4.
Both backgrounds are frozen opening plates; see each analysis for limitations.

## Rebuild and verify (PowerShell, repository root)

```powershell
.venv/Scripts/python.exe scripts/analyze-visual-presets.py --fractions 'C:\Users\Firas\Downloads\2_Comparer des fractions_1.mp4' --matter 'C:\Users\Firas\Downloads\2_Les changements d_état de la matière.mp4'
.venv/Scripts/python.exe scripts/build-visual-presets.py
.venv/Scripts/python.exe scripts/verify-visual-presets.py
```

Requires installed ffmpeg/ffprobe, Pillow, numpy, jsonschema and the declared
Windows fonts. No internet, cloud service, image generator or AI provider is
involved. Authoring scripts never import Manim or execute scene code.

The project adapter copies only verified assets into project-relative
storage, derives a reviewable immutable style revision, preserves educational and
production gates, and freezes the package identity with scene lineage. See
Decisions 0048 and 0049. A preset update must not silently restyle existing scenes.
