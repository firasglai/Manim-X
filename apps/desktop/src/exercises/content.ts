import type { ExerciseContent, ExerciseGrading, ExercisePreviewSession, ExerciseQuestion } from "../types/exercise";

/** Unsaved edits, kept while the teacher looks at another part of the project. Never written to disk. */
const drafts = new Map<string, { contentHash: string; content: ExerciseContent }>();

export const hasExerciseDrafts = () => drafts.size > 0;
export function readDraft(exerciseId: string, contentHash: string): ExerciseContent | null {
  const draft = drafts.get(exerciseId);
  return draft && draft.contentHash === contentHash ? draft.content : null;
}
export function writeDraft(exerciseId: string, contentHash: string, content: ExerciseContent | null) {
  if (content) drafts.set(exerciseId, { contentHash, content });
  else drafts.delete(exerciseId);
}

const NUMBER = /^-?[0-9]{1,18}(?:\.[0-9]{1,18}|\/[0-9]{1,18})?$/;
const POSITIVE = /^[0-9]{1,18}(?:\.[0-9]{1,18}|\/[0-9]{1,18})?$/;

/** Plain reasons a draft cannot be saved. The host and the grading check decide again after saving. */
export function questionProblems(question: ExerciseQuestion): string[] {
  const problems: string[] = [];
  const { grading } = question;
  if (!question.prompt.trim()) problems.push("Write the question.");
  if (!question.explanation.trim()) problems.push("Write the explanation shown after the answer.");
  if (grading.kind === "choice") {
    if (grading.options.length < 2) problems.push("Add at least two choices.");
    if (grading.options.some((option) => !option.text.trim())) problems.push("Every choice needs text.");
    if (!grading.acceptedChoiceIds.length) problems.push("Mark the correct choice.");
  } else if (grading.kind === "numeric") {
    if (!NUMBER.test(grading.acceptedAnswer)) problems.push("Write the answer as an integer, a decimal with a point, or a fraction such as 3/4.");
    if (grading.tolerance.kind !== "exact" && !POSITIVE.test(grading.tolerance.value)) problems.push("Write the tolerance as a positive number, for example 0.01.");
    if (grading.units?.some((unit) => !unit.symbol.trim() || !POSITIVE.test(unit.factor))) problems.push("Every unit needs a symbol and a positive factor.");
  } else {
    if (!grading.acceptedAnswer.trim()) problems.push("Write the accepted expression, for example (x+1)^2.");
    if (!grading.variables.length || grading.variables.length > 4) problems.push("Name one to four variables, for example x.");
    if (grading.nonzero.length > 8) problems.push("List at most eight expressions that are never zero.");
    if (grading.variables.some((variable) => !/^[A-Za-z]$/.test(variable.name))) problems.push("Each variable is one letter.");
  }
  return problems;
}

export const contentProblems = (content: ExerciseContent) =>
  (content.title.trim() ? 0 : 1) + content.questions.reduce((sum, question) => sum + questionProblems(question).length, 0);

const nextId = (prefix: string, used: string[]) => {
  let number = used.length + 1;
  while (used.includes(`${prefix}${number}`)) number += 1;
  return `${prefix}${number}`;
};

export function emptyGrading(kind: ExerciseGrading["kind"]): ExerciseGrading {
  if (kind === "choice") return { kind, selection: "single", options: [{ id: "a1", text: "", feedback: "" }, { id: "a2", text: "", feedback: "" }], acceptedChoiceIds: [] };
  if (kind === "numeric") return { kind, acceptedAnswer: "", tolerance: { kind: "exact" }, units: null };
  return { kind, acceptedAnswer: "", variables: [{ name: "x", domain: "real" }], nonzero: [] };
}

export function newQuestion(content: ExerciseContent): ExerciseQuestion {
  return { id: nextId("q", content.questions.map((question) => question.id)), prompt: "", hint: "", explanation: "", sourceBlockIds: [], grading: emptyGrading("numeric") };
}

export const newOption = (ids: string[]) => ({ id: nextId("a", ids), text: "", feedback: "" });

const CAPABILITY = /^[0-9a-f]{64}$/;
const ORIGINS = ["evs-preview://localhost", "http://evs-preview.localhost"];

/** Only the exact page address the host issues for this exercise may enter the frame. */
export function isPreviewSession(value: unknown, exerciseId: string): value is ExercisePreviewSession {
  if (!value || typeof value !== "object") return false;
  const session = value as Partial<ExercisePreviewSession>;
  return typeof session.capability === "string" && CAPABILITY.test(session.capability) && session.exerciseId === exerciseId
    && ORIGINS.some((origin) => session.url === `${origin}/${session.capability}/scene.html`);
}
