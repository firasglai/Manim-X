import { describe, expect, it } from "vitest";
import { describeFailureEvidence } from "./failureEvidence";

describe("describeFailureEvidence", () => {
  it("summarises render evidence", () => {
    expect(describeFailureEvidence({ schemaVersion: 1, phase: "latex", fingerprint: "a".repeat(64), sourceLine: 7 }))
      .toBe(`latex / source line 7 / fingerprint ${"a".repeat(12)}`);
  });
  it("accepts a v2 findings document with no phase or fingerprint", () => {
    expect(describeFailureEvidence({ schemaVersion: 2, checkRunId: "c", status: "blocked", findings: [{ ruleId: "CODE_UNKNOWN_ATTRIBUTE", severity: "error", line: 12 }] }))
      .toBe("pre-render check / source line 12");
  });
  it("accepts a v1 findings document", () => {
    expect(describeFailureEvidence({ schemaVersion: 1, findings: [] })).toBe("pre-render check");
  });
  it("does not throw on bare evidence", () => {
    expect(describeFailureEvidence({ schemaVersion: 1 })).toBe("unspecified");
  });
});
