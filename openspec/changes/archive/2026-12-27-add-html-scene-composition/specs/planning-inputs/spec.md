# Spec Delta

## MODIFIED Requirements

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
