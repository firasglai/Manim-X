import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useRejectedSceneCode } from "./useRejectedSceneCode";
import { ManimCodePanel } from "../components/ManimCodePanel";
import { EditWorkspace } from "../components/EditWorkspace";
import { fixRejectedSceneCode, readRejectedSceneCode } from "../services/tauriCommands";
import { MAX_MANUAL_FIX_ATTEMPTS, type RejectedSceneCode, type SceneTask } from "../types/agent";
import type { FixWithAiPayload } from "../components/RejectedCodeView";

vi.mock("@monaco-editor/react", () => ({
  default: ({ value, options }: { value: string; options?: { ariaLabel?: string } }) => <textarea aria-label={options?.ariaLabel ?? "Manim code editor"} value={value} readOnly />,
}));
vi.mock("../services/tauriCommands", () => ({
  isDesktopRuntime: () => true,
  readRejectedSceneCode: vi.fn(),
  fixRejectedSceneCode: vi.fn(),
  listSceneTaskArtifactRevisions: vi.fn(async () => []),
  inspectLatexAttachment: vi.fn(),
  approveLatexAttachment: vi.fn(),
  readTaskRetrievalEvidence: vi.fn(),
}));

const scene = { id: "scene_1", title: "Existing", className: "GenScene", codePath: "scenes/scene_1.py", status: "ready" as const, durationLabel: "12 sec", durationSeconds: 12, code: "class GenScene(Scene): pass" };
const failedTask = {
  schemaVersion: 5, taskId: "task_1", runId: "task_1", projectId: "project_1", operation: "modify", prompt: "Draw", durationSeconds: 10, targetSceneId: "scene_1",
  status: "failed", createdAt: "2026-11-19T10:00:00Z", updatedAt: "2026-11-19T10:05:00Z", approvalGates: { educational: "approved", production: "pending" }, artifacts: {}, repairAttempts: 0,
  diagnostics: [{ code: "CODE_SAFETY_INVALID", message: "import numpy is not allowed", createdAt: "2026-11-19T10:05:00Z" }],
} as unknown as SceneTask;
const rejected: RejectedSceneCode = {
  schemaVersion: 1, projectId: "project_1", runId: "task_1", jobId: "planning_1", taskId: "task_1", checkpoint: "code",
  attempts: [{ attempt: 0, sourceCode: "import numpy as np\n", sourceHash: "a".repeat(64), failureCode: "CODE_SAFETY_INVALID", timestamp: "2026-11-19T10:04:00Z", issues: [{ category: "FORBIDDEN_TEMPLATE_IMPORT", message: "numpy is not allowed.", severity: "blocking", line: 1 }] }],
  finalAttempt: 0, autoRepairAttempts: 2, maxAutoRepairAttempts: 2, terminalCode: "CODE_SAFETY_INVALID", createdAt: "2026-11-19T10:05:00Z",
};
const noop = async () => {};
const chatProps = { projectOpen: true, scenes: [scene], runningTaskId: null, status: "Idle", renderActive: false, renderPercentage: null, renderElapsedMs: 0, onStart: noop, onApproveEducational: noop, onApproveProduction: noop, onAccept: noop, onReject: noop, onRepair: noop, onRetryRender: noop, onRegenerate: noop, onCancelPlanning: noop, onCancelRender: noop };

/** The same wiring App.tsx has: the host-owned evidence feeds the chat and the code panel, and both call one handler that sends IDs only. */
function Workspace({ task, onStart = noop, runningTaskId = null }: { task: SceneTask | null; onStart?: (request: unknown) => Promise<void>; runningTaskId?: string | null }) {
  const rejectedCode = useRejectedSceneCode(task);
  const fixesLeft = Math.max(0, MAX_MANUAL_FIX_ATTEMPTS - (task?.manualFixAttempts ?? 0));
  const onFix = async (payload: FixWithAiPayload, note?: string) => { await fixRejectedSceneCode(payload.taskId, payload.jobId, payload.attempt, note); };
  return <>
    <EditWorkspace {...chatProps} onStart={onStart} runningTaskId={runningTaskId} activeTask={task} sceneSessionId="scene_1" rejectedCode={rejectedCode} onFixRejected={onFix} />
    <ManimCodePanel scene={scene} rejectedCode={rejectedCode} fixesLeft={fixesLeft} onFixWithAi={rejectedCode && fixesLeft > 0 && !runningTaskId ? (payload) => { void onFix(payload); } : undefined}
      fixUnavailableReason={rejectedCode && fixesLeft === 0 ? "AI fix limit reached (3 of 3). Edit the code yourself or start a new request." : undefined} />
  </>;
}

beforeEach(() => { vi.mocked(readRejectedSceneCode).mockReset(); vi.mocked(fixRejectedSceneCode).mockReset(); });

describe("rejected code beside the scene task", () => {
  it("shows the rejected panel for a failed task and keeps the technical diagnostics disclosure", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    render(<Workspace task={failedTask} />);
    expect(await screen.findByRole("region", { name: "Rejected code" })).toBeInTheDocument();
    expect(readRejectedSceneCode).toHaveBeenCalledWith("task_1");
    expect(screen.getByText("Technical diagnostics")).toBeInTheDocument();
    expect(screen.getByText(/CODE_SAFETY_INVALID: import numpy is not allowed/)).toBeInTheDocument();
  });

  it("shows only the existing diagnostics when no rejected evidence exists", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(null);
    render(<Workspace task={failedTask} />);
    await waitFor(() => expect(readRejectedSceneCode).toHaveBeenCalled());
    expect(screen.queryByRole("region", { name: "Rejected code" })).not.toBeInTheDocument();
    expect(screen.getByText("Technical diagnostics")).toBeInTheDocument();
    expect((screen.getByRole("textbox", { name: "Manim code editor" }) as HTMLTextAreaElement).value).toBe(scene.code);
  });

  it("does not look for evidence on a task that is not failed or cancelled, and survives a read error", async () => {
    const { rerender } = render(<Workspace task={{ ...failedTask, status: "waitingCodeReview" } as SceneTask} />);
    expect(readRejectedSceneCode).not.toHaveBeenCalled();
    vi.mocked(readRejectedSceneCode).mockRejectedValue(new Error("unreadable"));
    rerender(<Workspace task={{ ...failedTask, status: "cancelled" } as SceneTask} />);
    await waitFor(() => expect(readRejectedSceneCode).toHaveBeenCalledWith("task_1"));
    expect(screen.queryByRole("region", { name: "Rejected code" })).not.toBeInTheDocument();
  });
});

describe("manual Fix with AI from the scene chat (Decision 0050)", () => {
  const sourceMarker = "import numpy as np";

  it("starts the fix from the code panel button with IDs and the attempt only, never the source", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    vi.mocked(fixRejectedSceneCode).mockResolvedValue({ task: failedTask });
    render(<Workspace task={failedTask} />);
    const panel = within(await screen.findByRole("region", { name: "Rejected code" }));
    fireEvent.click(panel.getByRole("button", { name: "Fix with AI (3 left)" }));
    await waitFor(() => expect(fixRejectedSceneCode).toHaveBeenCalledTimes(1));
    expect(fixRejectedSceneCode).toHaveBeenCalledWith("task_1", "planning_1", 0, undefined);
    expect(JSON.stringify(vi.mocked(fixRejectedSceneCode).mock.calls)).not.toContain(sourceMarker);
  });

  it("offers the same action in the chat's task result with the stored issue summary", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    vi.mocked(fixRejectedSceneCode).mockResolvedValue({ task: failedTask });
    render(<Workspace task={failedTask} />);
    expect(await screen.findByText("Rejected before rendering:")).toBeInTheDocument();
    expect(screen.getByText(/1 error on line 1: numpy is not allowed\./, { selector: "p" })).toBeInTheDocument();
    fireEvent.click(within(screen.getByRole("region", { name: "Project AI chat" })).getByRole("button", { name: "Fix with AI (3 left)" }));
    await waitFor(() => expect(fixRejectedSceneCode).toHaveBeenCalledWith("task_1", "planning_1", 0, undefined));
  });

  it("treats a message sent while rejected code exists as instructions for that fix", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    vi.mocked(fixRejectedSceneCode).mockResolvedValue({ task: failedTask });
    const onStart = vi.fn(async () => {});
    render(<Workspace task={failedTask} onStart={onStart} />);
    expect(await screen.findByText(/Fixing rejected code: 1 error on line 1/)).toBeInTheDocument();
    const prompt = screen.getByLabelText("Scene task prompt") as HTMLTextAreaElement;
    expect(prompt.placeholder).toMatch(/how to fix the rejected code/);
    expect(screen.getByRole("button", { name: "Fix rejected code with AI" })).toBeDisabled();
    fireEvent.change(prompt, { target: { value: "  keep the circle blue  " } });
    fireEvent.click(screen.getByRole("button", { name: "Fix rejected code with AI" }));
    await waitFor(() => expect(fixRejectedSceneCode).toHaveBeenCalledWith("task_1", "planning_1", 0, "keep the circle blue"));
    expect(onStart).not.toHaveBeenCalled();
    await waitFor(() => expect(prompt.value).toBe(""));
  });

  it("lets the user drop the chip to start an ordinary new request instead", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    const onStart = vi.fn(async () => {});
    render(<Workspace task={failedTask} onStart={onStart} />);
    fireEvent.click(await screen.findByRole("button", { name: "Start a new request instead of fixing the rejected code" }));
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Draw a square instead" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledWith(expect.objectContaining({ prompt: "Draw a square instead" })));
    expect(fixRejectedSceneCode).not.toHaveBeenCalled();
  });

  it("is absent without evidence, for a running job, and keeps the normal send path unchanged", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(null);
    const onStart = vi.fn(async () => {});
    const { rerender } = render(<Workspace task={failedTask} onStart={onStart} />);
    await waitFor(() => expect(readRejectedSceneCode).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/Fixing rejected code/)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "Try a different idea" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));

    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    rerender(<Workspace task={{ ...failedTask, updatedAt: "2026-11-19T10:06:00Z" } as SceneTask} onStart={onStart} runningTaskId="task_1" />);
    await screen.findByRole("region", { name: "Rejected code" });
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Fix rejected code with AI" })).not.toBeInTheDocument();
    expect(fixRejectedSceneCode).not.toHaveBeenCalled();
  });

  it("shows the limit message instead of the action once the host's three attempts are used", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(rejected);
    const onStart = vi.fn(async () => {});
    render(<Workspace task={{ ...failedTask, manualFixAttempts: 3 } as SceneTask} onStart={onStart} />);
    await screen.findByRole("region", { name: "Rejected code" });
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).not.toBeInTheDocument();
    expect(screen.getAllByText(/AI fix limit reached \(3 of 3\)/).length).toBeGreaterThanOrEqual(2);
    expect(screen.queryByText(/Fixing rejected code:/)).not.toBeInTheDocument();
    // The composer falls back to the ordinary path.
    fireEvent.change(screen.getByLabelText("Scene task prompt"), { target: { value: "New idea" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scene task" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));
  });

  it("records each manual fix in the chat as the request and the rejected-code summary", async () => {
    vi.mocked(readRejectedSceneCode).mockResolvedValue(null);
    const fixing = { ...failedTask, status: "generatingCode", manualFixAttempts: 2, manualFixes: [
      { requestedAt: "2026-11-19T10:06:00Z", fromJobId: "planning_1", attempt: 0, summary: "1 error on line 3: Scene code cannot import 'numpy'.", note: "keep it blue", rejectedSourceHashes: ["a".repeat(64)] },
      { requestedAt: "2026-11-19T10:08:00Z", fromJobId: "planning_2", attempt: 1, summary: "1 error on line 4: Scene code cannot import 'scipy'.", rejectedSourceHashes: ["b".repeat(64)] },
    ] } as unknown as SceneTask;
    render(<Workspace task={fixing} runningTaskId="task_1" />);
    expect(screen.getByText("keep it blue")).toBeInTheDocument();
    expect(screen.getByText("Fixing rejected code: 1 error on line 3: Scene code cannot import 'numpy'.")).toBeInTheDocument();
    expect(screen.getByText("Fix the rejected code with AI.")).toBeInTheDocument();
    expect(screen.getByText(/line 4: Scene code cannot import 'scipy'/)).toBeInTheDocument();
    expect(screen.getAllByText("Fix rejected code")).toHaveLength(2);
  });
});
