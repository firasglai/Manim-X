# sequence-editor Specification

## Purpose
Give teachers one screen to arrange scenes, soundtrack and transitions by hand, with an accurate preview and the project style within reach.

## Requirements

### Requirement: The editor has a rail, a main area and a right panel

Opening the editor SHALL show, from left to right, the collapsed sidebar rail, the main editor and the right panel. The main editor SHALL contain a top bar, the preview canvas, the transport bar and the timeline. Leaving the editor SHALL restore the previous sidebar state.

#### Scenario: Opening and leaving
- **WHEN** the user opens the editor with the sidebar expanded and then goes back to the chat
- **THEN** the sidebar is a rail in the editor and expanded again in the chat

#### Scenario: Expanding the sidebar while editing
- **WHEN** the user expands the sidebar in the editor
- **THEN** the project tree is usable and the main editor and right panel remain unclipped

### Requirement: The preview keeps the project's shape

The canvas SHALL centre the preview at the project's aspect ratio, 16:9, 9:16 or 1:1, and fit it completely in the available space.

#### Scenario: A tall project
- **WHEN** a 9:16 project is open
- **THEN** the preview is a centred tall frame that is neither stretched nor cropped

#### Scenario: No preview is available
- **WHEN** the sequence preview is missing or fails to load
- **THEN** a frame of the same shape explains this and offers a retry

### Requirement: Existing editing behaviour is unchanged

The editor SHALL keep scene reorder, slot timing, transitions, soundtrack attach, clear and offset, waveform, coverage choices, playhead, scrubbing, timeline zoom, volume, fullscreen, preview render, final video and export, with their existing rules for when they are unavailable. It SHALL NOT show a control that does nothing.

#### Scenario: Rendering is busy
- **WHEN** a render or export is running
- **THEN** Export and Render preview are unavailable and cannot start a second job

#### Scenario: The soundtrack is too short
- **WHEN** scenes run past the soundtrack and the project blocks that case
- **THEN** Export is unavailable and the choices to hold or accept a silent tail are visible

#### Scenario: Controls from the reference design that do not exist
- **WHEN** the editor is shown
- **THEN** there is no split, trim, marker, pan, canvas zoom, undo or redo control

### Requirement: Project styles can be chosen in the editor

The right panel SHALL show the existing style presets under the title "Styles" and use the same rules as the Project plan. It SHALL NOT offer templates or change a scene that already exists.

#### Scenario: An approved plan
- **WHEN** the user selects another style on an approved Project plan
- **THEN** the style is selected but not used until the user presses Apply, and existing scenes keep theirs

#### Scenario: No Project plan
- **WHEN** the project has no Project plan
- **THEN** the panel shows the current style if there is one, explains that a plan is needed to choose, and offers to open the Project plan chat without starting an AI task

#### Scenario: The plan is working
- **WHEN** an AI task is running on the Project plan
- **THEN** the presets are visible but cannot be changed

#### Scenario: Selecting or applying fails
- **WHEN** the host rejects the choice
- **THEN** the error is shown in the panel and the previous style stays selected

### Requirement: Timeline moves work from the keyboard

Every timeline change that can be made by dragging SHALL also be possible with the keyboard: scene order, scene start and soundtrack start. The new value SHALL be announced to assistive technology and focus SHALL stay on the moved item.

#### Scenario: Reordering a scene
- **WHEN** a scene block has focus and the user presses the left or right arrow key
- **THEN** the scene moves one place, the order is saved, and the scene keeps focus

#### Scenario: Moving a scene start or the soundtrack
- **WHEN** a scene's start handle or the soundtrack has focus and the user presses an arrow key
- **THEN** it moves by 0.1 seconds, or by 1 second with Shift, and the new time is announced

### Requirement: Editing is manual

The editor SHALL NOT contain a chat input or any control that starts an AI task. AI work on scenes SHALL stay in the chat screen.

#### Scenario: Working in the editor
- **WHEN** the user reorders scenes, changes a transition, moves the soundtrack, chooses a style, renders a preview or exports
- **THEN** no AI task starts

#### Scenario: Changing a scene with AI
- **WHEN** the user goes back to the chat from the editor
- **THEN** the chat that was open before is shown with its Preview and any unsent prompt

#### Scenario: An AI task is already running
- **WHEN** the user opens the editor while an AI task started in the chat is running
- **THEN** the task continues and the editor neither cancels nor restarts it
