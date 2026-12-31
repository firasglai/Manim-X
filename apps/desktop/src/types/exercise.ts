/** H5 interactive exercises. These mirror schemas/exercise*.schema.json; the host is the authority. */
export interface ExerciseUnit { symbol: string; factor: string }
export interface ExerciseOption { id: string; text: string; feedback: string }
export type ExerciseTolerance = { kind: "exact" } | { kind: "absolute" | "relative"; value: string };
export type ExerciseGrading =
  | { kind: "choice"; selection: "single" | "multiple"; options: ExerciseOption[]; acceptedChoiceIds: string[] }
  | { kind: "numeric"; acceptedAnswer: string; tolerance: ExerciseTolerance; units: ExerciseUnit[] | null }
  | { kind: "algebraic"; acceptedAnswer: string; variables: { name: string; domain: "real" }[]; nonzero: string[] };
export interface ExerciseQuestion { id: string; prompt: string; hint: string; explanation: string; sourceBlockIds: string[]; grading: ExerciseGrading }
export type ExerciseLanguage = "en" | "fr";
export interface ExerciseContent { title: string; language: ExerciseLanguage; instructions: string; questions: ExerciseQuestion[] }
export type ExerciseStaleReason = "style" | "source" | "plan" | "scenes";

export interface ExerciseSummary {
  exerciseId: string;
  chapterId?: string;
  /** Set instead of every other field when the saved exercise cannot be read. */
  unavailable?: string;
  title: string | null;
  language: ExerciseLanguage | null;
  questionCount: number | null;
  currentRevision: number | null;
  approved: boolean;
  stale: ExerciseStaleReason[];
  accepted: { revision: number; acceptedAt: string; packageHash: string; stale: ExerciseStaleReason[] } | null;
  job: { jobId: string; status: "running" | "failed" | "cancelled"; error: string | null } | null;
  lastExport: ExerciseExport | null;
  updatedAt: string;
}
export interface ExerciseExport { revision: number; packageHash: string; relativePath: string; exportedAt: string }
export interface ExerciseBlockLocator { blockId: string; environment: string; startLine: number; endLine: number }
export interface ExerciseDetail extends ExerciseSummary {
  revision: {
    revision: number; contentHash: string; content: ExerciseContent; limitations: string[];
    origin: { kind: "source-blocks"; blocks: ExerciseBlockLocator[] } | { kind: "approved-plan" };
    producer: { kind: "human" } | { kind: "ai"; model: string };
  } | null;
  issues?: { questionId: string | null; message: string }[];
  exports: ExerciseExport[];
}
export interface ExerciseSource {
  sourceId: string; title: string; limitations?: string[];
  blocks: (ExerciseBlockLocator & { sectionPath: string[]; text: string; limitations: string[] })[];
}
export interface GenerateExerciseRequest { exerciseId?: string; chapterId?: string; blockIds: string[]; language: ExerciseLanguage; instruction: string; model?: string; reasoningEffort?: string }
export interface ExercisePreviewSession { url: string; capability: string; exerciseId: string; expiresInSeconds: number }
export interface ExerciseEvent {
  event: "queued" | "stage" | "completed" | "failed" | "cancelled";
  result?: { jobId?: string; exerciseId?: string; stage?: string };
  error?: { category?: string; message?: string };
}
