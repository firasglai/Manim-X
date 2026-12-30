// Browser twin of renderer/renderer_agent/exercise_grading.py (evs-grading-1). Learner input is
// parsed as data with exact BigInt rationals; nothing here evaluates text as code. The shared
// vectors in schemas/fixtures/exercises/grading-vectors.json hold both implementations together.
const EVSGrading = (() => {
  'use strict';
  const MAX_INPUT = 200, MAX_TOKENS = 100, MAX_DEPTH = 16, MAX_EXPONENT = 12, MAX_DEGREE = 24;
  const MAX_TERMS = 300, MAX_DIGITS = 18, MAX_COEFFICIENT_BITS = 4096, MAX_WORK = 20000;
  const NUMBER = /[0-9]+(?:[.,][0-9]+)?/y;
  const NUMERIC = /^([+-]?) ?(?:([0-9]+) )?([0-9]+)(?:([.,])([0-9]+)| ?\/ ?([0-9]+))?(?: ?([^0-9 .,/+-].*))?$/;
  const SYMBOLS = { '−': '-', '–': '-', '×': '*', '·': '*', '⋅': '*', '∙': '*', '÷': '/', '²': '^2', '³': '^3' };
  const UNIT_SYMBOLS = { '⋅': '·', '∙': '·', '*': '·', '²': '^2', '³': '^3', '\u03bc': '\u00b5', '\u2126': '\u03a9' };

  class GradingError extends Error {
    constructor(code) { super(code); this.code = code; }
  }
  const fail = code => { throw new GradingError(code); };
  const translated = (text, map) => Array.from(text, char => map[char] ?? char).join('');

  /* exact rationals: [numerator, positive denominator] in lowest terms */
  const abs = n => n < 0n ? -n : n;
  function gcdInt(a, b) { a = abs(a); b = abs(b); while (b) [a, b] = [b, a % b]; return a; }
  function Q(n, d = 1n) {
    if (d === 0n) fail('DIVISION_BY_ZERO');
    if (d < 0n) { n = -n; d = -d; }
    const g = gcdInt(n, d) || 1n;
    return [n / g, d / g];
  }
  const add = (a, b) => Q(a[0] * b[1] + b[0] * a[1], a[1] * b[1]);
  const mul = (a, b) => Q(a[0] * b[0], a[1] * b[1]);
  const div = (a, b) => Q(a[0] * b[1], a[1] * b[0]);
  const neg = a => [-a[0], a[1]];
  const size = a => [abs(a[0]), a[1]];
  const atMost = (a, b) => a[0] * b[1] <= b[0] * a[1];
  const ZERO = [0n, 1n], ONE = [1n, 1n];
  function rational(text) {
    const [n, d] = text.split('/');
    if (d !== undefined) return Q(BigInt(n), BigInt(d));
    const [whole, part = ''] = n.split('.');
    return Q(BigInt(whole + part), 10n ** BigInt(part.length));
  }

  const budgeted = () => ({ work: 0, spend(amount) { this.work += amount; if (this.work > MAX_WORK) fail('TOO_COMPLEX'); } });

  /* polynomials: Map of 'e0,e1,...' (declared variable order) to a nonzero rational */
  const powers = key => key.split(',').map(Number);
  const LIMIT = 1n << BigInt(MAX_COEFFICIENT_BITS);
  function bounded(poly) {
    for (const [key, value] of poly) if (value[0] === 0n) poly.delete(key);
    if (poly.size > MAX_TERMS) fail('TOO_COMPLEX');
    for (const [key, value] of poly) {
      if (powers(key).reduce((a, b) => a + b, 0) > MAX_DEGREE || abs(value[0]) >= LIMIT || value[1] >= LIMIT) fail('TOO_COMPLEX');
    }
    return poly;
  }
  function polyAdd(a, b, sign = 1) {
    const result = new Map(a);
    for (const [key, value] of b) result.set(key, add(result.get(key) ?? ZERO, sign < 0 ? neg(value) : value));
    return bounded(result);
  }
  function polyMul(a, b, budget) {
    budget.spend(a.size * b.size);
    const result = new Map();
    for (const [ka, va] of a) {
      const left = powers(ka);
      for (const [kb, vb] of b) {
        const right = powers(kb), key = left.map((x, i) => x + right[i]).join(',');
        result.set(key, add(result.get(key) ?? ZERO, mul(va, vb)));
      }
    }
    return bounded(result);
  }
  const same = (a, b) => a.size === b.size && [...a].every(([key, value]) => {
    const other = b.get(key);
    return other && other[0] === value[0] && other[1] === value[1];
  });
  const constant = poly => [...poly.keys()].every(key => powers(key).every(power => power === 0));
  function leading(poly) {
    let best = null;
    for (const key of poly.keys()) {
      const now = powers(key);
      if (!best) { best = now; continue; }
      const at = now.findIndex((power, i) => power !== best[i]);
      if (at >= 0 && now[at] > best[at]) best = now;
    }
    return best;
  }
  function exactDiv(a, b, budget) {
    const lead = leading(b), leadValue = b.get(lead.join(','));
    const quotient = new Map();
    let rest = new Map(a);
    while (rest.size) {
      const top = leading(rest);
      if (top.some((power, i) => power < lead[i])) return null;
      const shift = top.map((power, i) => power - lead[i]).join(',');
      const factor = div(rest.get(top.join(',')), leadValue);
      quotient.set(shift, factor);
      rest = polyAdd(rest, polyMul(new Map([[shift, factor]]), b, budget), -1);
    }
    return quotient;
  }

  /* univariate coefficient lists, highest degree first */
  function used(poly) {
    const found = new Set();
    for (const key of poly.keys()) powers(key).forEach((power, i) => { if (power) found.add(i); });
    return [...found].sort((a, b) => a - b);
  }
  function univariate(poly, index) {
    const degree = Math.max(...[...poly.keys()].map(key => powers(key)[index]));
    const values = Array(degree + 1).fill(ZERO);
    for (const [key, value] of poly) values[degree - powers(key)[index]] = value;
    return values;
  }
  const monic = values => { const first = size(values[0]); return values.map(value => div(value, first)); };
  function divmod(a, b, budget) {
    const rest = [...a], quotient = [];
    while (rest.length >= b.length) {
      budget.spend(b.length);
      const factor = div(rest[0], b[0]);
      quotient.push(factor);
      b.forEach((value, i) => { rest[i] = add(rest[i], neg(mul(factor, value))); });
      rest.shift();
    }
    while (rest.length && rest[0][0] === 0n) rest.shift();
    return [quotient, rest];
  }
  function polyGcd(a, b, budget) {
    while (b.length) {
      [a, b] = [b, divmod(a, b, budget)[1]];
      if (b.length) b = monic(b);
    }
    return a;
  }
  function realRoots(values, budget) {
    const degree = values.length - 1;
    if (degree < 1) return 0;
    const chain = [monic(values), monic(values.slice(0, -1).map((value, i) => mul(value, [BigInt(degree - i), 1n])))];
    for (;;) {
      const rest = divmod(chain[chain.length - 2], chain[chain.length - 1], budget)[1];
      if (!rest.length) break;
      chain.push(monic(rest.map(neg)));
    }
    const changes = atMinus => {
      const signs = chain.map(item => (item[0][0] > 0n) !== (atMinus && (item.length - 1) % 2 === 1));
      return signs.slice(1).filter((sign, i) => sign !== signs[i]).length;
    };
    return changes(true) - changes(false);
  }
  function nonzeroOnDomain(poly, conditions, budget) {
    let rest = poly;
    for (const condition of conditions) {
      while (!constant(rest)) {
        const quotient = exactDiv(rest, condition, budget);
        if (!quotient) break;
        rest = quotient;
      }
    }
    if (constant(rest)) return true;
    if (conditions.some(condition => exactDiv(condition, rest, budget))) return true;
    const only = used(rest);
    if (only.length !== 1) return null;
    let values = univariate(rest, only[0]);
    for (const condition of conditions) {
      const names = used(condition);
      if (names.length !== 1 || names[0] !== only[0]) continue;
      const other = univariate(condition, only[0]);
      while (values.length > 1) {
        const common = polyGcd(values, other, budget);
        if (common.length === 1) break;
        values = divmod(values, common, budget)[0];
      }
    }
    if (realRoots(values, budget) === 0) return true;
    const mixed = conditions.some(condition => used(condition).length > 1 && used(condition).includes(only[0]));
    return mixed ? null : false;
  }

  /* expression parser */
  const digit = token => /^[0-9]/.test(token);
  const letter = token => /^[A-Za-z]$/.test(token);
  function tokenize(source, language) {
    if (typeof source !== 'string' || !source.trim()) fail('EMPTY');
    if (Array.from(source).length > MAX_INPUT) fail('TOO_LONG');
    const text = translated(source, SYMBOLS), tokens = [];
    let index = 0;
    while (index < text.length) {
      const char = text[index];
      if (' \t\u00a0\u202f'.includes(char)) { index++; continue; }
      NUMBER.lastIndex = index;
      const match = NUMBER.exec(text);
      if (match) {
        if (match[0].includes(',') && language !== 'fr') fail('DECIMAL_COMMA');
        if (match[0].split(/[.,]/).some(part => part.length > MAX_DIGITS)) fail('TOO_LONG');
        tokens.push(match[0].replace(',', '.'));
        index += match[0].length;
      } else if ('+-*/^()'.includes(char) || letter(char)) { tokens.push(char); index++; } else fail('UNSUPPORTED_SYNTAX');
      if (tokens.length > MAX_TOKENS) fail('TOO_LONG');
    }
    return tokens;
  }
  function parse(source, variables, language, budget) {
    const tokens = tokenize(source, language), divisors = [];
    const zero = variables.map(() => 0).join(',');
    const one = () => new Map([[zero, ONE]]);
    let at = 0, depth = 0;
    const peek = () => tokens[at] ?? '';
    const take = () => tokens[at++] ?? '';
    const enter = () => { if (++depth > MAX_DEPTH) fail('TOO_COMPLEX'); };
    const multiply = (a, b) => [polyMul(a[0], b[0], budget), polyMul(a[1], b[1], budget)];
    const divide = (a, b) => {
      if (!b[0].size) fail('DIVISION_BY_ZERO');
      if (!constant(b[0])) divisors.push(b[0]);
      return multiply(a, [b[1], b[0]]);
    };
    function expression() {
      let left = term();
      while (peek() === '+' || peek() === '-') {
        const sign = take() === '+' ? 1 : -1, right = term();
        left = [polyAdd(polyMul(left[0], right[1], budget), polyMul(right[0], left[1], budget), sign), polyMul(left[1], right[1], budget)];
      }
      return left;
    }
    function term() {
      let left = unary(), divided = false;
      for (;;) {
        const token = peek();
        if (token === '*' || token === '/') {
          take();
          const right = unary();
          divided = token === '/';
          left = divided ? divide(left, right) : multiply(left, right);
        } else if (token === '(' || letter(token)) {
          if (divided) fail('AMBIGUOUS_DIVISION');
          left = multiply(left, power());
        } else return left;
      }
    }
    function unary() {
      if (peek() !== '+' && peek() !== '-') return power();
      enter();
      const negative = take() === '-', value = unary();
      depth--;
      return negative ? [new Map([...value[0]].map(([key, item]) => [key, neg(item)])), value[1]] : value;
    }
    function power() {
      const base = atom();
      if (peek() !== '^') return base;
      take();
      const wrapped = peek() === '(';
      if (wrapped) take();
      const negative = peek() === '-';
      if (negative) take();
      const token = take();
      if (!/^[0-9]+$/.test(token) || (wrapped && take() !== ')') || peek() === '^') fail('UNSUPPORTED_EXPONENT');
      const exponent = Number(token);
      if (exponent > MAX_EXPONENT) fail('UNSUPPORTED_EXPONENT');
      if (exponent === 0 && !base[0].size) fail('DIVISION_BY_ZERO');
      if (exponent === 0 && !constant(base[0])) divisors.push(base[0]);
      let value = [one(), one()];
      for (let i = 0; i < exponent; i++) value = multiply(value, base);
      return negative ? divide([one(), one()], value) : value;
    }
    function atom() {
      const token = take();
      if (digit(token)) {
        if (digit(peek())) fail('UNSUPPORTED_SYNTAX');
        const value = rational(token);
        return [value[0] === 0n ? new Map() : new Map([[zero, value]]), one()];
      }
      if (letter(token)) {
        if (!variables.includes(token)) fail('UNKNOWN_SYMBOL');
        if (digit(peek())) fail('UNSUPPORTED_SYNTAX');
        return [new Map([[variables.map(name => name === token ? 1 : 0).join(','), ONE]]), one()];
      }
      if (token === '(') {
        enter();
        const value = expression();
        if (take() !== ')' || digit(peek())) fail('UNSUPPORTED_SYNTAX');
        depth--;
        return value;
      }
      return fail('UNSUPPORTED_SYNTAX');
    }
    const value = expression();
    if (at !== tokens.length) fail('UNSUPPORTED_SYNTAX');
    return { value, divisors };
  }

  /* grading */
  const result = (verdict, code = null) => ({ verdict, code });
  function algebraic(grading, submission, language) {
    const budget = budgeted(), names = grading.variables.map(item => item.name);
    const conditions = grading.nonzero.map(text => {
      const [numerator, denominator] = parse(text, names, language, budget).value;
      if (!constant(denominator) || constant(numerator)) fail('DOMAIN_CONDITION_INVALID');
      return numerator;
    });
    const key = parse(grading.acceptedAnswer, names, language, budget).value;
    const { value: answer, divisors } = parse(submission, names, language, budget);
    if (!same(polyMul(answer[0], key[1], budget), polyMul(key[0], answer[1], budget))) return result('incorrect');
    const defined = divisors.map(divisor => nonzeroOnDomain(divisor, conditions, budget));
    if (defined.includes(false)) return result('incorrect', 'DOMAIN_NARROWED');
    if (defined.includes(null)) return result('invalid', 'DOMAIN_UNDECIDED');
    return result('correct');
  }
  const unitName = symbol => translated(symbol.replace(/\s+/g, ''), UNIT_SYMBOLS);
  function numeric(grading, submission, language) {
    if (typeof submission !== 'string' || !submission.trim()) fail('EMPTY');
    if (Array.from(submission).length > MAX_INPUT) fail('TOO_LONG');
    const text = submission.replace(/[ \t\u00a0\u202f]+/g, ' ').trim().replace(/[−–]/g, '-');
    const match = NUMERIC.exec(text);
    if (!match) fail('UNSUPPORTED_SYNTAX');
    const [, sign, whole, digits, separator, decimals, denominator, unit] = match;
    if (whole !== undefined && denominator === undefined) fail('UNSUPPORTED_SYNTAX');
    if (separator === ',' && language !== 'fr') fail('DECIMAL_COMMA');
    if ([whole, digits, decimals, denominator].some(part => part !== undefined && part.length > MAX_DIGITS)) fail('TOO_LONG');
    let value = denominator !== undefined ? Q(BigInt(digits), BigInt(denominator)) : rational(`${digits}.${decimals ?? '0'}`);
    value = add(value, [BigInt(whole ?? 0), 1n]);
    if (sign === '-') value = neg(value);
    if (grading.units === null) {
      if (unit) fail('UNIT_UNEXPECTED');
    } else {
      if (!unit) fail('UNIT_REQUIRED');
      const entry = grading.units.find(item => unitName(item.symbol) === unitName(unit));
      if (!entry) fail('UNIT_UNKNOWN');
      value = mul(value, rational(entry.factor));
    }
    const expected = rational(grading.acceptedAnswer), tolerance = grading.tolerance;
    let allowed = tolerance.kind === 'exact' ? ZERO : rational(tolerance.value);
    if (tolerance.kind === 'relative') allowed = mul(allowed, size(expected));
    return result(atMost(size(add(value, neg(expected))), allowed) ? 'correct' : 'incorrect');
  }
  function choice(grading, submission) {
    if (!Array.isArray(submission) || !submission.length) fail('EMPTY');
    const known = grading.options.map(option => option.id), chosen = new Set(submission);
    if (submission.some(item => !known.includes(item)) || chosen.size !== submission.length
      || (grading.selection === 'single' && submission.length !== 1)) fail('CHOICE_INVALID');
    const accepted = new Set(grading.acceptedChoiceIds);
    return result(accepted.size === chosen.size && [...accepted].every(id => chosen.has(id)) ? 'correct' : 'incorrect');
  }
  function grade(grading, submission, language = 'en') {
    try {
      if (grading.kind === 'choice') return choice(grading, submission);
      if (grading.kind === 'numeric') return numeric(grading, submission, language);
      if (grading.kind === 'algebraic') return algebraic(grading, submission, language);
      return result('invalid', 'UNSUPPORTED_RULE');
    } catch (error) {
      if (error instanceof GradingError) return result('invalid', error.code);
      throw error;
    }
  }
  return Object.freeze({ version: 'evs-grading-1', grade });
})();
