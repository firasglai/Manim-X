import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HtmlLayoutPreview, type HtmlLayoutPreviewProps } from "./HtmlLayoutPreview";
import { EditWorkspace } from "./EditWorkspace";
import * as commands from "../services/tauriCommands";
import { revokeHtmlLayoutPreview, useHtmlLayoutStore } from "../state/htmlLayoutStore";
import type { SceneTask } from "../types/agent";
import type { HtmlLayoutPreviewSession, HtmlSelection, LayoutReport } from "../types/htmlLayout";

vi.mock("../services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("../services/tauriCommands")>(),
  openHtmlLayoutPreview: vi.fn(),
  closeHtmlLayoutPreview: vi.fn(),
  startSceneTask: vi.fn(),
  writeSceneCode: vi.fn(),
  readTaskRetrievalEvidence: vi.fn(),
}));
vi.mock("@monaco-editor/react", () => ({ default: () => null }));
// Records every native IPC attempt. Like the real API outside Tauri, it never succeeds.
const ipc = vi.hoisted(() => ({ invoke: vi.fn() }));
vi.mock("@tauri-apps/api/core", async (importOriginal) => ({
  ...await importOriginal<typeof import("@tauri-apps/api/core")>(),
  invoke: ipc.invoke,
}));

const hash = "a".repeat(64);
const capability = "1".repeat(64);
const code = `<main><div data-evs-id="title">Title</div></main><script type="application/json" id="evs-scene">${JSON.stringify({
  beats: [], resources: [], objects: [{ id: "title" }, { id: "curve" }], groups: [{ id: "diagram", objectIds: ["title", "curve"] }],
})}</script>`;
const scene: HtmlLayoutPreviewProps["scene"] = {
  id: "scene_html", title: "Demo", engineKind: "html", entryPoint: "BEATS", manifestPath: "scenes/demo.manifest.json",
  codePath: "scenes/demo.html", status: "ready", durationLabel: "12 sec", durationSeconds: 12, code,
};
const bounds = { left: 0.1, bottom: 0.2, right: 0.4, top: 0.5 };
const report: LayoutReport = {
  schemaVersion: 1, sceneId: scene.id, sourceHash: hash, sceneSpecHash: "c".repeat(64), runtimeHash: "b".repeat(64),
  policyVersion: "evs-html-policy-1", styleIdentity: "unbound-v1", viewport: { width: 1920, height: 1080 },
  coordinates: "normalized-y-up",
  thresholds: { version: "html-layout-1", overflowPixels: 1, overlapRatio: 0.01, minTextPixels1080p: 24, maxFocalObjects: 1, maxComparisonFocalObjects: 2 },
  coverage: { samplingVersion: "html-samples-1", state: "sampled", reasons: [], requestedSampleCount: 1 },
  samples: [{ phaseId: "phase_1", timeSeconds: 2, objects: [
    { kind: "object", objectId: "title", visibility: "visible", bounds },
    { kind: "object", objectId: "curve", visibility: "visible", bounds },
  ] }],
  findings: [{ ruleId: "HTML_LAYOUT_OVERLAP", severity: "advisory", phaseId: "phase_1", timeSeconds: 2, objectIds: ["title", "curve"], measuredValue: 0.5, unit: "ratio" }],
};
const session: HtmlLayoutPreviewSession = {
  url: `http://evs-preview.localhost/${capability}/scene.html`, capability, sceneId: scene.id, sourceHash: hash,
  layoutReport: report,
  areas: [{ id: "top", name: "Top area", bounds: { xMin: 0.1, xMax: 0.9, yMin: 0.6, yMax: 0.95 }, content: "Title", objectIds: ["title"] }],
  objects: [{ objectId: "title", kind: "object" }, { objectId: "curve", kind: "object" }, { objectId: "diagram", kind: "group" }],
  durationSeconds: 12, expiresInSeconds: 900,
};
const selection: HtmlSelection = { schemaVersion: 1, sceneId: scene.id, sourceHash: hash, kind: "object", objectId: "title", timeSeconds: 0 };
const task: SceneTask = {
  schemaVersion: 6, engineKind: "html", taskId: "task_1", runId: "task_1", projectId: "project_1", operation: "create",
  prompt: "Explain", durationSeconds: 12, targetSceneId: scene.id, status: "completed", createdAt: "", updatedAt: "",
  approvalGates: { educational: "approved", production: "approved" }, artifacts: {}, repairAttempts: 0, diagnostics: [],
  latestProposal: { proposalId: "proposal_1", rootProposalId: "proposal_1", taskId: "task_1", projectId: "project_1", sceneId: scene.id, baseCodeHash: hash, proposedCodeHash: hash, sourceCode: code, language: "html", engineKind: "html", entryPoint: "BEATS", summary: "Accepted", assumptions: [], attempt: 0, status: "accepted" },
} as SceneTask;

let props: HtmlLayoutPreviewProps;
let post: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.clearAllMocks();
  ipc.invoke.mockRejectedValue(new Error("Native IPC is unavailable in this test"));
  useHtmlLayoutStore.setState({ activeCapability: null, draft: null, notice: null, revoke: null });
  vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValue(session);
  vi.mocked(commands.closeHtmlLayoutPreview).mockResolvedValue(undefined);
  props = { scene, projectKey: "project_1", sourceHash: hash, previewIdentity: "video_1", dirty: false, aspectRatio: "16:9", names: { title: "Opening title" }, onExport: vi.fn() };
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const frame = () => screen.getByTitle("Live HTML preview of Demo") as HTMLIFrameElement;

async function openPreview() {
  fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
  const iframe = await screen.findByTitle("Live HTML preview of Demo") as HTMLIFrameElement;
  post = vi.fn();
  Object.defineProperty(iframe.contentWindow!, "postMessage", { configurable: true, value: post });
  fireEvent.load(iframe);
  // Under load the frame can appear before the passive effect that listens for its messages has run.
  await act(async () => {});
  return iframe;
}

function send(data: unknown, options: { source?: MessageEventSource | null; origin?: string } = {}) {
  act(() => {
    window.dispatchEvent(new MessageEvent("message", {
      data,
      source: options.source === undefined ? frame().contentWindow : options.source,
      origin: options.origin ?? "null",
    }));
  });
}
const select = (value: unknown = selection) => send({ type: "evs:html-selection", capability, selection: value });
const lastControl = (action?: string) => {
  const calls = post.mock.calls.filter(([message]) => action === undefined || message.action === action);
  return calls[calls.length - 1]?.[0] as Record<string, unknown>;
};

function chatProps() {
  return {
    projectOpen: true, scenes: [scene], activeTask: task, sceneSessionId: scene.id, runningTaskId: null, status: "Idle",
    renderActive: false, renderPercentage: null, renderElapsedMs: 0, currentPreviewTimeSeconds: 4.25,
    onStart: vi.fn(async () => {}), onApproveEducational: vi.fn(async () => {}), onApproveProduction: vi.fn(async () => {}),
    onAccept: vi.fn(async () => {}), onReject: vi.fn(async () => {}), onRepair: vi.fn(async () => {}),
    onRetryRender: vi.fn(async () => {}), onRegenerate: vi.fn(async () => {}), onCancelPlanning: vi.fn(async () => {}),
    onCancelRender: vi.fn(async () => {}),
  };
}

describe("live HTML authoring preview", () => {
  it("opens a scripts-only frame and attaches a selection only when the teacher submits", async () => {
    const chat = chatProps();
    render(<><HtmlLayoutPreview {...props}/><EditWorkspace {...chat}/></>);
    expect(commands.openHtmlLayoutPreview).not.toHaveBeenCalled();
    const iframe = await openPreview();
    expect(commands.openHtmlLayoutPreview).toHaveBeenCalledWith(scene.id);
    expect(iframe.getAttribute("sandbox")).toBe("allow-scripts");
    expect(iframe.getAttribute("referrerpolicy")).toBe("no-referrer");
    expect(iframe.style.transform).toBe("");

    fireEvent.change(screen.getByLabelText("Live HTML time"), { target: { value: "2" } });
    expect(lastControl("seek")).toEqual({ type: "evs:html-control", capability, action: "seek", timeSeconds: 2 });
    select({ ...selection, timeSeconds: 2 });

    expect(screen.getByText("Selected object: Opening title (title)")).toBeInTheDocument();
    expect(screen.getByLabelText("Selected HTML object attachment")).toHaveTextContent("Opening title (title)");
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: "title" });
    expect(chat.onStart).not.toHaveBeenCalled();
    expect(commands.startSceneTask).not.toHaveBeenCalled();
    expect(commands.writeSceneCode).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Attachments and options" }));
    fireEvent.click(screen.getByRole("button", { name: "Pin current preview frame" }));
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Move the title" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    await waitFor(() => expect(chat.onStart).toHaveBeenCalledWith(expect.objectContaining({
      operation: "modify", targetSceneId: scene.id, prompt: "Move the title", planMode: false,
      htmlSelection: { ...selection, timeSeconds: 2 }, htmlPreviewCapability: capability, visualFocusTimestampsMs: [4250],
    })));
    await waitFor(() => expect(screen.queryByLabelText("Selected HTML object attachment")).not.toBeInTheDocument());
  });

  it("supports group selection, play and pause, and retains a selection after a failed submission", async () => {
    const chat = chatProps();
    chat.onStart.mockRejectedValueOnce(new Error("Submission failed"));
    render(<><HtmlLayoutPreview {...props}/><EditWorkspace {...chat}/></>);
    await openPreview();
    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    expect(lastControl("play")).toEqual({ type: "evs:html-control", capability, action: "play" });
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: null });
    send({ type: "evs:html-time", capability, timeSeconds: 3, playing: true });
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(lastControl()).toEqual({ type: "evs:html-control", capability, action: "pause" });
    send({ type: "evs:html-time", capability, timeSeconds: 3.1, playing: false });
    fireEvent.change(screen.getByLabelText("HTML selection type"), { target: { value: "group" } });
    expect(lastControl()).toMatchObject({ selectionMode: "group" });
    select({ ...selection, kind: "group", objectId: "diagram", timeSeconds: 3.1 });
    expect(screen.getByText("Selected group: diagram")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Enlarge the diagram" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    expect(await screen.findByText("Submission failed")).toBeInTheDocument();
    expect(screen.getByLabelText("Selected HTML object attachment")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Live HTML time"), { target: { value: "4" } });
    expect(screen.queryByLabelText("Selected HTML object attachment")).not.toBeInTheDocument();
  });

  it("rejects messages from other windows and rejects malformed, unknown, or stale selections", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    const message = { type: "evs:html-selection", capability, selection };
    send(message, { source: window });
    send(message, { source: null });
    send(message, { origin: "https://example.com" });
    send({ ...message, capability: "2".repeat(64) });
    expect(useHtmlLayoutStore.getState().draft).toBeNull();

    const invalid: unknown[] = [
      { ...selection, sceneId: "other" },
      { ...selection, sourceHash: "d".repeat(64) },
      { ...selection, objectId: "unknown" },
      { ...selection, kind: "group" },
      { ...selection, timeSeconds: -1 },
      { ...selection, timeSeconds: Number.NaN },
      { ...selection, timeSeconds: Number.POSITIVE_INFINITY },
      { ...selection, timeSeconds: 13 },
      { ...selection, timeSeconds: 1 },
      { ...selection, schemaVersion: 2 },
      { ...selection, html: "<b>extra</b>" },
      null,
    ];
    for (const value of invalid) {
      select();
      expect(useHtmlLayoutStore.getState().draft).not.toBeNull();
      select(value);
      expect(useHtmlLayoutStore.getState().draft).toBeNull();
    }
    send({ ...message, extra: true });
    send("x".repeat(10000));
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("Select the object again");
  });

  it("toggles child-positioned areas and findings independently and keeps export available", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const iframe = await openPreview();
    expect(lastControl()).toMatchObject({ overlays: { areas: [], findings: [] } });
    fireEvent.click(screen.getByLabelText("Show areas"));
    expect(lastControl()).toMatchObject({ overlays: {
      areas: [{ id: "top", name: "Top area", bounds: { left: 0.1, bottom: 0.6, right: 0.9, top: 0.95 } }], findings: [],
    } });
    fireEvent.click(screen.getByLabelText("Show findings"));
    expect(lastControl()).toMatchObject({ overlays: { findings: [{ ruleId: "HTML_LAYOUT_OVERLAP", bounds: [bounds, bounds] }] } });
    fireEvent.click(screen.getByLabelText("Show areas"));
    expect(lastControl()).toMatchObject({ overlays: { areas: [], findings: [{ ruleId: "HTML_LAYOUT_OVERLAP" }] } });
    const findings = screen.getByRole("list", { name: "Layout findings" });
    fireEvent.click(within(findings).getByRole("button", { name: "2.00 s" }));
    expect(lastControl("seek")).toEqual({ type: "evs:html-control", capability, action: "seek", timeSeconds: 2 });
    expect(iframe.getAttribute("style")).not.toContain("transform");
    expect(screen.queryByRole("button", { name: /drag|resize/i })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Export project" }));
    expect(props.onExport).toHaveBeenCalledTimes(1);
  });

  it("accepts the native host response and closes the preview when its session expires", async () => {
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({
      ...session, url: `evs-preview://localhost/${capability}/scene.html`, objects: [{ objectId: "title", kind: "object", name: "Native title" }],
      durationSeconds: 12, expiresInSeconds: 1,
    });
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    fireEvent.click(screen.getByLabelText("Show areas"));
    expect(screen.getByRole("list", { name: "Approved areas" })).toHaveTextContent("Top area");
    select();
    expect(screen.getByText("Selected object: Native title (title)")).toBeInTheDocument();
    await waitFor(() => expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledWith(capability), { timeout: 3000 });
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(screen.getByText(/live HTML preview expired/)).toBeInTheDocument();
  });

  it("clears the selection and closes when the host revokes the current session", async () => {
    let notify: ((event: { capability: string; sceneId: string; reason: string }) => void) | undefined;
    const stop = vi.fn();
    vi.spyOn(commands, "isDesktopRuntime").mockReturnValue(true);
    vi.spyOn(commands, "listenToHtmlLayoutPreviewRevoked").mockImplementation(async (handler) => { notify = handler; return stop; });
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    await waitFor(() => expect(notify).toBeDefined());
    select();
    act(() => notify!({ capability: "2".repeat(64), sceneId: scene.id, reason: "stale" }));
    expect(useHtmlLayoutStore.getState().draft).not.toBeNull();
    act(() => notify!({ capability, sceneId: scene.id, reason: "stale" }));
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
    expect(stop).toHaveBeenCalled();
  });

  it("accepts only the host's readiness and time messages from the current frame", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const iframe = await openPreview();
    post.mockClear();
    const ready = { type: "evs:html-ready", capability, sceneId: scene.id, sourceHash: hash };
    send({ ...ready, type: "evs:html-preview-ready" });
    send({ ...ready, sceneId: "other" });
    send({ ...ready, sourceHash: "d".repeat(64) });
    send({ ...ready, capability: "2".repeat(64) });
    send({ ...ready, extra: true });
    send(ready, { source: window });
    send(ready, { origin: "http://evs-preview.localhost" });
    expect(post).not.toHaveBeenCalled();

    send(ready);
    expect(post.mock.calls.slice(0, 2)).toEqual([
      [{ type: "evs:html-control", capability, action: "seek", timeSeconds: 0 }, "*"],
      [{ type: "evs:html-control", capability, action: "highlight", objectId: null }, "*"],
    ]);
    expect(lastControl()).toMatchObject({ type: "evs:html-preview-control", action: "update", selectionMode: "object" });
    post.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    expect(post.mock.calls).toEqual([
      [{ type: "evs:html-control", capability, action: "play" }, "*"],
      [{ type: "evs:html-control", capability, action: "highlight", objectId: null }, "*"],
    ]);

    const time = { type: "evs:html-time", capability, timeSeconds: 5, playing: true };
    send({ ...time, type: "evs:html-preview-time", sceneId: scene.id, sourceHash: hash });
    send({ ...time, sceneId: scene.id, sourceHash: hash });
    send({ ...time, capability: "2".repeat(64) });
    send({ ...time, timeSeconds: 13 });
    send({ ...time, timeSeconds: Number.NaN });
    send({ ...time, playing: "yes" });
    send(time, { source: window });
    expect(screen.getByLabelText("Live HTML time")).toHaveValue("0");
    send(time);
    expect(screen.getByLabelText("Live HTML time")).toHaveValue("5");
    send({ ...time, timeSeconds: 12, playing: false });
    expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();
    expect(iframe).toBeInTheDocument();
  });

  it("keeps playback running when delayed paused acknowledgements arrive", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    fireEvent.change(screen.getByLabelText("Live HTML time"), { target: { value: "12" } });
    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    send({ type: "evs:html-time", capability, timeSeconds: 12, playing: false });
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
    send({ type: "evs:html-time", capability, timeSeconds: 0, playing: true });
    send({ type: "evs:html-time", capability, timeSeconds: 0, playing: false });
    send({ type: "evs:html-time", capability, timeSeconds: 1, playing: true });
    expect(screen.getByLabelText("Live HTML time")).toHaveValue("1");
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
    send({ type: "evs:html-time", capability, timeSeconds: 12, playing: false });
    expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();
  });

  it.each([
    ["closed", /live HTML preview was closed/],
    ["stale", /live HTML preview is out of date/],
    ["expired", /live HTML preview expired/],
    ["project-changed", /because the project changed/],
    ["submitted", /selected object was sent/],
  ])("closes and clears the selection when the host reports %s", async (reason, notice) => {
    let notify: ((event: { capability: string; sceneId: string; reason: string }) => void) | undefined;
    const stop = vi.fn();
    vi.spyOn(commands, "isDesktopRuntime").mockReturnValue(true);
    vi.spyOn(commands, "listenToHtmlLayoutPreviewRevoked").mockImplementation(async (handler) => { notify = handler; return stop; });
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    select();
    act(() => notify!({ capability, sceneId: "other", reason }));
    act(() => notify!({ capability, sceneId: scene.id, reason: "unknown" }));
    expect(useHtmlLayoutStore.getState().draft).not.toBeNull();
    act(() => notify!({ capability, sceneId: scene.id, reason }));
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(useHtmlLayoutStore.getState().activeCapability).toBeNull();
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
    expect(screen.getByText(notice)).toBeInTheDocument();
    expect(stop).toHaveBeenCalledTimes(1);
  });

  it("does not display a preview that the host revokes while it is opening", async () => {
    vi.spyOn(commands, "isDesktopRuntime").mockReturnValue(true);
    let notify: ((event: { capability: string; sceneId: string; reason: string }) => void) | undefined;
    const stop = vi.fn();
    vi.spyOn(commands, "listenToHtmlLayoutPreviewRevoked").mockImplementation(async (handler) => { notify = handler; return stop; });
    vi.mocked(commands.openHtmlLayoutPreview).mockImplementationOnce(async () => {
      notify!({ capability, sceneId: scene.id, reason: "stale" });
      return session;
    });
    render(<HtmlLayoutPreview {...props}/>);
    fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
    expect(await screen.findByText(/live HTML preview is out of date/)).toBeInTheDocument();
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledExactlyOnceWith(capability);
    expect(stop).toHaveBeenCalledTimes(1);
  });

  it("refuses preview sessions with unexpected URLs, capabilities, or missing host fields", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const other = "2".repeat(64);
    const missingAreas: Partial<HtmlLayoutPreviewSession> = { ...session };
    delete missingAreas.areas;
    const { areas, ...rest } = session;
    const invalid: unknown[] = [
      ...[
        `https://evs-preview.localhost/${capability}/scene.html`,
        `http://localhost/${capability}/scene.html`,
        `http://evs-preview.localhost:8080/${capability}/scene.html`,
        `http://evs-preview.localhost.example.com/${capability}/scene.html`,
        `http://evs-preview.localhost/${other}/scene.html`,
        `http://evs-preview.localhost/${capability}/index.html`,
        `http://evs-preview.localhost/${capability}/../${capability}/scene.html`,
        `http://evs-preview.localhost/${capability}/scene.html?x=1`,
        `http://evs-preview.localhost/${capability}/scene.html#x`,
        `evs-preview://other/${capability}/scene.html`,
        `other-preview://localhost/${capability}/scene.html`,
        `http://user@evs-preview.localhost/${capability}/scene.html`,
      ].map((url) => ({ ...session, url })),
      ...["A".repeat(64), "1".repeat(63), "1".repeat(65), "capability_0123456789abcdef"].map((value) => ({
        ...session, capability: value, url: `http://evs-preview.localhost/${value}/scene.html`,
      })),
      missingAreas,
      { ...rest, approvedAreas: areas },
      { ...session, unexpected: true },
    ];
    for (const value of invalid) {
      vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce(value);
      fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
      expect(await screen.findByText("The host returned an invalid live HTML preview.")).toBeInTheDocument();
      expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
    }
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(invalid.length - 4);
  });

  it("reports partial, missing, and stale layout evidence without claiming a clean inspection", async () => {
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({
      ...session, objects: [], layoutReport: { ...report, coverage: { ...report.coverage, state: "partial", reasons: ["missing-registry"] }, samples: [], findings: [] },
    });
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    expect(screen.getByText(/Partial layout coverage/)).toHaveTextContent("No semantic object registry");
    select();
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Close live HTML preview" }));

    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({ ...session, layoutReport: { ...report, sourceHash: "e".repeat(64) } });
    await openPreview();
    expect(screen.getByText(/Layout evidence is unavailable because it is invalid/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close live HTML preview" }));

    const withoutReport = { ...session };
    delete withoutReport.layoutReport;
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce(withoutReport);
    await openPreview();
    expect(screen.getByText(/Layout evidence is unavailable. Render/)).toBeInTheDocument();
  });

  it.each([
    ["project", { projectKey: "project_2" }],
    ["source hash", { sourceHash: "f".repeat(64) }],
    ["source edit", { dirty: true, scene: { ...scene, code: `${code} ` } }],
    ["rendered preview", { previewIdentity: "video_2" }],
    ["scene", { scene: { ...scene, id: "other_scene" } }],
  ] as Array<[string, Partial<HtmlLayoutPreviewProps>]>)("revokes the session and clears selection after a change of %s", async (_name, change) => {
    const view = render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    select();
    expect(useHtmlLayoutStore.getState().draft).not.toBeNull();
    view.rerender(<HtmlLayoutPreview {...props} {...change}/>);
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledExactlyOnceWith(capability);
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
  });

  it("closes active and pending sessions and revokes a frame that navigates", async () => {
    const view = render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    select();
    fireEvent.click(screen.getByRole("button", { name: "Close live HTML preview" }));
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(1);
    expect(useHtmlLayoutStore.getState().draft).toBeNull();

    let resolve!: (value: unknown) => void;
    vi.mocked(commands.openHtmlLayoutPreview).mockReturnValueOnce(new Promise((done) => { resolve = done; }));
    fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
    fireEvent.click(screen.getByRole("button", { name: "Close live HTML preview" }));
    await act(async () => { resolve(session); });
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(2);
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();

    const iframe = await openPreview();
    fireEvent.load(iframe);
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(3);

    await openPreview();
    act(() => revokeHtmlLayoutPreview());
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(4);
    await openPreview();
    view.unmount();
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(5);
  });

  it("refuses mismatched sessions and unsafe URLs, and does not offer live selection for Manim", async () => {
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({ ...session, sourceHash: "f".repeat(64) });
    const view = render(<HtmlLayoutPreview {...props}/>);
    fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("does not match");
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledWith(capability);

    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({ ...session, url: "javascript:alert(1)" });
    fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
    expect(await screen.findByText("The host returned an invalid live HTML preview.")).toBeInTheDocument();

    view.rerender(<HtmlLayoutPreview {...props} scene={{ ...scene, engineKind: "manim", className: "Scene", entryPoint: undefined, manifestPath: undefined } as unknown as HtmlLayoutPreviewProps["scene"]}/>);
    expect(screen.queryByRole("button", { name: "Open live HTML preview" })).not.toBeInTheDocument();
  });

  it("does not submit a selection to another scene or to a planning request", async () => {
    const chat = chatProps();
    const other = { ...scene, id: "other_scene", title: "Other" };
    const view = render(<><HtmlLayoutPreview {...props}/><EditWorkspace {...chat} scenes={[scene, other]} sceneSessionId={other.id} activeTask={{ ...task, targetSceneId: other.id }}/></>);
    await openPreview();
    select();
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Change this" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    expect(await screen.findByText(/can only be sent in a code-only follow-up/)).toBeInTheDocument();
    expect(chat.onStart).not.toHaveBeenCalled();

    view.rerender(<><HtmlLayoutPreview {...props}/><EditWorkspace {...chat} activeTask={null}/></>);
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Change this" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    expect(chat.onStart).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Remove HTML selection" }));
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
  });

  it("pauses, seeks and selects objects and groups with no native IPC, model call or source edit", async () => {
    const chat = chatProps();
    render(<><HtmlLayoutPreview {...props}/><EditWorkspace {...chat}/></>);
    await openPreview();
    expect(commands.openHtmlLayoutPreview).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    send({ type: "evs:html-time", capability, timeSeconds: 1.5, playing: true });
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(lastControl()).toEqual({ type: "evs:html-control", capability, action: "pause" });
    send({ type: "evs:html-time", capability, timeSeconds: 1.75, playing: false });
    expect(screen.getByLabelText("Live HTML time")).toHaveValue("1.75");
    expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();

    // A click inside the paused frame resolves to the paused scene-local time.
    select({ ...selection, timeSeconds: 1.75 });
    expect(useHtmlLayoutStore.getState().draft?.selection).toEqual({ ...selection, timeSeconds: 1.75 });
    expect(screen.getByText("Selected object: Opening title (title)")).toBeInTheDocument();
    expect(screen.getByText(/at 1\.75 s/)).toBeInTheDocument();
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: "title" });
    expect(lastControl("seek")).toEqual({ type: "evs:html-control", capability, action: "seek", timeSeconds: 1.75 });

    // Seeking clears the selection and its highlight because it belonged to another moment.
    fireEvent.change(screen.getByLabelText("Live HTML time"), { target: { value: "6.5" } });
    expect(lastControl("seek")).toEqual({ type: "evs:html-control", capability, action: "seek", timeSeconds: 6.5 });
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: null });
    expect(useHtmlLayoutStore.getState().draft).toBeNull();

    fireEvent.change(screen.getByLabelText("HTML selection type"), { target: { value: "group" } });
    select({ ...selection, kind: "group", objectId: "diagram", timeSeconds: 6.5 });
    expect(useHtmlLayoutStore.getState().draft?.selection).toEqual({ ...selection, kind: "group", objectId: "diagram", timeSeconds: 6.5 });
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: "diagram" });
    expect(lastControl("update")).toMatchObject({ selectionMode: "group", selection: { kind: "group", objectId: "diagram", timeSeconds: 6.5 } });
    fireEvent.click(screen.getByLabelText("Show areas"));
    fireEvent.click(screen.getByLabelText("Show findings"));
    fireEvent.click(screen.getByRole("button", { name: "Clear selection" }));
    expect(useHtmlLayoutStore.getState().draft).toBeNull();
    expect(lastControl("highlight")).toEqual({ type: "evs:html-control", capability, action: "highlight", objectId: null });

    expect(ipc.invoke).not.toHaveBeenCalled();
    expect(chat.onStart).not.toHaveBeenCalled();
    expect(commands.startSceneTask).not.toHaveBeenCalled();
    expect(commands.writeSceneCode).not.toHaveBeenCalled();
    expect(commands.openHtmlLayoutPreview).toHaveBeenCalledTimes(1);
    expect(commands.closeHtmlLayoutPreview).not.toHaveBeenCalled();
    // The frame only ever receives bounded playback, highlight and overlay controls.
    for (const [message, target] of post.mock.calls as Array<[Record<string, unknown>, string]>) {
      expect(target).toBe("*");
      expect(["pause", "play", "seek", "highlight", "update"]).toContain(message.action);
      expect(message.capability).toBe(capability);
    }
  });

  it("presents layout warnings and areas from the report and offers no drag or resize controls", async () => {
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce({
      ...session,
      objects: [...session.objects, { objectId: "label", kind: "object", name: "Axis label" }],
      layoutReport: {
        ...report,
        samples: [...report.samples, { phaseId: "phase_2", timeSeconds: 7, objects: [
          { kind: "object", objectId: "label", visibility: "visible", bounds: { left: 0.92, bottom: 0.1, right: 1.08, top: 0.2 } },
          { kind: "object", objectId: "curve", visibility: "hidden" },
        ] }],
        findings: [...report.findings,
          { ruleId: "HTML_LAYOUT_SAFE_FRAME", severity: "advisory", phaseId: "phase_2", timeSeconds: 7, objectIds: ["label"], measuredValue: 153.6, unit: "px" },
          { ruleId: "HTML_LAYOUT_WRONG_AREA", severity: "advisory", phaseId: "phase_2", timeSeconds: 7, objectIds: ["label"], areaId: "top", measuredValue: 0.4, unit: "ratio" },
          { ruleId: "HTML_LAYOUT_SMALL_TEXT", severity: "advisory", phaseId: "phase_2", timeSeconds: 7, objectIds: ["label"], measuredValue: 14.25, unit: "px" },
        ],
      },
    });
    render(<HtmlLayoutPreview {...props}/>);
    await openPreview();
    expect(screen.getByText(/Layout checked at 2 sampled moments\. Moments between samples were not checked\./)).toBeInTheDocument();
    expect(screen.getByText(/4 advisory layout warnings\. Layout warnings are advisory and do not prevent export\./)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Layout findings" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Show findings"));
    const findings = within(screen.getByRole("list", { name: "Layout findings" })).getAllByRole("listitem");
    expect(findings.map((item) => item.textContent)).toEqual([
      "2.00 s Overlapping objects · Opening title (title), curve · phase_1 · 0.5 ratio",
      "7.00 s Outside safe frame · Axis label (label) · phase_2 · 153.6 px",
      "7.00 s Outside assigned area · Axis label (label) · phase_2 · Top area · 0.4 ratio",
      "7.00 s Small text · Axis label (label) · phase_2 · 14.25 px",
    ]);
    expect(screen.getByText("Measurement thresholds").closest("details")).toHaveTextContent("html-layout-1: overflow above 1 px; overlap above 1%; text below 24 px at 1080p");
    // Overlays follow the nearest sampled moment, and hidden objects receive no finding box.
    expect(screen.getByText("Overlay shows the nearest sampled moment: 2.00 s.")).toBeInTheDocument();
    fireEvent.click(within(screen.getByRole("list", { name: "Layout findings" })).getAllByRole("button", { name: "7.00 s" })[0]);
    expect(screen.getByText("Overlay shows the nearest sampled moment: 7.00 s.")).toBeInTheDocument();
    const overlay = lastControl("update") as { overlays: { areas: unknown[]; findings: Array<{ ruleId: string; bounds: unknown[] }> } };
    expect(overlay.overlays.findings.map((finding) => [finding.ruleId, finding.bounds.length])).toEqual([
      ["HTML_LAYOUT_SAFE_FRAME", 1], ["HTML_LAYOUT_WRONG_AREA", 1], ["HTML_LAYOUT_SMALL_TEXT", 1],
    ]);
    fireEvent.click(screen.getByLabelText("Show areas"));
    expect(screen.getByRole("list", { name: "Approved areas" })).toHaveTextContent("Top area");
    expect(screen.getByRole("button", { name: "Export project" })).toBeEnabled();

    const preview = screen.getByRole("region", { name: "Live HTML authoring preview" });
    expect(preview.querySelectorAll("[draggable='true'], [data-resize], [class*='resize'], [class*='drag']")).toHaveLength(0);
    expect(within(preview).queryAllByRole("button", { name: /drag|resize|move|width|height|position/i })).toHaveLength(0);
    expect(within(preview).getAllByRole("slider").map((slider) => slider.getAttribute("aria-label"))).toEqual(["Live HTML time"]);
    expect(within(preview).queryAllByRole("spinbutton")).toHaveLength(0);
    expect(within(preview).queryAllByRole("textbox")).toHaveLength(0);
    for (const [message] of post.mock.calls as Array<[Record<string, unknown>]>) {
      for (const key of ["bounds", "x", "y", "width", "height", "style", "source", "html"]) expect(message).not.toHaveProperty(key);
    }
  });
});
