import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PlanningInterview, PlanningInterviewQuestion } from "../types/agent";
import { InterviewQuestionCard, InterviewTranscript } from "./PlanningInterview";

const longChoice = "Décomposer le mouvement étape par étape pour des débutants, en gardant chaque relation visible.\nPuis expliquer pourquoi la vitesse horizontale reste constante et comparer les trajectoires sans masquer les annotations.";
const question: PlanningInterviewQuestion = {
  id: "q_long", topic: "motion-lifecycle",
  prompt: "Comment souhaitez-vous expliquer le mouvement et ses phases ?\n\nConservez les accents, les formules comme v_x(t) = v₀ cos(θ), et la référence https://example.test/" + "section".repeat(35) + ".\nChoisissez l'approche qui correspond au public.",
  choices: [longChoice, "Montrer d'abord le résultat, puis remonter aux causes."],
};

describe("planning interview presentation", () => {
  it("preserves every character and newline in long questions and choices", () => {
    const { container } = render(<InterviewQuestionCard question={question} onSelectChoice={vi.fn()} onSubmit={vi.fn()} canSubmit={false}/>);
    const prompt = container.querySelector(".planning-interview-prompt");
    expect(prompt?.textContent).toBe(question.prompt);
    const group = screen.getByRole("group", {name: "Answer choices"});
    expect(group).toHaveAttribute("aria-describedby", prompt?.id);
    expect(screen.getByRole("button", {name: /Décomposer le mouvement/}).textContent).toBe(longChoice);
    expect(screen.getByRole("button", {name: "Submit answer"})).toBeDisabled();
  });

  it("selects the exact complete choice without submitting it", () => {
    const onSelectChoice = vi.fn();
    const onSubmit = vi.fn();
    const { rerender } = render(<InterviewQuestionCard question={question} onSelectChoice={onSelectChoice} onSubmit={onSubmit} canSubmit={false}/>);
    const choice = screen.getByRole("button", {name: /Décomposer le mouvement/});
    expect(choice).toHaveAttribute("type", "button");
    expect(choice).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(choice);
    expect(onSelectChoice).toHaveBeenCalledWith(longChoice);
    expect(onSubmit).not.toHaveBeenCalled();
    rerender(<InterviewQuestionCard question={question} selectedChoice={longChoice} onSelectChoice={onSelectChoice} onSubmit={onSubmit} canSubmit/>);
    expect(screen.getByRole("button", {name: /Décomposer le mouvement/})).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", {name: "Submit answer"}));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it("disables every choice and submit while the parent marks controls busy", () => {
    const onSelectChoice = vi.fn();
    const onSubmit = vi.fn();
    render(<InterviewQuestionCard question={question} selectedChoice={longChoice} onSelectChoice={onSelectChoice} onSubmit={onSubmit} canSubmit disabled/>);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toBeDisabled();
      fireEvent.click(button);
    }
    expect(onSelectChoice).not.toHaveBeenCalled();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("supports a custom-answer question without inventing an options group", () => {
    render(<InterviewQuestionCard question={{...question, choices: []}} onSelectChoice={vi.fn()} onSubmit={vi.fn()} canSubmit/>);
    expect(screen.queryByRole("group", {name: "Answer choices"})).not.toBeInTheDocument();
    expect(screen.getByRole("button", {name: "Submit answer"})).toBeEnabled();
  });

  it("renders model markup as literal text rather than interpreting HTML", () => {
    const prompt = "<img src=x onerror=alert(1)>\n**Keep the original wording**";
    const { container } = render(<InterviewQuestionCard question={{...question, prompt, choices: ["<script>bad()</script>"]}} onSelectChoice={vi.fn()} onSubmit={vi.fn()} canSubmit={false}/>);
    expect(container.querySelector(".planning-interview-prompt")?.textContent).toBe(prompt);
    expect(container.querySelector("img, script")).toBeNull();
    expect(screen.getByRole("button", {name: "<script>bad()</script>"})).toBeInTheDocument();
  });

  it("reconstructs answered history without repeating a waiting question or losing orphan replies", () => {
    const answer = "D'abord une intuition.\n\nPuis un exemple détaillé avec les mêmes symboles.";
    const orphan = "Réponse conservée d'une question précédente.\nNe pas la perdre.";
    const interview: PlanningInterview = {
      schemaVersion: 1, round: 1, status: "waiting_user",
      questions: [question, {id: "q_waiting", topic: "areas", prompt: "Where should it appear?"}],
      answers: [{questionId: question.id, text: answer, createdAt: "2026-12-16T10:00:00Z"}, {questionId: "q_old", text: orphan, createdAt: "2026-12-16T10:00:01Z"}],
    };
    const { container } = render(<InterviewTranscript interview={interview}/>);
    expect([...container.querySelectorAll(".planning-interview-text")].map((element) => element.textContent)).toEqual([question.prompt, answer, orphan]);
    expect(screen.queryByText("Where should it appear?")).not.toBeInTheDocument();
  });
});
