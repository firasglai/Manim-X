import type { SuggestedSceneRef, SuggestedSourceSection } from "../types/agent";
import "./SuggestedScenePrompt.css";

const PROMPT_PREFIX = "Build suggested scene ";
const OBJECTIVE_MARKER = "\nLearning objective: ";
const ACTS_MARKER = "\nTeach exactly curriculum acts ";
const SECTIONS_MARKER = ".\nApproved source sections: ";
const CLOSING_MARKER = "\nUse the approved project notation";

export interface ParsedSuggestedScenePrompt {
  suggestionId: string;
  title: string;
  objective: string;
  curriculumActs: number[];
  sourceSections: SuggestedSourceSection[];
  closingNote: string;
}

/** True when the host authored a suggested-scene build prompt (prefix and/or task link). */
export function isSuggestedScenePrompt(prompt: string, suggestedSceneRef?: SuggestedSceneRef | null): boolean {
  return Boolean(suggestedSceneRef) || prompt.startsWith(PROMPT_PREFIX);
}

export function parseSuggestedScenePrompt(prompt: string): ParsedSuggestedScenePrompt | null {
  if (!prompt.startsWith(PROMPT_PREFIX)) return null;
  const objectiveAt = prompt.indexOf(OBJECTIVE_MARKER);
  const actsAt = prompt.indexOf(ACTS_MARKER);
  const sectionsAt = prompt.indexOf(SECTIONS_MARKER, actsAt >= 0 ? actsAt : 0);
  const closingAt = prompt.indexOf(CLOSING_MARKER, sectionsAt >= 0 ? sectionsAt : 0);
  if (objectiveAt < 0 || actsAt < 0 || sectionsAt < 0 || closingAt < 0) return null;
  if (!(objectiveAt < actsAt && actsAt < sectionsAt && sectionsAt < closingAt)) return null;

  const header = prompt.slice(PROMPT_PREFIX.length, objectiveAt);
  const colon = header.indexOf(": ");
  if (colon < 0) return null;
  const suggestionId = header.slice(0, colon).trim();
  const title = header.slice(colon + 2).trim();
  if (!suggestionId || !title) return null;

  const objective = prompt.slice(objectiveAt + OBJECTIVE_MARKER.length, actsAt);
  const actsRaw = prompt.slice(actsAt + ACTS_MARKER.length, sectionsAt);
  const sectionsRaw = prompt.slice(sectionsAt + SECTIONS_MARKER.length, closingAt);
  const closingNote = prompt.slice(closingAt + 1).trim();

  let curriculumActs: number[];
  let sourceSections: SuggestedSourceSection[];
  try {
    const actsParsed: unknown = JSON.parse(actsRaw);
    if (!Array.isArray(actsParsed) || !actsParsed.every((item) => typeof item === "number" && Number.isFinite(item))) {
      return null;
    }
    curriculumActs = actsParsed;
    const sectionsParsed: unknown = JSON.parse(sectionsRaw);
    if (!Array.isArray(sectionsParsed)) return null;
    sourceSections = [];
    for (const item of sectionsParsed) {
      if (!item || typeof item !== "object") return null;
      const record = item as Record<string, unknown>;
      if (typeof record.sectionId !== "string" || typeof record.citationId !== "string") return null;
      if (!Array.isArray(record.sectionPath) || !record.sectionPath.every((part) => typeof part === "string")) return null;
      if (typeof record.startLine !== "number" || typeof record.endLine !== "number") return null;
      sourceSections.push({
        sectionId: record.sectionId,
        citationId: record.citationId,
        sectionPath: record.sectionPath as string[],
        startLine: record.startLine,
        endLine: record.endLine,
      });
    }
  } catch {
    return null;
  }

  return { suggestionId, title, objective, curriculumActs, sourceSections, closingNote };
}

function formatSourceSection(section: SuggestedSourceSection): string {
  const path = section.sectionPath.join(" › ") || "Document introduction";
  return `${path} · lines ${section.startLine}–${section.endLine}`;
}

interface Props {
  prompt: string;
  suggestedSceneRef?: SuggestedSceneRef | null;
}

/** Presentation-only rendering of a host-authored suggested-scene build prompt. Plain text only. */
export function SuggestedScenePrompt({ prompt, suggestedSceneRef }: Props) {
  const parsed = parseSuggestedScenePrompt(prompt);
  if (!parsed) {
    return <p className="suggested-scene-prompt-fallback">{prompt}</p>;
  }

  const acts = parsed.curriculumActs.length
    ? parsed.curriculumActs
    : (suggestedSceneRef?.curriculumActs ?? []);

  return (
    <div className="suggested-scene-prompt" data-suggestion-id={parsed.suggestionId}>
      <h4 className="suggested-scene-prompt-title">{parsed.title}</h4>
      <div className="suggested-scene-prompt-field">
        <span className="suggested-scene-prompt-label">Learning objective</span>
        <p className="suggested-scene-prompt-objective">{parsed.objective}</p>
      </div>
      {acts.length > 0 && (
        <div className="suggested-scene-prompt-field">
          <span className="suggested-scene-prompt-label">Curriculum acts</span>
          <div className="suggested-scene-prompt-acts">
            {acts.map((act) => (
              <span className="suggested-scene-prompt-act" key={act}>
                Act {act}
              </span>
            ))}
          </div>
        </div>
      )}
      {parsed.sourceSections.length > 0 && (
        <div className="suggested-scene-prompt-field">
          <span className="suggested-scene-prompt-label">Approved source sections</span>
          <ul className="suggested-scene-prompt-sources">
            {parsed.sourceSections.map((section) => (
              <li key={section.sectionId}>{formatSourceSection(section)}</li>
            ))}
          </ul>
        </div>
      )}
      {parsed.closingNote && <p className="suggested-scene-prompt-note">{parsed.closingNote}</p>}
    </div>
  );
}

/** Chat caption for a suggested-scene task bubble. */
export function suggestedScenePromptLabel(
  task: { operation?: string; videoCategory?: string; outputLanguage?: string },
  options?: { projectPlan?: boolean },
): string {
  const kind = options?.projectPlan ? "Teaching plan" : task.operation === "modify" ? "Modify" : "Create";
  return `Suggested scene · ${kind} · ${task.videoCategory ?? "General"} · ${task.outputLanguage ?? "English"}`;
}
