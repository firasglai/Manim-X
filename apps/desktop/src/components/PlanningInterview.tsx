import { Fragment, useId } from "react";
import { Check, MessageCircleQuestion } from "lucide-react";
import type { PlanningInterview, PlanningInterviewQuestion, PlanningInterviewTopic } from "../types/agent";
import { Button } from "@/components/ui/button";
import { ChatMessage } from "@/components/ui/chat-message";
import { StatusCard } from "@/components/ui/status-card";
import "./PlanningInterview.css";

const topicLabels: Record<PlanningInterviewTopic, string> = {
  intent: "Intent", phases: "Phases", areas: "Areas", "motion-lifecycle": "Motion",
};

/** Plain text deliberately preserves model newlines without interpreting HTML or Markdown. */
function InterviewText({ text }: { text: string }) {
  return <p className="planning-interview-text">{text}</p>;
}

/** Reconstruct answered Q&A only; the waiting question has its own interactive card. */
export function InterviewTranscript({ interview }: { interview?: PlanningInterview | null }) {
  if (!interview) return null;
  const knownIds = new Set(interview.questions.map((question) => question.id));
  return <>
    {interview.questions.map((question) => {
      const answer = interview.answers.find((item) => item.questionId === question.id);
      if (!answer) return null;
      return <Fragment key={question.id}>
        <ChatMessage role="assistant" label={topicLabels[question.topic]}><InterviewText text={question.prompt}/></ChatMessage>
        <ChatMessage role="user"><InterviewText text={answer.text}/></ChatMessage>
      </Fragment>;
    })}
    {interview.answers.filter((answer) => !knownIds.has(answer.questionId)).map((answer) => (
      <ChatMessage role="user" key={`${answer.questionId}-${answer.createdAt}`}><InterviewText text={answer.text}/></ChatMessage>
    ))}
  </>;
}

export interface InterviewQuestionCardProps {
  question: PlanningInterviewQuestion;
  selectedChoice?: string | null;
  onSelectChoice: (choice: string) => void;
  onSubmit: () => void;
  canSubmit: boolean;
  disabled?: boolean;
}

/** Content-sized choice cards remain readable when the chat column is narrow. */
export function InterviewQuestionCard({ question, selectedChoice, onSelectChoice, onSubmit, canSubmit, disabled = false }: InterviewQuestionCardProps) {
  const promptId = useId();
  return <StatusCard
    tone="info"
    icon={<MessageCircleQuestion size={13}/>}
    title={topicLabels[question.topic]}
    className="planning-interview-card"
    actions={<Button variant="default" disabled={disabled || !canSubmit} onClick={onSubmit}>Submit answer</Button>}
  >
    <p id={promptId} className="planning-interview-text planning-interview-prompt">{question.prompt}</p>
    {Boolean(question.choices?.length) && <div className="planning-interview-choices" role="group" aria-label="Answer choices" aria-describedby={promptId}>
      {question.choices!.map((choice, index) => {
        const selected = selectedChoice === choice;
        return <button
          type="button"
          key={`${question.id}-${index}`}
          className="planning-interview-choice"
          aria-pressed={selected}
          disabled={disabled}
          onClick={() => onSelectChoice(choice)}
        >
          <span className="planning-interview-choice-indicator" aria-hidden="true">{selected && <Check size={11}/>}</span>
          <span className="planning-interview-text">{choice}</span>
        </button>;
      })}
    </div>}
  </StatusCard>;
}
