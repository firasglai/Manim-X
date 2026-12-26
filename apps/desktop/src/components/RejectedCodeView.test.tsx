import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RejectedCodeView } from "./RejectedCodeView";
import { summarizeIssues } from "../state/rejectedIssues";
import { ManimCodePanel } from "./ManimCodePanel";
import type { RejectedSceneCode } from "../types/agent";

const editor = vi.hoisted(() => ({
  createDecorationsCollection: vi.fn(),
  revealLineInCenter: vi.fn(),
  setPosition: vi.fn(),
}));
vi.mock("@monaco-editor/react", async () => {
  const React = await import("react");
  function MockEditor({ value, onMount, options }: { value: string; onMount?: (instance: unknown, monaco: unknown) => void; options?: { ariaLabel?: string; readOnly?: boolean } }) {
    const mounted = React.useRef(false);
    React.useEffect(() => {
      if (mounted.current) return;
      mounted.current = true;
      onMount?.(editor, {});
    }, [onMount]);
    return <textarea aria-label={options?.ariaLabel ?? "Monaco"} value={value} readOnly={options?.readOnly} data-read-only={String(options?.readOnly)} />;
  }
  return { default: MockEditor };
});

const hash = (character: string) => character.repeat(64);
const original = "from manim import *\n\nimport numpy as np\n\nclass GenScene(Scene):\n    def construct(self): pass\n";
const corrected = "from manim import *\nimport scipy\n\nclass GenScene(Scene):\n    def construct(self): self.wait()\n";

function fixture(overrides: Partial<RejectedSceneCode> = {}): RejectedSceneCode {
  return {
    schemaVersion: 1, projectId: "project_1", runId: "task_1", jobId: "planning_1", taskId: "task_1", sceneId: "scene_1", checkpoint: "code",
    attempts: [
      {
        attempt: 0, sourceCode: original, sourceHash: hash("a"), failureCode: "CODE_SAFETY_INVALID", timestamp: "2026-11-19T10:00:00Z",
        issues: [
          { category: "FORBIDDEN_TEMPLATE_IMPORT", message: "numpy is not allowed.", severity: "blocking", source: "safety-check", line: 3, column: 0, suggestion: "Use plain Python math." },
          { category: "SYNTAX_WARNING", message: "Unused name.", severity: "warning", line: 5 },
          { category: "SCENE_CLASS_INVALID", message: "No scene class found.", severity: "blocking", source: "scene-class" },
        ],
      },
      {
        attempt: 1, sourceCode: corrected, sourceHash: hash("b"), failureCode: "CODE_SAFETY_INVALID", timestamp: "2026-11-19T10:01:00Z",
        issues: [{ category: "FORBIDDEN_TEMPLATE_IMPORT", message: "scipy is not allowed.", severity: "blocking", line: 2, repeatedAt: [{ line: 4 }] }],
      },
    ],
    finalAttempt: 1, autoRepairAttempts: 2, maxAutoRepairAttempts: 2, terminalCode: "CODE_SAFETY_INVALID", createdAt: "2026-11-19T10:02:00Z",
    ...overrides,
  };
}

beforeEach(() => { vi.clearAllMocks(); });

describe("RejectedCodeView", () => {
  it("states that the code is rejected and not applied, with the final attempt's blocking count", () => {
    render(<RejectedCodeView rejected={fixture()} />);
    expect(screen.getByRole("region", { name: "Rejected code" })).toBeInTheDocument();
    expect(screen.getByText("Rejected code, not applied")).toBeInTheDocument();
    expect(screen.getByText("CODE_SAFETY_INVALID", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText(/1 blocking error/)).toBeInTheDocument();
    expect(screen.getByText(/Auto-corrected 2×, still failing/)).toBeInTheDocument();
    expect(screen.getByText(/never saved to the scene, rendered or run/)).toBeInTheDocument();
    // The final attempt is shown first, read-only.
    const editorBox = screen.getByRole("textbox", { name: /Rejected Manim code, Correction 1/ }) as HTMLTextAreaElement;
    expect(editorBox.value).toBe(corrected);
    expect(editorBox).toHaveAttribute("data-read-only", "true");
  });

  it("lists each issue by line and decorates those lines in the editor", () => {
    render(<RejectedCodeView rejected={fixture({ finalAttempt: 0, attempts: [fixture().attempts[0]], autoRepairAttempts: 0 })} />);
    expect(screen.getByText(/No automatic correction was run/)).toBeInTheDocument();
    expect(screen.getByText(/2 blocking errors/)).toBeInTheDocument();
    expect(screen.getByText(/plus 1 warning/)).toBeInTheDocument();
    const lined = within(screen.getByRole("list", { name: "Issues with a line" }));
    const numpyRow = lined.getByRole("button", { name: /Line 3:1\s*FORBIDDEN_TEMPLATE_IMPORT\s*numpy is not allowed\./ });
    expect(numpyRow).toBeInTheDocument();
    expect(lined.getByText("Suggestion: Use plain Python math.")).toBeInTheDocument();
    expect(lined.getByRole("button", { name: /Line 5/ })).toBeInTheDocument();
    // A finding without a line sits in its own group and is not a navigation target.
    const noLine = within(screen.getByRole("region", { name: "Issues without a line" }));
    expect(noLine.getByText("No line")).toBeInTheDocument();
    expect(noLine.getByText("No scene class found.")).toBeInTheDocument();
    expect(noLine.queryByRole("button")).not.toBeInTheDocument();
    const decorations = editor.createDecorationsCollection.mock.calls[0][0] as Array<{ range: { startLineNumber: number }; options: { className: string; hoverMessage: { value: string } } }>;
    expect(decorations.map((item) => item.range.startLineNumber)).toEqual([3, 5]);
    expect(decorations[0].options.className).toBe("evs-rejected-line");
    expect(decorations[1].options.className).toBe("evs-rejected-line-warn");
    expect(decorations[0].options.hoverMessage.value).toContain("numpy is not allowed");
  });

  it("reveals the line in the editor when an issue row is clicked", () => {
    render(<RejectedCodeView rejected={fixture({ finalAttempt: 0, attempts: [fixture().attempts[0]] })} />);
    fireEvent.click(screen.getByRole("button", { name: /Line 3/ }));
    expect(editor.revealLineInCenter).toHaveBeenCalledWith(3);
    expect(editor.setPosition).toHaveBeenCalledWith({ lineNumber: 3, column: 1 });
    expect(screen.getByRole("button", { name: /Line 3/ })).toHaveAttribute("aria-current", "true");
  });

  it("switches attempts, showing that attempt's source, counts and issues", () => {
    render(<RejectedCodeView rejected={fixture()} />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((tab) => tab.getAttribute("aria-label"))).toEqual(["Original, 2 blocking errors", "Correction 1, 1 blocking error"]);
    expect(screen.getByRole("tab", { name: /Correction 1/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("scipy is not allowed.")).toBeInTheDocument();
    expect(screen.getByText("+1 more line")).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByRole("tab", { name: /Original/ }), { button: 0, ctrlKey: false });
    expect((screen.getByRole("textbox", { name: /Rejected Manim code, Original/ }) as HTMLTextAreaElement).value).toBe(original);
    expect(screen.getByText("numpy is not allowed.")).toBeInTheDocument();
    expect(screen.queryByText("scipy is not allowed.")).not.toBeInTheDocument();
  });

  it("offers Fix with AI only when a handler is provided, and passes IDs rather than source", () => {
    const { rerender } = render(<RejectedCodeView rejected={fixture()} />);
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).not.toBeInTheDocument();
    const onFixWithAi = vi.fn();
    rerender(<RejectedCodeView rejected={fixture()} onFixWithAi={onFixWithAi} />);
    fireEvent.click(screen.getByRole("button", { name: /Fix with AI/ }));
    expect(onFixWithAi).toHaveBeenCalledTimes(1);
    const payload = onFixWithAi.mock.calls[0][0];
    expect(payload).toMatchObject({ taskId: "task_1", jobId: "planning_1", attempt: 1 });
    expect(payload).not.toHaveProperty("sourceCode");
  });

  it("shows how many fixes remain, or why none can start, and summarizes the blocking issues", () => {
    const { rerender } = render(<RejectedCodeView rejected={fixture()} onFixWithAi={vi.fn()} fixesLeft={2} />);
    expect(screen.getByRole("button", { name: "Fix with AI (2 left)" })).toBeInTheDocument();
    rerender(<RejectedCodeView rejected={fixture()} fixesLeft={0} fixUnavailableReason="AI fix limit reached (3 of 3)." />);
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("AI fix limit reached (3 of 3).");
    expect(summarizeIssues(fixture().attempts[0].issues)).toBe("2 errors on line 3: numpy is not allowed.");
    expect(summarizeIssues([{ category: "X", message: "Only a hint", severity: "warning", line: 4 }])).toBe("1 error on line 4: Only a hint");
    expect(summarizeIssues([])).toBe("0 errors");
  });

  it("explains a cancelled run and a repeated correction", () => {
    const duplicate = fixture().attempts[1];
    render(<RejectedCodeView rejected={fixture({ terminalCode: "CANCELLED", autoRepairAttempts: 1, attempts: [fixture().attempts[0], { ...duplicate, failureCode: "DUPLICATE_CORRECTION_PROPOSAL", duplicateOfAttempt: 0, issues: [] }] })} />);
    expect(screen.getByText(/Auto-corrected 1×, then stopped/)).toBeInTheDocument();
    expect(screen.getByText(/No blocking errors recorded/)).toBeInTheDocument();
    expect(screen.getByText(/already been refused for \(Original\)/)).toBeInTheDocument();
    expect(screen.getByText(/No issue details were recorded/)).toBeInTheDocument();
  });
});

describe("ManimCodePanel with rejected code", () => {
  const scene = { id: "scene_1", title: "Scene", className: "GenScene", codePath: "scenes/scene_1.py", status: "ready" as const, durationLabel: "5 sec", durationSeconds: 5, code: "class GenScene(Scene): pass" };

  it("shows the rejected view and lets the user switch to the accepted scene code and back", () => {
    render(<ManimCodePanel scene={scene} rejectedCode={fixture()} />);
    expect(screen.getByText("Rejected Manim code")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Rejected code" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Scene code" }));
    expect(screen.queryByRole("region", { name: "Rejected code" })).not.toBeInTheDocument();
    expect((screen.getByRole("textbox", { name: "Monaco" }) as HTMLTextAreaElement).value).toBe(scene.code);
    fireEvent.click(screen.getByRole("button", { name: "Rejected" }));
    expect(screen.getByRole("region", { name: "Rejected code" })).toBeInTheDocument();
  });

  it("shows only the ordinary editor when there is no rejected evidence", () => {
    render(<ManimCodePanel scene={scene} rejectedCode={null} />);
    expect(screen.queryByRole("region", { name: "Rejected code" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Scene code" })).not.toBeInTheDocument();
    expect(screen.getByText("Manim code", { selector: "strong" })).toBeInTheDocument();
    expect((screen.getByRole("textbox", { name: "Monaco" }) as HTMLTextAreaElement).value).toBe(scene.code);
  });

  it("shows proposed HTML source during review without replacing the accepted source", () => {
    const htmlScene = { id: "scene_html", title: "Demo", engineKind: "html" as const, entryPoint: "BEATS" as const, manifestPath: "scenes/demo.manifest.json", codePath: "scenes/demo.html", status: "ready" as const, durationLabel: "5 sec", durationSeconds: 5, code: "<main>Accepted</main>" };
    render(<ManimCodePanel scene={htmlScene} proposedCode="<main>Proposed</main>" />);
    expect(screen.getByText("Proposed HTML code")).toBeInTheDocument();
    expect((screen.getByRole("textbox", { name: "Monaco" }) as HTMLTextAreaElement).value).toBe("<main>Proposed</main>");
    expect(htmlScene.code).toBe("<main>Accepted</main>");
  });
});
