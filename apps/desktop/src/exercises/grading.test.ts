import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(__dirname, "../../../..");
const source = readFileSync(resolve(root, "renderer/html_runtime/exercise/grading.js"), "utf8");
const vectors = JSON.parse(readFileSync(resolve(root, "schemas/fixtures/exercises/grading-vectors.json"), "utf8")) as
  { language: string; grading: { kind: string }; submission: unknown; verdict: string; code: string | null }[];
// The shipped learner file, loaded as the classic script it is.
const grading = new Function(`${source};return EVSGrading;`)() as {
  version: string; grade: (rule: unknown, submission: unknown, language?: string) => { verdict: string; code: string | null };
};

describe("learner-side exercise grading", () => {
  it("matches every shared vector the Python approval checker uses", () => {
    expect(vectors.length).toBeGreaterThan(90);
    for (const { language, grading: rule, submission, verdict, code } of vectors) {
      expect({ submission, ...grading.grade(rule, submission, language) }).toEqual({ submission, verdict, code });
    }
  });

  it("contains no code evaluation, storage or network call", () => {
    expect(source).not.toMatch(/\beval\b|\bFunction\s*\(|import\s*\(|localStorage|sessionStorage|indexedDB|cookie|fetch|XMLHttpRequest|setTimeout/);
  });

  it("stops expensive input at its limits", () => {
    const rule = { kind: "algebraic", acceptedAnswer: "a", nonzero: [], variables: ["a", "b", "c", "d"].map((name) => ({ name, domain: "real" })) };
    const started = performance.now();
    for (const text of ["(a+b+c+d)^12*(a+b+c+d)^12", "(((a+b)^12)^12)^12", "(a+b+c+d)^6/(a-b+c-d)^6+(a+b-c-d)^6/(a+b+c+1)^6"]) {
      expect(grading.grade(rule, text).code).toBe("TOO_COMPLEX");
    }
    expect(performance.now() - started).toBeLessThan(3000);
  });
});
