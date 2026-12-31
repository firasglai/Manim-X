import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ExerciseContent, ExerciseDetail, ExerciseEvent, ExerciseSource } from "../types/exercise";

const api = vi.hoisted(() => ({
  approveExercise: vi.fn(), cancelPlanningJob: vi.fn(), createExercise: vi.fn(), deleteExercise: vi.fn(), exportExercise: vi.fn(), generateExercise: vi.fn(),
  isDesktopRuntime: vi.fn(() => true), listExerciseBlocks: vi.fn(), listExercises: vi.fn(), listenToExerciseEvents: vi.fn(), readExercise: vi.fn(),
  revealExerciseExport: vi.fn(), saveExercise: vi.fn(), openExercisePreview: vi.fn(), closeHtmlLayoutPreview: vi.fn(), listenToHtmlLayoutPreviewRevoked: vi.fn(),
}));
vi.mock("../services/tauriCommands", () => api);
const { ExerciseWorkspace } = await import("./ExerciseWorkspace");
const { hasExerciseDrafts, isPreviewSession, questionProblems, writeDraft } = await import("./content");

const id = `exercise_${"1".repeat(32)}`;
const content: ExerciseContent = {
  title: "Pente", language: "fr", instructions: "", questions: [
    { id: "q1", prompt: "Combien ?", hint: "", explanation: "Parce que.", sourceBlockIds: [], grading: { kind: "numeric", acceptedAnswer: "4", tolerance: { kind: "exact" }, units: null } },
    { id: "q2", prompt: "Lequel ?", hint: "", explanation: "Parce que.", sourceBlockIds: [], grading: { kind: "choice", selection: "single", options: [{ id: "a", text: "A", feedback: "" }, { id: "b", text: "B", feedback: "" }], acceptedChoiceIds: ["a"] } },
  ],
};
const detail = (change: Partial<ExerciseDetail> = {}): ExerciseDetail => ({
  exerciseId: id, chapterId: "chapter_1", title: "Pente", language: "fr", questionCount: 2, currentRevision: 1, approved: false, stale: [], accepted: null, job: null, lastExport: null, updatedAt: "", exports: [], issues: [],
  revision: { revision: 1, contentHash: "a".repeat(64), content, limitations: [], origin: { kind: "approved-plan" }, producer: { kind: "ai", model: "m" } }, ...change,
});
const accepted = { revision: 1, acceptedAt: "", packageHash: "p".repeat(64), stale: [] };
const session = (character: string) => ({ url: `http://evs-preview.localhost/${character.repeat(64)}/scene.html`, capability: character.repeat(64), exerciseId: id, expiresInSeconds: 60 });
const source: ExerciseSource = { sourceId: "s1", title: "lesson.tex", limitations: [], blocks: [
  { blockId: "block_1", environment: "exercice", startLine: 3, endLine: 5, sectionPath: [], text: "Résoudre", limitations: [] },
  { blockId: "block_2", environment: "problem", startLine: 8, endLine: 9, sectionPath: [], text: "Prouver", limitations: ["No separate answer was found."] }] };
const other: ExerciseSource = { ...source, sourceId: "s2", title: "other.tex", blocks: [{ ...source.blocks[0]!, blockId: "block_3" }] };

const props = { chapterId: "chapter_1", chapterTitle: "Chapter 1", hasPlan: true, model: "m", reasoningEffort: "medium", confirm: vi.fn(async () => true), onNotice: vi.fn(), onOpenProjectPlan: vi.fn() };
let emit: (event: ExerciseEvent) => void = () => undefined;
let revoke: (event: { capability: string; sceneId: string; reason: string }) => void = () => undefined;
const button = (name: string | RegExp) => screen.getByRole<HTMLButtonElement>("button", { name });

async function open(value: ExerciseDetail) {
  api.listExercises.mockResolvedValue([value]);
  api.readExercise.mockResolvedValue(value);
  const view = render(<ExerciseWorkspace {...props}/>);
  fireEvent.click(await screen.findByRole("button", { name: /Pente/ }));
  await screen.findByText(/Question 1$/);
  return view;
}

beforeEach(() => {
  vi.clearAllMocks();
  writeDraft(id, "", null);
  api.listenToExerciseEvents.mockImplementation(async (handler: typeof emit) => { emit = handler; return () => undefined; });
  api.listenToHtmlLayoutPreviewRevoked.mockImplementation(async (handler: typeof revoke) => { revoke = handler; return () => undefined; });
  api.closeHtmlLayoutPreview.mockResolvedValue(undefined);
  api.cancelPlanningJob.mockResolvedValue({});
  api.listExerciseBlocks.mockResolvedValue([]);
});
afterEach(cleanup);

describe("exercise review", () => {
  it("approves only the exact version whose every question was checked", async () => {
    await open(detail());
    expect(button("Approve and build").disabled).toBe(true);
    const [first, second] = screen.getAllByRole("checkbox", { name: /I checked this question/ });
    fireEvent.click(first!);
    expect(button("Approve and build").disabled).toBe(true);
    fireEvent.click(second!);
    expect(button("Approve and build").disabled).toBe(false);
    api.approveExercise.mockResolvedValue(detail({ approved: true, accepted }));
    fireEvent.click(button("Approve and build"));
    await waitFor(() => expect(api.approveExercise).toHaveBeenCalledWith(id, 1, "a".repeat(64)));
    await screen.findByText(/Version 1 is approved/);
    expect(screen.queryByRole("button", { name: "Approve and build" })).toBeNull();
  });

  it("blocks approval for a rejected answer key, a stale source and unsaved edits", async () => {
    await open(detail({ issues: [{ questionId: "q1", message: "This equivalence is not supported." }] }));
    const first = screen.getByRole("article", { name: "Question 1" });
    expect(within(first).getByRole("alert").textContent).toContain("not supported");
    expect(within(first).getByRole<HTMLInputElement>("checkbox", { name: /I checked/ }).disabled).toBe(true);
    expect(button("Approve and build").disabled).toBe(true);
    cleanup();

    await open(detail({ stale: ["style"], accepted }));
    expect(screen.getByText(/the project style changed/)).toBeTruthy();
    expect(button("Try it").disabled).toBe(false);
    expect(button("Export folder").disabled).toBe(false);
    api.saveExercise.mockResolvedValue(detail({ currentRevision: 2, accepted }));
    fireEvent.click(button("Update for review"));
    await waitFor(() => expect(api.saveExercise).toHaveBeenCalledWith(id, 1, content, true));
    cleanup();

    await open(detail());
    screen.getAllByRole("checkbox", { name: /I checked/ }).forEach((box) => fireEvent.click(box));
    fireEvent.change(screen.getAllByLabelText("Question")[0]!, { target: { value: "Nouveau ?" } });
    expect(screen.queryByRole("button", { name: "Approve and build" })).toBeNull();
    expect(hasExerciseDrafts()).toBe(true);
  });

  it("keeps an unsaved draft across navigation and after a failed save, and clears checks on a new version", async () => {
    const view = await open(detail());
    screen.getAllByRole("checkbox", { name: /I checked/ }).forEach((box) => fireEvent.click(box));
    fireEvent.change(screen.getByLabelText("Correct answer"), { target: { value: "2,5" } });
    expect(button("Save changes").disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Correct answer"), { target: { value: "5/2" } });
    view.unmount();
    await open(detail());
    expect(screen.getByLabelText<HTMLInputElement>("Correct answer").value).toBe("5/2");
    api.saveExercise.mockRejectedValueOnce(new Error("Disk full"));
    fireEvent.click(button("Save changes"));
    await screen.findByText("Disk full");
    expect(screen.getByLabelText<HTMLInputElement>("Correct answer").value).toBe("5/2");
    const saved = structuredClone(content);
    (saved.questions[0]!.grading as { acceptedAnswer: string }).acceptedAnswer = "5/2";
    api.saveExercise.mockResolvedValue(detail({ currentRevision: 2, revision: { ...detail().revision!, revision: 2, contentHash: "b".repeat(64), content: saved } }));
    fireEvent.click(button("Save changes"));
    await waitFor(() => expect(button("Approve and build").disabled).toBe(true));
    expect(api.saveExercise).toHaveBeenLastCalledWith(id, 1, saved, false);
    expect(hasExerciseDrafts()).toBe(false);
    expect(screen.getAllByRole<HTMLInputElement>("checkbox", { name: /I checked/ }).some((box) => box.checked)).toBe(false);
  });

  it("edits expression variables with separators and removes choices with their key", async () => {
    await open(detail());
    fireEvent.change(screen.getAllByLabelText("Answer type")[0]!, { target: { value: "algebraic" } });
    const variables = () => screen.getByLabelText<HTMLInputElement>("Variables");
    fireEvent.change(variables(), { target: { value: "x " } });
    expect(variables().value).toBe("x ");
    fireEvent.change(variables(), { target: { value: "x y" } });
    fireEvent.change(screen.getByLabelText("Accepted expression"), { target: { value: "x+y" } });
    const second = screen.getByRole("article", { name: "Question 2" });
    fireEvent.click(within(second).getByRole("button", { name: "Add choice" }));
    expect(within(second).getByRole("alert").textContent).toContain("Every choice needs text");
    fireEvent.click(within(second).getByRole("button", { name: "Remove choice 1" }));
    expect(within(second).getByRole("alert").textContent).toContain("Mark the correct choice");
    fireEvent.click(within(second).getByRole("radio", { name: "Choice 1 is correct" }));
    fireEvent.change(within(second).getByLabelText("Choice 2"), { target: { value: "C" } });
    api.saveExercise.mockResolvedValue(detail({ currentRevision: 2 }));
    fireEvent.click(button("Save changes"));
    await waitFor(() => expect(api.saveExercise).toHaveBeenCalled());
    const saved = api.saveExercise.mock.calls[0]![2] as ExerciseContent;
    expect(saved.questions[0]!.grading).toEqual({ kind: "algebraic", acceptedAnswer: "x+y", variables: [{ name: "x", domain: "real" }, { name: "y", domain: "real" }], nonzero: [] });
    expect(saved.questions[1]!.grading).toMatchObject({ options: [{ id: "b" }, { id: "a3", text: "C" }], acceptedChoiceIds: ["b"] });
  });
});

describe("exercise sources and generation", () => {
  it("uses blocks of one source when they exist and sends identifiers only", async () => {
    api.listExercises.mockResolvedValue([]);
    api.listExerciseBlocks.mockResolvedValue([source, other]);
    render(<ExerciseWorkspace {...props}/>);
    fireEvent.click((await screen.findAllByRole("button", { name: "New exercise" }))[0]!);
    expect(await screen.findAllByText(/lines 3–5/)).toHaveLength(2);
    expect(button("Write questions with AI").disabled).toBe(true);
    const boxes = screen.getAllByRole("checkbox");
    fireEvent.click(boxes[2]!);
    fireEvent.click(boxes[0]!);
    fireEvent.click(boxes[1]!);
    expect(screen.getAllByRole<HTMLInputElement>("checkbox").map((box) => box.checked)).toEqual([true, true, false]);
    api.generateExercise.mockResolvedValue(detail({ currentRevision: null, title: null, revision: null, job: { jobId: "planning_1", status: "running", error: null } }));
    fireEvent.click(button("Write questions with AI"));
    await waitFor(() => expect(api.generateExercise).toHaveBeenCalledWith({ chapterId: "chapter_1", blockIds: ["block_1", "block_2"], language: "en", instruction: "", model: "m", reasoningEffort: "medium" }));
    act(() => emit({ event: "stage", result: { exerciseId: id, stage: "checking" } }));
    await screen.findByText(/Checking every answer key/);
    fireEvent.click(button("Cancel"));
    expect(api.cancelPlanningJob).toHaveBeenCalledWith("planning_1");
    api.readExercise.mockResolvedValue(detail());
    act(() => emit({ event: "completed", result: { exerciseId: id } }));
    await screen.findByRole("article", { name: "Question 1" });
  });

  it("needs an approved plan before a new exercise", async () => {
    api.listExercises.mockResolvedValue([]);
    render(<ExerciseWorkspace {...props} hasPlan={false}/>);
    await screen.findByText("No exercises yet.");
    expect(button("New exercise").disabled).toBe(true);
    fireEvent.click(button("Open teaching plan"));
    expect(props.onOpenProjectPlan).toHaveBeenCalled();
  });
});

describe("exercise preview and export", () => {
  it("shows the host page in a script-only frame and starts again with a new session", async () => {
    api.openExercisePreview.mockResolvedValueOnce(session("a")).mockResolvedValueOnce(session("b"));
    const view = await open(detail({ approved: true, accepted }));
    fireEvent.click(button("Try it"));
    const frame = await screen.findByTitle<HTMLIFrameElement>("Exercise: Pente");
    expect(frame.getAttribute("sandbox")).toBe("allow-scripts");
    expect(frame.getAttribute("src")).toBe(session("a").url);
    fireEvent.click(button("Start again"));
    await waitFor(() => expect(screen.getByTitle("Exercise: Pente").getAttribute("src")).toBe(session("b").url));
    expect(api.closeHtmlLayoutPreview).toHaveBeenCalledWith("a".repeat(64));
    act(() => revoke({ capability: "b".repeat(64), sceneId: id, reason: "stale" }));
    expect(screen.queryByTitle("Exercise: Pente")).toBeNull();
    view.unmount();
    expect(api.closeHtmlLayoutPreview).toHaveBeenCalledWith("b".repeat(64));
  });

  it("refuses any address the host could not have issued", () => {
    expect(isPreviewSession(session("a"), id)).toBe(true);
    for (const change of [{ url: "https://example.com/" }, { url: `${session("a").url}?x` }, { capability: "x" }, { exerciseId: "other" }, { url: "javascript:alert(1)" }]) {
      expect(isPreviewSession({ ...session("a"), ...change }, id)).toBe(false);
    }
  });

  it("exports the approved version by identifier and reports a failure without losing the page", async () => {
    await open(detail({ approved: true, accepted }));
    api.exportExercise.mockRejectedValueOnce(new Error("The previous exercise folder is in use, so it was kept"));
    fireEvent.click(button("Export folder"));
    await screen.findByText(/so it was kept/);
    api.exportExercise.mockResolvedValue({ revision: 1, relativePath: "exports/exercises/pente_1", packageHash: "", exportedAt: "" });
    fireEvent.click(button("Export folder"));
    await waitFor(() => expect(props.onNotice).toHaveBeenCalledWith("Exercise exported to exports/exercises/pente_1", "success"));
    expect(api.exportExercise).toHaveBeenLastCalledWith(id);
  });
});

it("explains each unusable answer key in plain words", () => {
  const base = content.questions[0]!;
  expect(questionProblems(base)).toEqual([]);
  expect(questionProblems({ ...base, prompt: " ", explanation: "" })).toHaveLength(2);
  expect(questionProblems({ ...base, grading: { kind: "numeric", acceptedAnswer: "1/2", tolerance: { kind: "absolute", value: "-1" }, units: [{ symbol: "", factor: "1" }] } })).toHaveLength(2);
  expect(questionProblems({ ...base, grading: { kind: "algebraic", acceptedAnswer: "", variables: [], nonzero: [] } })).toHaveLength(2);
});
