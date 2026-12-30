import { open } from "@tauri-apps/plugin-dialog";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/tauriCommands";
import { chapterRecord, lessonRecord } from "../test/course";
import type { ApprovedLatexSourceRef } from "../types/agent";
import type { ChapterImportDiff, ImportEntry, SourceIndex, SourceSection } from "../types/chapter";
import type { ProjectSnapshot } from "../types/project";
import { ChapterPlanDialog } from "./ChapterPlanDialog";
import { ChapterSourceDialog } from "./ChapterSourceDialog";

vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn() }));
vi.mock("../services/tauriCommands", () => ({
  inspectLatexAttachment: vi.fn(), approveLatexAttachment: vi.fn(), inspectChapterSource: vi.fn(), inspectChapterUpdate: vi.fn(), chapterUpdateImpact: vi.fn(),
  confirmChapter: vi.fn(), confirmChapterUpdate: vi.fn(), discardChapterReview: vi.fn(async () => undefined), readChapterPlan: vi.fn(),
}));

const section = (id: string, title: string, startLine: number): SourceSection => ({
  sectionId: id, ordinal: startLine, title, label: null, startLine, endLine: startLine + 4, bodyHash: "", contextHash: "", effectiveHash: "",
  subsections: startLine === 1 ? [{ title: "Le triangle", level: "subsection", startLine: 2 }] : [], dependencies: { macros: [], references: [], unresolvedReferences: [], sharedDefinitions: 0 },
});
const index = (sections: SourceSection[], change: Partial<SourceIndex> = {}): SourceIndex => ({
  normalizerVersion: "evs-tex-sections-1", suggestedTitle: "Géométrie", sharedContextHash: "", sections, exerciseBlocks: [],
  coverage: { totalSections: sections.length, extractedSections: sections.length, truncated: false }, limitations: [], ...change,
});
const source = { title: "geo.tex", checksum: "c".repeat(64), lineCount: 40 } as ApprovedLatexSourceRef;
const inspection = { valid: true, title: "geo.tex", checksum: "c".repeat(64), byteSize: 900, lineCount: 40, preview: "\\section{Angles}", diagnostics: [] };
const saved = {} as ProjectSnapshot;
const button = (name: string | RegExp) => screen.getByRole("button", { name });

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(open).mockResolvedValue("C:/geo.tex");
  vi.mocked(api.inspectLatexAttachment).mockResolvedValue(inspection);
  vi.mocked(api.approveLatexAttachment).mockResolvedValue(source);
});
const pick = async (approve: string) => {
  fireEvent.click(button("Choose .tex file"));
  await screen.findByLabelText("File preview");
  fireEvent.click(button(approve));
};

describe("adding a chapter", () => {
  const draft = (value: SourceIndex) => ({ schemaVersion: 1 as const, draftId: "draft_1", projectId: "p", source, partialCoverage: false, index: value, createdAt: "", contentHash: "h" });
  const setup = () => { const props = { onClose: vi.fn(), onConfirmed: vi.fn() }; render(<ChapterSourceDialog {...props}/>); return props; };

  it("approves exact bytes, then creates only the lessons the teacher keeps", async () => {
    vi.mocked(api.inspectChapterSource).mockResolvedValue(draft(index([section("a", "Angles", 1), section("b", "Annexe", 10)])));
    vi.mocked(api.confirmChapter).mockResolvedValue(saved);
    const props = setup();
    await pick("Approve and read sections");
    expect(await screen.findByLabelText("Chapter title")).toHaveValue("Géométrie");
    expect(api.approveLatexAttachment).toHaveBeenCalledWith("C:/geo.tex", inspection.checksum);
    expect(screen.getByText("Possible scenes: Le triangle")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "Use section 10: Annexe" }));
    fireEvent.change(screen.getByLabelText("Title of lesson 1"), { target: { value: "Les angles" } });
    expect(api.confirmChapter).not.toHaveBeenCalled();
    fireEvent.click(button("Create chapter with 1 lesson"));
    await waitFor(() => expect(props.onConfirmed).toHaveBeenCalledWith(saved, true));
    expect(api.confirmChapter).toHaveBeenCalledWith({ draftId: "draft_1", contentHash: "h", title: "Géométrie", acceptPartialCoverage: false, lessons: [{ sectionId: "a", title: "Les angles" }] });
    expect(props.onClose).toHaveBeenCalled();
  });

  it("does not present an incomplete reading as complete", async () => {
    vi.mocked(api.inspectChapterSource).mockResolvedValue(draft(index([section("a", "Angles", 1)], { coverage: { totalSections: 130, extractedSections: 128, truncated: true }, limitations: ["TOO_MANY_SECTIONS: Two sections are not listed."] })));
    setup();
    await pick("Approve and read sections");
    expect(await screen.findByText("Only 128 of 130 sections could be listed")).toBeInTheDocument();
    expect(screen.getByText("Two sections are not listed.")).toBeInTheDocument();
    expect(button("Create chapter with 1 lesson")).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /parts of this file are not covered/ }));
    expect(button("Create chapter with 1 lesson")).toBeEnabled();
  });

  it("offers no approval for a rejected file and shows a changed file as an error", async () => {
    vi.mocked(api.inspectLatexAttachment).mockResolvedValueOnce({ ...inspection, valid: false, checksum: null, diagnostics: [{ code: "UNSAFE", message: "This command is not allowed.", line: 3 }] });
    setup();
    fireEvent.click(button("Choose .tex file"));
    expect(await screen.findByText("Line 3: This command is not allowed.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Approve/ })).not.toBeInTheDocument();
    vi.mocked(api.approveLatexAttachment).mockRejectedValueOnce(new Error("The file changed."));
    fireEvent.click(button("Choose another file"));
    fireEvent.click(await screen.findByRole("button", { name: "Approve and read sections" }));
    expect(await screen.findByText("The file changed.")).toHaveAttribute("role", "alert");
    expect(api.inspectChapterSource).not.toHaveBeenCalled();
  });

  it("removes the proposal and changes nothing when cancelled", async () => {
    vi.mocked(api.inspectChapterSource).mockResolvedValue(draft(index([section("a", "Angles", 1)])));
    const props = setup();
    await pick("Approve and read sections");
    await screen.findByLabelText("Chapter title");
    fireEvent.click(button("Cancel"));
    expect(api.discardChapterReview).toHaveBeenCalledWith("draft_1");
    expect(props.onClose).toHaveBeenCalled();
    expect(api.confirmChapter).not.toHaveBeenCalled();
  });
});

describe("updating a chapter's source", () => {
  const lessons = ["Angles", "Cercles", "Aires", "Volumes", "Symétrie"].map((title, at) => lessonRecord({ lessonId: `l${at}`, title }));
  const chapter = chapterRecord({ chapterId: "c1", title: "Géométrie", lessons, source });
  const none = { heading: false, position: false, content: "none" as const, sharedContext: false };
  const entry = (value: Partial<ImportEntry> & Pick<ImportEntry, "class">): ImportEntry => ({ lessonId: null, previous: null, next: null, basis: null, candidates: [], changes: none, ...value });
  const next = [section("n0", "Angles", 1), section("n1", "Les cercles", 10), section("n2", "Aires", 20), section("n3", "Nouveau", 30), section("n4", "Double", 40)];
  const diff: ChapterImportDiff = {
    schemaVersion: 1, diffId: "import_1", projectId: "p", chapterId: "c1", baseStateHash: "base", previousSource: source, nextSource: source, sharedContext: "none", createdAt: "", contentHash: "h", nextIndex: index(next),
    entries: [
      entry({ class: "unchanged", lessonId: "l0", previous: section("p0", "Angles", 1), next: next[0] }),
      entry({ class: "changed", lessonId: "l1", previous: section("p1", "Cercles", 10), next: next[1], changes: { ...none, heading: true, content: "educational" } }),
      entry({ class: "moved", lessonId: "l2", previous: section("p2", "Aires", 50), next: next[2], changes: { ...none, position: true } }),
      entry({ class: "added", next: next[3] }),
      entry({ class: "ambiguous", next: next[4], candidates: [{ sectionId: "p4", lessonId: "l4", title: "Symétrie", score: 500 }] }),
      entry({ class: "removed", lessonId: "l3", previous: section("p3", "Volumes", 30) }),
    ],
  };
  const start = async () => {
    vi.mocked(api.inspectChapterUpdate).mockResolvedValue(diff);
    const props = { onClose: vi.fn(), onConfirmed: vi.fn() };
    render(<ChapterSourceDialog chapter={chapter} {...props}/>);
    await pick("Approve and compare");
    await screen.findByRole("region", { name: "Effect on your lessons" });
    return props;
  };
  const choice = (name: RegExp) => screen.getByRole("combobox", { name });

  it("shows every match class and asks about an ambiguous section", async () => {
    await start();
    for (const [name, title] of [["Needs your choice", "Double"], ["Changed", "Les cercles"], ["Moved", "Aires"], ["Added", "Nouveau"], ["Removed", "Volumes"], ["Unchanged", "Angles"]]) {
      expect(within(screen.getByRole("region", { name })).getByText(title, { selector: "strong" })).toBeInTheDocument();
    }
    expect(screen.getByText("Renamed from “Cercles”")).toBeInTheDocument();
    expect(screen.getByText("“Volumes” keeps its scenes, audio and videos.")).toBeInTheDocument();
    expect(choice(/Double/)).toHaveValue("");
    expect(button("Confirm update")).toBeDisabled();
    expect(api.chapterUpdateImpact).not.toHaveBeenCalled();
  });

  it("applies only explicit choices, with the effect that was shown", async () => {
    const impact = { staleLessonIds: ["l1"], unlinkedLessonIds: ["l3"] };
    vi.mocked(api.chapterUpdateImpact).mockResolvedValue(impact);
    vi.mocked(api.confirmChapterUpdate).mockResolvedValue(saved);
    const props = await start();
    fireEvent.change(choice(/Double/), { target: { value: "link:l0" } });
    expect(screen.getByText("One lesson can continue in one section only.")).toBeInTheDocument();
    expect(button("Confirm update")).toBeDisabled();
    fireEvent.change(choice(/Double/), { target: { value: "link:l4" } });
    fireEvent.change(choice(/Nouveau/), { target: { value: "skip" } });
    expect(await screen.findByText("To check again because their source changed: Cercles")).toBeInTheDocument();
    expect(screen.getByText("Kept without a source section: Volumes")).toBeInTheDocument();
    expect(api.confirmChapterUpdate).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("checkbox", { name: "Put the lessons in the order of the new source" }));
    fireEvent.click(button("Confirm update"));
    await waitFor(() => expect(props.onConfirmed).toHaveBeenCalledWith(saved, false));
    expect(api.confirmChapterUpdate).toHaveBeenCalledWith({
      diffId: "import_1", contentHash: "h", baseStateHash: "base", applySourceOrder: true, acceptPartialCoverage: false, impact,
      decisions: [
        { sectionId: "n0", action: "link", lessonId: "l0" }, { sectionId: "n1", action: "link", lessonId: "l1" }, { sectionId: "n2", action: "link", lessonId: "l2" },
        { sectionId: "n3", action: "skip" }, { sectionId: "n4", action: "link", lessonId: "l4" },
      ],
    });
  });

  it("keeps the review open when the host refuses, and changes nothing on cancel", async () => {
    vi.mocked(api.chapterUpdateImpact).mockResolvedValue({ staleLessonIds: [], unlinkedLessonIds: [] });
    vi.mocked(api.confirmChapterUpdate).mockRejectedValue(new Error("This chapter changed since the review was made."));
    const props = await start();
    fireEvent.change(choice(/Double/), { target: { value: "create" } });
    await screen.findByText("Existing work is not affected.");
    fireEvent.click(button("Confirm update"));
    expect(await screen.findByText("This chapter changed since the review was made.")).toHaveAttribute("role", "alert");
    expect(props.onConfirmed).not.toHaveBeenCalled();
    fireEvent.click(button("Cancel"));
    expect(api.discardChapterReview).toHaveBeenCalledWith("import_1");
  });
});

it("shows the approved chapter plan with what was left out", async () => {
  vi.mocked(api.readChapterPlan).mockResolvedValue({
    schemaVersion: 1, projectId: "p", chapterId: "c1", revision: 2, parentRevision: 1, title: "Géométrie", source, index: index([section("a", "Angles", 1), section("b", "Annexe", 10)]),
    items: [{ kind: "lesson", lessonId: "l0", title: "Old title", sectionId: "a" }], approvedBy: "teacher", approvedAt: "2026-12-30T00:00:00Z", contentHash: "h",
  });
  const onUpdate = vi.fn();
  render(<ChapterPlanDialog chapter={chapterRecord({ chapterId: "c1", title: "Géométrie", lessons: [lessonRecord({ lessonId: "l0", title: "Les angles" })] })} onClose={vi.fn()} onUpdate={onUpdate}/>);
  expect(await screen.findByText("lines 1–5 · Lesson: Les angles")).toBeInTheDocument();
  expect(screen.getByText("lines 10–14 · Left out")).toBeInTheDocument();
  fireEvent.click(button("Update source…"));
  expect(onUpdate).toHaveBeenCalled();
});
