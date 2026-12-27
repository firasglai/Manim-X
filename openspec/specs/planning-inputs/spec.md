# planning-inputs Specification

## Purpose
Defines the bounded set of inputs a planning submission carries, and establishes that the
application resolves no application-owned reference token out of the educational prompt.

## Requirements

### Requirement: The planning options surface is bounded

The planning-options panel SHALL expose video category, output language and timer context, plus the
Plan mode control. For a new scene only, the teacher SHALL also choose or visibly inherit its initial Manim/HTML engine. Existing scene follow-ups SHALL show the fixed engine as read-only and SHALL NOT offer a switch control. It SHALL NOT expose a template catalog action, a source-preview modal, or a
control that copies a reference code.

#### Scenario: Opening the planning options panel

- **WHEN** the user toggles the planning-options panel open
- **THEN** video category, output language, timer context, Plan mode and the initial engine choice for a new scene are the only controls
  present

#### Scenario: A code-only follow-up submission

- **WHEN** the scene has completed approved planning and the composer labels the submission a
  code-only follow-up
- **THEN** the submission preserves the scene category, output language and duration, and accepts
  neither a new source attachment nor any reference input

#### Scenario: An existing scene is modified
- **WHEN** the teacher opens a follow-up for an existing scene
- **THEN** the saved engine remains fixed, new source attachments retain their existing planning rules, and neither natural-language prompts nor model suggestions can override the scene engine

### Requirement: Reference tokens are not resolved

The application SHALL NOT recognise an application-owned reference token inside a planning prompt.
Text of that shape SHALL be submitted to planning verbatim as part of the educational prompt, SHALL
NOT be stripped from it, and SHALL NOT populate task metadata or any planning artifact field.

#### Scenario: A prompt contains one reference-shaped token

- **WHEN** the user submits a planning prompt containing text of the form at-reference followed by
  an identifier
- **THEN** the prompt reaches planning with that text intact, the task manifest records no
  reference template identifier, version or source hash, and no error is reported

#### Scenario: A prompt contains several reference-shaped tokens

- **WHEN** the user submits a planning prompt containing more than one such token, or one naming an
  identifier that never existed
- **THEN** the submission is accepted unchanged, no resolution is attempted, and no
  ambiguous-reference or unknown-reference error is reported

#### Scenario: Composition assembles its prompt

- **WHEN** the composer assembles a composition prompt for a scene
- **THEN** no template source, template excerpt or reference identifier is included, and the
  composer manifest it reports does not claim a template input
