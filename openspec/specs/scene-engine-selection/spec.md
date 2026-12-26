# scene-engine-selection Specification

## Purpose

Let teachers choose each scene's renderer once, mix scene engines within a lesson, and keep existing scene identities stable.

## Requirements

### Requirement: Engine choice is fixed when a scene is created

A new scene SHALL record exactly one engine kind, Manim or HTML, chosen explicitly or inherited from the project default shown at creation. That choice SHALL remain immutable for that scene. Changing the project default SHALL affect only later scenes. A lesson SHALL allow independently chosen engines in successive scenes. No switch-engine action or cross-engine regeneration of an existing scene SHALL be offered. A legacy scene without an engine kind SHALL be interpreted as Manim without rewriting its source.

#### Scenario: A lesson mixes engines
- **WHEN** a teacher creates one Manim scene and then chooses HTML for a new scene in the same lesson
- **THEN** both retain their initial engines and are rendered in the lesson's chosen order

#### Scenario: A caller tries to change an existing engine
- **WHEN** a saved scene or a continuation request names a different engine from that scene's recorded kind
- **THEN** the host rejects the mismatch, leaves source and media unchanged and directs the teacher to create a separate scene

### Requirement: Scene engine kind is distinct from the machine's Manim runtime

Manim scenes SHALL use the host-verified ManimGX runtime or the explicitly activated ManimCE machine fallback under Decision 0053. HTML scenes SHALL use the verified HTML runtime and browser identity. A renderer failure SHALL NOT change either choice. A task SHALL freeze the scene kind and verified renderer identity rather than infer them from model output or filename.

#### Scenario: Manim fallback is active
- **WHEN** an HTML scene and a Manim scene are rendered on a machine with an explicitly activated CE fallback
- **THEN** the HTML scene uses its verified HTML renderer and the compatible Manim scene uses CE, without offering CE as a third scene kind

#### Scenario: A required runtime is unavailable
- **WHEN** the runtime for the requested scene kind is unavailable
- **THEN** the request returns actionable dependency guidance without switching engines or replacing its retained preview
