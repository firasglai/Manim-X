# layout-probe Specification

## Purpose
Help teachers identify and correct HTML scene layout using measured semantic objects and selected-element AI follow-ups.

## Requirements

### Requirement: Measurements identify visible semantic objects at known scene times

During isolated HTML rendering, the application SHALL measure declared semantic objects at phase ends and declared action/key times, retaining object/area/phase IDs, scene-local time, visible bounds, effective text size and source/runtime/style identities. Measurements SHALL use normalized y-up scene coordinates after accounting for viewport scaling. Hidden or removed objects and intentional group containment SHALL NOT be reported as ordinary unwanted overlaps. Unmapped or unmeasured objects and sample-time limits SHALL be reported as incomplete coverage, never a clean inspection.

#### Scenario: A label overflows its assigned area
- **WHEN** a visible declared label exceeds its approved area at a sampled time
- **THEN** the report identifies its stable object ID, area, time and numeric overflow with the exact measured source revision

#### Scenario: Object mapping is missing
- **WHEN** a visible authored object lacks a unique semantic mapping or cannot be measured
- **THEN** the report records incomplete coverage and its reason, preserves the valid video and does not fabricate object-specific evidence

### Requirement: Visual findings guide correction without disabling export

Checks SHALL distinguish outside-frame content, wrong-area placement, unapproved overlap, unreadably small text, competing focal objects and lifecycle inconsistencies. Their versioned thresholds SHALL be inspectable and tied to the report. A visual layout finding alone SHALL NOT invalidate a successful MP4, disable Export or erase retained media. The teacher SHALL remain able to submit follow-up prompts until satisfied. Every requested correction run SHALL remain bounded to at most two automatic repairs; there SHALL be no lifetime limit of two teacher messages. Code-policy and render failures SHALL retain their independent blocking behavior.

#### Scenario: Visual warnings remain after repairs
- **WHEN** two automatic attempts do not resolve a visual overlap
- **THEN** the warnings and latest reviewable result stay visible, the teacher can send another prompt or export an otherwise valid accepted scene, and no further background repair starts by itself

#### Scenario: A selected correction introduces invalid code
- **WHEN** a requested correction violates a mandatory code policy or fails rendering
- **THEN** that result is not installed and the previous accepted source and successful preview remain recoverable regardless of the visual-warning export policy

### Requirement: A teacher can select an HTML object for an AI follow-up

A sandboxed live HTML authoring preview SHALL let the teacher pause or seek, click one visible semantic object or declared group, see its highlight/name and attach it to a normal AI edit prompt. The request SHALL freeze the scene ID, accepted source hash, object/group ID and scene-local timestamp. The AI SHALL receive the corresponding approved spec, current source, frozen style/runtime API evidence and applicable measurements. Selection SHALL NOT grant arbitrary filesystem, shell, native IPC or unrestricted DOM access. This iteration SHALL NOT provide direct dragging/resizing, and the flattened MP4 player SHALL NOT pretend to expose editable DOM objects.

#### Scenario: The teacher asks to move a selected label
- **WHEN** the teacher selects a label in the live HTML preview and submits a prompt
- **THEN** the follow-up identifies that label and time precisely and produces the ordinary reviewable source proposal without immediately changing the accepted scene

#### Scenario: A selection becomes stale
- **WHEN** its source hash changed, the object was removed or a frame sends an invalid selection message
- **THEN** the host refuses the stale or invalid selection, asks the teacher to select again as appropriate, and changes no scene

### Requirement: The preview isolates generated content from application authority

The authoring preview SHALL execute generated HTML only in a sandboxed child frame with scripts allowed, a strict application-owned content policy, no persistent storage or network, and no Tauri access. Only a bounded, validated object-selection channel SHALL communicate with the editor. Closing/reopening the preview SHALL not change accepted scene source. An overlay SHALL distinguish selected-object highlights, declared areas and measured findings from the final exported picture.

#### Scenario: Generated content attempts a native command
- **WHEN** a preview script attempts to access application IPC or send a forged selection payload
- **THEN** it cannot invoke a native operation and the editor rejects an unbound or invalid message

#### Scenario: The teacher exports with overlays visible
- **WHEN** selection or measurement overlays are enabled in the editor
- **THEN** export uses accepted scene content without editor highlights, areas or selection controls
