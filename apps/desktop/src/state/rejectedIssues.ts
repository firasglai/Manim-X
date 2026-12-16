import type { RejectedIssue } from "../types/agent";

const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;

/** "2 errors on lines 2, 5: <first message>", the same wording the host records in the task's manual fix history. */
export function summarizeIssues(issues: RejectedIssue[]): string {
  const blocking = issues.filter((issue) => issue.severity === "blocking");
  const shown = blocking.length > 0 ? blocking : issues;
  const lines = [...new Set(shown.flatMap((issue) => (issue.line !== undefined ? [issue.line] : [])))].sort((left, right) => left - right);
  const where = lines.length === 0 ? "" : ` on ${lines.length === 1 ? "line" : "lines"} ${lines.slice(0, 5).join(", ")}${lines.length > 5 ? ", ..." : ""}`;
  return `${plural(shown.length, "error")}${where}${shown[0] ? `: ${shown[0].message}` : ""}`;
}
