# 0020: Chat hides Manim source; review lives in the right-hand code panel

Date: 2026-08-15

## Context

FR-071 and section 22.4 require generated Manim to be reviewable and never silently replace accepted source. The previous AI Chat card embedded a side-by-side Monaco diff of the current scene versus the proposal. That made the initial conversation dense, while the right-hand Preview column already owns the Manim editor.

## Decision

- AI Chat no longer renders Manim source or a code diff for created, modified or repaired proposals.
- Chat still shows the proposal summary plus explicit Accept & render / Reject controls while `waitingCodeReview`.
- While a proposal needs review, the right-hand Manim panel displays the proposed source as "Proposed Manim code". After acceptance or rejection it returns to the accepted scene source.
- Accepted source still cannot change without those chat controls; AST validation and isolated rendering remain unchanged.

## Consequences

- Chat remains the approval surface; code inspection moves to the existing right-hand panel.
- Review is no longer a side-by-side diff inside the conversation. Users inspect the proposed file in the Manim panel, then accept or reject in chat.
- FR-071's "presented as a diff" wording is a presentation-level deviation until the PRD is amended.

## Affected requirements

- FR-071
- FR-072
- FR-080
- FR-081
- Section 9.3
- Section 22.4
