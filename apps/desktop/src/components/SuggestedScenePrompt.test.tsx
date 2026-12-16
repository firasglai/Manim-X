import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  isSuggestedScenePrompt,
  parseSuggestedScenePrompt,
  SuggestedScenePrompt,
  suggestedScenePromptLabel,
} from "./SuggestedScenePrompt";

const sections = [
  {
    citationId: "SRC_LATEX",
    endLine: 22,
    sectionId: "section_aaaaaaaaaaaaaaaa",
    sectionPath: ["Les Composés Aromatiques"],
    startLine: 13,
  },
  {
    citationId: "SRC_LATEX",
    endLine: 40,
    sectionId: "section_bbbbbbbbbbbbbbbb",
    sectionPath: ["Les Composés Aromatiques", "Structure"],
    startLine: 23,
  },
];

const samplePrompt = [
  "Build suggested scene scene_01_structure: Comprendre le cercle du benzène",
  "Learning objective: De 0 à 30 s : présenter la structure\nPuis relier aux électrons.",
  "Teach exactly curriculum acts [1].",
  `Approved source sections: ${JSON.stringify(sections)}`,
  "Use the approved project notation, educational package and style. Do not repeat other scenes or invent new claims.",
].join("\n");

describe("parseSuggestedScenePrompt", () => {
  it("parses title, objective, acts, and readable source sections", () => {
    const parsed = parseSuggestedScenePrompt(samplePrompt);
    expect(parsed).not.toBeNull();
    expect(parsed?.suggestionId).toBe("scene_01_structure");
    expect(parsed?.title).toBe("Comprendre le cercle du benzène");
    expect(parsed?.objective).toBe("De 0 à 30 s : présenter la structure\nPuis relier aux électrons.");
    expect(parsed?.curriculumActs).toEqual([1]);
    expect(parsed?.sourceSections).toEqual(sections);
    expect(parsed?.closingNote).toContain("approved project notation");
  });

  it("returns null for ordinary prompts", () => {
    expect(parseSuggestedScenePrompt("Explain the derivative visually")).toBeNull();
  });

  it("returns null when JSON is truncated", () => {
    expect(parseSuggestedScenePrompt("Build suggested scene a: Title\nLearning objective: x\nTeach exactly curriculum acts [1.\nApproved source sections: [\nUse the approved project notation")).toBeNull();
  });
});

describe("isSuggestedScenePrompt", () => {
  it("detects by prefix or suggestedSceneRef", () => {
    expect(isSuggestedScenePrompt(samplePrompt)).toBe(true);
    expect(isSuggestedScenePrompt("hello", { curriculumArtifactId: "c", curriculumRevision: 1, curriculumContentHash: "h".repeat(64), suggestionId: "s", curriculumActs: [1] })).toBe(true);
    expect(isSuggestedScenePrompt("hello")).toBe(false);
  });
});

describe("SuggestedScenePrompt", () => {
  it("renders structured fields without dumping raw JSON", () => {
    render(<SuggestedScenePrompt prompt={samplePrompt} />);
    expect(screen.getByText("Comprendre le cercle du benzène")).toBeTruthy();
    expect(screen.getByText(/De 0 à 30 s/)).toBeTruthy();
    expect(screen.getByText("Act 1")).toBeTruthy();
    expect(screen.getByText("Les Composés Aromatiques · lines 13–22")).toBeTruthy();
    expect(screen.getByText("Les Composés Aromatiques › Structure · lines 23–40")).toBeTruthy();
    expect(screen.getByText(/Use the approved project notation/)).toBeTruthy();
    expect(document.body.textContent).not.toContain('"sectionId"');
    expect(document.body.textContent).not.toContain('"citationId"');
    expect(document.body.textContent).not.toContain(JSON.stringify(sections));
  });

  it("falls back to pre-wrap plain text when parse fails", () => {
    const broken = "Build suggested scene broken: Title\nLearning objective: only";
    const { container } = render(<SuggestedScenePrompt prompt={broken} />);
    expect(container.querySelector(".suggested-scene-prompt-fallback")?.textContent).toBe(broken);
    expect(screen.queryByText("Learning objective")).toBeNull();
  });
});

describe("suggestedScenePromptLabel", () => {
  it("prefixes Suggested scene for create tasks", () => {
    expect(suggestedScenePromptLabel({ operation: "create", videoCategory: "General", outputLanguage: "French" }))
      .toBe("Suggested scene · Create · General · French");
  });
});
