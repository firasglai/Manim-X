# Spec Delta

## MODIFIED Requirements

### Requirement: Layout problems remain post-render advisory evidence

Layout findings available from ManimGX's render diagnostics SHALL be retained as advisory
post-render evidence with the job's logs, source locations and author object names when
provided. A layout problem alone SHALL NOT turn a successful valid video into a failed
render, block export or erase a retained preview. Normal rendering SHALL NOT require an
additional inspection invocation. For Manim, no new layout-checker UI or repair loop is introduced.
HTML scenes with an approved semantic-object registry SHALL expose versioned semantic layout
measurements, overlays and selected-object follow-ups for mapped objects in a sandboxed live
authoring preview. HTML scenes without that registry SHALL remain renderable and report incomplete
layout coverage. HTML visual findings remain advisory and do not disable Export.
Teacher-requested correction runs retain the two-automatic-attempt bound and can be followed by
later teacher prompts.

#### Scenario: A rendered scene contains a reported collision

- **WHEN** ManimGX render exits 0, produces a valid video and reports intersecting objects
- **THEN** the job completes, retains the collision text and any produced storyboard under
  its job evidence, and does not interpret the collision as a runtime failure

#### Scenario: Diagnostic parsing cannot recognize a layout report

- **WHEN** a successful valid render produces layout text the application cannot interpret
- **THEN** it retains the original UTF-8 log, does not claim a clean inspection and does not
  reject the video or rerun the scene just to interpret the report

#### Scenario: An inspection fixture exits 1 because of layout

- **WHEN** acceptance testing runs an isolated inspection that exits 1 with a measured
  layout finding while the corresponding render exits 0 with a valid video
- **THEN** the render remains a success and the inspection result is classified as advisory
  layout evidence rather than a RE-09 runtime failure

#### Scenario: HTML layout warnings remain after a correction
- **WHEN** an accepted HTML scene has a valid video and unresolved visual findings
- **THEN** the teacher can review those findings, submit another ordinary follow-up, or export without treating the findings as a render failure. Selected-object follow-ups are available for objects mapped in the approved registry.
