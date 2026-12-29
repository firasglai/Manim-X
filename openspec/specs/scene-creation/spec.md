# scene-creation Specification

## Purpose
Defines how a scene comes into existence inside an open project: what the user supplies, what the
application owns, and what happens to scenes that earlier builds created from a template catalog
that no longer exists.

## Requirements

### Requirement: A scene is created from a title alone

Creating a scene SHALL require a title and resolve its initial engine from an explicit Manim/HTML choice or the visible project default. The application
SHALL own the scene identifier, the scene directory and the starter scene content. No catalog,
template identifier, template version or source hash SHALL participate in scene creation, and no
application command SHALL accept one.

#### Scenario: Creating a scene in an open project

- **WHEN** the user supplies a scene title while a project is open
- **THEN** the application creates one scene containing the blank starter scene content, assigns
  it an application-owned scene identifier, and returns the updated project snapshot

#### Scenario: Starter code matches the engine that renders it

- **WHEN** a project's first scene or a later Manim scene is created
- **THEN** its starter code imports the Python module of the engine selected on this computer, `manimgx` for ManimGX and `manim` for Manim CE, so it renders without an edit

#### Scenario: No catalog path is offered

- **WHEN** the user reaches any scene-creation surface
- **THEN** no template catalog, template picker or create-from-template action is presented, and
  the only offered input is the scene title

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

### Requirement: Scenes created by earlier builds stay usable

A scene that an earlier build created from a template SHALL remain openable, editable, renderable
and exportable. The application SHALL NOT resolve, revalidate or display the template a scene
originated from, and SHALL NOT make a scene usable or unusable on the basis of template provenance
stored in the project record.

#### Scenario: Opening a project whose scenes came from templates

- **WHEN** the user opens a project whose scene records carry template provenance written by an
  earlier build
- **THEN** every scene opens, its code is editable, and it renders and exports exactly as a scene
  created from a title would, with no template provenance shown anywhere in the interface

#### Scenario: Template provenance in the record is unreadable

- **WHEN** a scene record carries template provenance that is malformed, names a template that no
  longer exists, or stamps an engine version the build does not run
- **THEN** the application ignores that provenance, opens the project, and reports no validation
  error for it
