# Decision 0001: Selective Generative Manim reuse

**Status:** Accepted  
**Date:** 2026-07-30  
**PRD references:** Sections 25-28; RE-01-RE-10; NFR-05; NFR-07

## Context

Generative Manim provides a working Flask API, LLM-provider routes, a thin Animo HTTP client, and local/cloud rendering code. Educational Video Studio is a local-first Tauri application whose persistent Python agent must own isolated render subprocesses without HTTP or cloud dependencies.

The reference reviewed for this decision is `marcelo-earth/generative-manim` at commit `2e7dd448394ff2d6ff8caad120f4dbc80185cba0` under the Apache License 2.0.

## Decision

Use the upstream project as an architectural and behavioral reference for:

- argument-array Manim process construction;
- scene-class identifier validation;
- aspect-ratio and quality presets;
- progress and error parsing ideas;
- later FFmpeg composition and AI prompt research.

Do not install or import Generative Manim as the renderer engine. Do not inherit its Flask routes, HTTP client, Azure/public media handling, Docker deployment assumptions, or LLM-provider routing in the rendering MVP.

Our engine runs `python -m manim` from the project virtual environment, creates one job directory per render, filters the child environment, validates code with Python AST, and returns local structured results.

## Consequences

- The desktop product remains local-first and transport-independent.
- Manim can be upgraded and tested independently from the upstream web API.
- Useful upstream changes can be reviewed and ported deliberately.
- Any future direct code reuse must retain the upstream license and modification notices.
