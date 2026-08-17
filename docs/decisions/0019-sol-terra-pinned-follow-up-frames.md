# Decision 0019: Pinned Preview moments on Sol/Terra code follow-ups

Date: 2026-08-15

Affected requirements: FR-092, FR-093, FR-105-107, RE-06, RE-10, NFR-03/05/08-11; Phase 7.10.3.

## Context

FR-106 bound pin-current-frame to Gemma Visual QA so a focused eight-frame inspection could cite one exact Preview time. After an initial scene Preview exists, users still need that control in the same Sol or Terra scene chat: keep the first pinned moment, attach a second, and send a code-only follow-up without switching to Gemma.

Sending Preview frames or video to GPT-5.6 would open a new multimodal path, mix Visual QA evidence with composition, and violate the existing Sol/Terra code/planning contract.

## Decision

- Expose the same pin-current-frame control in Sol and Terra after a completed accepted Preview.
- Keep pinned timestamps on the composer until removed or submitted. Allow at most two distinct scene-local times.
- Freeze those timestamps on the code-follow-up task as `visualFocus` and supply them to Phase 7 as exact-moment locations for the change request.
- Do not extract, upload or attach PNG frames, full video or Python source to Sol or Terra.
- Leave Gemma Visual QA unchanged: it still requires one pinned moment and still sends exactly eight hashed frames.

## Consequences

Follow-up edits can name the visible moments they target without repeating planning or invoking the remote critic. Composer provenance advances to `phase7-v10-pinned-follow-up`. Fine-grained timing claims remain out of scope because the models still do not see the pixels.
