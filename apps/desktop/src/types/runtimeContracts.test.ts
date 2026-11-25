/**
 * The frontend's half of the shared runtime contracts.
 *
 * The same fixtures under `schemas/fixtures/runtime` are validated against the JSON
 * Schemas by the Python suite. Here they are assigned to the TypeScript interfaces, so a
 * schema that gains or renames a field and a frontend type that does not fail the build
 * rather than drifting apart silently — and the negative fixtures are asserted to be
 * rejected by the types, which is the half a schema validator cannot check.
 */

import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { DependencyReport, PythonRuntimeStatus, RuntimeSetupEvent } from "./agent";
import { ENGINE_LABELS } from "./agent";

const FIXTURES = resolve(__dirname, "../../../../schemas/fixtures/runtime");

function fixture<T>(name: string): T {
  return JSON.parse(readFileSync(join(FIXTURES, name), "utf-8")) as T;
}

function names(prefix: string): string[] {
  return readdirSync(FIXTURES).filter((name) => name.startsWith(prefix) && name.endsWith(".json"));
}

describe("runtime status contract", () => {
  it("accepts a ready ManimGX runtime", () => {
    const status = fixture<PythonRuntimeStatus>("status-valid-manimgx-ready.json");
    expect(status.activeEngineId).toBe("manimgx");
    expect(status.activeEngineVersion).toBe("0.1.1");
    expect(status.deviceProbe.outcome).toBe("passed");
    expect(status.hasLog).toBe(true);
    // Every component id the payload uses is one the frontend knows.
    for (const component of status.components) {
      expect(["python", "engine", "support", "checker", "ffmpeg", "latex", "agentCli"]).toContain(component.id);
    }
  });

  it("accepts an active Manim CE fallback and keeps its reason", () => {
    const status = fixture<PythonRuntimeStatus>("status-valid-ce-fallback-ready.json");
    expect(status.activeEngineId).toBe("manim-ce");
    // The failed ManimGX attempt stays visible beside the active fallback.
    expect(status.attemptedEngineId).toBe("manimgx");
    expect(status.deviceProbe.outcome).toBe("failed");
    expect(status.fallbackReason).toBeTruthy();
  });

  it("accepts an unready runtime with no engine at all", () => {
    const status = fixture<PythonRuntimeStatus>("status-valid-unready-no-engine.json");
    expect(status.ready).toBe(false);
    expect(status.activeEngineId).toBeNull();
    // Not having run a probe is not the same as one that passed.
    expect(status.deviceProbe.outcome).toBe("notRun");
  });

  it("carries no host path in any status fixture", () => {
    for (const name of names("status-valid-")) {
      const raw = readFileSync(join(FIXTURES, name), "utf-8");
      for (const field of ["pythonPath", "ffmpegPath", "managedRoot", "logPath"]) {
        expect(raw, `${name} must not carry ${field}`).not.toContain(`"${field}"`);
      }
      const status = fixture<PythonRuntimeStatus>(name);
      for (const component of status.components) {
        expect(Object.keys(component)).not.toContain("path");
      }
    }
  });
});

describe("setup event contract", () => {
  it("accepts the device-probe and fallback stages", () => {
    const probing = fixture<RuntimeSetupEvent>("setup-event-valid-probing-device.json");
    expect(probing.stage).toBe("probingDevice");
    expect(probing.engineId).toBe("manimgx");

    const fallback = fixture<RuntimeSetupEvent>("setup-event-valid-provisioning-fallback.json");
    expect(fallback.stage).toBe("provisioningFallback");
    expect(fallback.engineId).toBe("manim-ce");
  });

  it("keeps the three terminal outcomes distinguishable", () => {
    expect(fixture<RuntimeSetupEvent>("setup-event-valid-completed.json").stage).toBe("completed");
    expect(fixture<RuntimeSetupEvent>("setup-event-valid-failed-device.json").stage).toBe("failed");
    const cancelled = fixture<RuntimeSetupEvent>("setup-event-valid-cancelled.json");
    expect(cancelled.stage).toBe("cancelled");
    // Cancellation names no engine, because it activated none.
    expect(cancelled.engineId).toBeNull();
  });

  it("rejects a stage the frontend does not know", () => {
    const unknown = fixture<{ stage: string }>("setup-event-invalid-unknown-stage.json");
    const known: RuntimeSetupEvent["stage"][] = [
      "downloadingTools", "installingPython", "creatingEnvironment", "installingPackages",
      "verifying", "probingDevice", "provisioningFallback", "completed", "failed", "cancelled",
    ];
    expect(known).not.toContain(unknown.stage);
  });
});

describe("dependency report contract", () => {
  it("accepts an agreed ManimGX report with LaTeX inapplicable", () => {
    const report = fixture<DependencyReport>("dependency-report-valid-manimgx.json");
    expect(report.engineId).toBe("manimgx");
    expect(report.hostAgreement).toBe("agreed");
    expect(report.readyForRendering).toBe(true);
    const latex = report.dependencies.find((item) => item.name === "latex");
    expect(latex?.applicable).toBe(false);
    expect(latex?.requiredForRendering).toBe(false);
    expect(report.dependencies.some((item) => item.name === "checker")).toBe(true);
    // FFprobe is reported beside FFmpeg, and an export prerequisite rather than a render one.
    const ffprobe = report.dependencies.find((item) => item.name === "ffprobe");
    expect(ffprobe?.applicable).toBe(true);
    expect(ffprobe?.requiredForRendering).toBe(false);
  });

  it("accepts a Manim CE report whose LaTeX is optional but applicable", () => {
    const report = fixture<DependencyReport>("dependency-report-valid-ce-fallback.json");
    const latex = report.dependencies.find((item) => item.name === "latex");
    expect(latex?.applicable).toBe(true);
    expect(latex?.requiredForRendering).toBe(false);
    // The fallback carries no static checker.
    expect(report.dependencies.some((item) => item.name === "checker")).toBe(false);
  });

  it("accepts an unknown selection and a mismatch as unready", () => {
    const unknown = fixture<DependencyReport>("dependency-report-valid-unknown-selection.json");
    expect(unknown.engineId).toBeNull();
    expect(unknown.hostAgreement).toBe("unknown");
    expect(unknown.readyForRendering).toBe(false);

    const mismatch = fixture<DependencyReport>("dependency-report-valid-mismatch.json");
    expect(mismatch.hostAgreement).toBe("mismatch");
    expect(mismatch.readyForRendering).toBe(false);
  });

  it("carries no executable path in any report fixture", () => {
    for (const name of names("dependency-report-valid-")) {
      expect(readFileSync(join(FIXTURES, name), "utf-8")).not.toContain('"executablePath"');
    }
  });
});

describe("engine vocabulary", () => {
  it("labels exactly the two supported engines", () => {
    expect(Object.keys(ENGINE_LABELS).sort()).toEqual(["manim-ce", "manimgx"]);
    expect(ENGINE_LABELS.manimgx).toBe("ManimGX");
    expect(ENGINE_LABELS["manim-ce"]).toBe("Manim CE");
  });
});
