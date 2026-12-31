# Interactive exercises

Programme H5, [Decision 0062](decisions/0062-interactive-html-exercises.md). Grading rules: [exercise grading](exercise-grading.md).
Preview isolation: [HTML live preview security](html-preview-security.md#exercise-preview-h5).

An exercise is a set of graded questions exported as a folder of ordinary web files. It works without internet, is never
part of a lesson video and never becomes an MP4. This is a teacher-facing beta.

## Write, review and approve

Open **Exercises** under the project in the sidebar. The project plan must be approved first.

1. **Choose the source.** When the approved `.tex` has `exercise`, `exercice` or `problem` blocks, select one or more
   from one file. When it has none, questions come from the approved plan and its scenes.
2. **Write the questions** with AI or by hand. The AI proposes text and answer keys only. It never writes the page.
3. **Review.** Every question shows its answer key, hint and explanation. The application checks each key and names every
   one it cannot grade reliably. Mark each question as checked.
4. **Approve and build.** The approval freezes the exact questions, keys, source and style. The application then builds the
   page from that approved version, checks it and stores it.

Each save makes a new version. Older versions, approvals and built pages are kept. A new version needs its own approval;
until then the last approved version can still be tried and exported. A change to the project style, the source, the plan or
a scene is shown as **Needs an update**. It never changes or removes approved work.

## Try and export

**Try it** opens the approved page in an isolated frame. **Start again** opens a fresh copy.

**Export folder** copies the approved page to `exports/exercises/<title>_<id>/`. Open `index.html` in a browser. Exporting
again replaces the folder only after the new copy is complete and verified. If the export fails, the previous folder stays.
A crash between the two final renames is repaired the next time the project opens. Deleting an exercise moves it to
`.trash/exercises/` and keeps its exported folder.

## What learners should know

- **Nothing is saved.** Answers and scores exist only while the page is open. Reloading starts again. The page sends
  nothing and has no accounts, analytics or results.
- **The answers are in the folder.** Grading runs on the learner's device, so the answer key is readable in the page source.
  Do not use an exercise as a test whose answers must stay secret.
- **A mathematically equal answer is accepted, whatever its form.** See the grading rules for what is supported.

## Folder contents

| File | Content |
|---|---|
| `index.html` | The questions as data, a content security policy and one fixed start line |
| `runtime/` | The adapted engine, MathJax, the grading code and their licences |
| `evs_style.css`, `assets/` | The frozen project style, with its fonts and images |

All paths are relative and all scripts are ordinary script files, so the folder works from disk without a server.

The files use standard HTML, need no native bridge and adapt to an upright phone screen, so a later mobile client could show
them in a WebView. **No mobile client or mobile WebView has been built or tested.** Tested browsers are listed in the
[implementation ledger](implementation-ledger.md).

## Storage and identity

```text
exercises/<exerciseId>/
  exercise.json                 current version, approval, accepted package, job, recent exports
  revisions/0001.json           immutable content, source and style (exercise.schema.json)
  approvals/<approvalId>.json   immutable approval of one version (exercise-approval.schema.json)
  packages/<first 16 of hash>/  immutable built page; exercise.json holds the full hash
```

A chapter lists its exercise IDs among its ordered items in `project.json`. A project from before chapters lists them in
`implicitChapter` until it is upgraded; a project without exercises has no such entry. The frontend sends
IDs and question content only; Rust owns every path. Rust checks file names, sizes and SHA-256 hashes when a page is built and
again on every preview and export, against the approval that it was built from.
