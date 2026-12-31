# Spec Delta

## MODIFIED Requirements

### Requirement: A scene is created from a title alone

Creating a scene SHALL require a title in a selected lesson and resolve its initial Manim/HTML engine from an explicit choice or the visible project default. Its lesson membership SHALL resolve through application-owned IDs, and the engine SHALL remain immutable (H2). The application
SHALL own the scene identifier, the scene directory and the starter scene content. No catalog,
template identifier, template version or source hash SHALL participate in scene creation, and no
application command SHALL accept one.

#### Scenario: Creating a scene in an open project

- **WHEN** the user supplies a scene title while a project and target lesson are open
- **THEN** the application creates one scene containing the blank starter scene content, assigns
  it an application-owned scene identifier, and returns the updated project snapshot

#### Scenario: Starter code matches the engine that renders it

- **WHEN** a project's first scene or a later Manim scene is created
- **THEN** its starter code imports the Python module of the engine selected on this computer, `manimgx` for ManimGX and `manim` for Manim CE, so it renders without an edit

#### Scenario: No catalog path is offered

- **WHEN** the user reaches any scene-creation surface
- **THEN** no template catalog, template picker or create-from-template action is presented, and
  the scene title is the only required input; an optional initial Manim/HTML choice is offered,
  falling back to the visible project default when omitted

#### Scenario: A caller supplies a template identifier

- **WHEN** a frontend or test caller invokes scene creation with a template identifier, template
  version or source hash
- **THEN** the request is rejected as an unknown command or unknown argument, no scene directory
  is created, and the project record is left unchanged

#### Scenario: The title is empty or collides with an existing scene

- **WHEN** the supplied title is empty, whitespace-only, or already names a scene in the project
- **THEN** the application rejects the request with a message naming the reason, creates no scene
  directory, and leaves the project record unchanged

#### Scenario: Initial engine choice is frozen
- **WHEN** a new scene is created with a chosen or visibly inherited engine
- **THEN** the scene stores that kind once, later edits cannot change it, and missing legacy kinds resolve to Manim

#### Scenario: Scene creation names an invalid lesson
- **WHEN** a creation request names a missing lesson or one outside the active project
- **THEN** the host rejects it before writing files and leaves all chapter/lesson records unchanged
