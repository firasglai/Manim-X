# prompt-home Specification

## Purpose
Let a teacher start from a prompt, with or without a project, and never lose what they typed or any existing input option.

## Requirements

### Requirement: The home screen starts with the prompt

With an empty conversation the application SHALL show the heading "Describe your scene", the subtitle "Create anything with TE Studio" and a centred input. Once the conversation has content the input SHALL be docked at the bottom.

#### Scenario: Starting a scene
- **WHEN** the user sends the first prompt of a new scene chat
- **THEN** the conversation is shown and the input is docked at the bottom whenever it is available

#### Scenario: Planning the whole video
- **WHEN** the user opens an empty Project plan
- **THEN** the centred layout explains that the whole video is being planned instead of asking for a scene

### Requirement: Sending without a project never loses the prompt

With no project open, sending SHALL ask the user to create or open a project. The application SHALL NOT create a project without the user choosing its folder and name, and SHALL keep the prompt until it is sent or cleared by the user.

#### Scenario: Creating a project from the prompt
- **WHEN** the user sends a prompt with no project open and then creates a project
- **THEN** a new scene chat opens with the prompt in the input, not yet sent

#### Scenario: Opening a project that already has chats
- **WHEN** the user sends a prompt with no project open and then opens an existing project
- **THEN** a new scene chat opens with the prompt, and no existing chat receives it

#### Scenario: The user cancels
- **WHEN** the user cancels the question, the folder picker or the project name
- **THEN** no project is created, no AI task starts and the prompt is still in the input

#### Scenario: Creating the project fails
- **WHEN** the project cannot be created or opened
- **THEN** the error is shown and the prompt is still in the input

### Requirement: The input keeps every existing option

The input SHALL place text above a row with the + button at the left and the model selector and Send at the right. The + button SHALL open the attachments and planning options that apply to the current chat. Attached, pinned and selected items and Plan mode SHALL be visible as chips without opening the panel, and all but Plan mode SHALL be removable there.

#### Scenario: Keyboard sending
- **WHEN** the user presses Enter, or Shift+Enter
- **THEN** Enter sends when sending is possible, and Shift+Enter adds a line

#### Scenario: Options that do not apply
- **WHEN** the chat is a code-only follow-up
- **THEN** LaTeX attachment and Plan mode are not offered, and the fixed engine, language and duration are shown as fixed

#### Scenario: A narrow panel
- **WHEN** the input is too narrow for the Send label
- **THEN** Send becomes a round icon button with the same accessible name

#### Scenario: Sending is not possible
- **WHEN** the input is empty or a task is already running
- **THEN** Send is disabled, has readable text, and pressing Enter starts nothing

#### Scenario: Starting the task fails
- **WHEN** the host rejects the request
- **THEN** the error is shown beside the input and the prompt and chips are kept
