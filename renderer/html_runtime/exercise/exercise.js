// Turns one approved exercise (the inert evs-exercise data block) into engine question beats.
// Teacher text always enters the page as text nodes, and every answer, score and message lives
// only in this page's memory: a reload starts again. Loaded after engine.js and grading.js.
const EVSExercise = (() => {
  'use strict';
  const DATA = JSON.parse(document.getElementById('evs-exercise').textContent);
  const FR = DATA.language === 'fr';
  const WORDS = FR ? {
    exercise: 'Exercice', start: 'Commencer', question: n => `Question ${n} sur ${DATA.questions.length}`, results: 'Résultats',
    chooseAll: 'Choisissez toutes les bonnes réponses.', units: 'Unité : ', or: ' ou ', hint: 'Indice', finished: 'Exercice terminé',
    score: (r, n) => `${r} sur ${n} ${r > 1 ? 'réponses justes' : 'réponse juste'} du premier coup.`, again: 'Recommencer',
    session: 'Rien n’est enregistré : fermer ou recharger la page efface les réponses.',
    keys: [['1–8', 'Choisir une réponse'], ['Entrée', 'Vérifier, puis continuer'], ['S', 'Montrer la réponse après un essai'], ['Échap', 'Quitter la zone de réponse'], ['?', 'Afficher cette liste']],
    invalid: 'Cette réponse ne peut pas être lue. Écrivez par exemple 3/4, 0,75 ou 2 1/4.',
    invalidAlgebra: 'Cette expression ne peut pas être lue. Utilisez + - * / ^, des parenthèses et les variables de la question.',
  } : {
    exercise: 'Exercise', start: 'Start', question: n => `Question ${n} of ${DATA.questions.length}`, results: 'Results',
    chooseAll: 'Choose every correct answer.', units: 'Unit: ', or: ' or ', hint: 'Hint', finished: 'Exercise finished',
    score: (r, n) => `${r} of ${n} right on the first try.`, again: 'Start again',
    session: 'Nothing is saved: closing or reloading this page clears the answers.',
    keys: [['1–8', 'Choose an answer'], ['Enter', 'Check, then continue'], ['S', 'Show the answer after a try'], ['Esc', 'Leave the answer box'], ['?', 'Show this list']],
    invalid: 'That answer cannot be read. Write for example 3/4, 0.75 or 2 1/4.',
    invalidAlgebra: 'That expression cannot be read. Use + - * / ^, brackets and the variables in the question.',
  };
  const BODY = PORTRAIT ? 34 : 24, OPTION = PORTRAIT ? 34 : 28;
  const REASONS = FR ? {
    EMPTY: 'Écrivez ou choisissez d’abord une réponse.', UNIT_REQUIRED: 'Ajoutez l’unité à votre réponse.', UNIT_UNKNOWN: 'Cette unité n’est pas acceptée ici.',
    UNIT_UNEXPECTED: 'Écrivez le nombre sans unité.', DIVISION_BY_ZERO: 'Cette réponse divise par zéro.',
    AMBIGUOUS_DIVISION: 'Ajoutez des parenthèses : (1/2)x ou 1/(2x).', TOO_LONG: 'Cette réponse est trop longue.', TOO_COMPLEX: 'Cette réponse est trop complexe. Simplifiez-la.',
    UNKNOWN_SYMBOL: 'Utilisez seulement les variables de la question.', UNSUPPORTED_EXPONENT: 'Les exposants doivent être des entiers de -12 à 12.',
  } : {
    EMPTY: 'Write or choose an answer first.', UNIT_REQUIRED: 'Add the unit to your answer.', UNIT_UNKNOWN: 'That unit is not accepted here.',
    UNIT_UNEXPECTED: 'Write the number without a unit.', DECIMAL_COMMA: 'Use a point for decimals, for example 0.75.', DIVISION_BY_ZERO: 'That answer divides by zero.',
    AMBIGUOUS_DIVISION: 'Add brackets: (1/2)x or 1/(2x).', TOO_LONG: 'That answer is too long.', TOO_COMPLEX: 'That answer is too complex. Simplify it.',
    UNKNOWN_SYMBOL: 'Use only the variables in the question.', UNSUPPORTED_EXPONENT: 'Exponents must be whole numbers from -12 to 12.',
  };
  const grade = (question, answer) => EVSGrading.grade(question.grading, answer, DATA.language);
  const reason = (question, code) => REASONS[code] ?? (question.grading.kind === 'algebraic' ? WORDS.invalidAlgebra : WORDS.invalid);

  // Text with $inline$ or \(inline\) math. A formula MathJax cannot read is shown as marked source, never hidden.
  const MATH_SPAN = /\\\$|\$\$([^$]+)\$\$|\$((?:\\\$|[^$])+)\$|\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\]/g;
  function text(value, size = 28) {
    const parts = [];
    let at = 0;
    for (const match of value.matchAll(MATH_SPAN)) {
      parts.push(value.slice(at, match.index));
      at = match.index + match[0].length;
      const tex = match[1] ?? match[2] ?? match[3] ?? match[4];
      if (tex === undefined) { parts.push('$'); continue; }
      try {
        const drawing = mathEl([TX(tex)], size);
        drawing.setAttribute('role', 'img');
        drawing.setAttribute('aria-label', tex);
        parts.push(drawing);
      } catch { parts.push(h('code', 'tex-error', tex)); }
    }
    parts.push(value.slice(at));
    return h('span', '', parts.filter(part => part !== ''));
  }

  function withHint(question, body) {
    if (!question.hint) return;
    const shown = h('p', '', [text(question.hint, BODY)]), button = h('button', 'btn quiet', WORDS.hint);
    shown.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    button.onclick = () => { shown.hidden = !shown.hidden; button.setAttribute('aria-expanded', String(!shown.hidden)); };
    body.append(h('div', 'hint-row', [button, shown]));
  }
  const notice = body => {
    const line = h('p', 'note');
    line.setAttribute('role', 'status');
    body.append(line);
    return line;
  };

  const choices = question => (body, api) => {
    const { options, acceptedChoiceIds, selection } = question.grading;
    const many = selection === 'multiple', picked = new Set();
    const list = h('div', 'choices');
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', many ? WORDS.chooseAll : question.label);
    if (many) body.append(h('p', 'units', WORDS.chooseAll));
    const buttons = options.map((option, index) => {
      const button = h('button', 'opt', [kbd(String(index + 1)), text(option.text, OPTION)]);
      if (many) { button.setAttribute('role', 'checkbox'); button.setAttribute('aria-checked', 'false'); }
      button.onclick = () => {
        note.textContent = '';
        if (many) {
          picked.has(option.id) ? picked.delete(option.id) : picked.add(option.id);
          button.setAttribute('aria-checked', String(picked.has(option.id)));
          return;
        }
        const right = grade(question, [option.id]).verdict === 'correct';
        button.classList.add(right ? 'good' : 'bad');
        if (!right) button.disabled = true;
        api.grade(right, [text(right ? question.explanation : option.feedback, BODY)]);
      };
      list.append(button);
      return button;
    });
    body.append(list);
    const note = notice(body);
    withHint(question, body);
    const mark = () => options.forEach((option, index) => {
      if (acceptedChoiceIds.includes(option.id)) buttons[index].classList.add('good');
    });
    return {
      ...(many && { check() {
        const result = grade(question, [...picked]);
        if (result.verdict === 'invalid') { note.textContent = reason(question, result.code); return; }
        const right = result.verdict === 'correct';
        if (right) mark();
        const wrong = options.filter(option => picked.has(option.id) && !acceptedChoiceIds.includes(option.id) && option.feedback);
        api.grade(right, right ? [text(question.explanation, BODY)] : wrong.flatMap(option => [text(option.feedback, BODY), ' ']));
      } }),
      reveal() { mark(); return [text(question.explanation, BODY)]; },
      lock() { buttons.forEach(button => { button.disabled = true; }); note.textContent = ''; },
      key(event) {
        const button = /^[1-8]$/.test(event.key) ? buttons[event.key - 1] : null;
        if (!button || button.disabled) return false;
        button.click();
        return true;
      },
    };
  };

  const entry = question => (body, api) => {
    const { units, acceptedAnswer, kind } = question.grading;
    const box = h('input', 'box');
    Object.assign(box, { type: 'text', inputMode: 'text', autocomplete: 'off', spellcheck: false, maxLength: 200 });
    box.setAttribute('autocapitalize', 'off');
    box.setAttribute('aria-label', translate('answerBox'));
    box.oninput = () => { box.classList.remove('bad'); note.textContent = ''; };
    body.append(h('div', 'entry', [box, ...(units ? [h('span', 'units', WORDS.units + units.map(unit => unit.symbol).join(WORDS.or))] : [])]));
    const note = notice(body);
    withHint(question, body);
    requestAnimationFrame(() => { if (P.started) box.focus({ preventScroll: true }); });
    return {
      check() {
        const result = grade(question, box.value);
        // An unreadable answer is a typing problem, never a wrong answer.
        if (result.verdict === 'invalid') { note.textContent = reason(question, result.code); box.focus({ preventScroll: true }); return; }
        const right = result.verdict === 'correct';
        box.classList.toggle('good', right);
        box.classList.toggle('bad', !right);
        api.grade(right, right ? [text(question.explanation, BODY)] : []);
      },
      reveal() {
        const key = (FR && kind === 'numeric' ? acceptedAnswer.replace('.', ',') : acceptedAnswer) + (units ? ` ${units[0].symbol}` : '');
        box.value = key;
        box.classList.remove('bad');
        return [key, '. ', text(question.explanation, BODY)];
      },
      lock() { box.disabled = true; note.textContent = ''; },
    };
  };

  function results() {
    const panel = card(SCREEN, 'fin');
    const right = DATA.questions.filter(question => SCORE[question.key]?.right).length;
    const again = h('button', 'btn go', WORDS.again);
    again.onclick = restart;
    P.keys = event => event.key === 'Enter' ? (restart(), true) : false;
    panel.append(h('div', 'finwrap', [mascotEl(200), h('p', 'kicker', WORDS.finished), h('p', 'prompt', [text(DATA.title, 56)]),
      h('p', 'score', WORDS.score(right, DATA.questions.length)), h('p', 'units', WORDS.session), h('div', 'acts', [again])]));
  }

  DATA.questions.forEach((question, index) => { question.key = `question-${index}`; question.label = WORDS.question(index + 1); });
  const beats = () => [
    ...DATA.questions.map(question => ({
      id: question.key, title: question.label, dur: .01, run() {},
      ask: done => quiz(SCREEN, [{ id: question.key, prompt: [text(question.prompt, 38)], build: question.grading.kind === 'choice' ? choices(question) : entry(question) }], done, question.label),
    })),
    { id: 'results', title: WORDS.results, dur: .01, run() {}, ask: results },
  ];

  // The engine's cover and help describe a film. After boot() they describe this exercise.
  addEventListener('DOMContentLoaded', () => {
    $('bHome').remove();
    $('stage').setAttribute('aria-hidden', 'true');
    $('coverK').textContent = WORDS.exercise;
    $('coverT').replaceChildren(text(DATA.title, 64));
    $('coverGo').textContent = WORDS.start;
    $('cover').querySelector('small').replaceChildren(text(DATA.instructions, 22), h('br'), WORDS.session);
    $('help').querySelector('.help-cols').replaceChildren(h('dl', '', WORDS.keys.flatMap(([key, does]) => [h('dt', '', [kbd(key)]), h('dd', '', does)])));
  });
  return Object.freeze({ beats, chapter: () => ({ number: 1, title: DATA.title, minutes: 1, language: DATA.language }) });
})();
const exerciseBeats = EVSExercise.beats, exerciseChapter = EVSExercise.chapter;
