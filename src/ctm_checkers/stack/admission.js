/* Shared STACK expression admission.
 * SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later. The accompanying data
 * is derived from STACK (https://github.com/maths/moodle-qtype_stack at 33383047af39;
 * copyright the University of Edinburgh, Aalto University and STACK's other contributors;
 * STACK's Readme says GPL Version 3). The terms of both licences apply; see NOTICE.
 * Factory only: no eval, CAS, DOM, network, runtime startup or global state.
 * This bounded grammar is CTM's current subset, not STACK's full PHP parser.
 */
(function (root) {
  'use strict';
  function createAdmission(data) {
    // Copy data so callers cannot change a live admission instance's policy.
    data = JSON.parse(JSON.stringify(data));
    if (data.schema !== 1 || !/^[a-f0-9]{40}$/.test(data.stackCommit)) throw new TypeError('Invalid admission data');
    const limits = data.limits;
    const set = name => new Set(data[name]);
    const readable = set('READABLE'), unreadable = set('UNREADABLE'), callable = set('CALLABLE'), forbiddenFunctions = set('FORBIDDEN_FUNCTIONS');
    const unsafeWords = set('UNSAFE_WORDS');
    // The names that no input's allowed words may unlock (stack/unsafe_words.py holds the same rule).
    const isUnsafeWord = word => typeof word === 'string' && (unsafeWords.has(word) || /^(?:ctm_|%_)/.test(word) || /^\?|lisp|^eval_string|^parse_string|^ev_string|^to_lisp/i.test(word));
    const functions = set('FUNCTIONS'), allowedFunctions = set('functions');
    const trigFunctions = set('TRIG_FUNCTIONS'), forbidden = set('GLOBALLY_FORBIDDEN');
    const protectedVariables = set('PROTECTED_VARIABLES'), protectedFunctions = new Set([...data.PROTECTED_FUNCTIONS, ...data.arcSynonyms]);
    const logic = new Map(Object.entries(data.logic));
    const logicPrecedence = new Map(Object.entries(data.logicPrecedence));
    function cases(names) {
      const out = new Map();
      for (const name of names) {
        const lower = name.toLowerCase();
        if (!out.has(lower)) out.set(lower, []);
        out.get(lower).push(name);
      }
      return out;
    }
    const variableCases = cases(data.VARIABLES), functionCases = cases(data.FUNCTIONS);
    // The scientific units that STACK's input rules know (stack_cas_casstring_units: get_permitted_units, find_units_synonyms, check_units_case).
    // A unit is a code of the list of units that take a prefix, with or without a prefix, or a code of the units that take none.
    const unitsData = data.UNITS || {prefixes: [], units: [], nonPrefix: [], synonyms: {}};
    const unitCodes = new Set(), unitsInOrder = [];
    for (const code of unitsData.nonPrefix) { unitCodes.add(code); unitsInOrder.push(code); }
    for (const unit of unitsData.units) {
      unitCodes.add(unit); unitsInOrder.push(unit);
      for (const prefix of unitsData.prefixes) { unitCodes.add(prefix + unit); unitsInOrder.push(prefix + unit); }
    }
    // The words that students use for a unit, by their lower case; a word that is the unit itself is no synonym (find_units_synonyms).
    const unitSynonyms = new Map();
    for (const [unit, words] of Object.entries(unitsData.synonyms)) for (const word of words) unitSynonyms.set(word.toLowerCase(), unit);
    // The valid spellings that differ from a lower case word that is not a unit itself, in the order in which STACK finds them.
    const unitCases = new Map();
    for (const code of unitsInOrder) {
      const lower = code.toLowerCase();
      if (unitCodes.has(lower)) continue;
      if (!unitCases.has(lower)) unitCases.set(lower, []);
      if (!unitCases.get(lower).includes(code)) unitCases.get(lower).push(code);
    }
    const allowed = new Set('0123456789,./\\%#&{}[]()$@!"\'?`^~*_+qwertyuiopasdfghjklzxcvbnmQWERTYUIOPASDFGHJKLZXCVBNM:;=>< |-');
    const controls = new Map([['\n', '\\n'], ['\r', '\\r'], ['\t', '\\t'], ['\v', '\\v'], ['\x1b', '\\e'], ['\f', '\\f']]);
    const safeSpaces = [[' or ', 'STACKOR'], [' and ', 'STACKAND'], ['not ', 'STACKNOT'], ['nounnot ', 'STACKNOUNNOT'],
      [' nor ', 'STACKNOR'], [' nand ', 'STACKNAND'], [' xor ', 'STACKXOR'], [' xnor ', 'STACKXNOR'],
      [' implies ', 'STACKIMPLIES'], [' nounor ', 'STACKNOUNOR'], [' nounand ', 'STACKNOUNAND'],
      [' else if ', '%%STACKELSEIF%%'], [' if ', '%%STACKIF%%'], [':if ', ':%%STACKIF%%'],
      [' then ', '%%STACKTHEN%%'], [' else ', '%%STACKELSE%%']];
    const mark = '@@Is@@';
    // The native engine reads the parts of STACK's student grammar that the bounded subset leaves out when `extended` is set: the relations
    // < > <= >= #, the postfix ! and !!, string literals, and calls of the names that STACK lets a student call (the names of its security map
    // that students may call, the names of two characters or fewer, the input's allowed words). The Python reference (student_input.py) has
    // none of these, so the bounded subset stays what a call without the option reads; the flag is read by the helpers below while one
    // (synchronous) admitExpression runs.
    // `units`: the input is a units input (stack_cas_security with units): the units are constants that a student may read (is_allowed_to_read),
    // that the filter 410 does not split (get_protected_identifiers), and the security check looks for the synonyms and the wrong case of a unit.
    // `xMultiplication`: the filter 210_x_used_as_multiplication, which the numerical and the units inputs apply (inputbase::validate_contents_filters).
    let extendedMode = false, callPolicy = null, literals = [], unitsMode = false, xMode = false, plusMinusMode = false, keepLeading = false;
    const RELATIONS = new Set(['<', '>', '<=', '>=', '#']);
    // The text of the string literals that were set aside before the stars and spaces were read ("s0", "s1", ...), put back into a text or a node.
    const unmaskText = value => extendedMode && literals.length ? value.replace(/"s([0-9]+)"/g, (found, index) => literals[Number(index)] ?? found) : value;
    const CHAINED = operator => 'You appear to have "chained operators" e.g. \\(a ' + operator + ' b ' + operator + ' c\\).  You need to connect individual clauses with logical operations such as \\(and\\) or \\(or\\).';
    const RELATION_TEX = {'<': '<', '<=': '\\leq ', '>': '>', '>=': '\\geq', '#': '\\neq ', '=': '='};
    const comma = 'A comma in your expression appears in a strange way.  Commas are used to separate items in lists, sets etc.  You need to use a decimal point, not a comma, in floating point numbers.';
    class AdmissionError extends Error {
      constructor(message, status = 'invalid') { super(message); this.status = status; }
    }
    const invalid = message => { throw new AdmissionError(message); };
    const unsupported = message => { throw new AdmissionError(message, 'unsupported'); };
    const replace = (text, old, value) => text.split(old).join(value);
    function studentText(raw) {
      let text = raw;
      for (const [old, value] of data.REPLACEMENTS) text = replace(text, old, value);
      for (const character of text) if (!allowed.has(character)) {
        invalid('CAS commands may not contain the following characters: ' + (controls.get(character) || character) + '.');
      }
      return text;
    }
    // The text with a mark for each space between two terms (STACK's lexer reads such a space as a multiplication
    // that it tags as a fixed space), or null when there is none.
    function markSpaces(text) {
      const collapsed = text.trim().replace(/[ \t\n\r\f\v]+/g, ' ');
      if (!collapsed.includes(' ')) return null;
      let marked = collapsed, fixed = false;
      for (const [key, placeholder] of safeSpaces) marked = replace(marked, key, placeholder);
      // A list or a set followed by a bracket is a call of it (STACK keeps {1} (x) as it is): no fixed space there.
      for (const pattern of [/([A-Za-z0-9_)]+)[ ]([A-Za-z0-9_(%{]+)/g, /([\]}])[ ]([A-Za-z0-9_%{]+)/g]) {
        while (pattern.test(marked)) {
          pattern.lastIndex = 0; fixed = true;
          marked = marked.replace(pattern, '$1' + mark + '$2');
        }
      }
      for (const [key, placeholder] of safeSpaces) marked = replace(marked, placeholder, key);
      return fixed ? marked : null;
    }
    function inputForm(marked) {
      return replace(marked.replace(/[ \t\n\r\f\v]*([-+*/^=,()\[\]{}<>])[ \t\n\r\f\v]*/g, '$1'), mark, '_');
    }
    function spaceMessages(text) {
      const marked = markSpaces(text);
      if (marked === null) return [[], new Set()];
      const messages = ['Illegal spaces found in expression ' + inputForm(marked) + '.'], trig = new Set();
      for (const match of marked.matchAll(/([A-Za-z0-9_%]+)@@Is@@/g)) {
        if (trigFunctions.has(match[1])) {
          messages.push('To apply a trig function to its arguments you must use brackets, not spaces.  For example use ' + match[1] + '(...) instead.');
          trig.add(match[1]);
        }
      }
      return [messages, trig];
    }
    // The input's `insertstars` mode as STACK's filters: stack_input_factory::convert_legacy_insert_stars
    // (1 stars, 2 spaces, 4 single-letter variables, 16 unknown functions). Mode 0 allows neither stars nor spaces.
    const MODE_BITS = [0, 1, 1 | 4, 2, 1 | 2, 1 | 4 | 2, 1 | 2 | 16, 1 | 2 | 16 | 4];
    const MISSING_STARS = form => 'You seem to be missing * characters. Perhaps you meant to type ' + form + '.';
    const TRIG_SPACE = name => 'To apply a trig function to its arguments you must use brackets, not spaces.  For example use ' + name + '(...) instead.';
    const isWord = value => logic.has(value) || value === 'true' || value === 'false';
    const X_MULTIPLICATION = 'Your answer appears to use the character "x" as a multiplication sign.  Please use * for multiplication.';
    // The student's text as a list of items: each has the whitespace before it (`pre`), the star that precedes it
    // (null, 'insert': a missing *, 'space': a fixed space, 'func': an unknown function's) and `call` when it is
    // a function's name. Null when the text has a character that the grammar's lexer refuses.
    function starItems(marked) {
      const pattern = extendedMode
        ? /([ \t\n\r\f\v]*)(?:(@@Is@@)|((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([%_A-Za-z][%_A-Za-z0-9]*)|(\*\*|\+\-|<=|>=|!!|[=+*/^(),{}\[\]<>#!-])|("(?:[^"\\]|\\.)*"))/y
        : /([ \t\n\r\f\v]*)(?:(@@Is@@)|((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([%_A-Za-z][%_A-Za-z0-9]*)|(\*\*|\+\-|[=+*/^(),{}\[\]-]))/y;
      const items = [];
      let pos = 0, space = false;
      while (pos < marked.length) {
        if (!marked.slice(pos).trim()) break;
        pattern.lastIndex = pos;
        const match = pattern.exec(marked);
        if (!match) return null;
        pos = pattern.lastIndex;
        if (match[2] !== undefined) { space = true; continue; }
        const value = match[3] ?? match[4] ?? match[5] ?? match[6];
        if (value === '+-' && !plusMinusMode) return null;
        items.push({k: match[3] !== undefined ? 'number' : match[4] !== undefined ? 'name' : match[6] !== undefined ? 'string' : 'op', v: value,
          pre: match[1], star: space ? 'space' : null, call: false});
        space = false;
      }
      items.forEach((item, i) => { item.call = item.k === 'name' && items[i + 1]?.v === '(' && items[i + 1].star !== 'space'; });
      // STACK's preparser trims the answer: the whitespace before the first item is no whitespace that a star has seen. (Not the whitespace that
      // follows the `=` of an equivalence line that starts with it: the answer was trimmed before that sign.)
      if (items.length && !keepLeading) items[0].pre = '';
      return items;
    }
    const part = (value, star) => ({k: /^[0-9]+$/.test(value) ? 'number' : 'name', v: value, pre: '', star, call: false});
    // STACK's filters that insert stars (stack/cas/parsingrules 402, 403, 406, 407, 410 and the lexer's own), in
    // its order. `bits` is the mode's bits.
    // STACK's parser calls an inserted star a fixed space when it has seen whitespace since its last reduction: the whitespace
    // before the operand that ends at items[index], or before the opening brackets and prefix operators that lead to it; a
    // closing bracket, an infix operator or an earlier star reduces first.
    function seenSpace(items, index) {
      const closing = [')', ']', '}'];
      // an opening bracket or a prefix operator: STACK's parser shifts it without reducing
      const leading = k => {
        const item = items[k];
        if (['(', '[', '{', 'not', 'nounnot'].includes(item.v)) return true;
        if (item.v !== '+' && item.v !== '-') return false;
        // The whitespace before the sign of an exponent (a^ -2b) and before a sign that follows `not` is not seen by the star: STACK's parser has reduced it.
        if (k > 0 && (items[k - 1].v === '^' || items[k - 1].v === '**' || items[k - 1].v === 'not' || items[k - 1].v === 'nounnot')) return false;
        return k === 0 || (items[k - 1].k === 'op' && !closing.includes(items[k - 1].v)) || (logic.has(items[k - 1].v) && items[k - 1].k !== 'number');
      };
      if (closing.includes(items[index].v) || items[index].star !== null) return false;
      for (let k = index; k >= 0; k--) {
        if (k < index && (!leading(k) || items[k].star !== null)) return false;
        if (items[k].pre !== '') return true;
      }
      return false;
    }
    // get_protected_identifiers('variable', units): the variables and constants of the security map, and the units of a units input.
    const protectedName = name => protectedVariables.has(name) || (unitsMode && unitCodes.has(name));
    // The filter 210_x_used_as_multiplication (stack/cas/parsingrules): a student who writes 523.2 x 10^2 m uses the letter x as a multiplication
    // sign. It looks at the parsed answer, where a product is nested on the right (a*b*c is a*(b*c), a/b*c is a/(b*c)): a product whose first
    // factor is the variable x and whose second is a power of 10 (x*10^2*m, x*10^2/s, x*10^2), and every variable x10 (the name that the
    // lexer makes of "x10"). It stops at the first one that it marks. The products it marks are invalid: the security check does not look inside them. The items that it marks carry
    // `x210` (and `x210id` for the name x10, which the filter 410 can still split into two names that are not marked: the error stays and the
    // answer is valid, as STACK has it, and its message goes with the valid answer: the result carries it as `notice`); an error is given once, with the first one.
    const OPEN = ['(', '[', '{'], CLOSE = [')', ']', '}'];
    function markUsedAsMultiplication(items) {
      const isTen = item => item !== undefined && item.k === 'number' && /^[0-9]+$/.test(item.v) && Number(item.v) === 10;
      const power = item => item !== undefined && (item.v === '^' || item.v === '**');
      items.forEach((item, i) => {
        // The filter stops at the first thing that it marks: whatever comes later is not looked at.
        if (items.xFound) return;
        // The name of a function is marked too, but its call is no product that the security check skips (it is a forbidden function).
        if (item.k === 'name' && item.v === 'x10') { if (!item.call) { item.x210 = true; item.x210id = true; } items.xFound = true; return; }
        if (!(item.k === 'name' && item.v === 'x' && !item.call)) return;
        // x is the first factor of a product only when it is not the exponent or the base of something, and the next factor is a power of ten.
        if (power(items[i - 1]) || power(items[i + 1]) || items[i + 1]?.v === '[' || items[i + 1]?.v === '!' || items[i + 1]?.v === '!!') return;
        const next = items[i + 1];
        let ten = -1;
        if (next && next.v === '*' && next.k === 'op' && next.star === null && isTen(items[i + 2]) && items[i + 2].star === null && power(items[i + 3])) ten = i + 2;
        else if (next && next.star !== null && isTen(next) && power(items[i + 2])) ten = i + 1;
        if (ten < 0) return;
        // What follows the power 10^k decides whether the product has the shape x*(10^k*?), x*(10^k/?) or x*10^k. A division chain is nested on
        // the left (a/b/c is (a/b)/c), a product on the right and a product that follows a divisor belongs to the divisor (a/b*c/d is a/(b*(c/d))),
        // so 10^k/m/s is no power of ten over something, while 10^k/m, 10^k*m/s and 10^k/m*s are.
        const skipGroup = j => {
          for (let depth = 0; j < items.length; j++) {
            if (OPEN.includes(items[j].v)) depth++;
            else if (CLOSE.includes(items[j].v) && --depth === 0) return j + 1;
          }
          return -1;
        };
        const skipTerm = j => {
          while (items[j] && items[j].k === 'op' && ['-', '+'].includes(items[j].v) && items[j].star === null) j++;
          const item = items[j];
          if (!item) return -1;
          if (item.k === 'number') j++;
          else if (item.k === 'name') j = item.call && items[j + 1]?.v === '(' ? skipGroup(j + 1) : j + 1;
          else if (OPEN.includes(item.v)) j = skipGroup(j);
          else return -1;
          while (j >= 0 && items[j] && items[j].star === null && ['!', '!!'].includes(items[j].v)) j++;
          if (j >= 0 && power(items[j]) && items[j].star === null) j = skipTerm(j + 1);
          return j;
        };
        const product = j => items[j] !== undefined && ((items[j].v === '*' && items[j].k === 'op' && items[j].star === null) || items[j].star !== null);
        const divide = j => items[j] !== undefined && items[j].v === '/' && items[j].k === 'op' && items[j].star === null;
        let after = skipTerm(ten + 2);
        if (after < 0) return;
        if (divide(after)) {
          const divisor = skipTerm(after + 1);
          if (divisor < 0 || (divide(divisor) && !product(divisor))) return;
        }
        // The product ends at the first sign, comma, bracket, equality or logic word that is not inside a bracket of its own.
        let end = items.length - 1;
        for (let j = ten + 1, depth = 0; j < items.length; j++) {
          const v = items[j].v, before = items[j - 1];
          if (OPEN.includes(v)) depth++;
          else if (CLOSE.includes(v)) { if (depth === 0) { end = j - 1; break; } depth--; }
          else if (depth === 0 && items[j].k === 'op' && ((['+', '-'].includes(v) && !power(before) && !['*', '/', '+', '-'].includes(before.v)) || [',', '=', '<', '>', '<=', '>=', '#'].includes(v))) { end = j - 1; break; }
          else if (depth === 0 && logic.has(v) && items[j].k === 'name') { end = j - 1; break; }
        }
        for (let j = i; j <= end; j++) items[j].x210 = true;
        items.xFound = true;
      });
    }
    // The filter 025_no_trig_power (stack/cas/parsingrules): the power of a trigonometric function written without brackets. It runs before the
    // filters that insert stars, on the tree of the lexer's and the parser's own stars, and refuses three shapes (the invalid node is skipped by
    // the security check). The first is a star that the lexer inserted before a bracket (sin^2(x), sin^-2(x), 2sin^2(x)) whose right operand is
    // that bracket alone (not (x)*y, (x)/y, (x)^2, (x)(y), (x)[1], (x)!, nor a logic word after it) and whose left operand is a power whose base is a
    // trigonometric function by itself (a^b^sin^2(x) has the base a; not sin^2(x), which is the power of a prefix operator). The second is a
    // power whose base is a trigonometric function and whose exponent is a call (sin^y(x), but not sin^y(x)^2). The third (a name of a
    // trigonometric function that has a superscript character) cannot occur: the characters are refused before.
    const TRIG_POWER = name => 'You cannot take a power of a trig function by writing ' + name + '^. The square of the value of \\(\\' + name
      + '(x)\\) is typed in as ' + name + '(x)^2.  The inverse of \\(\\' + name + '(x)\\) is written a' + name + '(x) and not \\(\\' + name + '^{-1}(x)\\) .';
    function trigPowers(items) {
      const isPower = item => item !== undefined && item.k === 'op' && (item.v === '^' || item.v === '**');
      const closer = open => {
        for (let j = open, depth = 0; j < items.length; j++) {
          if (OPEN.includes(items[j].v) && items[j].k === 'op') depth++;
          else if (CLOSE.includes(items[j].v) && items[j].k === 'op' && --depth === 0) return j;
        }
        return -1;
      };
      // The first item of the operand that ends at items[end] (a name, a number, a bracket with the name of its call or the operand it indexes,
      // and the factorials that follow), or -1.
      const operandStart = end => {
        let j = end;
        for (;;) {
          while (j >= 0 && items[j].k === 'op' && (items[j].v === '!' || items[j].v === '!!')) j--;
          if (j < 0) return -1;
          if (!(items[j].k === 'op' && CLOSE.includes(items[j].v))) return j;
          let open = j;
          for (let depth = 0; open >= 0; open--) {
            if (items[open].k === 'op' && CLOSE.includes(items[open].v)) depth++;
            else if (items[open].k === 'op' && OPEN.includes(items[open].v) && --depth === 0) break;
          }
          if (open < 0) return -1;
          const before = items[open - 1];
          if (open > 0 && items[open].v === '(' && before.k === 'name' && before.call) return open - 1;
          if (open > 0 && items[open].v === '[' && (before.k === 'name' || before.k === 'number' || (before.k === 'op' && CLOSE.includes(before.v)))) { j = open - 1; continue; }
          return open;
        }
      };
      const found = [];
      items.forEach((item, i) => {
        // 1. sin^2(x): the star that the lexer inserted between a number and a bracket.
        if (item.k === 'op' && item.v === '(' && item.star === 'insert' && i > 0 && items[i - 1].k === 'number') {
          const end = closer(i), next = items[end + 1];
          if (end < 0 || !(next === undefined || (next.k === 'op' && next.star === null && ['+', '-', '=', '<', '>', '<=', '>=', '#', ',', ')', ']', '}'].includes(next.v)))) return;
          // The left operand: a power chain (a^b^c^2 is a^(b^(c^2))) with the sign of an exponent (a^-b) on the way.
          let p = i - 1, powers = 0, base = null;
          for (;;) {
            while (p > 1 && items[p - 1].k === 'op' && (items[p - 1].v === '-' || items[p - 1].v === '+') && isPower(items[p - 2])) p--;
            if (p > 1 && isPower(items[p - 1])) {
              const start = operandStart(p - 2);
              if (start < 0) return;
              powers++; base = {start, end: p - 2, operator: items[p - 1].v}; p = start;
            } else break;
          }
          if (!powers || base.start !== base.end || base.operator !== '^') return;
          const name = items[base.start];
          if (name.k !== 'name' || name.call || !trigFunctions.has(name.v) || (base.start > 0 && ['not', 'nounnot'].includes(items[base.start - 1].v))) return;
          found.push({name: name.v, from: base.start, to: end});
        }
        // 2. sin^y(x): a power whose exponent is a call.
        if (item.k === 'op' && item.v === '^' && i > 0 && items[i - 1].k === 'name' && !items[i - 1].call && trigFunctions.has(items[i - 1].v)
          && items[i + 1]?.k === 'name' && items[i + 1].call && !(i > 1 && ['not', 'nounnot'].includes(items[i - 2].v))) {
          const end = closer(i + 2), next = items[end + 1];
          // What follows the call decides whether it is the whole exponent: a power, a factorial, an index or a second call (without a space) goes on with it, and so does a
          // logic word (STACK's tree nests the logic operators under the power).
          if (end < 0 || (next !== undefined && ((next.k === 'op' && ((next.v === '(' && next.star !== 'space') || (next.star === null && ['^', '**', '!', '!!', '['].includes(next.v)))) || (next.k === 'name' && logic.has(next.v))))) return;
          found.push({name: items[i - 1].v, from: i - 1, to: end});
        }
      });
      return found.sort((a, b) => a.from - b.from);
    }
    function fixItems(items, bits, noSplit = new Set()) {
      // The filters 402, 403 and 406 skip what a trigonometric function and a space have made invalid: the product
      // that starts with the function (sin x^2 is sin*(x^2): up to the end of the product).
      items.forEach((item, i) => {
        if (!(item.k === 'name' && !item.call && trigFunctions.has(item.v) && items[i + 1]?.trig)) return;
        for (let j = i, depth = 0; j < items.length; j++) {
          const v = items[j].v;
          if (j > i && depth === 0 && (['+', '-', '=', ',', ')', ']', '}'].includes(v) || logic.has(v))) break;
          if (['(', '[', '{'].includes(v)) depth++;
          else if ([')', ']', '}'].includes(v)) depth--;
          items[j].frozen = true;
        }
      });
      for (let i = 1; i < items.length; i++) {
        const a = items[i - 1], b = items[i];
        if (b.star === null && b.pre === '' && !logic.has(b.v) && (a.k === 'number' || [')', ']', '}'].includes(a.v) || (a.k === 'name' && !isWord(a.v) && b.v === '{'))
          && !([']', '}'].includes(a.v) && b.v === '(')
          && (b.k === 'name' || b.v === '(' || b.v === '{' || (a.k === 'number' && b.v === '[') || ([')', ']', '}'].includes(a.v) && b.k === 'number'))) {
          b.star = seenSpace(items, i - 1) ? 'space' : 'insert';
        }
        // A number, whitespace and a list: the whitespace is a fixed space (3 [1]), as it is before a name.
        if (b.star === null && b.pre !== '' && a.k === 'number' && b.v === '[') { b.star = 'space'; b.pre = ''; }
      }
      // 025: before the filters that split names; what it refuses is skipped by the security check and by the filters 402, 403 and 406.
      items.powers = trigPowers(items);
      for (const power of items.powers) for (let j = power.from; j <= power.to; j++) items[j].skip = items[j].frozen = true;
      if (xMode) markUsedAsMultiplication(items);
      // 402: a prefix before the name of a known function (xsin(x)).
      for (let i = 0; i < items.length; i++) {
        const item = items[i];
        // An input's allowed word is not split (402: is_allowed_to_call('s', name)); noSplit holds those that are.
        if (!(item.call && item.v.length > 1 && !protectedFunctions.has(item.v) && !noSplit.has(item.v)) || item.frozen || item.x210) continue;
        for (let n = item.v.length - 1; n > 0; n--) {
          const suffix = item.v.slice(-n);
          if (!protectedFunctions.has(suffix)) continue;
          const group = {};
          items.splice(i, 1, {...item, v: item.v.slice(0, item.v.length - n), call: false, group},
            {k: 'name', v: suffix, pre: '', star: 'insert', call: true, group, made: true, x210: item.x210, skip: item.skip});
          for (let j = i + 2, depth = 0; j < items.length; j++) {
            items[j].group = items[j].group ?? group;
            depth += items[j].v === '(' ? 1 : items[j].v === ')' ? -1 : 0;
            if (depth === 0) break;
          }
          i++;
          break;
        }
      }
      // 403: letters after digits (a2b3 is a2*b3).
      for (let i = 0; i < items.length; i++) {
        const item = items[i];
        if (item.k !== 'name' || item.call || isWord(item.v) || item.frozen || item.x210) continue;
        const splits = [];
        let alpha = true, last = 0;
        for (let j = 1; j < item.v.length; j++) {
          const c = item.v[j];
          if (alpha && /[0-9]/.test(c)) alpha = false;
          else if (!alpha && /[A-Za-z]/.test(c)) { alpha = false; splits.push(item.v.slice(last, j)); last = j; }
        }
        splits.push(item.v.slice(last));
        if (splits.length > 1) {
          const group = item.group ?? {};
          items.splice(i, 1, ...splits.map((value, n) => n ? {...part(value, 'insert'), group, made: true, x210: item.x210, skip: item.skip} : {...item, v: value, group}));
          i += splits.length - 1;
        }
      }
      // 406: a name that the answer also uses as a variable is not a function (x(x+1)).
      const used = new Set(items.filter(item => item.k === 'name' && !item.call && !isWord(item.v)).map(item => item.v));
      items.forEach((item, i) => {
        if (item.call && !item.frozen && used.has(item.v)) {
          item.call = false; items[i + 1].star = 'insert'; items[i + 1].made = true;
          const group = item.group ?? {};
          item.group = group;
          for (let j = i + 1, depth = 0; j < items.length; j++) {
            items[j].group = items[j].group ?? group;
            depth += items[j].v === '(' ? 1 : items[j].v === ')' ? -1 : 0;
            if (depth === 0) break;
          }
        }
      });
      // 407: any other function is a product (f(x) is f*(x)).
      if (bits & 16) items.forEach((item, i) => {
        if (item.call && !protectedFunctions.has(item.v)) { item.call = false; items[i + 1].star = 'func'; }
      });
      // 410: names of several letters are products of single letters and known names.
      if (bits & 4) for (let i = 0; i < items.length; i++) {
        const item = items[i];
        if (item.k !== 'name' || item.call || isWord(item.v) || item.v.length < 2 || protectedName(item.v)) continue;
        let split = null;
        for (let l = item.v.length - 1; l > 0; l--) {
          if (!protectedName(item.v.slice(0, l))) continue;
          const rest = item.v.slice(l);
          split = rest[0] === '_' ? false : [item.v.slice(0, l), rest];
          break;
        }
        if (split === null) split = item.v[0] === '_' || item.v[1] === '_' ? false : [item.v[0], item.v.slice(1)];
        if (split) {
          const group = item.group ?? {};
          // The node that the filter 410 makes of the name x10 is a new one: the mark of the filter 210 was on the name.
          const kept = item.x210id ? undefined : item.x210;
          items.splice(i, 1, {...item, v: split[0], group, x210: kept, x210id: false}, {...part(split[1], 'insert'), group, made: true, x210: kept, skip: item.skip});
        }
      }
      return items;
    }
    const written = (items, spaceMark, offsets = null) => {
      let text = '';
      items.forEach((item, i) => {
        if (i) text += item.pre;
        if (item.star) { if (offsets && (item.star === 'space' ? (!offsets.spaces || item.trig) : item.star === 'insert' && !offsets.stars && !item.made)) offsets.set.add(text.length); text += item.star === 'space' ? spaceMark : '*'; }
        text += item.v;
      });
      return text;
    };
    const formOf = text => text.replace(/[ \t\n\r\f\v]*([-+*/^=,()\[\]{}<>])[ \t\n\r\f\v]*/g, '$1');
    // STACK's errors for the stars and spaces that its filters insert, with the starred text. Null when the text
    // is outside the grammar's lexer.
    function fixStars(text, insertstars, noSplit = new Set()) {
      const bits = MODE_BITS[insertstars];
      const items = starItems(markSpaces(text) ?? text);
      if (items === null) return null;
      // A name that ends in digits and is followed by a number that starts with the decimal point (ms0.5, x2.5) is no decimal number: STACK reads the name and
      // the number .5 (x2*.5). The modes that do not insert stars refuse it with the message of the missing star, as STACK does; the modes that insert them
      // would have to read x2*.5, which the grammar has no number for, and the answer is refused with the grammar's trailing text (STACK accepts it there: a
      // verdict difference for every input; the filters that split a name would otherwise have made a number of the last digit and the point, ms0.5 is m*s*0.5).
      for (let i = 1; i < items.length; i++) {
        const item = items[i];
        if (!(item.k === 'number' && item.v[0] === '.' && item.star === null && item.pre === '' && items[i - 1].k === 'name' && !items[i - 1].call && /[0-9]$/.test(items[i - 1].v))) continue;
        if (bits & 1) return null;
        item.star = 'insert';
      }
      // The limits are those of the answer as written; the starred text has up to twice the tokens.
      if (!text.trim() || text.length > limits.MAX_CHARS) invalid('Empty or oversized expression');
      if (items.length > limits.MAX_TOKENS) invalid('Too many tokens');
      // 030: a trigonometric function before a space (not the power of the next operand).
      const trigItems = items.filter((item, i) => item.k === 'name' && !item.call && trigFunctions.has(item.v)
        && items[i + 1]?.star === 'space' && !['^', '**'].includes(items[i - 1]?.v));
      const trig = trigItems.map(item => item.v);
      for (const item of trigItems) items[items.indexOf(item) + 1].trig = true;
      fixItems(items, bits, noSplit);
      const errors = [];
      if (!(bits & 1) && items.some(item => item.star === 'insert')) errors.push(MISSING_STARS(formOf(written(items, '*'))));
      if (!(bits & 2) && items.some(item => item.star === 'space')) errors.push('Illegal spaces found in expression ' + formOf(written(items, '_')) + '.');
      // The products that STACK tags invalid (the filters that insert or fix too much for the mode, and a trigonometric
      // function and a space); its security check does not look inside them.
      const flags = {spaces: insertstars === 0 || (bits & 2) !== 0, stars: insertstars === 0 || (bits & 1) !== 0, set: new Set()};
      const starred = written(items, '*', flags);
      // Mode 3 does not allow the stars of the filters either; STACK's security check does not look inside their products.
      const groups = new Map(), xRanges = [], powerRanges = [];
      let token = -1;
      items.forEach((item, at) => {
        token += item.star ? 2 : 1;
        // The tokens of the products that the filter 025 refused.
        if (item.skip) powerRanges.push([token, token + 1]);
        // The tokens of the products that the filter 210 marked (the tokens of the star before the first item of a run belong to it).
        if (item.x210) {
          if (at > 0 && items[at - 1].x210) xRanges[xRanges.length - 1][1] = token + 1;
          else xRanges.push([token - (item.star ? 1 : 0), token + 1]);
        }
        if (item.group) {
          const range = groups.get(item.group) ?? [token - (item.star ? 1 : 0), token];
          range[1] = token;
          groups.set(item.group, range);
        }
      });
      // The error of the filter 210 follows the errors of the stars and the spaces (the parser's own); it is no reason for an invalid answer when the
      // filter 410 has split the name that it marked and nothing else is wrong.
      // One message for each name; the filter 025 comes before the filter 030 (a trigonometric function and a space).
      const powers = [...new Set(items.powers.map(power => power.name))].map(TRIG_POWER);
      const own = [...errors, ...powers, ...trig.map(TRIG_SPACE)];
      return {errors: [...own, ...(items.xFound ? [X_MULTIPLICATION] : [])], onlyX: items.xFound === true && !own.length && !xRanges.length,
        trig, text: starred, invalid: flags.set,
        ranges: [...(insertstars === 3 ? [...groups.values()].map(([from, to]) => [from, to + 1]) : []), ...xRanges, ...powerRanges]};
    }
    // Same lexical order and ASCII rules as the existing bounded Python grammar.
    const lex = () => extendedMode
      ? /[ \t\n\r\f\v]*(?:((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([%_A-Za-z][%_A-Za-z0-9]*)|(\*\*|\+\-|<=|>=|!!|[=+*/^(),{}\[\]<>#!-])|("(?:[^"\\]|\\.)*"))/g
      : /[ \t\n\r\f\v]*(?:((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([%_A-Za-z][%_A-Za-z0-9]*)|(\*\*|\+\-|[=+*/^(),{}\[\]-]))/g;
    const tokenKind = m => m[1] !== undefined ? 'number' : m[2] !== undefined ? 'name' : m[4] !== undefined ? 'string' : 'op';
    function caseMessage(name, variants, kind, allowedWords = noWords) {
      // get_case_variants: the spellings of the security map, then the input's allowed words of the same letters; sorted, not unique.
      const spellings = [...(variants.get(name.toLowerCase()) || []), ...[...allowedWords].sort().filter(word => word.toLowerCase() === name.toLowerCase())].sort();
      return spellings.length && !spellings.includes(name)
        ? 'Input is case sensitive: ' + name + ' is an unknown ' + kind + '. Did you mean ' + spellings.join(', ') + '?' : null;
    }
    // cassecurity::is_allowed_to_read, with the input's allowed words.
    function isReadable(name, keys, forbiddenWords = noWords, allowedWords = noWords) {
      if (unreadable.has(name)) return false;
      if (allowedWords.has(name)) return true;
      if (forbiddenWords.has(name)) return false;
      if (unitsMode && unitCodes.has(name)) return true;
      if (readable.has(name)) return true;
      if (keys.has(name)) return false;
      return (name.length <= 2 && !functions.has(name)) || /[0-9]$/.test(name);
    }
    // cassecurity::is_allowed_to_call, with the input's allowed words. A function of the security map that is forbidden is refused first.
    function isCallable(name, keys, forbiddenWords = noWords, allowedWords = noWords) {
      if (forbiddenFunctions.has(name) || forbiddenWords.has(name)) return false;
      if (callable.has(name)) return true;
      if (keys.has(name)) return false;
      if (allowedWords.has(name)) return true;
      return name !== 'In' && name.length <= 2;
    }
    const noWords = new Set();
    // cassecurity::is_allowed_as_operator, as 998_security.filter.php calls it: the operators of the answer
    // that the input forbids, each once. STACK lists first the structural ones that the answer contains
    // (`,` when a call, list or set has more than one item; `(` and `)` for a call or a bracketed group;
    // `[` `]` for a list or an index; `{` `}` for a set), then the operators in the order of the answer.
    function operatorMessages(tree, text, forbiddenWords) {
      if (!forbiddenWords.size) return [];
      // Every parenthesis of a valid answer opens a call or a bracketed group, which STACK counts alike.
      let commas = false, parentheses = text.includes('('), brackets = false, braces = false;
      const found = [];
      (function visit(n) {
        let operator = null;
        if (['binary', 'unary', 'logical'].includes(n.kind)) operator = n.value === '**' ? '^' : n.value;
        else if (n.kind === 'equation') operator = '=';
        else if (n.kind === 'compare' || n.kind === 'postfix') operator = n.value;
        if (operator !== null && !found.includes(operator)) found.push(operator);
        if (n.kind === 'list' || n.kind === 'index') brackets = true;
        if (n.kind === 'set') braces = true;
        if (['call', 'list', 'set'].includes(n.kind) && n.children.length > 1) commas = true;
        n.children.forEach(visit);
      })(tree);
      const structural = [];
      if (commas) structural.push(',');
      if (parentheses) structural.push('(', ')');
      if (brackets) structural.push('[', ']');
      if (braces) structural.push('{', '}');
      return [...structural, ...found].filter(operator => forbiddenWords.has(operator))
        .map(operator => 'Forbidden operator: ' + operator + '.');
    }
    function identifierMessages(text, keys, authorNames, forbiddenWords = noWords, skip = noWords, skipTokens = noWords, allowedWords = noWords) {
      // finditer intentionally continues past gaps, as the Python reference
      // does when constructing diagnostics for a rejected expression.
      const tokens = [...text.matchAll(lex())].map(m => [tokenKind(m), m[1] ?? m[2] ?? m[3] ?? m[4]]);
      const calls = [], variables = [];
      tokens.forEach(([kind, name], index) => {
        if (kind !== 'name' || logic.has(name) || name === 'true' || name === 'false' || skipTokens.has(index)) return;
        const target = tokens[index + 1]?.[1] === '(' ? calls : variables;
        if (!target.includes(name)) target.push(name);
      });
      const messages = [];
      for (const name of calls) {
        if (name === 'In' && !allowedWords.has(name)) messages.push('You have typed in the expression In.  The natural logarithm is entered as ln in lower case.  ("Lima November" not "India November")');
        else {
          const message = caseMessage(name, functionCases, 'function', allowedWords);
          if (message) messages.push(message);
          else if (forbiddenWords.has(name) || (!allowedFunctions.has(name.toLowerCase()) && !isCallable(name, keys, forbiddenWords, allowedWords))) messages.push('Forbidden function: ' + name + '.');
        }
      }
      for (const name of variables) {
        const before = messages.length;
        if (skip.has(name)) continue;
        if (unitsMode && !allowedWords.has(name)) {
          // 998_security: the words that students use for a unit (find_units_synonyms), then the units in the wrong case (check_units_case).
          const unit = unitSynonyms.get(name.toLowerCase());
          if (unit !== undefined && unit !== name) { messages.push('You appear to have units ' + name + '.  Did you mean ' + unit + '?'); continue; }
          if (!unitCodes.has(name) && unitCases.has(name.toLowerCase()))
            { messages.push('Input of units is case sensitive:  ' + name + ' is an unknown unit. Did you mean one from the following list [' + unitCases.get(name.toLowerCase()).join(', ') + ']?'); continue; }
        }
        if (forbidden.has(name)) { messages.push('The expression ' + name + ' is forbidden.'); continue; }
        const parts = isReadable(name, keys, forbiddenWords, allowedWords) ? [name] : [...new Set(name.split('_'))];
        for (const part of parts) {
          if (!(isReadable(part, keys, forbiddenWords, allowedWords) || (part !== name && isCallable(part, keys, forbiddenWords, allowedWords)))) {
            messages.push(caseMessage(part, variableCases, 'variable', allowedWords) || 'Forbidden variable or constant: ' + part + '.');
          } else if (part.length > 1) {
            const message = caseMessage(part, variableCases, 'variable', allowedWords);
            if (message) messages.push(message);
          }
        }
        if (authorNames.has(name) && !allowedWords.has(name) && !(unitsMode && unitCodes.has(name)) && messages.length === before) messages.push('Forbidden variable or constant: ' + name + '.');
      }
      return messages;
    }
    function quoted(character) {
      if (character === "'") return '"\'"';
      return "'" + (character === '\\' ? '\\\\' : character) + "'";
    }
    function tokenize(source, factor = 1) {
      if (!source.trim() || source.length > limits.MAX_CHARS * factor) invalid('Empty or oversized expression');
      const out = [], pattern = lex();
      let pos = 0;
      while (pos < source.length) {
        if (!source.slice(pos).trim()) break;
        pattern.lastIndex = pos;
        const match = pattern.exec(source);
        if (!match || match.index !== pos) {
          const position = pos + /^[ \t\n\r\f\v]*/.exec(source.slice(pos))[0].length;
          const character = source[position];
          invalid('Unexpected character ' + quoted(character) + ' (U+' + character.codePointAt(0).toString(16).toUpperCase().padStart(4, '0') + ') at position ' + position);
        }
        const kind = tokenKind(match), value = match[1] ?? match[2] ?? match[3] ?? match[4];
        if (value === '+-' && !plusMinusMode) unsupported('Plus/minus input requires explicit alternatives');
        if (kind === 'number' && value.length > limits.MAX_DIGITS) invalid('Number too long');
        out.push([kind, value, pattern.lastIndex - value.length, pattern.lastIndex]);
        pos = pattern.lastIndex;
        if (out.length > limits.MAX_TOKENS * factor) invalid('Too many tokens');
      }
      out.push(['end', '', source.length, source.length]);
      return out;
    }
    const node = (kind, value = '', children = []) => ({kind, value, children});
    const binding = new Map(Object.entries({xor: 0, xnor: 0, implies: 1, or: 2, nounor: 2, and: 4, nounand: 4,
      '=': 6, '+': 10, '-': 10, '+-': 10, '*': 20, '/': 20, '^': 30, '**': 30}));
    // `factor`: the starred text of an answer that was within the limits has up to twice the tokens.
    function parse(text, insertstars, report = null, factor = 1) {
      const tokens = tokenize(text, factor);
      let pos = 0;
      // The nodes that a bracket closed: (a<b)<c is not a chain.
      const grouped = new Set();
      const current = () => tokens[pos][1];
      function take(value) { if (current() !== value) invalid('Expected ' + quoted(value)); pos++; }
      function expression(minimum = 0, depth = 0) {
        if (depth > limits.MAX_DEPTH) invalid('Expression nested too deeply');
        const begin = pos;
        const [kind, value] = tokens[pos++];
        let lhs;
        if (value === 'not' || value === 'nounnot') lhs = node('logical', 'not', [expression(5, depth + 1)]);
        else if (value === 'true' || value === 'false') lhs = node('boolean', value);
        else if (kind === 'number') lhs = node('number', value);
        else if (kind === 'string') lhs = node('string', unmaskText(value));
        else if (kind === 'name') {
          if (current() === '(') {
            // The extended grammar calls what STACK lets a student call, under the name as typed; the bounded one only its list, in lower case.
            const listed = allowedFunctions.has(value.toLowerCase()), approved = !!(callPolicy && callPolicy(value));
            if (!listed && !approved) invalid('Function ' + value + ' is not allowed; use ' + value + '*(...) for multiplication');
            take('(');
            const args = [];
            if (current() !== ')') do { args.push(expression(0, depth + 1)); if (current() !== ',') break; take(','); } while (true);
            take(')'); lhs = node('call', listed ? value.toLowerCase() : value, args);
            // (the extended grammar marks a call that STACK lets a student make and that the native engine does not refuse)
            if (approved) lhs.policy = true;
          } else lhs = node('name', value);
        } else if (value === '+' || value === '-' || (plusMinusMode && value === '+-')) lhs = node('unary', value, [expression(25, depth + 1)]);
        else if (value === '(') { lhs = expression(0, depth + 1); take(')'); if (extendedMode) grouped.add(lhs); }
        else if (value === '[' || value === '{') {
          const closing = value === '[' ? ']' : '}', items = [];
          if (current() !== closing) do { items.push(expression(0, depth + 1)); if (current() !== ',') break; take(','); } while (true);
          take(closing); lhs = node(value === '[' ? 'list' : 'set', '', items);
        } else invalid('Expected an expression');
        while (true) {
          const op = current();
          if (op === '[' && 40 >= minimum) { take('['); const idx = expression(0, depth + 1); take(']'); lhs = node('index', '', [lhs, idx]); continue; }
          if (extendedMode && (op === '!' || op === '!!') && 40 >= minimum) { pos++; lhs = node('postfix', op, [lhs]); continue; }
          const previous = tokens[pos - 1], following = tokens[pos];
          const implied = !logic.has(following[1]) && previous[3] === following[2]
            && (previous[0] === 'number' || previous[1] === ')')
            && (following[0] === 'name' || following[1] === '(' || (previous[1] === ')' && following[0] === 'number'));
          const bp = implied ? 20 : extendedMode && RELATIONS.has(op) ? 6 : (binding.get(op) ?? -1);
          if (bp < minimum) break;
          if (implied && !insertstars) invalid('Missing * for multiplication (this input requires an explicit *)');
          if (!implied) pos++;
          const operator = pos - 1;
          // STACK's parser nests a product on the right (a*b*c is a*(b*c)); the report needs its shape.
          const rhs = expression(op === '^' || op === '**' || (report && bp === 20) ? bp : bp + 1, depth + 1);
          if (report && !implied && report.invalid.has(tokens[operator][2])) report.ranges.push([begin, pos]);
          if (!implied && logic.has(op)) lhs = node('logical', logic.get(op), [lhs, rhs]);
          else if (!implied && extendedMode && (op === '=' || RELATIONS.has(op))) {
            // STACK's filter 050: a relation with a relation as an operand (not one that a bracket closed) is a chain.
            const relation = n => (n.kind === 'equation' || n.kind === 'compare') && !grouped.has(n);
            if (relation(lhs) || relation(rhs)) invalid(CHAINED(RELATION_TEX[op]));
            lhs = op === '=' ? node('equation', '=', [lhs, rhs]) : node('compare', op, [lhs, rhs]);
          } else if (!implied && op === '=') {
            if (lhs.kind === 'equation' || rhs.kind === 'equation') unsupported('Chained equations are unsupported');
            lhs = node('equation', '=', [lhs, rhs]);
          } else lhs = node('binary', implied ? '*' : op, [lhs, rhs]);
        }
        return lhs;
      }
      const tree = expression();
      if (tokens[pos][0] !== 'end') invalid(current() === ',' ? comma : 'Unexpected trailing text');
      return tree;
    }
    function precedence(n) {
      if (n.kind === 'logical') return logicPrecedence.get(n.value);
      if (n.kind === 'equation' || n.kind === 'compare') return 6;
      if (n.kind === 'unary') return 25;
      return n.kind === 'binary' ? binding.get(n.value) : 40;
    }
    function writtenText(n) {
      function child(item, parent, equal = false) {
        const text = writtenText(item), bp = precedence(item);
        return bp < parent || (equal && bp === parent) ? '(' + text + ')' : text;
      }
      if (['number', 'name', 'boolean'].includes(n.kind)) return n.value;
      if (n.kind === 'list' || n.kind === 'set') return (n.kind === 'list' ? '[' : '{') + n.children.map(writtenText).join(',') + (n.kind === 'list' ? ']' : '}');
      if (n.kind === 'call') return n.value + '(' + n.children.map(writtenText).join(',') + ')';
      if (n.kind === 'index') return child(n.children[0], 40) + '[' + writtenText(n.children[1]) + ']';
      if (n.kind === 'postfix') return child(n.children[0], 40) + n.value;
      if (n.kind === 'string') return n.value;
      if (n.kind === 'unary') return n.value + child(n.children[0], 25);
      if (n.kind === 'logical' && n.value === 'not') return 'not ' + child(n.children[0], 5);
      const power = n.kind === 'binary' && ['^', '**'].includes(n.value);
      let op = n.value === '**' ? '^' : n.value;
      if (n.kind === 'logical') op = ' ' + op + ' ';
      // A relation with a relation as an operand is only read when a bracket closed the operand (a chain is refused), so the brackets are written on both sides.
      const relation = n.kind === 'equation' || n.kind === 'compare';
      return child(n.children[0], precedence(n), power || relation) + op
        + child(n.children[1], power && n.children[1].kind === 'unary' ? 25 : precedence(n), !power);
    }
    function admitExpression(raw, options = {}) {
      if (typeof raw !== 'string' || !options || typeof options !== 'object' || Array.isArray(options)) throw new TypeError('Expected expression text and admission options');
      const {insertstars = 0, questionVariables = [], authorNames = [], forbiddenWords = [], allowedWords: allowedInput = [], extended = false, units = false, xMultiplication = false, plusMinus = false, afterEquals = false} = options;
      for (const names of [questionVariables, authorNames, forbiddenWords, allowedInput]) if (!Array.isArray(names) || names.some(n => typeof n !== 'string')) throw new TypeError('Expected arrays of author variable names');
      if (!Number.isInteger(insertstars) || insertstars < 0 || insertstars > 7) throw new TypeError('Expected insertstars 0 to 7');
      // A word that unlocks a name the engine never runs is ignored, whatever an author allows.
      const allowedWords = allowedInput.filter(word => !isUnsafeWord(word));
      const keys = new Set(questionVariables), names = new Set(authorNames), forbiddenSet = new Set(forbiddenWords), allowedSet = new Set(allowedWords);
      // The filter that splits a prefix from a function's name leaves an allowed word whole (402).
      const noSplit = new Set(allowedWords.filter(word => !forbiddenSet.has(word) && !keys.has(word)));
      let normalized = null;
      extendedMode = extended === true; literals = []; unitsMode = units === true; xMode = xMultiplication === true; plusMinusMode = plusMinus === true; keepLeading = afterEquals === true;
      callPolicy = extendedMode ? name => !isUnsafeWord(name) && isCallable(name, keys, forbiddenSet, allowedSet) : null;
      try {
        normalized = studentText(raw);
        // The string literals are set aside as "s0", "s1", ... while the stars and spaces are read (a space in a string is no product).
        let masked = normalized;
        if (extendedMode) {
          masked = normalized.replace(/"(?:[^"\\]|\\.)*"/g, found => { literals.push(found); return '"s' + (literals.length - 1) + '"'; });
          // STACK's security check refuses the apostrophe (it quotes a name or a call) before anything is evaluated.
          if (masked.includes("'")) invalid('Apostrophes are not permitted in responses.');
        }
        // STACK's filters insert the missing stars and the fixed spaces, then the mode decides whether they are errors.
        const fixed = fixStars(masked, insertstars, noSplit);
        let text = masked, factor = 1;
        // The error of the filter 210 comes first among those of the security check (the name that it marked was split and the answer is
        // valid unless something else is wrong).
        const leading = fixed && fixed.onlyX ? [X_MULTIPLICATION] : [];
        if (fixed) {
          text = fixed.text; factor = 2;
          if (fixed.errors.length && !fixed.onlyX) {
            // STACK's security check does not look inside the products that it has marked invalid.
            const report = {invalid: fixed.invalid, ranges: []};
            try { parse(text, 1, report, 2); } catch (error) { if (!(error instanceof AdmissionError)) throw error; report.ranges = []; }
            const skipped = new Set();
            for (const [from, to] of [...report.ranges, ...fixed.ranges]) for (let index = from; index < to; index++) skipped.add(index);
            invalid(unmaskText([...fixed.errors, ...identifierMessages(text, keys, names, forbiddenSet, new Set(fixed.trig), skipped, allowedSet)].join(' ')));
          }
        } else {
          const [spaces, trig] = spaceMessages(masked);
          if (spaces.length) invalid(unmaskText([...spaces, ...(trig.size ? [] : identifierMessages(masked, keys, names, forbiddenSet, noWords, noWords, allowedSet))].join(' ')));
        }
        let tree;
        try { tree = parse(text, 1, null, factor); }
        catch (error) {
          if (!(error instanceof AdmissionError)) throw error;
          if (error.status === 'invalid' && error.message.startsWith('Function ')) {
            const messages = identifierMessages(text, keys, names, forbiddenSet, noWords, noWords, allowedSet);
            if (messages.length) invalid([...leading, ...messages].join(' '));
          }
          throw error;
        }
        const messages = [...operatorMessages(tree, text, forbiddenSet), ...identifierMessages(text, keys, names, forbiddenSet, noWords, noWords, allowedSet)];
        if (messages.length) invalid([...leading, ...messages].join(' '));
        // The message of the filter 210 is a message of a valid answer when the filter 410 has split the name x10 and nothing else is wrong: it is carried
        // as `notice` (the feedback of an admitted answer stays empty) and shown with the answer, which stays valid.
        return {schema: 1, stackCommit: data.stackCommit, status: 'admitted', normalized, canonical: writtenText(tree), tree, feedback: '', ...(leading.length ? {notice: leading.join(' ')} : {})};
      } catch (error) {
        if (!(error instanceof AdmissionError)) throw error;
        return {schema: 1, stackCommit: data.stackCommit, status: error.status, normalized, canonical: null, tree: null, feedback: error.message};
      } finally {
        extendedMode = false; callPolicy = null; literals = []; unitsMode = false; xMode = false; plusMinusMode = false; keepLeading = false;
      }
    }
    // ---- The lines of an equivalence reasoning input (stack_equiv_input).
    // The response is cut into lines at the line feed (response_to_contents), every line is trimmed of PHP's white space, and a line with nothing
    // in it is no line. Each line is read as an algebraic answer of the input, with the settings of the input's own reading
    // (caslines_to_answer: `+-` is the operator #pm#, no semicolon, no keys), and the grammar of a line (the parser rule Equivline) adds three
    // things: `= expression` (the unary equals, stackeq), `let v = value` (stacklet) and, with the option `comments`, a text in double quotes.
    const EQUIV_MAX_LINES = 200, EQUIV_MAX_CHARS = 32768, EQUIV_COMMENT_MAX = 200;
    const EQUIV_TRIM = /^[ \t\n\r\0\x0B]+|[ \t\n\r\0\x0B]+$/g;
    // stack_string('equivnocomments'), stack_string('studentinputtoolong').
    const EQUIV_NO_COMMENTS = 'You are not permitted to use comments in this input type.  Please just work line by line.';
    const EQUIV_TOO_LONG = 'Your input is longer than permitted by STACK.';
    // What a comment may hold: its text is typeset inside a TeX text box by the host, where a backslash, a brace, a dollar sign, a percent sign and the like
    // are TeX; a comment therefore holds letters, digits, spaces and the punctuation of ordinary prose only (a difference from STACK, which sets it in the
    // box as the learner typed it).
    const EQUIV_COMMENT_CHARS = /^[\p{L}\p{N} .,;:!?'()\[\]+\-=*\/@]*$/u;
    const EQUIV_COMMENT_MESSAGE = 'A comment may hold letters, digits, spaces and the characters . , ; : ! ? \' ( ) [ ] + - = * / @ only.';
    // A text in quotes is a comment on a line of its own and nothing else: inside an expression it is no mathematics and the CAS cannot grade it.
    // STACK writes a number in scientific notation (1e10) as the call displaysci and forbids that call in this input.
    const EQUIV_STRING_MESSAGE = 'A text in quotes is a comment, and a comment is a line of its own: it cannot be part of an expression.';
    const EQUIV_STRING_CALL_MESSAGE = 'The function %s makes a text, and a text is a comment: it cannot be part of an expression.';
    const EQUIV_SCI_MESSAGE = 'Forbidden function: displaysci. (A number in scientific notation, such as 1e10, is not accepted here: write the number out.)';
    // The functions of Maxima's string library that give a text (or a list of texts) back, and that STACK's security map lets a student call or that a
    // map of another version might: `ascii(65)` is "A", and a text inside an expression is no mathematics (the CAS cannot grade it, and it would
    // reach the typesetter as the characters of the text: `ascii(92)` is a backslash). The security map names no return types, so the list is of the
    // functions of the library; the engine checks every evaluated line for a text as well (equiv-engine.js), so that a function that this list lacks
    // is still refused before it is graded.
    const EQUIV_STRING_FUNCTIONS = new Set(['ascii', 'charat', 'charlist', 'concat', 'printf', 'scopy', 'sconcat', 'sdowncase', 'sexplode', 'simplode', 'sinsert',
      'sinvertcase', 'smake', 'split', 'sremove', 'sremovefirst', 'sreverse', 'ssort', 'ssubst', 'ssubstfirst', 'string', 'strim', 'striml', 'strimr',
      'substring', 'supcase', 'tex', 'tex1', 'tokens']);
    const EQUIV_LET_AFTER_EQUALS = 'A line that starts with = continues the line before it; a "let" line stands on its own, as in let x=2.';
    const equivMessage = message => ({status: 'invalid', canonical: null, tree: null, feedback: message});
    // The faults that a tree of an expression line can hold whatever the input's other settings: a quoted text, a number in scientific notation.
    function equivTreeFault(tree) {
      const stack = [tree];
      while (stack.length) {
        const node = stack.pop();
        if (!node || typeof node !== 'object') continue;
        if (node.kind === 'string') return EQUIV_STRING_MESSAGE;
        if (node.kind === 'call' && EQUIV_STRING_FUNCTIONS.has(String(node.value).toLowerCase())) return EQUIV_STRING_CALL_MESSAGE.replace('%s', String(node.value));
        if (node.kind === 'number' && /[eE]/.test(String(node.value))) return EQUIV_SCI_MESSAGE;
        if (Array.isArray(node.children)) for (const child of node.children) stack.push(child);
      }
      return null;
    }
    function equivLine(line, options) {
      const base = {insertstars: options.insertstars, questionVariables: options.questionVariables, authorNames: options.authorNames,
        forbiddenWords: options.forbiddenWords, allowedWords: options.allowedWords, extended: true, plusMinus: true};
      const one = text => admitExpression(text, base);
      const refused = result => ({status: result.status, canonical: null, tree: null, feedback: result.feedback});
      // A comment: the whole line is one string, read here without the expression parser (the text is never an expression).
      if (line[0] === '"') {
        if (!/^"[^"]*"$/.test(line) || line.length < 2) {
          const result = one(line);
          if (result.status !== 'admitted') return {kind: 'expression', ...refused(result)};
          if (result.tree.kind === 'string') return {kind: 'comment', ...equivMessage(EQUIV_COMMENT_MESSAGE)};
          const fault = equivTreeFault(result.tree);
          return {kind: 'expression', ...(fault ? equivMessage(fault) : result)};
        }
        if (!options.comments) return {kind: 'comment', ...equivMessage(EQUIV_NO_COMMENTS)};
        const text = line.slice(1, -1);
        if (text.length > EQUIV_COMMENT_MAX || !EQUIV_COMMENT_CHARS.test(text)) return {kind: 'comment', ...equivMessage(EQUIV_COMMENT_MESSAGE)};
        return {kind: 'comment', status: 'admitted', canonical: line, tree: {kind: 'string', value: line, children: []}, feedback: ''};
      }
      // `let v = value`: the word, then white space (the preparser protects `let ` from the insertion of stars).
      const let_ = /^let[ \t]+(.*)$/s.exec(line);
      if (let_) {
        const result = one(let_[1]);
        if (result.status !== 'admitted') return {kind: 'let', ...refused(result)};
        const tree = result.tree;
        if (tree.kind !== 'equation' || tree.children[0].kind !== 'name') return {kind: 'let', ...equivMessage('A "let" line gives a value to a variable, as in let x=2.')};
        const fault = equivTreeFault(tree);
        if (fault) return {kind: 'let', ...equivMessage(fault)};
        return {kind: 'let', status: 'admitted', canonical: result.canonical, tree, feedback: '', ...(result.notice ? {notice: result.notice} : {})};
      }
      // `= expression`: the unary equals of a line that continues the line before it.
      if (line[0] === '=') {
        if (/^[ \t]*let(?![A-Za-z0-9_])/i.test(line.slice(1))) return {kind: 'prefixEquals', ...equivMessage(EQUIV_LET_AFTER_EQUALS)};
        const result = admitExpression(line.slice(1), {...base, afterEquals: true});
        if (result.status !== 'admitted') return {kind: 'prefixEquals', ...refused(result)};
        const fault = equivTreeFault(result.tree);
        if (fault) return {kind: 'prefixEquals', ...equivMessage(fault)};
        return {kind: 'prefixEquals', status: 'admitted', canonical: result.canonical, tree: result.tree, feedback: '', ...(result.notice ? {notice: result.notice} : {})};
      }
      const result = one(line);
      const fault = result.status === 'admitted' ? equivTreeFault(result.tree) : null;
      if (fault) return {kind: 'expression', ...equivMessage(fault)};
      return {kind: 'expression', ...(result.status === 'admitted' ? {status: 'admitted', canonical: result.canonical, tree: result.tree, feedback: '', ...(result.notice ? {notice: result.notice} : {})} : refused(result))};
    }
    function admitEquiv(raw, options = {}) {
      if (typeof raw !== 'string' || !options || typeof options !== 'object' || Array.isArray(options)) throw new TypeError('Expected the text of an equivalence reasoning answer and admission options');
      const {insertstars = 0, questionVariables = [], authorNames = [], forbiddenWords = [], allowedWords = [], comments = false} = options;
      for (const names of [questionVariables, authorNames, forbiddenWords, allowedWords]) if (!Array.isArray(names) || names.some(n => typeof n !== 'string')) throw new TypeError('Expected arrays of author variable names');
      if (!Number.isInteger(insertstars) || insertstars < 0 || insertstars > 7) throw new TypeError('Expected insertstars 0 to 7');
      if (typeof comments !== 'boolean') throw new TypeError('Expected comments to be true or false');
      const answer = {schema: 1, stackCommit: data.stackCommit};
      if (raw.length > EQUIV_MAX_CHARS || /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(raw)) return {...answer, status: 'invalid', lines: [], feedback: EQUIV_TOO_LONG};
      const texts = raw.split('\n').map(line => line.replace(EQUIV_TRIM, '')).filter(line => line !== '');
      if (!texts.length) return {...answer, status: 'blank', lines: [], feedback: ''};
      if (texts.length > EQUIV_MAX_LINES) return {...answer, status: 'invalid', lines: [], feedback: EQUIV_TOO_LONG};
      const lines = texts.map((text, index) => ({index: index + 1, raw: text, ...equivLine(text, {insertstars, questionVariables, authorNames, forbiddenWords, allowedWords, comments})}));
      const bad = lines.filter(line => line.status !== 'admitted');
      return {...answer, status: bad.length ? 'invalid' : 'admitted', lines, feedback: [...new Set(bad.map(line => line.feedback))].join(' ')};
    }
    return Object.freeze({schema: 1, stackCommit: data.stackCommit, admitExpression, admitEquiv, isUnsafeWord});
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = createAdmission;
  else root.CTMCreateStackAdmission = createAdmission;
})(typeof globalThis !== 'undefined' ? globalThis : this);
