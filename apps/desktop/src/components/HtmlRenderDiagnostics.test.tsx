import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { HtmlRenderDiagnostics } from "./HtmlRenderDiagnostics";
import { describeFailureEvidence, isHtmlRenderError } from "../state/failureEvidence";
import type { HtmlSceneFindings, RenderError } from "../types/agent";

it("reports v3 finding locations, incomplete coverage and provenance without runtime paths", () => {
  const findings: HtmlSceneFindings = {
    schemaVersion: 3, engineKind: "html", entryPoint: "BEATS", sceneId: "scene-1", checkRunId: "check_1",
    codeHash: "e".repeat(64), createdAt: "2026-12-26T00:00:00Z", status: "blocked",
    analysis: { state: "incomplete", parserName: "HTML policy parser", parserVersion: "1", reason: "Parser could not finish." },
    renderer: {
      runtimeId: "papermorph", runtimeRevision: "d4b436b8", runtimeHash: "runtime", browserVersion: "161.0.8219.4", browserBuild: "1260",
      browserHash: "browser", playwrightVersion: "1.66.1", policyVersion: "evs-html-policy-1", captureVersion: "evs-html-capture-1",
      clockVersion: "papermorph-seek-1", encoderVersion: "ffmpeg", encoderHash: "encoder", fontHash: "font", adapterHash: "adapter",
    },
    findings: [{ ruleId: "HTML_PARSE_ERROR", severity: "blocking", message: "Expected a closing delimiter.", line: 12, column: 7, objectId: "diagram" }],
  };
  const error: RenderError = {
    category: "UNKNOWN_ERROR", message: "HTML source failed mandatory policy validation.",
    file: "C:\\Private\\scene.html", stderr: "/home/private/log", details: "Could not read 'C:\\Users\\Private Files\\chrome.exe'",
    evidence: { stage: "html-static-validation", findings },
  };
  expect(isHtmlRenderError(error)).toBe(true);
  expect(describeFailureEvidence(error.evidence!)).toBe("html-static-validation / source line 12");
  expect(describeFailureEvidence(findings)).toBe("pre-render check / source line 12");
  render(<HtmlRenderDiagnostics error={error} onClear={vi.fn()} onOpenSettings={vi.fn()}/>);
  expect(screen.getByText("HTML_PARSE_ERROR")).toBeInTheDocument();
  expect(screen.getByText(/Line 12, column 7 · Object diagram/)).toBeInTheDocument();
  expect(screen.getByText(/Analysis incomplete/)).toBeInTheDocument();
  fireEvent.click(screen.getByText("Source and check identity"));
  expect(screen.getByText(/evs-html-policy-1/)).toBeInTheDocument();
  expect(screen.getByText(/Could not read.*\[local path\]/)).toBeInTheDocument();
  expect(screen.queryByText(/Private|chrome\.exe|\/home\//)).not.toBeInTheDocument();
});
