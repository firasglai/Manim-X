# Design

## Context

The shell is `App.tsx` with component styles in `App.css` (1,126 lines, 785 hex values, two stacked `body` rules and repeated overrides of the same classes). Tailwind 4 without Preflight, `@ui-sdk/react` and Radix are already used in the composer, Settings and review cards through `--evs-*` variables under `[data-evs-theme]`. `useSettingsTheme` stores `dark`, `light` or `system` in `localStorage` under `evs.settings.theme`, but only Settings reads it.

Visual reference: the owner's mockup. The owner's written brief wins where they differ. See proposal.md for scope, the action list and owner decisions.

## Goals / Non-Goals

**Goals:** one token system, three looks, the new layout, every existing action.

**Non-Goals:** new editing features, AI actions in the editor, a timeline library, chapter data, changes to Rust, Python, schemas, the CSP or the HTML preview sandbox, and rewriting timeline logic.

## Decisions

### 1. Two token groups, resolved by a surface attribute

`<html>` carries `data-chrome="dark|light"` and `data-editor="dark|light"`. The app always sets both to the same value (owner, 2026-12-28; see Decision 0068). Each group defines raw variables (`--chrome-*`, `--editor-*`).

Components never read the raw variables. They read the existing semantic names (`--evs-bg`, `--evs-surface`, `--evs-fg` and so on), which `[data-surface="chrome"]` and `[data-surface="editor"]` map to one group. The app root is `chrome`; the main editor region is `editor`. This keeps the current Tailwind colour names and `--ui-*` mapping working, so there is still one styling system.

Popovers, menus, selects and tooltips render at the end of `<body>`, outside their surface. Each popup wrapper in `components/ui` therefore sets `data-surface` on its own content, taken from a small React context. This keeps a menu on the greys of the region that opened it.

*Rejected:* a single `data-theme` with one palette per theme, because the two regions use different greys. *Rejected:* `light-dark()`, because it follows one colour scheme per element and hides which group a component uses.

### 2. Theme preference

Choices are `light`, `dark` and `system`. The storage key stays `evs.settings.theme`. The old hook writes only when the user picks a theme, so any stored value is a real choice and is kept. No value, an unknown value or blocked storage gives Dark. System resolves to Light or Dark, never Studio, and follows OS changes while the app is open.

`useSettingsTheme` becomes a small Zustand store, `theme/themeStore.ts`, matching the other stores. The Toaster, Monaco and the waveform canvas read the resolved theme from it. Changing theme never remounts the workspace, so prompts, playback and edits survive.

### 3. No flash at startup

`index.html` loads `/theme-boot.js`, a small blocking classic script in `<head>`, before the stylesheet and app. It reads the preference and sets both attributes and `color-scheme`. The CSP has no `script-src`, so `default-src 'self'` applies: a same-origin file is allowed and an inline script is not. The token stylesheet is linked from `index.html`, so the first frame has the right background in dev and in production.

The boot script repeats the resolve logic in `themeStore.ts`. A test runs both over every stored value and OS setting and requires the same result.

*Rejected:* setting the theme in `main.tsx`; it loads as a deferred module after the first paint.

### 4. Fonts

Variable `woff2` files for Schibsted Grotesk and Inter (both SIL OFL 1.1) go in `apps/desktop/src/assets/fonts/` with their `OFL.txt`, and are listed in `NOTICE`. They come from the fonts' official repositories; the source URL, version and SHA-256 are recorded beside them. Vite serves them from the app origin, which `font-src 'self'` allows. The subset must cover French accents, Greek and common maths symbols; missing glyphs fall back to the system font. No npm font package is added.

### 5. CSS structure

`App.css` is split by surface into files under `src/styles/` (`tokens.css`, `shell.css`, `chat.css`, `editor.css`, `gates.css`). Each work step moves the rules it touches, replaces hex values with tokens and deletes rules that no longer match anything. The later duplicate of a rule is the one in effect today, so it is the one kept. When a step is complete, a test fails if its files contain a hex colour outside `tokens.css`.

Two kinds of colour are content, not theme, and stay literal: the black background behind video, and preset or scene colours shown as swatches.

Seven components are never rendered by the app (`AppHeader`, `InspectorPanel`, `PlanningWorkspace`, `ProjectBar`, `SceneSidebar`, `StudioTabs`, `TimelinePanel`). They are left alone; removing them is separate work.

### 6. Sidebar tree

`ProjectSidebar` keeps its props and sorting. A pure function, `buildSidebarTree`, turns them into nested nodes with a `kind` (`project`, `plan`, `scene`, `draft`). H6 can add `chapter`, `lesson` and `exercise` kinds without changing how nodes are drawn. The tree uses nested lists with disclosure buttons (`aria-expanded`), as today.

*Rejected:* `role="tree"`. It needs its own arrow-key model and does not allow the Play and "..." buttons inside rows.

"..." buttons are always in the tab order. They appear on row hover, on row focus, on the active row and while their menu is open. Menus use `@ui-sdk/react/menu`.

Scene status text comes from the scene record: Not rendered, Edited, Queued, Rendering, Ready, Failed, Cancelled. A running AI task shows as Working. Status is given as text for assistive technology, not by colour alone.

Search matches project names and paths in recents, and scene and draft titles in the open project. It works on data already in memory.

### 7. Chat input

`EditWorkspace` keeps the conversation, the input logic and the request-building code. The home screen is its empty state, including when no project is open, so there is one input and no second copy to drift. The request sent to `startSceneTask` does not change.

The + button opens a popover panel rather than a menu, because it contains selects and segmented controls. The controls inside keep their accessible names. The Models selector lists the existing models, with reasoning effort below the list.

The Send button changes shape with a container query: pill when wide, round icon when narrow. Its accessible name stays the same.

### 8. Sending without a project

Send is enabled when there is text. It opens a dialog with Create project, Open project and Cancel. The draft lives in a small store outside `EditWorkspace`, because opening a project remounts that component. After a project opens, the app shows a new scene chat with the text in the input. **It is not sent automatically**: opening a project can bring its own plan, style and default engine, and the user should see those first. Cancelling at any point leaves the text in place. LaTeX attachment stays disabled until a project is open because the approval is stored in the project.

### 9. Editor

`SequenceWorkspace` keeps its state, effects and pointer logic. Only its markup and classes are rearranged:

- **Top bar:** Back to chat, project name, Export, "..." (Render preview, Final video, Show in folder).
- **Canvas:** a box sized to the project's aspect ratio that fits the space, with the video inside using `object-fit: contain`.
- **Transport:** play, step, timecode, scrub, volume, fullscreen, timeline zoom. The scrub control stays because FR-120 requires it, although the mockup omits it.
- **Timeline:** ruler, scene clips, soundtrack, playhead, transition gutters.
- **Right panel:** Styles only. It reuses `ProjectPresetPicker` logic with the latest Project plan task.

The editor contains no control that starts an AI task. Rendering and export are local jobs and stay. *Rejected:* the chat input drawn in the mockup's right panel, because the owner wants this step to be manual and every AI request needs a plan or code review that belongs in the chat.

Opening the editor collapses the sidebar to the rail and leaving restores the previous state. The user can expand it while editing. Decision 0068 records this because PRD 8.8 says the sidebar stays.

The waveform canvas reads its colours from tokens and redraws when the theme changes.

### 10. Sizes

At 980x660 the main editor or chat area gives up the remaining 44px.

| Region | 1440x900 | 1024x680 |
| --- | --- | --- |
| Sidebar, expanded / rail | 260 / 40 | 260 / 40 |
| Editor right panel | 300 | 264 |
| Main editor, rail / expanded | 1100 / 880 | 720 / 500 |
| Chat and Preview, sidebar expanded | about 700 + 480 | about 400 + 364 |

At 500px the transport wraps to two rows; nothing is hidden or clipped.

### 11. Motion

Transitions last 120-180ms and use opacity or transform. With `prefers-reduced-motion: reduce` they are off, and spinners become a static "working" state with text.

## Risks / Trade-offs

- **Losing an action while moving controls** -> the action table in proposal.md is checked item by item in task 6.1, in the real app where possible.
- **CSS order.** `App.css` relies on later rules overriding earlier ones -> move one surface at a time and compare screenshots after each step.
- **Popups in the wrong group** -> one test per popup type checks its `data-surface`.
- **Rebuilding the input could change a request** -> existing request assertions stay unchanged and must pass.
- **The window itself may flash** before the webview paints, which page code cannot control. This is checked in the real app and reported.
- **Input borders are low contrast** (1.2:1 to 1.4:1) in the supplied palette. The input is still identified by its text, its fill and a strong focus ring.

## Migration

No project or settings data changes. An existing saved theme now applies to the whole app: a user who had chosen Light in Settings will see a light app. To go back, revert the frontend; an older build reads an unknown `studio` value as Dark.
