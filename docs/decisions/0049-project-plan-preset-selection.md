# 0049: Select the project's visual preset in Project plan

Date: 2026-11-18

Status: Implemented locally; automated checks passed; native/live acceptance pending.

Affected requirements: FR-083 through FR-088, FR-096, FR-097, FR-129, RE-07 and RE-11.

## User flow

The Project plan conversation asks which visual style to use through two
application-owned preview cards: Dark grid and Light graph paper. The choice is
persisted on that plan task as a draft. A new plan without an existing project
style must choose before approval. Approving the plan activates its educational
package and chosen project style together in project.json. The two artifacts
remain independent: revising educational content does not reset the style.

An approved current project plan can select a different style and explicitly
Apply project style without regenerating the educational package. Existing
scenes are never rewritten. FR-087/FR-088's mismatch and export acknowledgement
remain in force. Scene chats display the exact inherited style, with no picker.
Selection is project-local, not a saved application preference.

## Contract and boundary

This implements the integration deferred by Decision 0048. It amends Decision
0047's statement that a project plan never carries a theme: it now carries a
separate application-owned preset draft, never a model-generated style artifact.
The five educational artifacts and their approval set remain unchanged.
FR-084's bootstrap remains available for legacy projects/tasks; a selected
preset instead activates a human-approved project style before the first scene.
Scene production gates still approve their storyboard and scene specification.

The existing immutable style-charter content gains optional visualPreset data:
package ID/version/manifest hash, name, project-relative background and hash,
render recipe and generation rules. Thus the style reference already frozen in
each task and accepted scene also freezes the entire preset contract. No new
application-global setting or project schema migration is needed. Unknown/legacy
styles without the optional data continue to work.

The trusted host embeds the two data packages, verifies their manifest hashes
for every runtime file and copies only the selected background beneath a
content-addressed project asset directory. Frontend mutations take task/preset
IDs only. A stale style reference rejects application of an older draft. Files
remain inside the project after path resolution; imported evidence frames and
reference MP4s are not shipped to the renderer.

## Planning and rendering

New scene tasks reuse the exact immutable project style. Production
materialization binds the required background asset before hashing the scene
specification. Both planning and composition receive preset rules; code-only
follow-ups and repairs preserve the frozen source style. Acceptance records the
task's style reference, even if another project style has since become active.

The render controller resolves the scene's own style revision, verifies its
content hash and the background's bytes, and stages only that background into
the isolated job directory before cache lookup or subprocess launch. Preview
and export share this controller. The persistent agent never imports scene code
or an engine to do this. Projects render with their copied assets after moving
to another machine; they do not consult the application's current preset pack.

## Limits and acceptance

The original assets remain still opening plates and the font matches remain
inferred. This change does not certify exact visual cloning, provide missing
font installation, add image attachments or introduce a visual critic.

Native acceptance: start a project plan with a supported source attachment;
choose a card; approve; create two scenes; verify inherited style/resource and
rendered background; reopen/move the project; confirm a second project has an
independent selection; change style and confirm existing scenes retain their
original reference and export requires the existing mismatch acknowledgement.
Live generated visual quality and rebuilt native desktop layout remain open.

Prompt provenance advances to phase5-v13-project-preset,
phase7-v16-project-preset (CE) and phase7-v17-gx-project-preset (GX). Historical
proposal versions remain valid in the schema; the composer's charter document
and its hash are unchanged. The manifest points to the new CE prompt revision.
