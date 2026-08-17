# 0022: Conversational Plan mode before typed artifacts

Date: 2026-08-16

## Context

FR-061 required inspect-and-edit of planning artifacts before approval, but the chat dumped educational/production JSON and tables that users could not change. Sol filled missing audience, phases, areas, and motion with assumptions. FR-081 still requires inspectable artifacts and two approval gates.

## Decision

- Create and planning-required Modify default to Plan mode: Sol asks bounded clarifying questions first, then generates the eight typed artifacts from a frozen interview.
- Plan mode off keeps the previous one-shot educational then production checkpoints for evals and power users.
- Code-only follow-ups never interview (Decision 0017).
- Chat shows compact review summaries. Raw JSON and phase/area/motion tables stay inside collapsed details. Monaco remains read-only.
- Interview answers on the same task, plus one Plan-mode revise round while a gate is waiting, are the FR-061 draft-update path. They regenerate the affected suffix (FR-079) and never silently approve.

## Consequences

- A new `planningInterview` / `waitingInterview` task phase and application-owned interview contract sit outside the eight charter artifact types.
- Educational and production gates remain mandatory.
- Live evaluation continues to use Plan mode off or a skipped interview.

## Affected requirements

- FR-060
- FR-061
- FR-065
- FR-066
- FR-075
- FR-079
- FR-081
- FR-085
- FR-092
- Section 5.7
- Section 22.1
- Section 22.2
