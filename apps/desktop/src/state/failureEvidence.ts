import type { HtmlSceneFindings, RenderError, RenderEvidence } from "../types/agent";

export function htmlSceneFindings(evidence: RenderEvidence | null | undefined): HtmlSceneFindings | undefined {
  if (!evidence) return;
  if (evidence.schemaVersion === 3 && evidence.engineKind === "html" && Array.isArray(evidence.findings)) {
    return evidence as HtmlSceneFindings;
  }
  if (evidence.findings && !Array.isArray(evidence.findings) && evidence.findings.schemaVersion === 3) return evidence.findings;
}

export function isHtmlRenderError(error: RenderError | null | undefined): boolean {
  return Boolean(htmlSceneFindings(error?.evidence) || error?.evidence?.stage?.startsWith("html-"));
}

/** A worker can include machine-owned paths in raw browser diagnostics. */
export function withoutRuntimePaths(message: string): string {
  return message.replace(/(?:file:\/\/\/|[a-z]:[\\/]|\\\\|(?<![\w:/])\/(?!\/))[^"'`<>\r\n]*/gi, "[local path]");
}

/**
 * One-line summary of `error.evidence` for either producer: render evidence
 * (phase + fingerprint) or a pre-render gate's `scene-code-findings` document, which
 * has neither field. Never throws on a missing field.
 */
export function describeFailureEvidence(evidence: RenderEvidence): string {
  const parts: string[] = [];
  if (evidence.stage) parts.push(evidence.stage);
  else if (evidence.phase) parts.push(evidence.phase);
  else if (Array.isArray(evidence.findings)) parts.push("pre-render check");
  const findings = htmlSceneFindings(evidence)?.findings ?? (Array.isArray(evidence.findings) ? evidence.findings : undefined);
  const line = evidence.sourceLine ?? findings?.find((finding) => typeof finding.line === "number")?.line;
  if (line) parts.push(`source line ${line}`);
  if (evidence.fingerprint) parts.push(`fingerprint ${evidence.fingerprint.slice(0, 12)}`);
  return parts.length ? parts.join(" / ") : "unspecified";
}
