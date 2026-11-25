# ManimGX migration — OpenSpec working plan

Status: **in flight.** OpenSpec is initialized (`openspec/config.yaml` carries the project
context, the authority split of §7 and per-artifact rules). Two changes are open:
`amend-planning-scope-decision` (B0, all artifacts written, `validate --strict` passes) and
`remove-template-system` (C1), which is now implemented and archived — see
[Decision 0039](docs/decisions/0039-retire-the-template-systems.md) and the C1 entry in the
implementation ledger. Nothing else on the ladder is implemented. The A0 spike has run **five of
its six gates, all passed**; only gate 5, on the client's machine, is outstanding and it still
blocks A1. Measured results are in §2. This file is the agreed shape of the work, the exact
commands, and the order to run them in. It is not a PRD and not a decision record; both of
those still get written where `CLAUDE.md` says they go.

Canonical rules stay in [`docs/prd.md`](docs/prd.md). Progress and evidence stay in
[`docs/implementation-ledger.md`](docs/implementation-ledger.md). This file is scaffolding
and should be deleted once the last change here is archived.

---

## 1. What this migration decides

| Decision | Value |
|---|---|
| Primary render engine | **ManimGX** `0.1.1` (Rust + wgpu), default for all new work |
| ManimCE | **Stays provisionable** as an automatic fallback when the ManimGX device probe fails. Not a user-facing engine picker |
| Engine switching | Directory layout supports it now; settings UI is future work (J2) |
| Reference + project templates | **Removed**, to avoid version-pin collisions |
| Educational planning scope | Moves from **scene-scoped** to **project-scoped** |
| Project LaTeX source | Optional at project creation, attachable later |
| Scene generation | **Sequential**, one at a time. No parallel subagents |
| Keyword surface | `keyword_surface.py` deleted; replaced by ManimGX static types via `ty` |
| ManimGX API in the composer | BM25S index over `llms-full.txt`. **Mandatory, not an enhancement** — see §3.4 |
| Planning model CLI | Codex CLI stays (client has GPT Plus). Claude is an adapter swap, not an architecture change |

### Why ManimGX first rather than dual-engine first

Both the engine track and the planning-scope track end by rewriting charters 01–07.
Running them in either order with two first-class engines means writing those charters
twice. Committing to ManimGX as the single target collapses that to one rewrite.

### Why ManimCE is kept provisionable after all

Three facts together make deleting the only working render path too thin a margin:
ManimGX is at `0.1.1` and twelve days old, Windows has **no CPU fallback** (§2.3), and the
client runs Windows virtualized on a Mac (§4). ManimCE stays as an automatic fallback
behind a device probe. This is not the dual-engine abstraction — no per-engine charters, no
per-engine surfaces, no engine picker. One extra package set and one probe.

### Why templates are removed rather than ported

`MANIM_VERSION` is stamped into template descriptors and a mismatch rejects the template
outright (`reference_template_library.rs:108`, plus eight sites in `template_library.rs`).
Changing the default engine silently invalidates the whole catalog. Porting the catalog is
not worth doing before the engine is proven, and leaving it in place produces a confusing
"templates disappeared" failure. Removing it is the honest option.

---

## 2. Measured facts

Everything in this section was observed on 2026-10-19 on the development machine
(native Windows 11, x86_64, NVIDIA RTX 3050 + AMD Radeon, Python 3.13.15, uv 0.8.15),
in an isolated scratchpad venv. **Not** on the client's machine.

### 2.1 Distribution and maturity

```
0.1.0   2026-10-07
0.1.1   2026-10-07     <- current
```

Two releases, same day. `requires_python >=3.13`; the docs recommend 3.14. Wheels:

```
manimgx-0.1.1-cp313-abi3-macosx_11_0_arm64.whl
manimgx-0.1.1-cp313-abi3-macosx_11_0_x86_64.whl
manimgx-0.1.1-cp313-abi3-manylinux_2_28_aarch64.whl
manimgx-0.1.1-cp313-abi3-manylinux_2_28_x86_64.whl
manimgx-0.1.1-cp313-abi3-pyemscripten_2026_0_wasm32.whl
manimgx-0.1.1-cp313-abi3-win_amd64.whl
```

**`win_amd64` only. There is no `win_arm64` wheel.** See §4.

Pin exactly. A `0.1.x` released this recently will break things between minors.

### 2.2 It is not a single self-contained wheel

Installing `manimgx` pulled: `numpy==2.5.4`, `pillow==13.0.0`, `skia-pathops==0.9.2`,
`svgelements==1.9.6`, `networkx==3.7`, `typer==0.27.3`, `rich==15.0.0`,
`markdown-it-py`, `mdurl`, `pygments`, `shellingham`, `typing-extensions`.

`RUNTIME_PACKAGES` needs these resolved and pinned. **`svgelements` timed out** on the
default 30 s uv HTTP timeout and succeeded at `UV_HTTP_TIMEOUT=180`; provisioning must
raise it.

### 2.3 GPU backends

From the docs, verbatim in substance:

> It draws on the GPU: Metal on macOS, Direct3D 12 on Windows, Vulkan on Linux. With no GPU
> (a server, a container) it draws on the CPU, with nothing more to install: **the Linux
> wheels bring Mesa's lavapipe.**

The software-rendering fallback is **Linux-only**. On Windows it is D3D12 or nothing.
This is the reason for the install-time GPU probe in A1 and the ManimCE fallback.

### 2.4 Render, measured

```
manimgx render scene.py Reels -r 854x480 --fps 15
Reels.mp4  7.00 s, 854x480 at 15 fps, 0.1 MB (rendered in 1.8 s)
```

5 s wall including cold start. Export-resolution render not yet measured.

### 2.5 LaTeX math — A0 gate 1 PASSES

A scene using `\mathbb{N} \subset \mathbb{Z} \subset \mathbb{D} \subset \mathbb{Q} \subset
\mathbb{R}`, `\sqrt{2} \notin \mathbb{Q}`, `\frac{a}{b} \in \mathbb{Q}` and `[a;b] \subset
\mathbb{R}`, plus `Text("Les Nombres Réels")`, typeset correctly through Typst with **no
LaTeX installed**. Accents intact, blackboard-bold intact, fraction and radical correct.

Context on the source document: `math_4_1_Les_Nombres_Réels.tex` is a PDF conversion. Its
preamble carries `amsmath`, `pxfonts`, `ucs`, `pict2e`, `wasysym`, `tikz`, `babel` and
sixteen `\DeclareUnicodeCharacter` lines, and it defines two macros. **None of that needs
to convert** — the `.tex` is a BM25S retrieval source, not something rendered wholesale.
What renders is the `MathTex` strings the composer emits, and those work.

### 2.6 `inspect` — A0 gate 3 PASSES

```
manimgx inspect scene.py Reels     -> exit 1 when layout problems exist
manimgx render  scene.py Reels     -> exit 0, prints the same problems
```

The finding names the author's own variables:

```
layout: 1 problem
  [1] t=6.5–7s (scene.py:17)  frac (MathTex '\sqrt{2} \notin \mathbb{Q}, \…')
      and circle (Circle): Circle runs through the text
```

It also writes `<Scene>.storyboard.png` with red boxes around the colliding objects.

This is `ENHANCEMENTS.md` Step 1b — the geometric layout checker that names the author's
own variables — available for free. It is complementary to `static_gate.py`, not a
replacement: the gate catches API defects statically, `inspect` catches layout defects
after evaluation.

### 2.7 UTF-8 — concrete A2 requirement

Without `PYTHONUTF8=1` the CLI's stdout came back mojibake on Windows (`R�els`, `0.00�`).
With it, clean. The agent runs **strict UTF-8 JSONL**; the ManimGX subprocess env must set
`PYTHONUTF8=1` or this surfaces as protocol corruption, not as a text bug.

### 2.8 Local development and build — both confirmed available

- Dev: `uv pip install manimgx` into `.venv`; `workspace_python()` already adopts that
  `.venv` in debug builds, so `pnpm desktop` picks it up with no Rust change.
- Local installer: `pnpm package:local` -> `scripts/build-local-installer.ps1` ->
  `dist-local/Manim-X-local-setup.exe`. Already produced once. **GitHub Actions is not in
  the path.**

### 2.9 Dependency set and `ty`, re-measured — A0, 2026-10-20

A second clean install resolved and installed **18 packages, not the 12 in §2.2**:

```
annotated-doc==0.0.5      manimgx==0.1.1                      pillow==13.0.0
colorama==0.4.6           manimgx-fonts==2026.9.26.post1      pygments==2.21.0
isosurfaces==0.1.2        manimgx-fonts-cjk==2026.9.26.post1  rich==15.0.0
markdown-it-py==4.2.0     networkx==3.7                       shellingham==1.5.4
mdurl==0.1.2              numpy==2.5.4                        skia-pathops==0.9.2
svgelements==1.9.6        typer==0.27.3                       typing-extensions==4.16.0
```

§2.2 is missing `annotated-doc`, `colorama`, `isosurfaces`, `pygments` and — load-bearing —
**`manimgx-fonts` and `manimgx-fonts-cjk`**, which are where the no-LaTeX typesetting fonts
come from. `RUNTIME_PACKAGES` pins all eighteen. No download timeout on this run, with
`UV_HTTP_TIMEOUT=180` set throughout, so §2.2's timeout finding is neither confirmed nor
contradicted; keep the raised timeout.

**`ty` is a separate install. This answers §11 question 6.** After `uv pip install
manimgx==0.1.1` the venv holds no `ty.exe` and `ty` appears nowhere in the dependency tree.
`uv pip install ty` gives `ty 0.0.89 (82b0fd431 2026-10-16)`. **A1 provisions and verifies it
as its own entry in the ManimGX package set; A2 consumes it.** It rides its own release
cadence — an `0.0.x` from Astral — so pin it exactly for the same reason ManimGX is pinned
exactly.

**New A1 constraint: `MAX_PATH`.** `uv pip install` **failed** into a 150-character
scratchpad path, on `annotated_doc`'s `dist-info/REQUESTED`, reporting
`failed to persist temporary file: Le chemin d'accès spécifié est introuvable. (os error 3)`
— a Windows path-length limit surfacing as "path not found". The managed runtime root must
stay short, and A1's provisioning must not report this to the user as a missing path.

### 2.10 Construct coverage — A0 gate 2 PASSES

`examples/basic-circle/scene.py` ported, type-checks clean, inspects clean, renders. Two
edits of substance: `from manim import *` -> `import manimgx as m` with `m.` prefixes, and
`-ql` -> `-r 854x480 --fps 15`. **No class, keyword or method substitution was needed.**

```
manimgx inspect smoke.py BasicCircle
  #0   0.00– 1.00s  smoke.py:12  Create(Circle)
  #1   1.00– 3.00s  smoke.py:13  Write(Text 'A first Manim scene')
  #2   3.00– 4.00s  smoke.py:14  wait
layout: no problems in 3 samples
```

Coverage over the smoke scene plus the four bundled template scenes, by inventory extracted
from the sources and then probed twice — `hasattr` for existence, `ty` for keyword and
argument-type acceptance, because runtime cannot see a rejected keyword (§2.11):

| Category | n |
|---|---|
| Scene base class | 1 |
| Mobject classes | 12 |
| Animation classes | 8 |
| Direction / colour constants | 17 |
| Mobject methods | 15 |
| Scene surface (`self.play`, `self.wait`, `self.camera.background_color`) | 3 |
| `.animate` chain | 1 |
| Keyword arguments | 20 |
| Container semantics (`MathTex` part indexing, `VGroup` index/iterate/unpack) | 4 |
| Star-import side effect (`np`) | 1 |
| **Denominator** | **82** |

**82/82 = 100%. Zero renamed, zero unsupported. The list of unsupported constructs is
empty.** `np` is re-exported by `from manimgx import *` exactly as in CE, which matters
because `permutations-combinations/scene.py` calls `np.array` without importing numpy.

Scene duration did not shift: ManimGX gives the ported scene 4.00 s, and ManimCE 0.22.0
gives the same, because CE's `Write` picks `run_time = 1 if length < 15 else 2` over
submobject count (`manim/animation/creation.py:352`) and the label has 16 glyphs. One scene
is not a general guarantee about charter 03's duration arithmetic, but it is not evidence
against it either.

**Read this number narrowly.** The five scenes use *none* of the CE spellings ManimGX
renamed — no `ShowCreation`, `ApplyMethod`, `ScaleInPlace`, `FadeToColor`,
`MovingCameraScene`, `Group`, `arrange_submobjects`, `get_edge_center`,
`rotate_about_origin`, `add_foreground_mobjects`, `tex_template`, TikZ, `\def`,
manim-voiceover or manim-slides. The port therefore exercised the rename surface not at all.
And **C1 removes four of the five sources from the shipped product**; as implemented they move
to `renderer/tests/fixtures/static_gate/corpus/` as byte-identical test fixtures, so the gate's
measurement corpus stays at five sources and 160/118, while the content the product *ships* is
down to the 10-line example. 100% says what shipped ported cleanly; it says nothing
about ManimGX's class surface, so §10's "no published list of unsupported ManimGX classes"
row **stays open** and A3 remains the mitigation for what the composer will emit.

### 2.11 `ty` versus the renderer, per defect class — A0 gate 4 PASSES

Three single-defect scenes, each run through `ty 0.0.89` and then through `manimgx render`:

| Defect | `ty` | `manimgx render` | Only `ty` sees it |
|---|---|---|---|
| Unknown keyword — `m.Circle(colour=m.BLUE)` | **caught**, exit 1, `unknown-argument`, prints the real signature | **missed**, exit 0, clean layout report, **wrong video** | **yes** |
| Unknown attribute / method — `circle.set_colour(...)`, `circle.radius_in_pixels` | caught, exit 1, both in one pass | caught, exit 1, first only, with a `did you mean` hint | no |
| Misspelled class — `m.Cirlce(...)` | caught, exit 1, `Module manimgx has no member Cirlce` | caught, exit 1, with a `did you mean Circle` hint | no |

`ty` misses none of the three.

The first row is the one that justifies deleting `keyword_surface.py` rather than porting
it, and it was confirmed visually rather than taken from the docs. The `colour=` scene
renders, exits 0 and reports no layout problems; its storyboard contains **no ManimGX
`BLUE` (88, 196, 221) pixels at all** where the correct scene has 1256 of them. A
hallucinated keyword is a silently off-colour video, and no runtime probe can see it.

Stage cost: `ty check` on an 11-play scene ran in **0.57 s**, with no cold penalty across
three runs. The mypy stage it replaces carries a 45 s timeout.

Exit codes were re-measured without a pipe in the way, which also re-confirms §2.6:
`inspect` exits **1** with a layout problem present and **0** when clean.

### 2.12 Export-resolution render — A0 gate 6 PASSES

Two scenes, both resolutions, 30 and 60 fps, cold then warm. Cold = first invocation of
that resolution in a fresh shell. Wall from bash `time`; engine as the CLI reports it.
**All twelve runs exit 0.**

```
scene          run    resolution  fps  wall      engine  bytes    video
BasicCircle    COLD   1280x720    30   4.462 s   1.1 s    22622   4.00 s
BasicCircle    warm   1280x720    30   3.051 s   1.1 s    22622   4.00 s
BasicCircle    COLD   1920x1080   30   3.436 s   1.5 s    36269   4.00 s
BasicCircle    warm   1920x1080   30   3.471 s   1.5 s    36269   4.00 s
BasicCircle    COLD   1920x1080   60   4.075 s   2.0 s    47334   4.00 s
BasicCircle    warm   1920x1080   60   3.990 s   2.0 s    47334   4.00 s
KeywordSurface COLD   1280x720    30   4.111 s   2.2 s    80728  10.80 s
KeywordSurface warm   1280x720    30   4.167 s   2.2 s    80728  10.80 s
KeywordSurface COLD   1920x1080   30   5.036 s   3.1 s   121535  10.80 s
KeywordSurface warm   1920x1080   30   5.115 s   3.2 s   121535  10.80 s
KeywordSurface COLD   1920x1080   60   6.782 s   4.7 s   178861  10.80 s
KeywordSurface warm   1920x1080   60   6.792 s   4.7 s   178861  10.80 s
```

- **Faster than real time at 1080p60** — 10.80 s of video in 4.7 s of engine time, 0.44x.
  §2.4's 480p figure is not a ceiling that export resolution breaks.
- **Cold ≈ warm.** Only the first `manimgx` invocation in a fresh shell pays ~1.4 s; after
  that the two are within noise. No per-resolution warm-up, no shader-cache effect worth
  modelling.
- **A fixed ~2 s of non-render overhead per invocation.** `wall − engine` is 1.92–2.09 s in
  every row regardless of scene, resolution or frame rate. For a 480p preview at 1.1 s of
  engine time, **interpreter and CLI start-up is two thirds of the latency the user feels**.
  Preview responsiveness is an invocation-overhead and cache problem, not a render problem.
- 1080p30 costs 1.4x the 720p30 engine time and 1.5x the bytes; 60 fps costs ~1.5x of 30.
  Both scale mildly, and nothing suggests a resolution ceiling on this GPU.
- Byte sizes are not representative: both scenes are nearly empty frames at the default
  CRF 23.
- `inspect` on the 11-play scene: 4.457 s cold, 3.043 s warm, encoding no video, so flat in
  scene length — ~2 s of that is the same invocation overhead.

### 2.13 Not yet measured

- **A0 gate 5: anything at all on the client's machine.** Not measured, and now **assumed**
  rather than blocking — see §2.14. Three gates passing on a native RTX 3050 says nothing
  about a virtualized guest with no D3D12 device, and §11 question 1 is still unanswered.
- ManimGX's own class surface beyond the 82 constructs of §2.10, and therefore what the
  Phase 7 composer will emit against it.
- Render cost for a scene of real lesson weight and bitrate.

### 2.14 Gate 5 is assumed, not measured — decision 2026-10-20

A0 gate 5 was **deliberately skipped** and A1 proceeds on the assumption that ManimGX
renders inside the client's Windows guest. This is a decision, not a measurement, and it is
recorded here so that nothing downstream reads gate 5 as passed.

Why the assumption is cheap: if the guest turns out to have no usable D3D12 device, the
remedy was always going to be the macOS build of §4, which is the agreed direction anyway.
Measuring the gate first would therefore change *when* that is discovered, not *what is
done about it*.

What carries the risk in its place, and must not be dropped from A1 on the grounds that
gate 5 is "assumed passed":

- the **install-time GPU probe** in A1 — a machine with no usable device fails at install,
  with a clear message, never silently at first render; and
- the **provisioned `manim-ce` fallback** the probe falls back to.

Both are now load-bearing rather than belt-and-braces. §11 question 1 (which Mac) stays
open, and gate 5 stays available to run the moment his machine is reachable.

### 2.15 Render CLI flags and FFmpeg, measured — 2026-10-20

Prompted by a review of the A1/A2 PRD absorption, which asserted two things §2 did not
measure. A clean `manimgx==0.1.1` install into a short path (`C:\Users\Firas\gxv`) resolved
**exactly the eighteen distributions of §2.9**, which re-confirms that list on a second
machine-state.

**The output flag exists.** `manimgx render --help` on 0.1.1:

```
-o, --output <path>      The video (.mp4). [default: <Scene>.mp4 beside the file]
-r, --resolution WxH     Pixels, e.g. 1280x720. [default: the scene's config, 1920x1080]
--fps <int range>        [default: the scene's config, 60 unless set]
--preset <ultrafast|…|placebo>   [default: medium]
--crf <float range>      [default: 23.0; 0<=x<=51]
```

The `<Scene>.mp4` default is why §2.4 produced `Reels.mp4` without naming an output. A2's
argv — `-r WxH --fps N -o scene.mp4 --preset medium --crf 23` — is confirmed rather than
assumed, and `--preset` / `--crf` existing as real inputs is what makes their presence in
the RE-11 cache identity correct.

**The engine encodes its own video, and ships no FFmpeg binary.** No file matching
`*ffmpeg*` exists anywhere in that environment, and `imageio-ffmpeg` is not among the
eighteen. With `ffmpeg` removed from `PATH` entirely, a 854x480 15 fps scene rendered
**exit 0** to a valid 3.7 KB mp4 plus its storyboard, reporting `layout: no problems in 2
samples`. The encoder is inside `_engine.pyd` (55.8 MB) — the same bundled x264 that creates
the GPL-3 position of §3.6.

So a ManimGX **render** needs no external FFmpeg, but the product still does: `exporting.py`
invokes a bare `"ffmpeg"` executable for normalization and concatenation, and FR-108's
soundtrack mux does the same. FFmpeg therefore remains a provisioned prerequisite on both
engine paths — `imageio-ffmpeg` today — and is a separate package-set entry for the same
reason `ty` is. A1's `design.md` already listed it correctly outside the eighteen; the
"wheel-provided FFmpeg" phrasing that reached ENG-02, the `managed-engine-runtime` spec and
§17.4 was wrong and has been corrected in all three.

---

## 3. Runtime environment layout

### 3.1 Today

```
<app-data>/runtime/
  venv/           <- single hardcoded path, python_runtime.rs:227
  logs/
```

One environment. `RUNTIME_PACKAGES` pins `manim==0.22.0` + `imageio-ffmpeg`.
`REQUIRED_MODULES` includes `manim`, so a runtime without ManimCE reports unusable.

### 3.2 After

```
<app-data>/runtime/
  envs/
    manimgx/      <- provisioned on first run. Default.
    manim-ce/     <- provisioned only when the ManimGX device probe fails.
  logs/
```

`managed_python(root)` becomes `managed_python(root, engine_id)` resolving
`root/envs/<engineId>/...`. The active engine id is decided by the device probe today and
read from settings later (J2). That is the entire cost of "switchable from settings as
future work": pick the directory shape now, wire the setting whenever.

### 3.3 Constants that become engine-scoped

In `apps/desktop/src-tauri/src/python_runtime.rs`:

| Constant | Line | Change |
|---|---|---|
| `RUNTIME_PACKAGES` | 63 | `manimgx==0.1.1` + its pinned dep tree (§2.2) |
| `REQUIRED_MODULES` | 73 | `manim` -> `manimgx` |
| `SUPPORT_MODULES` | 78 | unchanged (`bm25s`, `jsonschema`, `yaml`) |
| `MANIM_VERSION` | 48 | replaced by `ENGINE_ID` + `ENGINE_VERSION` |

Two package sets now exist (manimgx, manim-ce), so these become a small per-engine pair
rather than one flat list. Do **not** build a general engine descriptor table.

### 3.4 First-run install, after this change

**No LaTeX distribution** — ManimGX typesets through Typst with bundled fonts. That removes
the worst prerequisite the product has. It is *not* "one wheel": see §2.2 for the dep tree.

### 3.5 Non-negotiable

Engine identity joins the preview cache key. `engine.py:450` currently feeds
`manimVersion`; it must feed `engineId` **and** `engineVersion`. Without this, a cache
entry written by one engine is served for the other the moment the fallback triggers.
Silent wrong-preview is the worst failure class in this app.

### 3.6 Licensing

ManimGX native wheels bundle x264 and are **GPL-3.0-or-later as a whole** (ManimGX's own
code is MIT). After this migration the installer provisions that wheel on every machine.
That is the product's licensing position, not a footnote. **Settle it before Change A1.**

---

## 4. Client platform

The client runs **Windows virtualized on a Mac** to execute the shipped `.exe`. That
combination is the worst case for this engine:

- **No `win_arm64` wheel** (§2.1). On an Apple Silicon Mac the Windows guest is ARM64, so
  an x64 Python under Windows Prism emulation is required to load `win_amd64`.
- **No Windows CPU fallback** (§2.3). GPU work goes wgpu -> D3D12 -> hypervisor -> Metal,
  with nothing to degrade to if any link is missing.
- Hypervisor D3D12 support varies: Parallels 19/20 advertises DirectX 12, VMware Fusion is
  DirectX 11 era, UTM/QEMU has nothing usable.

**Blocking question: is the client's Mac Apple Silicon or Intel?** On Intel the guest is
x86_64, `win_amd64` installs natively, and only the D3D12 question remains.

**Answered 2026-11-23 (Decision 0054): Intel.** A 13" 2019 MacBook Pro, Core i7 x86_64,
Intel Iris Plus Graphics 655 (Metal), 16 GB, macOS Sequoia 15.7.7. The guest's device probe
failed — no usable D3D12 device — so the macOS build below was built: native
`x86_64-apple-darwin`, the `macosx_11_0_x86_64` wheel, Metal, unsigned for now.

### The real fix is probably a macOS build

The client virtualizes Windows *because the executable is Windows-only*. A macOS build
removes every layer at once: native `macosx_11_0_arm64` wheel, Metal backend, no emulation,
no hypervisor, no fallback needed. Tauri builds for macOS; the cost is a macOS CI target
plus signing and notarization.

A render VPS was considered and **rejected**: it contradicts the local-first product
definition in `CLAUDE.md`, sends the client's curriculum `.tex` and scene code off his
machine, turns the isolated-subprocess boundary into a network boundary, adds per-render
cost and latency to a loop whose selling point is a 1.8 s render, and removes offline
operation.

---

## 5. Agent pipeline, before and after

### 5.1 Before — everything is scene-scoped

```
one task == one scene (5-60s)
   |
   v
 plan-mode interview            topics: intent, phases, areas, motion-lifecycle
   |
   v
 educational checkpoint         charters 1-4, ONE Codex call PER SCENE
   intent-brief, source-pack, knowledge-map, curriculum, math-dossier
   |
   v
 educational gate (human)       per scene
   |
   v
 production checkpoint          charters 5-6
   style-charter? + storyboard + scene-spec
   |
   v
 production gate (human)        per scene
   |
   v
 composer (charter 07) -> scene-code-proposal -> isolated preview
```

Consequence: scene 3's curriculum knows nothing about scene 1's. Symbol identities,
citation IDs and the teaching arc are re-invented per scene. For a multi-scene lesson this
is a defect, not a preference.

### 5.2 After — educational package is project-scoped

```
PROJECT CREATED
   |
   +-- optional .tex attach     (skippable, attachable later, same pattern as FR-108 soundtrack)
   |
   v
 PROJECT interview              topics: outcome, audience, total duration, lesson arc, scope-out
   |
   v
 PROJECT educational checkpoint charters 1-4, ONE Codex call PER PROJECT
   intent-brief, source-pack, knowledge-map, curriculum, math-dossier
   |
   v
 PROJECT educational gate       approved ONCE, freezes the lesson plan
   |
   v
 curriculum emits the scene list + allocates the project duration per scene
   |
   v
 ===== per scene, SEQUENTIALLY =====
   |
   +-- scene interview          topics: phases, areas, motion-lifecycle
   |
   v
 production checkpoint          charters 5-6, reuses project package + active style
   storyboard + scene-spec (with entryState / exitState continuity)
   |
   v
 production gate (human)        per scene
   |
   v
 composer (charter 07, with retrieved ManimGX API slices)
   -> scene-code-proposal -> static gate -> isolated preview -> manimgx inspect
   |
   v
 next scene, carrying exitState forward as the next scene's entryState
```

### 5.3 What moves scope

| Artifact | Before | After |
|---|---|---|
| intent-brief | task | **project** |
| source-pack | task | **project** |
| knowledge-map | task | **project** |
| curriculum | task | **project**, and it emits the scene list |
| math-dossier | task | **project** |
| style-charter | project already (FR-084) | unchanged |
| storyboard | task | scene |
| scene-spec | task | scene |

Five artifacts promote. Two stay. **No ninth artifact is added** — this stays inside
Decision 0003's freeze on artifact types, but it *does* change stage ownership and gate
placement, which Decision 0003 also froze. That amendment is Change B0 and is mandatory.

### 5.4 The composer cannot work without retrieval

ManimGX was released **2026-10-07**, after every available model's training cutoff.
Neither `gpt-5.6-sol` nor any Claude model knows it exists. The composer's prior is
ManimCE, and the renames it will reach for by default (`MovingCameraScene`, `ApplyMethod`,
`arrange_submobjects`) are exactly the ones that changed.

Worse: ManimGX **silently ignores keywords it does not accept**, so some hallucinated API
will not fail loudly — it will render something wrong.

So the BM25S index over `llms-full.txt` is **load-bearing infrastructure, not a quality
enhancement**. It gets its own change (A3) and lands before J1 rather than inside it.

### 5.5 Precedent this follows

Two shipped patterns, not an invention:

- **FR-084 style-charter** — bootstrap on the first task, approval activates it as the
  project theme, later tasks use `styleMode: reuse` and omit it. Exactly the shape the
  educational package needs.
- **FR-108 optional soundtrack** — offered at project creation, skippable, attachable
  later, hashed copy into project-owned storage, frontend never keeps the original path.
  Exactly the shape the optional `.tex` needs.

### 5.6 Biggest expected quality win

Charter 04's mandate is stable symbol identities. Today that stability is guaranteed inside
one 5-60s scene and nowhere else — scene 1's `x` and scene 9's `x` are independently
invented. Project-scoping the math dossier makes symbol identity enforceable across the
whole video. Same for citations: one `.tex` approved once gives one citation ID space.

### 5.7 Why sequential and not parallel subagents

1. `CLAUDE.md` permits **one** isolated Codex child (planning OR composition). Parallel
   generation needs a child pool, interleaved JSONL correlation and a PRD change.
2. Coherence. Scene 4 must know scene 3 ended with the axes on canvas and the focal object
   dimmed. Parallel scenes cannot see each other; sequential gets continuity for free.
3. The economics already shifted: the four-charter educational call moves from once per
   scene to once per project. On a ten-scene lesson that is already a large reduction.

Parallelism stays available as a later change that requires nothing here to be redone.

---

## 6. The Claude Code skill

A ManimGX skill under `.claude/skills/` is a **development-loop artifact. It never ships
and it is not part of the pipeline.** The product's composer is a Codex child with a
filtered env; it cannot load Claude Code skills.

| | consumer | delivery | ships |
|---|---|---|---|
| Skill | the developer, in Claude Code | `.claude/skills/manimgx/` | no |
| Composer context | the Codex child | charter prose + BM25S-retrieved slices (A3) | yes |

Same source material, two destinations, no shared code. Scope the skill to `llms.txt`-sized
content — the semantic traps, the rename table, the CLI — and point at `llms-full.txt` for
lookup rather than inlining it.

Its value to the product is indirect but real: it is the instrument that produces J1's
content. `static_gate.py` fixes severity *by measurement* — `blocking` only for defects
measured to fail a real render — so those rules cannot be written from documentation. The
skill is how defects get found cheaply enough to measure.

---

## 7. Bootstrap

Install the CLI.

```bash
npm install -g @fission-ai/openspec@latest
```

Initialize OpenSpec in the repository root. Creates `openspec/specs/`,
`openspec/changes/`, and tool instruction files.

```bash
openspec init --tools claude
```

Confirm the install and the resolved root.

```bash
openspec view
```

### Authority split — settle this before the first change

OpenSpec and the existing `CLAUDE.md` increment workflow are two spec systems. Agreed
split, to avoid maintaining two truths:

- An **OpenSpec change** owns the delta while it is in flight.
- On `openspec archive`, the delta is absorbed into `docs/prd.md` as FR/RE/EX/NFR text.
- `docs/implementation-ledger.md` continues to hold status and verification evidence.
- Divergences from the PRD still get a record under `docs/decisions/`.

---

## 8. Change ladder

```
C (cleanup)  C1 remove templates   (do first, unblocks A1)

A (engine)   A0 spike -> A1 env -> A2 backend -> A3 API index ---------------\
                                                                              >-- J1 charters -> J2 setting
B (planning) B0 decision -> B1 .tex -> B2 package -> B3 scenes ->            /
             B4 interview -> B5 continuity -> B6 staleness -----------------/
```

A and B touch disjoint files and run in parallel. J1 is the single charter rewrite the
whole ordering exists to protect.

---

### C1 — Remove the template system

Run this first. It unblocks A1 by removing the `MANIM_VERSION` pins that would otherwise
break on the engine switch.

```bash
openspec new change remove-template-system --goal "Retire the project template library and the global reference template catalog, including their Manim-version-pinned descriptors, Tauri commands and planning inputs"
```

**Touches:** `template_library.rs` (665 lines), `reference_template_library.rs` (352 lines),
~8 Tauri commands in `lib.rs`, `template_validation.py`, template references in
`composer.py` and `charters/07-manim-scene-composer.md`, the Templates UI surface,
`schemas/template.schema.json` and `schemas/template-library.schema.json`.

**Retires:** FR-089, FR-090, FR-091, and the Templates portion of FR-092. Needs a decision
record under `docs/decisions/`.

**Done when:** no module references `MANIM_VERSION` through a template descriptor; the
`@reference:<templateId>` token path is gone from the planning composer.

---

### A0 — ManimGX spike (no OpenSpec change)

Throwaway. Do not write a spec for it. Its job is to kill the track cheaply if ManimGX
cannot handle the content.

| # | Gate | Status |
|---|---|---|
| 1 | Curriculum math typesets through `MathTex` | **PASSED** 2026-10-19 (§2.5) |
| 2 | Port `examples/basic-circle/scene.py`, record construct coverage | **PASSED** 2026-10-20 — 82/82 constructs, 100%, no unsupported construct (§2.10) |
| 3 | `manimgx inspect` catches overlap/off-frame, exit code confirmed | **PASSED** 2026-10-19 (§2.6), exit codes re-confirmed 2026-10-20 (§2.11) |
| 4 | `ty` catches a misspelled keyword statically | **PASSED** 2026-10-20 — all three defect classes, exit 1, 0.57 s (§2.11) |
| 5 | One frame renders **on the client's machine**, inside his VM | **not run. ASSUMED to pass** by decision 2026-10-20 — no longer blocking A1 (§2.14) |
| 6 | Export-resolution (720p/1080p) render completes | **PASSED** 2026-10-20 — 1080p60 at 0.44x realtime (§2.12) |

**Five of six passed. Gate 5 was not run and is assumed to pass by decision (§2.14), so A1
is unblocked.** The development machine is native Windows with a discrete GPU and proves
nothing about a virtualized guest on a Mac (§4); that remains true, and the assumption does
not make it false. What carries the risk instead is the ManimCE device-probe fallback in A1
and the macOS build in §4.

Two results change what A1 and A2 must specify, beyond confirming the track: `ty` is a
**separate** pinned install rather than part of the ManimGX package set (§2.9, closing §11
question 6), and provisioning must keep the runtime root short because `uv pip install`
fails on a long Windows path with a misleading "path not found" (§2.9).

Gate 2's 100% is a floor, not a coverage claim about ManimGX — the five scenes exercise none
of the renamed CE spellings and C1 deletes four of them. §10's "no published list of
unsupported ManimGX classes" row stays open; see §2.10.

Results recorded in `docs/implementation-ledger.md` ("A0 spike — ManimGX engine viability").

---

### A1 — Per-engine runtime environment

```bash
openspec new change add-manimgx-runtime-environment --goal "Provision the managed Python runtime per engine under runtime/envs/<engineId>, defaulting to manimgx, probing the GPU at install time and falling back to a provisioned manim-ce environment when no usable device is found"
```

**Touches:** `python_runtime.rs` (`managed_python`, `candidates`, `RUNTIME_PACKAGES`,
`REQUIRED_MODULES`, `MANIM_VERSION` -> `ENGINE_ID`/`ENGINE_VERSION`, the setup stepper
events, `UV_HTTP_TIMEOUT` per §2.2), `dependency_check.py` (drop the LaTeX probe for the
ManimGX path, swap the Manim probe), `agent_manager.rs:604` interpreter resolution.

**Install-time GPU probe.** Attempt a one-frame ManimGX render during provisioning. A
machine with no usable D3D12 device must fail **at install, with a clear message**, never
silently at first render. On failure, provision `manim-ce` and record which engine is
active.

**Done when:** a clean machine provisions `runtime/envs/manimgx/` with no LaTeX
distribution, the setup stepper reports the probe result accurately, and a simulated probe
failure provisions and activates `manim-ce` instead.

---

### A2 — ManimGX render backend and static gate

```bash
openspec new change add-manimgx-render-backend --goal "Render and export through the manimgx CLI with engine identity in the preview cache key, UTF-8 forced in the subprocess env, and the runtime keyword-surface probe replaced by ManimGX static types checked by ty"
```

**Touches:** `engine.py:239` `build_manim_command` (argv; `-r`/`--fps` replace `-ql`/`-qh`;
**`PYTHONUTF8=1` in the subprocess env** per §2.7), `engine.py:450` cache identity,
`engine.py:296` error-string mapping, `static_gate.py` (type stage mypy -> ty;
`TEMPLATE_IMPORT_ALLOWLIST`, import-origin and warmup-probe strings move from `manim` to
`manimgx`), **delete `keyword_surface.py`** and `test_keyword_surface.py`.

**Exit-code semantics to encode** (§2.6): `inspect` exits 1 when layout problems exist;
`render` exits 0 and prints the same problems. Decide whether `inspect` runs as a
pre-render gate, a post-render warning channel, or both, and record it.

**Why the surface is deleted, not ported:** `keyword_surface.py` admits only classes that
raise `TypeError` on an unknown keyword. ManimGX documents the opposite — *"most mobjects
and animations silently ignore keywords they don't accept"* — so the probe would admit
nothing and produce an empty surface. ManimGX ships static types instead, so the checker
covers unknown names, unsupported keywords and wrong argument types before render. Net
reduction in code, and it retires the `logging.getLogger("manim")` muting at
`keyword_surface.py:450` along with the stdout-corruption hazard behind it.

**Done when:** a scene renders end to end through ManimGX at 480p preview and at export
resolution; `ty` blocks a misspelled keyword before the render queue is reached; no
mojibake reaches the JSONL stream.

---

### A3 — ManimGX API retrieval index

Load-bearing, not an enhancement. See §5.4.

```bash
openspec new change add-manimgx-api-retrieval-index --goal "Index the pinned ManimGX API documentation with the existing BM25S retrieval and serve the composer per-scene API slices as citable evidence"
```

**Touches:** the Phase 5A.1 retrieval path, `schemas/retrieval-evidence.schema.json`,
`composer.py` prompt assembly.

**Source:** `https://manimgx.academa.ai/llms-full.txt`, 2.47 MB, roughly 600k tokens — far
past any context window, which is why it must be retrieved rather than inlined. Pin the
snapshot alongside `ENGINE_VERSION` and re-index on upgrade.

**Done when:** a composition run cites retrieved ManimGX API evidence, and a scene composed
with the index uses no retired ManimCE name.

---

### B0 — Amend Decision 0003

```bash
openspec new change amend-planning-scope-decision --goal "Record the decision to re-scope the five educational artifacts and the educational gate from task scope to project scope, superseding Decision 0003 on stage ownership and gate placement"
```

Documentation only. **Blocks B2.** Without it the rest of track B is unmergeable by the
repository's own rules.

---

### B1 — Project-scoped optional LaTeX source

```bash
openspec new change add-project-scoped-latex-source --goal "Attach and approve the curriculum LaTeX source at project creation instead of per scene task, optional and skippable, with one project-wide citation ID space"
```

**Touches:** `latex_source.rs` (already does checksum, verify and the 2 MB cap — it just
needs to hang off the project record), `project_manager.rs:172` `latex_source_ref` moves
from the task request to the project record, `project.schema.json`,
`scene-task.schema.json`, project-creation UI.

**Pattern to copy:** FR-108. Offered at creation, skippable, completable later, hashed copy
into project-owned storage, frontend never retains the original path.

**Quality floor to specify:** without a `.tex` every claim cites `SRC_PROMPT`. Today a weak
prompt-only plan damages one scene; project-scoped it damages every scene in the project.
Require **either** an attached `.tex` **or** a completed project interview before the
project educational gate can be approved.

---

### B2 — Project educational package

The largest change in the ladder.

```bash
openspec new change add-project-educational-package --goal "Bootstrap intent-brief, source-pack, knowledge-map, curriculum and math-dossier once per project behind a single project educational gate, reused by every scene task"
```

**Touches:** `sol.py` (`build_checkpoint_prompt`, the artifact chain, `project_manim_version`
and `stamp_scene_spec_manim_version` at 1006/1016/1198), charters 01-04 and their manifest
hashes, the five artifact schemas, `planning-artifact.schema.json`, Rust revision and gate
persistence in `project_manager.rs`.

**Must include the B6 lineage field** — every scene-spec records which curriculum acts it
descends from. Adding it later is a migration.

**Done when:** a second scene in the same project consumes the approved project package
without re-running charters 01-04.

---

### B3 — Curriculum emits the scene breakdown

```bash
openspec new change add-curriculum-scene-breakdown --goal "Let the approved project curriculum emit the ordered scene list and allocate the agreed project duration across scenes"
```

**Touches:** `charters/03-curriculum-architect.md`, `curriculum.schema.json`, scene-task
creation in `project_manager.rs`.

**Watch:** `durationSeconds` is frozen per task at 5-60 seconds today. A project total
exceeds that. Every validator asserting the 5-60 range needs auditing. Charter 03 already
has a known weakness making acts sum to the target duration; a larger budget split across
more scenes makes that harder, not easier.

---

### B4 — Split the interview

```bash
openspec new change add-project-scoped-interview --goal "Split the plan-mode interview into a project-level educational interview and a per-scene production interview"
```

**Touches:** `build_interview_prompt` in `sol.py`, `planning-interview.schema.json`,
`PLANNING_PROMPT_VERSION`.

**Split:** `intent` + total duration + lesson arc + scope-out go to the project interview.
`phases`, `areas`, `motion-lifecycle` stay per scene.

---

### B5 — Scene continuity contract

```bash
openspec new change add-scene-continuity-contract --goal "Carry entry and exit canvas state between consecutive scenes so storyboards compose into one continuous lesson"
```

**Touches:** `scene-spec.schema.json` (`entryState` / `exitState` fields),
`charters/05-visual-language-director.md`, `charters/06-scene-specification-composer.md`.

Fields on an existing artifact, not a ninth artifact — stays inside Decision 0003.

Without this, project-scoping fixes the pedagogy and still cuts hard between every scene.

---

### B6 — Lineage-scoped staleness

Ships last. **Sketch its `design.md` first**, before B2.

```bash
openspec new change add-lineage-scoped-staleness --goal "Scope gate revocation and staleness to the edited act's descendants instead of every scene in the project"
```

**The problem:** project curriculum act 9 is edited; scenes 1-8 were approved against the
unedited curriculum. Blanket revocation is correct and unusable at twelve scenes. Lineage
revocation is usable but requires every scene-spec to record which acts it descends from —
**a field that must exist from B2, not be bolted on here.** That dependency is why the
design is written early even though the change ships late.

Write the design file by hand at `openspec/changes/add-lineage-scoped-staleness/design.md`
as soon as B2 starts, then:

```bash
openspec validate add-lineage-scoped-staleness --strict
```

---

### J1 — ManimGX charters

Runs after A3 and B5.

```bash
openspec new change rewrite-charters-for-manimgx --goal "Rewrite charters 05, 06 and 07 for project-scoped planning and ManimGX semantics, and re-hash the charter and composer manifests"
```

**ManimGX semantics the charters must encode** — these are behavioural, not renames:

- `.animate` applies its method calls **when the animation starts**, not when created
- inside a `Succession`, each `.animate` starts where the previous one ended
- simultaneous animations on the same mobject **add** their movements
- rotation moves the mobject as one rigid piece about one point
- updaters receive exact elapsed time and run frame-rate independently
- `MovingCameraScene` -> `Scene`; `ApplyMethod`/`ScaleInPlace`/`FadeToColor` -> `.animate`;
  `arrange_submobjects` -> `arrange`; `PGroup` -> `Group`; `get_edge_center(UP)` -> `get_top()`
- `VGroup` and `Group` are the same class; `c2p` and `coords_to_point` are both kept
- 9:16 frame is 8 units **wide** and ~14.2 high, where ManimCE gives 4.5 wide
- `self.say(...)` replaces the voiceover context manager
- `next_section()` replaces `next_slide()`; `add_subcaption` writes subtitle files
- all names live at the package top level; ManimCE submodule paths do not exist

Charter 05's motion recipes (continuous tracing, parameter morphing, progressive
accumulation, field reconfiguration, object transfer, cause-effect transformation) were
written against ManimCE timing and need re-grounding. **This is where animation quality is
won or lost.**

Charters keep pedagogy and technique. API facts come from A3's index, not from charter
prose.

---

### J2 — Engine selection setting (deferred)

Not part of this migration. Recorded so the directory shape is not re-litigated later.

```bash
openspec new change add-engine-selection-setting --goal "Expose engine selection in settings, let the user override the device-probe result and surface the GPL-3 notice for the manimgx wheel"
```

---

## 9. Per-change working loop

For each change id, in order:

Show what artifact is expected next.

```bash
openspec status --change <change-id>
```

Print the instructions for producing it.

```bash
openspec instructions artifact --change <change-id>
```

Write `proposal.md`, `tasks.md`, `specs/` deltas, and `design.md` where the *how* is
contested (B2 and B6 at minimum). Delta headers are
`## ADDED Requirements` / `## MODIFIED Requirements` / `## REMOVED Requirements`, each with
`### Requirement: <name>` and `#### Scenario: <name>` using WHEN/THEN bullets.

Validate strictly. Nothing proceeds on a failing validate.

```bash
openspec validate <change-id> --strict
```

Review the requirement diff before implementing.

```bash
openspec show <change-id> --diff
```

Implement, then absorb the delta into `docs/prd.md`, update
`docs/implementation-ledger.md` with evidence, and archive.

```bash
openspec archive <change-id>
```

### Housekeeping

```bash
openspec list --changes
```

```bash
openspec validate --all --strict --report findings
```

```bash
openspec view
```

---

## 10. Risk register

| Risk | Likelihood | Mitigation |
|---|---|---|
| ~~Curriculum `.tex` math does not convert to Typst~~ | **retired** | Measured 2026-10-19, §2.5 |
| Client's VM exposes no usable D3D12 device | **occurred** (device probe failed in the guest) | Native Intel macOS build, Decision 0054. Remaining: ManimGX on Iris Plus 655 / Metal is unmeasured until gate 5 runs natively on the MacBook |
| ~~Apple Silicon client, no `win_arm64` wheel~~ | **retired** | Client's Mac is Intel (Decision 0054). Apple Silicon builds deferred |
| ManimGX `0.1.1` churn or abandonment | medium | Pin exactly. ManimCE stays provisionable |
| GPL-3 wheel in the shipped installer | certain | Settle the licensing position before A1 |
| Composer writes ManimCE code it hallucinates | **certain without A3** | No model knows ManimGX (§5.4). A3 before J1 |
| Silently-ignored keywords hide bad API | **confirmed, measured** | `ty` static stage (A2). Reproduced 2026-10-20: `colour=` renders exit 0 with no blue pixels (§2.11). Runtime probing cannot catch it |
| Long Windows runtime path breaks provisioning | **observed** | Keep the runtime root short; `MAX_PATH` reports as "path not found" (§2.9) |
| Mojibake corrupts the strict-UTF-8 JSONL stream | certain if unhandled | `PYTHONUTF8=1` in the subprocess env (§2.7) |
| Provisioning download timeouts | observed | Raise `UV_HTTP_TIMEOUT` (§2.2) |
| Staleness blast radius unusable at scale | high | B6 design written before B2 so the lineage field exists early |
| Project gate too heavy to review honestly | high | Needs partial approval or per-act revise, or users will rubber-stamp it |
| Codex context limit on project-scoped educational call | medium | Retrieval excerpt cap is 24k characters today; BM25S becomes load-bearing |
| Charter 03 duration arithmetic degrades | medium | Already a known weakness; larger budgets make it worse. Watch in evals |
| Existing ManimCE projects stop rendering | high | Fallback env keeps them renderable; confirm in A1 |
| Migration of existing task-scoped artifacts | high | **Open question — decide in B2, not later** |
| No published list of unsupported ManimGX classes | medium | A0 gate 2 coverage pass is the only measurement available |

### Acceptance debt

The ledger shows Phase 5A.1, Phase 8 and Decisions 0026/0027/0029/0031/0032/0033 as
*"Implemented locally; automatically verified; native acceptance pending."* The static gate
(Decision 0034) just entered the same state. This migration adds two more tracks on top of
that backlog. Consider closing native acceptance on at least Phase 8 and the static gate
before J1.

---

## 11. Open questions

1. ~~**Which Mac does the client have?**~~ **Answered 2026-11-23 (Decision 0054):** Intel
   (2019 MacBook Pro, Iris Plus 655). A0 gate 5 now runs natively on macOS, not in the VM.
2. ~~**macOS build.**~~ **Answered 2026-11-23 (Decision 0054):** yes — a native Intel
   `x86_64-apple-darwin` build, unsigned and not notarized; Apple Silicon deferred.
   Distribution stays blocked by question 3 (Decision 0036).
3. **Licensing.** Is GPL-3.0-or-later acceptable for the distributed application? Blocks A1.
4. **Fallback visibility.** When the device probe falls back to ManimCE, is the user told,
   and does it change what the composer may emit? Decide in A1.
5. **`inspect` placement.** Pre-render gate, post-render warning, or both? Decide in A2.
6. ~~**`ty` as a dependency.**~~ **Answered 2026-10-20 (§2.9):** separate. `manimgx==0.1.1`
   does not depend on `ty` and installs no `ty` binary. `ty==0.0.89` is pinned as its own
   entry in the ManimGX package set: **A1 provisions and verifies it, A2 consumes it.**
7. **Migration.** Do existing projects with task-scoped artifacts get migrated, or do the
   two shapes coexist? Decide in B2.
8. **Project gate granularity.** All-or-nothing, or per-act approval?
9. **Python version.** Runtime pins 3.13; ManimGX docs recommend 3.14. Stay or move?
10. **Templates.** Confirmed removed. Any future replacement is a new change, not a restore.
