# studio-navigation Specification

## Purpose
Let teachers find and manage their projects, scenes and drafts from one sidebar that shows real project data and can collapse to a rail.

## Requirements

### Requirement: The sidebar shows real project data

The sidebar SHALL show, from top to bottom, the logo and collapse button, Search, New project, All projects with an expandable tree, and Settings. The tree SHALL show recent projects and, for the open project, its Project plan, scenes and draft chats. It SHALL NOT show a level or item that has no data behind it.

#### Scenario: An open project with scenes
- **WHEN** a project with Manim and HTML scenes is open and expanded
- **THEN** each scene shows its title, a Manim or HTML badge and its current status, and no scene is labelled as a video file

#### Scenario: No projects yet
- **WHEN** there are no recent projects
- **THEN** the tree shows one short message about creating or opening a project and no example items

#### Scenario: A scene render fails
- **WHEN** a scene's recorded status becomes failed
- **THEN** its row says Failed in text as well as by any colour or icon

### Requirement: Search filters what is already loaded

Search SHALL filter recent projects by name and path, and the open project's scenes and draft chats by title. It SHALL NOT read the file system or open a project.

#### Scenario: Matching a scene
- **WHEN** the user types part of a scene title from the open project
- **THEN** that scene is shown under its project even if the project was collapsed

#### Scenario: No match
- **WHEN** nothing matches
- **THEN** the tree says so and clearing the search restores the previous expanded state

### Requirement: Every existing sidebar action stays available

The sidebar SHALL keep open folder, create project, remove from Studio, project plan, new scene chat, add scene, edit source, delete scene, delete draft, open sequence and settings. Edit, delete and remove SHALL be in a row menu that works by pointer and keyboard and keeps the existing confirmations.

#### Scenario: Deleting a scene by keyboard
- **WHEN** the user focuses a scene's menu button, opens it and chooses Delete
- **THEN** the existing confirmation opens and nothing is deleted until it is confirmed

#### Scenario: Deleting a draft that is still working
- **WHEN** the user opens the menu of a draft whose AI task is running
- **THEN** Delete is unavailable and the menu says the task must be cancelled first

#### Scenario: Opening a row menu
- **WHEN** the user opens a row menu
- **THEN** the row's scene or project is not selected, expanded or collapsed

### Requirement: Collapsing the sidebar leaves a rail

Collapsing the sidebar SHALL leave a narrow rail with a control to expand it. Ctrl+B, or Cmd+B on a Mac, SHALL toggle it on every workspace screen.

#### Scenario: Collapsing from the keyboard
- **WHEN** the user presses the shortcut while focus is inside the sidebar
- **THEN** the sidebar collapses to the rail and focus moves to the expand control

#### Scenario: Other modifiers
- **WHEN** the user presses Control+B on a Mac, or the shortcut with Shift or Alt
- **THEN** the sidebar does not change
