import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InspectorPanel } from "./InspectorPanel";
import type { DependencyReport, DependencyStatus, PythonRuntimeStatus } from "../types/agent";

const dependency = (overrides: Partial<DependencyStatus> & Pick<DependencyStatus, "name" | "displayName">): DependencyStatus => ({
  available: true, applicable: true, version: null, expectedVersion: "", requiredForRendering: true, guidance: "", ...overrides,
});

const gxReport: DependencyReport = {
  schemaVersion: 1, platform: "windows", architecture: "AMD64", checkedAt: "2026-10-20T19:06:00Z",
  engineId: "manimgx", engineVersion: "0.1.1", detectedEngineVersion: "0.1.1",
  hostAgreement: "agreed", readyForRendering: true,
  dependencies: [
    dependency({ name: "python", displayName: "Python", version: "3.13.15", expectedVersion: ">=3.13", guidance: "The managed runtime installs Python 3.13." }),
    dependency({ name: "engine", displayName: "ManimGX", version: "0.1.1", expectedVersion: "0.1.1", guidance: "Install the supported ManimGX runtime (0.1.1)." }),
    dependency({ name: "checker", displayName: "ty", version: "0.0.89", expectedVersion: "0.0.89", guidance: "The managed runtime installs ty separately." }),
    dependency({ name: "latex", displayName: "LaTeX", available: false, applicable: false, requiredForRendering: false, expectedVersion: "Not applicable", guidance: "ManimGX typesets with its bundled fonts, so no LaTeX distribution is needed." }),
  ],
};

const ceReport: DependencyReport = {
  ...gxReport,
  engineId: "manim-ce", engineVersion: "0.22.0", detectedEngineVersion: "0.22.0",
  dependencies: [
    dependency({ name: "python", displayName: "Python", version: "3.13.15", expectedVersion: ">=3.13", guidance: "The managed runtime installs Python 3.13." }),
    dependency({ name: "engine", displayName: "Manim CE", version: "0.22.0", expectedVersion: "0.22.0", guidance: "Install the supported Manim CE environment (0.22.0)." }),
    dependency({ name: "latex", displayName: "LaTeX", available: false, requiredForRendering: false, expectedVersion: "Optional", guidance: "Optional for Manim CE. Without it those scenes cannot render." }),
  ],
};

const runtime = (overrides: Partial<PythonRuntimeStatus> = {}): PythonRuntimeStatus => ({
  ready: true, installing: false, source: "managed",
  activeEngineId: "manimgx", activeEngineVersion: "0.1.1", attemptedEngineId: "manimgx",
  deviceProbe: { outcome: "passed", reason: null }, fallbackReason: null,
  version: "3.13.15", missingModules: [], message: "ManimGX 0.1.1 is ready.",
  components: [], checkedAt: "2026-10-20T19:06:00Z", hasLog: true, ...overrides,
});

describe("InspectorPanel", () => {
  it("shows available and missing dependency states", () => {
    const report: DependencyReport = {
      ...gxReport, readyForRendering: false,
      dependencies: [
        dependency({ name: "python", displayName: "Python", version: "3.13.15", expectedVersion: ">=3.13", guidance: "Install Python" }),
        dependency({ name: "engine", displayName: "ManimGX", available: false, expectedVersion: "0.1.1", guidance: "Install ManimGX 0.1.1" }),
      ],
    };
    render(<InspectorPanel tab="dependencies" state="ready" report={report} error={null} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    expect(screen.getByText("3.13.15")).toBeInTheDocument();
    expect(screen.getByText("Not found")).toBeInTheDocument();
    expect(screen.getByText("Install ManimGX 0.1.1")).toBeInTheDocument();
  });

  it("opens the logs tab", () => {
    const onTabChange = vi.fn();
    render(<InspectorPanel tab="dependencies" state="ready" report={gxReport} error={null} onTabChange={onTabChange} onRecheck={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /logs/i }));
    expect(onTabChange).toHaveBeenCalledWith("logs");
  });

  it("names the active engine, so a user who dismissed setup still knows", () => {
    render(<InspectorPanel tab="dependencies" state="ready" report={gxReport} error={null} runtime={runtime()} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    expect(screen.getByText("ManimGX 0.1.1")).toBeInTheDocument();
  });

  /** A fallback is never left implicit behind a ready badge. */
  it("keeps the fallback explanation visible after setup closes", () => {
    render(<InspectorPanel tab="dependencies" state="ready" report={ceReport} error={null}
      runtime={runtime({
        activeEngineId: "manim-ce", activeEngineVersion: "0.22.0", attemptedEngineId: "manimgx",
        deviceProbe: { outcome: "failed", reason: "No usable Direct3D 12 device was found." },
        fallbackReason: "ManimGX could not use this machine's graphics device, so Manim CE 0.22.0 was installed and verified instead.",
      })}
      onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    expect(screen.getByText("Manim CE 0.22.0")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("could not use this machine's graphics device");
  });

  /** Inapplicable is not missing: ManimGX needs no LaTeX, so nothing is reported wrong. */
  it("shows an inapplicable component as not needed rather than missing", () => {
    render(<InspectorPanel tab="dependencies" state="ready" report={gxReport} error={null} runtime={runtime()} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    const card = screen.getByText("LaTeX").closest("article") as HTMLElement;
    expect(card).toHaveClass("is-not-applicable");
    expect(card).not.toHaveClass("is-missing");
    expect(screen.getByText("Not needed")).toBeInTheDocument();
  });

  it("keeps optional Manim CE LaTeX guidance, with what its absence costs", () => {
    render(<InspectorPanel tab="dependencies" state="ready" report={ceReport} error={null} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    const card = screen.getByText("LaTeX").closest("article") as HTMLElement;
    expect(card).toHaveClass("is-missing");
    expect(card).toHaveTextContent("those scenes cannot render");
  });

  /** Two processes disagreeing about what is installed is itself the failure. */
  it("reports a host/agent disagreement instead of a ready runtime", () => {
    render(<InspectorPanel tab="dependencies" state="ready" error={null} onTabChange={vi.fn()} onRecheck={vi.fn()}
      report={{ ...gxReport, detectedEngineVersion: "0.1.0", hostAgreement: "mismatch", readyForRendering: false }} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("disagree about the engine");
    expect(alert).toHaveTextContent("Rendering stays disabled");
  });

  it("reports a missing engine selection as unknown rather than guessing", () => {
    render(<InspectorPanel tab="dependencies" state="ready" error={null} onTabChange={vi.fn()} onRecheck={vi.fn()}
      report={{ ...gxReport, engineId: null, engineVersion: null, detectedEngineVersion: null, hostAgreement: "unknown", readyForRendering: false }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("was not told which engine to use");
  });

  it("renders no host path, because the host owns every location", () => {
    const { container } = render(<InspectorPanel tab="dependencies" state="ready" report={gxReport} error={null} runtime={runtime()} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    const text = container.textContent ?? "";
    expect(text).not.toMatch(/[A-Za-z]:\\/);
    expect(text).not.toContain("site-packages");
  });
});
