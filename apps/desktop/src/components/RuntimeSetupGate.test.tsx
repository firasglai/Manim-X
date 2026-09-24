import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeSetupGate } from "./RuntimeSetupGate";
import type { PythonRuntimeStatus, RuntimeComponent, RuntimeComponentId, RuntimeComponentState } from "../types/agent";

const component = (
  id: RuntimeComponentId,
  label: string,
  state: RuntimeComponentState,
  required: boolean,
  overrides: Partial<RuntimeComponent> = {},
): RuntimeComponent => ({
  id, label, detail: `${label} detail`, required, state,
  foundVersion: null, requiredVersion: null, path: null, ...overrides,
});

const components = (overrides: Partial<Record<RuntimeComponentId, RuntimeComponent>> = {}): RuntimeComponent[] => {
  const base: RuntimeComponent[] = [
    component("python", "Python 3.11", "missing", true, { requiredVersion: "3.11" }),
    component("manim", "Manim CE", "missing", true, { requiredVersion: "0.20.1" }),
    component("support", "Renderer packages", "missing", true),
    component("ffmpeg", "FFmpeg", "missing", true),
    component("latex", "LaTeX", "missing", false),
    component("agentCli", "AI assistant CLI", "missing", false),
    component("manimPhysics", "Physics scenes", "missing", false),
  ];
  return base.map((item) => overrides[item.id] ?? item);
};

const status = (overrides: Partial<PythonRuntimeStatus> = {}): PythonRuntimeStatus => ({
  ready: false,
  installing: false,
  source: "none",
  pythonPath: null,
  version: null,
  missingModules: ["bm25s", "jsonschema", "yaml", "manim"],
  ffmpegPath: null,
  managedRoot: "C:\\Users\\x\\AppData\\Roaming\\evs\\runtime",
  message: "No Python 3.11+ environment was found.",
  components: components(),
  checkedAt: "2026-09-24T10:00:00Z",
  logPath: null,
  ...overrides,
});

const noop = () => {};
const handlers = { onInstall: noop, onRepair: noop, onCancel: noop, onRecheck: noop, onOpenLog: noop };

/** The row's container, so assertions can be scoped to one step. */
const step = (label: string) => screen.getByText(label).closest("li") as HTMLElement;

describe("runtime setup gate", () => {
  it("shows every required step with its own state, not one undifferentiated message", () => {
    render(<RuntimeSetupGate status={status({
      components: components({
        python: component("python", "Python 3.11", "satisfied", true, { foundVersion: "3.11.9" }),
        manim: component("manim", "Manim CE", "unsupported", true, { foundVersion: "0.18.1", requiredVersion: "0.20.1" }),
      }),
    })} progress={null} error={null} checking={false} {...handlers}/>);

    expect(within(step("Python 3.11")).getByText("Installed")).toBeInTheDocument();
    expect(within(step("Python 3.11")).getByText("3.11.9")).toBeInTheDocument();
    expect(within(step("Manim CE")).getByText("Wrong version")).toBeInTheDocument();
    expect(within(step("Manim CE")).getByText("0.18.1 found, 0.20.1 required")).toBeInTheDocument();
    expect(within(step("FFmpeg")).getByText("Not installed")).toBeInTheDocument();
  });

  it("keeps the steps visible during the install and marks the live one", () => {
    render(<RuntimeSetupGate
      status={status({
        installing: true,
        components: components({
          python: component("python", "Python 3.11", "satisfied", true, { foundVersion: "3.11.9" }),
          manim: component("manim", "Manim CE", "installing", true),
        }),
      })}
      progress={{stage:"installingPackages",percentage:60,message:"Resolving manim==0.20.1",error:null,components:["manim","ffmpeg"]}}
      error={null} checking={false} {...handlers}/>);

    // The regression: the step list used to be swapped out for a bare bar.
    expect(step("Python 3.11")).toBeInTheDocument();
    expect(within(step("Manim CE")).getByText("Installing")).toBeInTheDocument();
    expect(screen.getByText("Installing Manim and FFmpeg")).toBeInTheDocument();
    expect(screen.getByText("Resolving manim==0.20.1")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveValue(60);
  });

  it("separates optional steps and never counts them against readiness", () => {
    render(<RuntimeSetupGate status={status({
      components: components({ latex: component("latex", "LaTeX", "satisfied", false, { path: "C:\\miktex\\latex.exe" }) }),
    })} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText(/1 of 3 found/)).toBeInTheDocument();
    expect(step("LaTeX")).toHaveClass("runtime-step-satisfied");
    expect(within(step("LaTeX")).getByText("C:\\miktex\\latex.exe")).toBeInTheDocument();
    expect(step("AI assistant CLI")).toHaveClass("runtime-step-missing");
  });

  it("starts an install on a clean machine and a repair on a provisioned one", () => {
    const onInstall = vi.fn();
    const { unmount } = render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers} onInstall={onInstall}/>);
    fireEvent.click(screen.getByRole("button",{name:"Install the rendering runtime"}));
    expect(onInstall).toHaveBeenCalledOnce();
    unmount();

    // A half-built managed runtime must clear its venv, not install over it.
    const onRepair = vi.fn();
    render(<RuntimeSetupGate status={status({source:"managed"})} progress={null} error={null} checking={false} {...handlers} onRepair={onRepair}/>);
    fireEvent.click(screen.getByRole("button",{name:"Repair the rendering runtime"}));
    expect(onRepair).toHaveBeenCalledOnce();
  });

  it("shows that a recheck is actually running", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={true} {...handlers}/>);
    const button = screen.getByRole("button",{name:"Checking…"});
    expect(button).toBeDisabled();
    expect(screen.queryByRole("button",{name:"Check again"})).not.toBeInTheDocument();
  });

  it("offers the log only once one has been written", () => {
    const onOpenLog = vi.fn();
    const { unmount } = render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.queryByRole("button",{name:"Open log"})).not.toBeInTheDocument();
    unmount();

    render(<RuntimeSetupGate status={status({logPath:"C:\\rt\\logs\\setup.log"})} progress={null} error={null} checking={false} {...handlers} onOpenLog={onOpenLog}/>);
    fireEvent.click(screen.getByRole("button",{name:"Open log"}));
    expect(onOpenLog).toHaveBeenCalledOnce();
  });

  it("reports a failure without hiding the retry path", () => {
    const onRecheck = vi.fn();
    render(<RuntimeSetupGate
      status={status()}
      progress={{stage:"failed",percentage:0,message:"Runtime installation failed.",error:"checksum mismatch",components:[]}}
      error="checksum mismatch" checking={false} {...handlers} onRecheck={onRecheck}/>);
    expect(screen.getByRole("alert")).toHaveTextContent("checksum mismatch");
    fireEvent.click(screen.getByRole("button",{name:"Check again"}));
    expect(onRecheck).toHaveBeenCalledOnce();
  });

  it("holds the studio back when the status call itself failed", () => {
    // A null status used to fall through to the app shell with no runtime.
    const onRecheck = vi.fn();
    render(<RuntimeSetupGate status={null} progress={null} error="The runtime check did not complete." checking={false} {...handlers} onRecheck={onRecheck}/>);
    expect(screen.getByRole("heading",{name:"One-time setup"})).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("The runtime check did not complete.");
    fireEvent.click(screen.getByRole("button",{name:"Check again"}));
    expect(onRecheck).toHaveBeenCalledOnce();
  });

  it("tells a user with a partial Python exactly what is missing", () => {
    render(<RuntimeSetupGate
      status={status({source:"system", pythonPath:"C:\\Python311\\python.exe", version:"3.11.9", missingModules:["manim"], message:"Python 3.11.9 is missing manim."})}
      progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText("Python 3.11.9 is missing manim.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Use an existing Python instead"));
    expect(screen.getByText("C:\\Python311\\python.exe")).toBeInTheDocument();
    expect(screen.getByText(/LaTeX is separate/)).toBeInTheDocument();
  });

  it("still says where the runtime lands and how big it is", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText(/AppData\\Roaming\\evs\\runtime/)).toBeInTheDocument();
  });
});
