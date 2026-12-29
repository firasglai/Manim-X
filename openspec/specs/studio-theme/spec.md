# studio-theme Specification

## Purpose
Give the whole application one consistent, accessible Light, Dark or System appearance that works offline and fits the minimum window.

## Requirements

### Requirement: The theme applies to the whole application

The application SHALL offer the themes Light, Dark and System, and SHALL apply the chosen theme to every screen, dialog, menu, notification and code view. Dark SHALL be the default. Every region SHALL use the same light or dark appearance at the same time. System SHALL use Light or Dark according to the operating system.

#### Scenario: First use
- **WHEN** the application starts and no theme has been saved
- **THEN** every region, including the editor, is dark

#### Scenario: Changing the theme while working
- **WHEN** the user changes the theme with an unsent prompt, unsaved code or a playing preview
- **THEN** every visible surface changes and the prompt, code and playback position are kept

#### Scenario: The operating system changes appearance
- **WHEN** System is selected and the operating system switches between light and dark
- **THEN** the application follows without a restart

#### Scenario: Using the switch
- **WHEN** the user presses the Dark mode switch in the sidebar or its rail
- **THEN** the sidebar, chat, editor, panels and menus all change together and the choice is saved

### Requirement: A saved theme is respected

The application SHALL keep a theme the user saved before this change. It SHALL store the preference only on this computer and SHALL NOT write it to a project.

#### Scenario: A theme saved by an earlier version
- **WHEN** an earlier version saved Light, Dark or System
- **THEN** that choice is active for the whole application on first start

#### Scenario: The saved value is unusable
- **WHEN** the saved value is unknown or storage cannot be read
- **THEN** the application starts in Dark without an error

#### Scenario: The preference cannot be saved
- **WHEN** the user picks a theme and storage cannot be written
- **THEN** the theme applies for the current session and the application keeps working

### Requirement: The page never shows the wrong theme first

The application SHALL apply the theme before the page is first painted, without weakening the content security policy.

#### Scenario: Starting in Light
- **WHEN** Light is saved and the application starts
- **THEN** no dark page content is painted before the light interface

#### Scenario: Starting under the release security policy
- **WHEN** the packaged application starts
- **THEN** the theme is applied with no content security policy violation and no remote request

### Requirement: Fonts are bundled

The application SHALL ship its interface fonts and their licences and SHALL NOT request a font from the network.

#### Scenario: Offline start
- **WHEN** the computer is offline
- **THEN** the interface uses the bundled fonts, including for French accented text

#### Scenario: A character is missing from a bundled font
- **WHEN** a title contains a character the bundled font lacks
- **THEN** a system font displays that character

### Requirement: The interface is accessible in every theme

Text smaller than 24px, or smaller than 18.66px when bold, SHALL have a contrast of at least 4.5:1 with its background, and focus indicators at least 3:1. Every action SHALL be reachable and operable by keyboard with a visible focus indicator and an accessible name. Animation SHALL stop when the operating system requests reduced motion.

#### Scenario: Keyboard-only use
- **WHEN** a user moves through any screen with the keyboard
- **THEN** each control receives visible focus in a logical order and closing a dialog or menu returns focus to the control that opened it

#### Scenario: Reduced motion
- **WHEN** the operating system requests reduced motion
- **THEN** transitions and spinning indicators do not animate and running work is still described in text

### Requirement: Content fits the minimum window

At a 1024x680 window, and at the smallest window the application allows, in every theme and with the sidebar expanded or collapsed, the application SHALL NOT clip a control or require horizontal scrolling of the page.

#### Scenario: Smallest window with a tall project
- **WHEN** a 9:16 project is open in the editor at 1024x680 with the sidebar expanded
- **THEN** the full preview, transport, timeline and Styles are visible or reachable by scrolling inside their own panel
