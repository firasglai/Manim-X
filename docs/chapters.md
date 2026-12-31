# Chapters and lessons

A project holds ordered chapters. A chapter is made from one approved `.tex` file. Each `\section` the teacher keeps
becomes a lesson, and each lesson exports one video. Exercises sit anywhere between the lessons of a chapter.
Decision: [0065](decisions/0065-chapters-lessons-and-reviewed-source-updates.md).

## Who owns what

| Record | Owns |
|---|---|
| Project | Title, render settings, one shared style, scene records, ordered chapters |
| Chapter | Approved source and its earlier revisions, approved lesson structure (chapter plan), active teaching plan, item order |
| Lesson | Its place in the source, scene order, soundtrack, export history, "source changed" mark |
| Exercise | Its own revisions and packages, listed in the item order of one chapter |

Chapters and lessons are stored inside `project.json` version 3, so one atomic file replacement commits any change to the
course. `sceneOrder` at project level is derived from the lessons, in reading order, and is checked when a project opens.
The scene, task, media and source files keep the folders and names they had before.

```text
project.json                                   version 3: chapters -> lessons -> scene order
planning/approved-sources/<checksum>.tex       exact approved copies, never changed
planning/chapters/<chapterId>/plans/0001.json  immutable approved lesson structures
planning/upgrades/                             backup of a project file from before chapters
.cache/chapters/<reviewId>.json                a review that waits for confirmation; safe to delete
```

Schemas: `chapter`, `lesson`, `chapter-plan`, `chapter-source-index`, `chapter-import-diff` and `project` version 3.

Two words are easy to confuse. The **chapter plan** is the approved list of lessons. The **teaching plan** is the
educational package (curriculum, sources, mathematics) that already existed; it now belongs to a chapter.

## Permanent IDs and source locators

Rust creates `chapter_…` and `lesson_…` IDs once. They never change and are never made from a title, line, position or
checksum. Scenes, tasks, audio and exports refer to them.

A `sectionId` is different. It is made from the source checksum, heading and lines, so it names a place in one exact file. It
is evidence, not identity. A lesson keeps its current section link and all earlier ones in `sectionHistory`. Old source copies,
citations and plans stay readable after an update.

## Add a chapter

1. Choose a `.tex` file. The app inspects it as text and shows its path, size and checksum.
2. Approve that exact file. An approved copy is stored; TeX never runs.
3. Review the sections, limits and proposed titles. Clear a section to leave it out.
4. Confirm. The host checks the review hash, checksum and stored copy again, then writes the chapter plan and the lessons.

No scene, plan approval or model call is started. An exact file can be the source of only one chapter.

## Update a chapter's source

The app compares the current approved file with a newly approved one. It shows every section of both files in one class:

| Class | Meaning |
|---|---|
| Unchanged | Same teaching content, heading and order. Formatting may differ |
| Changed | The section, or something it depends on, teaches something different |
| Moved or renamed | Same content at another position or under another heading |
| Added | No earlier section fits |
| Removed | The new file has no section for it |
| Ambiguous | More than one match is possible, or the match is not certain |

Matches are proposed from a unique `\label`, then from unique identical content, then from the heading, words and order together. The
last kind needs a clear lead over every other candidate and is never used for a heading that appears twice. Everything
uncertain is ambiguous, and the teacher must decide it.

For each new section the teacher links a lesson, creates one, or skips it. The dialog then shows the effect: lessons to
review, lessons without a section, and new lessons. Confirmation carries the review hash, the state of the chapter when
the review was made, the choices and that exact effect. The host computes the effect again and refuses if anything differs.

Cancelling, an old review or an undecided section changes nothing. A lesson whose section disappeared keeps its scenes, audio and
history and becomes unlinked. The app never deletes it. Deleting a lesson is a separate action, possible only when it has no scenes. A
lesson title follows a changed heading only when the teacher never renamed the lesson.

## When a lesson is marked "source changed"

A lesson depends on its section body and on what that section uses:

- macros it uses, directly or through other macros, and environments the file defines;
- sections it refers to with `\ref`, `\eqref` and similar commands, also from inside a macro it uses;
- everything those sections use and refer to in turn, through any number of steps. Sections that refer to each other are read once;
- text outside every section, and definition or notation blocks anywhere in the file, with the macros they use, because the reader
  cannot prove that a lesson does not rely on them.

An edit to one section, or to a macro it uses, therefore marks that lesson, the lessons that refer to it, and the lessons that refer to those.
Exercises made from those sections are marked in the same way. An edit to shared text marks every lesson of
the chapter. The review shows this before confirmation. A changed file checksum alone marks nothing.

A lesson is marked only when there is work that the change can make wrong: it has scenes, or the chapter has a teaching plan. A
marked lesson still previews and exports. New AI planning and approval for it stop until the teaching plan is written
again from the current source, or until the teacher uses **Mark as reviewed**. Nothing is regenerated automatically.

The mark freezes what the lesson was made of at that moment: the code hash of each scene, and the active teaching plan. Later source changes keep
those first values. If a later import brings back the content the lesson was made from, the mark clears only when no scene was
edited or added and no other teaching plan was approved in the meantime. Otherwise it stays until the teacher marks the lesson as reviewed.

## Normalization limits

Reader version `evs-tex-sections-1`. Its version is part of each fingerprint, so a later reader cannot silently
treat its result as equal to an earlier one.

Ignored: `%` comments and `comment` blocks, repeated spaces, single line breaks, extra blank lines, and the name of a
label. Kept: every mathematical token, the difference between a space and none, paragraph breaks, and literal text such as
`verbatim`. When the reader is not sure that an edit is only formatting, it counts as a real change.

Not read as sections:

| Note | Cause |
|---|---|
| `MACRO_HEADING` | A command, environment or hook writes the heading. Replace it with `\section{…}`; the teacher must accept the gap to continue |
| `UNREADABLE_HEADING` | A heading has no complete title in braces (at most 2,000 characters); must be accepted |
| `TOO_MANY_SECTIONS` | Only the first 128 sections are listed; must be accepted |
| `MORE_LIMITATIONS` | More than 120 notes; must be accepted |
| `NO_SECTIONS` | No readable `\section`; the file cannot become a chapter |
| `SEVERAL_CHAPTERS` | Several `\chapter` headings are read as one chapter |
| `TOO_MANY_SUBSECTIONS` | Only the first 64 scene hints of a section are listed |
| `TEXT_AFTER_DOCUMENT` | Text after `\end{document}` |
| `UNRESOLVED_REFERENCE`, `EMPTY_SECTION` | A missing label or an empty section |

Headings inside definitions are found by structure; no definition is expanded. The reader knows `\newcommand` and its variants
(`xargs` and `etoolbox` included), `\def`, `\let`, `\newenvironment`, and the `\NewDocumentCommand` family with its expandable, environment and copy
forms. For any other defining command it reports a heading whose title contains a parameter such as `#1`, or that stands inside braces
before `\begin{document}`.

A restyled heading command is not a gap. A copy such as `\let\oldsection\section` is reported only when the document uses it, and a new
`\section` is accepted when it passes its own title to that copy exactly once, directly or in one branch of a test such as `\IfBooleanTF`.
Your `\section{…}` commands are still read. A new `\section` that writes a second heading, a fixed title or another level is reported, and so is every
form the reader is not sure about.

The reader cannot see a heading that never appears as `\section` in the text, for example one built with `\csname` or
`\@startsection`, or one made by a package.

Starred headings are read like others. Subsections are hints for scenes, never lessons. `\input` and `\include` stay refused by the
existing source check, so one chapter is one file. Two edits that only change meaning through TeX category codes or conditionals are
compared as text, not as typeset output.

## Audio and export

Each lesson has its own scene order, markers, transitions, soundtrack and export. The host refuses an order that mixes lessons and an
export result that contains another lesson's scene. Two lessons may use the same recording; the file is removed only when no
lesson uses it. The exported file is named after the lesson, and each export records its `lessonId`. Manim and
HTML scenes can be mixed in one lesson. The style belongs to the project; a chapter or a lesson cannot override it.

## Fit to slot in a lesson

[Fit to slot](scene-slot-fitting.md) belongs to the lesson that holds the scene. The window sends only the scene ID; the host finds the lesson and
freezes its markers, scene order and soundtrack. A change in another lesson never makes a fit stale; a change in its own lesson does.

- An accepted fit changes the scene's code, so it counts as changed scene work for the "source changed" mark. A waiting or rejected fit does not.
- A source update changes neither the scene nor its slot, so a waiting fit can still be accepted afterwards. It then counts as work newer than the mark.
- A marked lesson can be fitted, like any code-only follow-up of an approved scene. A fit never clears the mark.
- The upgrade to chapters keeps accepted fits and their timing. A fit that was waiting for review before the upgrade is refused as stale and must be requested again.

## Projects from before chapters

An older project opens without being changed. The app shows it as Chapter 1 with Lesson 1, which holds its scene order and
audio; its exercises belong to Chapter 1. It can be edited, rendered and exported in its older format for as long as wanted. No
`.tex` is required or invented.

**Upgrade to chapters** in the sidebar stores that same structure, with the same IDs the app was already showing. It is needed before
adding a chapter, renaming or moving lessons. After confirmation the host:

1. copies the exact bytes of `project.json` to `planning/upgrades/project-v<version>-<hash>.json`;
2. writes `planning/upgrades/pending.json` with both hashes;
3. replaces `project.json` in one atomic step, reads it back and checks it;
4. removes the pending note.

No scene, media, task, source, export or exercise file is moved, rewritten or deleted. Exports made before the upgrade stay in
the history without a lesson.

If the app or computer stops during these steps, the next opening finds either the complete older file or the complete new one and
continues with it. The note is only a hint. A project that opens normally is used as it is, even when the note is damaged or could not be removed.

The backup is restored automatically in one case only: `project.json` still has exactly the bytes the upgrade wrote, and they cannot be
used. The hash of the backup is checked first and the unusable file is kept beside it. Every other file that does not open was written
later, or its origin is unknown: a file from a newer version of the app, a later save that breaks a rule, a damaged file or a missing one. Opening
then stops and changes nothing. To recover the version from before the upgrade, close the project and copy the backup named in the message to
`project.json`. It does not contain work done after the upgrade.

To return to the older format by hand, close the project and copy the backup over `project.json`. Chapters, lessons and scenes
added after the upgrade are then no longer listed, although their files stay in the folder. Versions of the app from before
chapters cannot open a version 3 project. This version names a project from a later version as such and does not change it.

The source of Chapter 1 of an upgraded project cannot be updated, because no `.tex` structure was ever approved for it. Add the
file as a new chapter instead.
