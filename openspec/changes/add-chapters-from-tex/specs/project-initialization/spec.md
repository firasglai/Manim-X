# Spec Delta

## MODIFIED Requirements

### Requirement: Initialization provisions no template library

Creating a project SHALL provision a project root, settings/style metadata and empty chapter/lesson storage. New projects start without chapters; adding a chapter uses the approved native .tex flow. Legacy source-free projects remain openable through a virtual compatibility chapter and lesson.
The application SHALL NOT create a template library inside the project, SHALL NOT copy a bundled
template pack into it, and SHALL NOT expose a command that initializes or inventories one.

#### Scenario: Creating a new project

- **WHEN** the user creates a project through the native directory dialog
- **THEN** the project root contains the project record, empty chapter/lesson storage and no template library
  directory, and the returned project snapshot carries no template inventory

#### Scenario: Opening a project that an earlier build populated

- **WHEN** the user opens a project whose record carries a template library inventory, or whose
  root still contains a template directory written by an earlier build
- **THEN** the project opens, the inventory is ignored and is not resurfaced in the interface, no
  validation error is reported for it, and the application neither reads nor deletes the leftover
  directory

#### Scenario: A caller requests template library initialization

- **WHEN** a frontend or test caller invokes template library initialization or a template listing
- **THEN** the request is rejected as an unknown command and the project record is left unchanged

#### Scenario: A project predates chapters
- **WHEN** a legacy project is opened
- **THEN** a recoverable compatibility chapter/lesson exposes existing scenes and audio without requiring a .tex file or deleting older files
