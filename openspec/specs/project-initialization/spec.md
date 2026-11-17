# project-initialization Specification

## Purpose
Defines what the application provisions when a project is created or opened, and establishes that a
project's engine-version agreement is decided by the project record alone rather than by any
bundled catalog descriptor.

## Requirements

### Requirement: Initialization provisions no template library

Creating a project SHALL provision a project root, its metadata record and its scene storage only.
The application SHALL NOT create a template library inside the project, SHALL NOT copy a bundled
template pack into it, and SHALL NOT expose a command that initializes or inventories one.

#### Scenario: Creating a new project

- **WHEN** the user creates a project through the native directory dialog
- **THEN** the project root contains the project record and scene storage and no template library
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

### Requirement: Engine-version agreement comes from the project record

A project's declared engine version SHALL be checked against the build's pinned engine version at
exactly one place, the project record. No bundled, compile-time or catalog descriptor SHALL be able
to reject work on engine-version grounds, and no engine-version mismatch SHALL be reported to the
user as a missing or empty catalog.

#### Scenario: The project declares the pinned engine version

- **WHEN** a project whose record declares the build's pinned engine version is opened
- **THEN** the project opens and planning and rendering proceed

#### Scenario: The project declares a different engine version

- **WHEN** a project whose record declares a different engine version is opened
- **THEN** the application reports exactly one mismatch, naming the version the project declares
  and the version the build requires, and attributes it to the project record
