# 0023: User-initiated global reference video preview

Date: 2026-08-17

Status: Superseded

> **Superseded by [Decision 0039](0039-retire-the-template-systems.md) on 2026-10-20.** Ladder step C1 removed the global reference catalog and its video preview; nothing below is in force. The record is kept because it explains why the system existed and what its boundary was.

Affected requirements: FR-089, FR-092, GRT-01, GRT-02, GRT-06, RE-01, NFR-01, NFR-02, NFR-04.

## Context

FR-092 specified a Templates page with a simple immutable-source preview modal. GRT-06 forbids executing global references during browsing. The catalog therefore showed an icon placeholder and Python source. Users cannot see a representative still or play the bundled Manim scenes.

## Decision

- Listing and descriptor reads remain non-executing, ID-bounded, and available without an open project.
- Play is an explicit user action. It materializes bundled source into an application cache directory keyed by template ID and source hash, then queues the existing isolated Manim preview through the shared FIFO. It never runs scene code in the persistent agent.
- Cached MP4 and PNG files live under a short application cache path (`r/<12-char hash>/`), not the project folder. The short leaf keeps Windows Manim media paths under `MAX_PATH`. Projects do not depend on that cache.
- The source modal is replaced by a video modal. Copy `@reference:<templateId>` remains the way to attach a reference to a task. Source stays inspectable behind a collapsed control.
- Bundled PNG stills give every card a correct thumbnail before the first Play. A later successful render may replace that still with an extracted frame.
- Template preview jobs use a reserved `refpreview_` scene ID, a 300-second timeout, and never write project render records.

## Consequences

- First Play of each long reference can take minutes and occupies the one Manim subprocess.
- Play is disabled while a scene or export already owns the renderer, and when rendering dependencies are not ready.
- FR-092’s source-preview modal is no longer the primary Templates preview. Decision 0009’s split between global references and project-local templates is unchanged.
