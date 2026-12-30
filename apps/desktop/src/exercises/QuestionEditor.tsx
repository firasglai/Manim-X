import { useId, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ExerciseGrading, ExerciseQuestion } from "../types/exercise";
import { emptyGrading, newOption, questionProblems } from "./content";

interface Props {
  question: ExerciseQuestion;
  number: number;
  /** What the grading check found in the saved version. */
  issues: string[];
  checked: boolean;
  canCheck: boolean;
  disabled: boolean;
  removable: boolean;
  onChange: (question: ExerciseQuestion) => void;
  onChecked: (checked: boolean) => void;
  onRemove: () => void;
}

const KINDS: Record<ExerciseGrading["kind"], string> = { choice: "Choices", numeric: "Number", algebraic: "Expression" };

function Text({ label, value, onChange, disabled, rows, help }: { label: string; value: string; onChange: (value: string) => void; disabled: boolean; rows?: number; help?: string }) {
  const id = useId();
  return <div className="exercise-field">
    <label htmlFor={id}>{label}</label>
    {rows
      ? <textarea id={id} rows={rows} value={value} disabled={disabled} aria-describedby={help ? `${id}-help` : undefined} onChange={(event) => onChange(event.target.value)}/>
      : <input id={id} type="text" value={value} disabled={disabled} aria-describedby={help ? `${id}-help` : undefined} onChange={(event) => onChange(event.target.value)}/>}
    {help && <small id={`${id}-help`}>{help}</small>}
  </div>;
}

function Choices({ grading, disabled, name, onChange }: { grading: Extract<ExerciseGrading, { kind: "choice" }>; disabled: boolean; name: string; onChange: (grading: ExerciseGrading) => void }) {
  const single = grading.selection === "single";
  const update = (index: number, change: Partial<{ text: string; feedback: string }>) =>
    onChange({ ...grading, options: grading.options.map((option, at) => at === index ? { ...option, ...change } : option) });
  const mark = (id: string, on: boolean) => onChange({
    ...grading,
    acceptedChoiceIds: single ? [id] : grading.options.map((option) => option.id).filter((item) => item === id ? on : grading.acceptedChoiceIds.includes(item)),
  });
  return <fieldset className="exercise-choices" disabled={disabled}>
    <legend>Choices</legend>
    <label className="exercise-inline"><input type="checkbox" checked={!single} onChange={(event) => onChange({
      ...grading, selection: event.target.checked ? "multiple" : "single",
      acceptedChoiceIds: event.target.checked ? grading.acceptedChoiceIds : grading.acceptedChoiceIds.slice(0, 1),
    })}/> Several choices are correct</label>
    {grading.options.map((option, index) => <div key={option.id} className="exercise-choice">
      <input type={single ? "radio" : "checkbox"} name={name} aria-label={`Choice ${index + 1} is correct`} checked={grading.acceptedChoiceIds.includes(option.id)} onChange={(event) => mark(option.id, event.target.checked)}/>
      <input type="text" aria-label={`Choice ${index + 1}`} value={option.text} onChange={(event) => update(index, { text: event.target.value })}/>
      <input type="text" aria-label={`Feedback for choice ${index + 1}`} placeholder="Feedback when picked (optional)" value={option.feedback} onChange={(event) => update(index, { feedback: event.target.value })}/>
      <Button size="icon" variant="ghost" aria-label={`Remove choice ${index + 1}`} disabled={grading.options.length <= 2}
        onClick={() => onChange({ ...grading, options: grading.options.filter((item) => item.id !== option.id), acceptedChoiceIds: grading.acceptedChoiceIds.filter((id) => id !== option.id) })}><Trash2 size={13}/></Button>
    </div>)}
    {grading.options.length < 8 && <Button size="sm" onClick={() => onChange({ ...grading, options: [...grading.options, newOption(grading.options.map((option) => option.id))] })}><Plus size={12}/>Add choice</Button>}
  </fieldset>;
}

function Numeric({ grading, disabled, onChange }: { grading: Extract<ExerciseGrading, { kind: "numeric" }>; disabled: boolean; onChange: (grading: ExerciseGrading) => void }) {
  const id = useId();
  const units = grading.units ?? [];
  const setUnits = (next: typeof units) => onChange({ ...grading, units: next.length ? next : null });
  return <div className="exercise-rule">
    <Text label="Correct answer" value={grading.acceptedAnswer} disabled={disabled} help="An integer, a decimal with a point, or a fraction. Equal values such as 0.75 and 3/4 are both accepted." onChange={(acceptedAnswer) => onChange({ ...grading, acceptedAnswer })}/>
    <div className="exercise-field">
      <label htmlFor={`${id}-tolerance`}>Tolerance</label>
      <select id={`${id}-tolerance`} disabled={disabled} value={grading.tolerance.kind} onChange={(event) => {
        const kind = event.target.value as "exact" | "absolute" | "relative";
        onChange({ ...grading, tolerance: kind === "exact" ? { kind } : { kind, value: grading.tolerance.kind === "exact" ? "0.01" : grading.tolerance.value } });
      }}>
        <option value="exact">Exact value</option><option value="absolute">Within a distance</option><option value="relative">Within a proportion</option>
      </select>
      {grading.tolerance.kind !== "exact" && <input type="text" aria-label="Tolerance value" disabled={disabled} value={grading.tolerance.value}
        onChange={(event) => onChange({ ...grading, tolerance: { kind: grading.tolerance.kind as "absolute" | "relative", value: event.target.value } })}/>}
    </div>
    <fieldset className="exercise-choices" disabled={disabled}>
      <legend>Units</legend>
      {!units.length && <small>No unit. A typed unit is refused.</small>}
      {units.map((unit, index) => <div key={index} className="exercise-choice">
        <input type="text" aria-label={`Unit ${index + 1}`} value={unit.symbol} onChange={(event) => setUnits(units.map((item, at) => at === index ? { ...item, symbol: event.target.value } : item))}/>
        <input type="text" aria-label={`Factor of unit ${index + 1}`} disabled={disabled || index === 0} value={unit.factor} onChange={(event) => setUnits(units.map((item, at) => at === index ? { ...item, factor: event.target.value } : item))}/>
        <Button size="icon" variant="ghost" aria-label={`Remove unit ${index + 1}`} onClick={() => setUnits(units.filter((_, at) => at !== index).map((item, at) => at === 0 ? { ...item, factor: "1" } : item))}><Trash2 size={13}/></Button>
      </div>)}
      {units.length > 0 && <small>The answer is in the first unit. A factor converts one of the other unit into it.</small>}
      {units.length < 8 && <Button size="sm" onClick={() => setUnits([...units, { symbol: "", factor: "1" }])}><Plus size={12}/>Add unit</Button>}
    </fieldset>
  </div>;
}

/** A list typed as text. The typed text is kept, so a separator can be entered before the next item. */
function ListText({ items, separator, split, onChange, ...field }: { label: string; items: string[]; separator: string; split: RegExp; help: string; rows?: number; disabled: boolean; onChange: (items: string[]) => void }) {
  const parse = (value: string) => value.split(split).map((item) => item.trim()).filter(Boolean);
  const joined = items.join(separator);
  const [raw, setRaw] = useState(joined);
  const value = parse(raw).join(separator) === joined ? raw : joined;
  return <Text {...field} value={value} onChange={(next) => { setRaw(next); onChange(parse(next)); }}/>;
}

function Algebraic({ grading, disabled, onChange }: { grading: Extract<ExerciseGrading, { kind: "algebraic" }>; disabled: boolean; onChange: (grading: ExerciseGrading) => void }) {
  return <div className="exercise-rule">
    <Text label="Accepted expression" value={grading.acceptedAnswer} disabled={disabled} help="Polynomials and fractions of polynomials. Every equivalent form is accepted." onChange={(acceptedAnswer) => onChange({ ...grading, acceptedAnswer })}/>
    <ListText label="Variables" items={grading.variables.map((variable) => variable.name)} separator=" " split={/[\s,]+/} disabled={disabled} help="One letter each, separated by spaces. They are real numbers."
      onChange={(names) => onChange({ ...grading, variables: names.map((name) => ({ name, domain: "real" as const })) })}/>
    <ListText label="Never zero" items={grading.nonzero} separator={"\n"} split={/\n/} rows={2} disabled={disabled} help="One expression per line. x-1 means that x is not 1."
      onChange={(nonzero) => onChange({ ...grading, nonzero })}/>
  </div>;
}

/** One question with its complete answer key. Text is edited as source; $...$ marks a formula. */
export function QuestionEditor({ question, number, issues, checked, canCheck, disabled, removable, onChange, onChecked, onRemove }: Props) {
  const id = useId();
  const problems = questionProblems(question);
  const { grading } = question;
  const setGrading = (next: ExerciseGrading) => onChange({ ...question, grading: next });
  return <article className="exercise-question" aria-labelledby={`${id}-title`}>
    <header>
      <h3 id={`${id}-title`}>Question {number}</h3>
      <label className="exercise-inline">Answer type
        <select disabled={disabled} value={grading.kind} onChange={(event) => setGrading(emptyGrading(event.target.value as ExerciseGrading["kind"]))}>
          {Object.entries(KINDS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}
        </select>
      </label>
      <Button size="icon" variant="ghost" aria-label={`Remove question ${number}`} disabled={disabled || !removable} onClick={onRemove}><Trash2 size={13}/></Button>
    </header>
    <Text label="Question" rows={3} value={question.prompt} disabled={disabled} onChange={(prompt) => onChange({ ...question, prompt })}/>
    {grading.kind === "choice" ? <Choices grading={grading} disabled={disabled} name={`${id}-correct`} onChange={setGrading}/>
      : grading.kind === "numeric" ? <Numeric grading={grading} disabled={disabled} onChange={setGrading}/>
        : <Algebraic grading={grading} disabled={disabled} onChange={setGrading}/>}
    <Text label="Hint (optional)" value={question.hint} disabled={disabled} onChange={(hint) => onChange({ ...question, hint })}/>
    <Text label="Explanation" rows={2} value={question.explanation} disabled={disabled} onChange={(explanation) => onChange({ ...question, explanation })}/>
    {(problems.length > 0 || issues.length > 0) && <ul className="exercise-problems" role="alert">
      {[...problems, ...issues].map((message, index) => <li key={index}>{message}</li>)}
    </ul>}
    <label className="exercise-inline exercise-checked"><input type="checkbox" checked={checked} disabled={disabled || !canCheck} onChange={(event) => onChecked(event.target.checked)}/> I checked this question and its answer</label>
  </article>;
}
