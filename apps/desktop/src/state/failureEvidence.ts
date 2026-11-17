import type { RenderEvidence } from "../types/agent";

/**
 * One-line summary of `error.evidence` for either producer: render evidence
 * (phase + fingerprint) or a pre-render gate's `scene-code-findings` document, which
 * has neither field. Never throws on a missing field.
 */
export function describeFailureEvidence(evidence: RenderEvidence): string {
  const parts: string[] = [];
  if (evidence.phase) parts.push(evidence.phase);
  else if (Array.isArray(evidence.findings)) parts.push("pre-render check");
  const line = evidence.sourceLine ?? evidence.findings?.find((finding) => typeof finding.line === "number")?.line;
  if (line) parts.push(`source line ${line}`);
  if (evidence.fingerprint) parts.push(`fingerprint ${evidence.fingerprint.slice(0, 12)}`);
  return parts.length ? parts.join(" / ") : "unspecified";
}
