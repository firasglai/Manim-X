import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeSetupGate } from "./RuntimeSetupGate";
import type { DeviceProbeStatus, PythonRuntimeStatus, RuntimeComponent, RuntimeComponentId, RuntimeComponentState } from "../types/agent";

const component = (
  id: RuntimeComponentId,
  label: string,
  state: RuntimeComponentState,
  required: boolean,
  overrides: Partial<RuntimeComponent> = {},
): RuntimeComponent => ({
  id, label, detail: `${label} detail`, required, state,
  foundVersion: null, requiredVersion: null, ...overrides,
});

/** The ManimGX stepper: an engine row, a separate checker row, and no LaTeX row. */
const components = (overrides: Partial<Record<RuntimeComponentId, RuntimeComponent>> = {}): RuntimeComponent[] => {
  const base: RuntimeComponent[] = [
    component("python", "Python 3.13", "missing", true, { requiredVersion: "3.13" }),
    component("engine", "ManimGX", "missing", true, { requiredVersion: "0.1.1" }),
    component("support", "Renderer packages", "missing", true),
    component("checker", "Static checker (ty)", "missing", true, { requiredVersion: "0.0.89" }),
    component("ffmpeg", "FFmpeg", "missing", true),
    component("agentCli", "AI assistant CLI", "missing", false),
  ];
  return base.map((item) => overrides[item.id] ?? item);
};

/** The ManimCE fallback stepper: no checker row, and LaTeX back as optional. */
const ceComponents = (): RuntimeComponent[] => [
  component("python", "Python 3.13", "satisfied", true, { foundVersion: "3.13.15", requiredVersion: "3.13" }),
  component("engine", "Manim CE", "satisfied", true, { foundVersion: "0.22.0", requiredVersion: "0.22.0" }),
  component("support", "Renderer packages", "satisfied", true),
  component("ffmpeg", "FFmpeg", "satisfied", true),
  component("latex", "LaTeX", "missing", false),
  component("agentCli", "AI assistant CLI", "missing", false),
];

const notRun: DeviceProbeStatus = { outcome: "notRun", reason: null };

const status = (overrides: Partial<PythonRuntimeStatus> = {}): PythonRuntimeStatus => ({
  ready: false,
  installing: false,
  source: "none",
  activeEngineId: null,
  activeEngineVersion: null,
  attemptedEngineId: "manimgx",
  deviceProbe: notRun,
  fallbackReason: null,
  version: null,
  missingModules: ["bm25s", "jsonschema", "yaml", "manimgx"],
  message: "No Python 3.13+ environment was found.",
  components: components(),
  checkedAt: "2026-09-24T10:00:00Z",
  hasLog: false,
  ...overrides,
});

const noop = () => {};
const handlers = { onInstall: noop, onInstallFallback: noop, onRepair: noop, onCancel: noop, onRecheck: noop, onOpenLog: noop };

/** The row's container, so assertions can be scoped to one step. */
const step = (label: string) => screen.getByText(label).closest("li") as HTMLElement;

describe("runtime setup gate", () => {
  it("reports failed Chromium isolation separately and defers optional setup until the baseline is ready", () => {
    const onSetup = vi.fn();
    render(<RuntimeSetupGate status={status({
      schemaVersion: 2,
      html: { ready: false, isolation: "failed", identity: null, reason: "Isolation could not be established." },
    })} htmlRuntime={{ onSetup }} progress={null} error={null} checking={false} {...handlers}/>);
    const html = within(screen.getByRole("region", { name: "HTML runtime readiness" }));
    expect(html.getByText("Chromium for HTML scenes: Isolation verification failed")).toBeInTheDocument();
    expect(html.getByText(/only needed for HTML scenes/)).toBeInTheDocument();
    expect(html.getByRole("button", { name: "Set up HTML runtime" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Install the rendering runtime" })).toBeEnabled();
    expect(onSetup).not.toHaveBeenCalled();
  });

  it("shows every required step with its own state, not one undifferentiated message", () => {
    render(<RuntimeSetupGate status={status({
      components: components({
        python: component("python", "Python 3.13", "satisfied", true, { foundVersion: "3.13.15" }),
        engine: component("engine", "ManimGX", "unsupported", true, { foundVersion: "0.1.0", requiredVersion: "0.1.1" }),
      }),
    })} progress={null} error={null} checking={false} {...handlers}/>);

    expect(within(step("Python 3.13")).getByText("Installed")).toBeInTheDocument();
    expect(within(step("Python 3.13")).getByText("3.13.15")).toBeInTheDocument();
    expect(within(step("ManimGX")).getByText("Wrong version")).toBeInTheDocument();
    expect(within(step("ManimGX")).getByText("0.1.0 found, 0.1.1 required")).toBeInTheDocument();
    expect(within(step("FFmpeg")).getByText("Not installed")).toBeInTheDocument();
  });

  it("keeps the steps visible during the install and marks the live one", () => {
    render(<RuntimeSetupGate
      status={status({
        installing: true,
        components: components({
          python: component("python", "Python 3.13", "satisfied", true, { foundVersion: "3.13.15" }),
          engine: component("engine", "ManimGX", "installing", true),
        }),
      })}
      progress={{stage:"installingPackages",percentage:60,message:"Resolving manimgx==0.1.1",error:null,engineId:"manimgx",components:["engine","ffmpeg"]}}
      error={null} checking={false} {...handlers}/>);

    // The regression: the step list used to be swapped out for a bare bar.
    expect(step("Python 3.13")).toBeInTheDocument();
    expect(within(step("ManimGX")).getByText("Installing")).toBeInTheDocument();
    expect(screen.getByText("Installing the engine and its packages")).toBeInTheDocument();
    expect(screen.getByText("Resolving manimgx==0.1.1")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveValue(60);
  });

  /** The ManimGX stepper carries the checker as its own row, because it is its own install. */
  it("shows the static checker as a required step of its own on the ManimGX path", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(within(step("Static checker (ty)")).getByText("0.0.89 required")).toBeInTheDocument();
  });

  /** ManimGX typesets from bundled fonts, so the row is absent rather than shown as missing. */
  it("shows no LaTeX row at all while ManimGX is the engine", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.queryByText("LaTeX")).not.toBeInTheDocument();
  });

  it("keeps LaTeX as an optional row on the Manim CE fallback", () => {
    render(<RuntimeSetupGate status={status({ components: ceComponents(), activeEngineId: "manim-ce", activeEngineVersion: "0.22.0" })}
      progress={null} error={null} checking={false} {...handlers}/>);
    fireEvent.click(screen.getByText(/Optional, never required to start/));
    expect(step("LaTeX")).toHaveClass("runtime-step-missing");
    expect(screen.queryByText("Static checker (ty)")).not.toBeInTheDocument();
  });

  it("separates optional steps and never counts them against readiness", () => {
    const withLatex = ceComponents().map((item) =>
      item.id === "latex" ? { ...item, state: "satisfied" as const } : item);
    render(<RuntimeSetupGate status={status({ components: withLatex })} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText(/1 of 2 found/)).toBeInTheDocument();
    fireEvent.click(screen.getByText(/Optional, never required to start/));
    expect(step("LaTeX")).toHaveClass("runtime-step-satisfied");
    expect(step("AI assistant CLI")).toHaveClass("runtime-step-missing");
  });

  // ------------------------------------------------- the device probe and fallback

  it("names the device check as its own stage rather than more installing", () => {
    render(<RuntimeSetupGate
      status={status({ installing: true })}
      progress={{stage:"probingDevice",percentage:80,message:"Checking whether ManimGX can use this machine's graphics device…",error:null,engineId:"manimgx",components:["engine"]}}
      error={null} checking={false} {...handlers}/>);
    expect(screen.getByText("Checking this machine's graphics device")).toBeInTheDocument();
  });

  it("distinguishes fallback provisioning from the failed ManimGX attempt", () => {
    render(<RuntimeSetupGate
      status={status({ installing: true, attemptedEngineId: "manim-ce" })}
      progress={{stage:"provisioningFallback",percentage:60,message:"Installing Manim CE 0.22.0 instead…",error:null,engineId:"manim-ce",components:["engine","support","ffmpeg"]}}
      error={null} checking={false} {...handlers}/>);
    expect(screen.getByText("Installing the Manim CE fallback")).toBeInTheDocument();
    expect(screen.getByText("Installing Manim CE 0.22.0 instead…")).toBeInTheDocument();
  });

  /** The central honesty requirement: a failed probe is never shown as a passed one. */
  it("never calls a failed device probe passed, and says which engine is active instead", () => {
    render(<RuntimeSetupGate status={status({
      activeEngineId: "manim-ce",
      activeEngineVersion: "0.22.0",
      attemptedEngineId: "manimgx",
      deviceProbe: { outcome: "failed", reason: "No usable Direct3D 12 device was found." },
      fallbackReason: "ManimGX could not use this machine's graphics device, so Manim CE 0.22.0 was installed and verified instead.",
      components: ceComponents(),
      message: "ManimGX is unavailable on this machine. Manim CE 0.22.0 is active.",
    })} progress={null} error={null} checking={false} {...handlers}/>);

    const outcome = screen.getByRole("status");
    expect(outcome).toHaveTextContent("ManimGX cannot use this machine's graphics device");
    expect(outcome).toHaveTextContent("Manim CE is installed, verified and active instead");
    expect(outcome).toHaveTextContent("No usable Direct3D 12 device was found.");
    expect(screen.queryByText(/rendered a test frame/)).not.toBeInTheDocument();
  });

  it("reports a passed probe as a measured result rather than an assumption", () => {
    render(<RuntimeSetupGate status={status({
      activeEngineId: "manimgx", activeEngineVersion: "0.1.1", attemptedEngineId: "manimgx",
      deviceProbe: { outcome: "passed", reason: null },
    })} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText(/rendered a test frame, so ManimGX can run here/)).toBeInTheDocument();
  });

  /** A probe that has not run is not a probe that passed. */
  it("claims nothing about the device before a probe has run", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.queryByText(/rendered a test frame/)).not.toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  /** Downloads finishing is not readiness, and a device failure mid-fallback says so. */
  it("does not imply an active engine when the device probe failed", () => {
    render(<RuntimeSetupGate status={status({
      activeEngineId: null,
      deviceProbe: { outcome: "failed", reason: "The probe produced no frame." },
      fallbackReason: "ManimGX could not use this machine's graphics device.",
    })} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByRole("status")).toHaveTextContent("ManimGX is required, so setup stopped here");
  });

  // ManimGX is a requirement, not a preference: Manim CE is a different engine
  // with a different API, so it is offered and never substituted silently.
  it("offers Manim CE only as a deliberate choice after a device failure", () => {
    const onInstallFallback = vi.fn();
    render(<RuntimeSetupGate status={status({
      activeEngineId: null,
      deviceProbe: { outcome: "failed", reason: "The probe produced no frame." },
      fallbackReason: "ManimGX could not use this machine's graphics device.",
    })} progress={null} error={null} checking={false} {...handlers} onInstallFallback={onInstallFallback}/>);
    const button = screen.getByRole("button", { name: /Install Manim CE instead/ });
    fireEvent.click(button);
    expect(onInstallFallback).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("will not run on it unchanged");
  });

  it("does not offer Manim CE when the device probe passed", () => {
    render(<RuntimeSetupGate status={status({
      activeEngineId: "manimgx",
      attemptedEngineId: "manimgx",
      deviceProbe: { outcome: "passed", reason: null },
    })} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.queryByRole("button", { name: /Install Manim CE instead/ })).toBeNull();
  });

  it("keeps a failed fallback distinguishable from a cancellation", () => {
    const { unmount } = render(<RuntimeSetupGate
      status={status()}
      progress={{stage:"failed",percentage:0,message:"Runtime installation failed.",error:"ManimGX is unavailable on this machine, and installing the Manim CE fallback also failed.",engineId:null,components:[]}}
      error="ManimGX is unavailable on this machine, and installing the Manim CE fallback also failed."
      checking={false} {...handlers}/>);
    expect(screen.getByText("Failed")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("the Manim CE fallback also failed");
    unmount();

    render(<RuntimeSetupGate
      status={status()}
      progress={{stage:"cancelled",percentage:0,message:"Runtime installation was cancelled.",error:"Runtime installation was cancelled.",engineId:null,components:[]}}
      error="Runtime installation was cancelled." checking={false} {...handlers}/>);
    expect(screen.getByRole("alert")).toHaveTextContent("cancelled");
    // Cancelling is not a device verdict, so nothing claims one.
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  // --------------------------------------------------------------- actions and paths

  it("starts an install on a clean machine and a repair on a provisioned one", () => {
    const onInstall = vi.fn();
    const { unmount } = render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers} onInstall={onInstall}/>);
    fireEvent.click(screen.getByRole("button",{name:"Install the rendering runtime"}));
    expect(onInstall).toHaveBeenCalledOnce();
    unmount();

    // A half-built managed runtime must be replaced, not installed over.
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

  it("offers the log from a flag, never from a host path", () => {
    const onOpenLog = vi.fn();
    const { unmount } = render(<RuntimeSetupGate status={status()} progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.queryByRole("button",{name:"Open log"})).not.toBeInTheDocument();
    unmount();

    render(<RuntimeSetupGate status={status({hasLog:true})} progress={null} error={null} checking={false} {...handlers} onOpenLog={onOpenLog}/>);
    fireEvent.click(screen.getByRole("button",{name:"Open log"}));
    expect(onOpenLog).toHaveBeenCalledOnce();
  });

  it("reports a failure without hiding the retry path", () => {
    const onRecheck = vi.fn();
    render(<RuntimeSetupGate
      status={status()}
      progress={{stage:"failed",percentage:0,message:"Runtime installation failed.",error:"checksum mismatch",engineId:null,components:[]}}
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
      status={status({source:"system", version:"3.13.15", missingModules:["manimgx"], message:"ManimGX 0.1.1 is not installed."})}
      progress={null} error={null} checking={false} {...handlers}/>);
    expect(screen.getByText("ManimGX 0.1.1 is not installed.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Use an existing Python instead"));
    expect(screen.getByText("3.13.15")).toBeInTheDocument();
    expect(screen.getByText("manimgx")).toBeInTheDocument();
  });

  /**
   * The host owns every location. A path in this payload would be a path the frontend
   * could act on, and the whole point of the bounded contract is that it cannot.
   */
  it("renders no host path anywhere, even when the runtime is fully provisioned", () => {
    const { container } = render(<RuntimeSetupGate status={status({
      source: "managed", version: "3.13.15", activeEngineId: "manimgx", activeEngineVersion: "0.1.1",
      deviceProbe: { outcome: "passed", reason: null }, hasLog: true,
    })} progress={null} error={null} checking={false} {...handlers}/>);
    fireEvent.click(screen.getByText("Use an existing Python instead"));
    const text = container.textContent ?? "";
    expect(text).not.toMatch(/[A-Za-z]:\\/);
    expect(text).not.toContain("AppData");
    expect(text).not.toContain("site-packages");
  });
});
