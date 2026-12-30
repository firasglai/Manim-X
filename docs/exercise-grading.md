# Exercise grading rules (`evs-grading-1`)

Programme H5, [Decision 0062](decisions/0062-interactive-html-exercises.md). This is the complete grading surface of an interactive exercise. A question that does not fit one of these rules cannot be approved; it must be rewritten, usually as a choice question. No model judges an answer, and no learner input is ever evaluated as code.

The rules live in `schemas/exercise-content-proposal.schema.json`. `renderer/renderer_agent/exercise_grading.py` checks answer keys before approval; `renderer/html_runtime/exercise/grading.js` grades learners. `schemas/fixtures/exercises/grading-vectors.json` holds both to the same results.

## Results

| Result | Meaning |
|---|---|
| `correct` / `incorrect` | The answer was read and compared. |
| `invalid` | The answer could not be read, or its domain cannot be decided. The learner is asked to rewrite it; it never counts as wrong. |

## Choice

`selection` is `single` (exactly one key) or `multiple` (the learner must select exactly the accepted set). Options are compared by ID, never by text. Two options with the same text are refused as contradictory.

## Numeric

Accepted input: an integer, a decimal, a fraction `3/4` or a mixed number `2 1/4`, with an optional sign. French exercises accept a decimal comma or point; English exercises accept a point only. Digit grouping (`1 000`, `1,000`) and exponent notation are refused, because they are ambiguous. Each number has at most 18 digits per part.

Every value is an exact rational. The key and tolerance are written as strings, never JSON floats.

| Tolerance | Accepts |
|---|---|
| `exact` | the same value: `6/8` equals `0.75` |
| `absolute` | a distance of at most `value` |
| `relative` | a distance of at most `value` × the size of the key; refused when the key is 0 |

`units: null` means the answer has no unit, and a typed unit is `invalid`. Otherwise a unit is required. The first unit is the key's unit with factor `1`; each other factor converts one of that unit into the first (`1 m/s` = `18/5 km/h`). Only proportional units are supported, so not degrees Celsius to Fahrenheit.

## Algebraic

Polynomials and quotients of polynomials in one to four declared single-letter variables, over the real numbers.

- Operators: `+ - * / ^`, parentheses, implicit multiplication (`2x`, `(x-1)(x+1)`, `ab`), and the typed signs `−`, `·`, `×`, `÷`, `²`, `³`.
- Exponents are whole numbers from -12 to 12. `x^2^3` is refused.
- `1/2x` is refused as ambiguous: write `(1/2)x` or `1/(2x)`.
- Functions, roots, absolute values, equations, inequalities, constants such as π and e, and symbolic exponents are not supported.

Two answers are equal when their normalized quotients are equal. **Form is not judged**: for "Factorise x²-1", the learner may retype `x^2-1` and be marked correct. Ask such a question as a choice, or ask for one factor.

### Domain

Each variable is a real number. `nonzero` lists polynomials that are not zero on the question's domain, so `x-1` declares x ≠ 1. Cancelling never hides a hole:

- A key that divides by something that can be zero is refused until the excluded values are declared.
- A learner's answer that divides by something that can be zero on the declared domain is `incorrect`, even when it simplifies to the key.
- A denominator with no real root, such as `x^2+1`, is fine.
- With several variables, a denominator that is neither covered by `nonzero` nor reducible to one variable is `invalid` rather than guessed.

## Limits

200 characters, 100 symbols, 16 nested parentheses, total degree 24, 300 terms, 4096-bit coefficients and a fixed amount of arithmetic per answer. Beyond them the answer is `invalid`.

## Source blocks

Only `exercise`, `exercice` and `problem` environments (and their starred forms) of the approved `.tex` are extracted, as text; TeX never runs. Each block records its environment, the source checksum, its first and last line (one-based, including `\begin` and `\end`) and the hash of its exact text. Any other environment that looks like an exercise, and any answer that is not clearly separated from its question, is reported to the teacher as a limitation. It is never guessed.

## Example

<!-- tested by renderer/tests/test_exercise_contracts.py -->
```json
{
  "title": "Rates of change",
  "language": "en",
  "instructions": "Answer every question.",
  "questions": [
    {
      "id": "speed", "prompt": "A car covers 54 km in 1.5 h. What is its average speed?", "hint": "Divide distance by time.",
      "explanation": "$54 / 1.5 = 36$ km/h, which is 10 m/s.", "sourceBlockIds": [],
      "grading": {
        "kind": "numeric", "acceptedAnswer": "36", "tolerance": {"kind": "exact"},
        "units": [{"symbol": "km/h", "factor": "1"}, {"symbol": "m/s", "factor": "18/5"}]
      }
    },
    {
      "id": "secant", "prompt": "Simplify $\\frac{(x+h)^2 - x^2}{h}$ for $h \\neq 0$.", "hint": "",
      "explanation": "Expand, then divide each term by $h$.", "sourceBlockIds": [],
      "grading": {
        "kind": "algebraic", "acceptedAnswer": "2x+h", "nonzero": ["h"],
        "variables": [{"name": "x", "domain": "real"}, {"name": "h", "domain": "real"}]
      }
    }
  ]
}
```
