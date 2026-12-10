# 0055: Owner-authorized v1.1.5 tag and draft build

Date: 2026-12-10

Status: Accepted for this release's tag and draft build only.

Affected: PRD sections 17.3 and 17.4; release verification for FR-001,
FR-002, FR-005 and FR-094. Related: Decisions 0036, 0040 and 0054.

## Context and decision

After being told that Decision 0036 remains open and restricts release tagging
and distribution, the application owner explicitly requested the version bump,
commit, tag and authenticated GitHub release workflow for the current fixes.

This instruction authorizes preparing 1.1.5, pushing the annotated v1.1.5 tag,
and running the existing checked workflow to create a draft in
firasglai/Manim-X-releases. It is a narrow exception to the recorded no-tag
instruction. The workflow must retain its checks and draft-only publication.

This record does not select a licensing option or resolve Decision 0036. It
does not authorize public publication or delivery to the client. The draft
remains for owner review and native macOS installation/folder-opening testing;
public publication and distribution remain pending.

## Verification

The implementation ledger records version consistency, the release commit/tag,
workflow outcome and draft assets. A successful CI or installer build does not
establish native installed-app acceptance.

## 2026-12-10: Recovery build 1.1.6

Release run 48594429233 failed in Homebrew setup before macOS application
checks/building: Python 3.15 could not link an existing idle3.15 path. Windows
passed. After receiving that diagnosis, the owner requested the fix and another
build. The same authorization extends to the corrected CI/release setup and a
fresh v1.1.6 tag/draft. The v1.1.5 tag is preserved. Checks remain enabled and
the publication/distribution limits above remain in force.
