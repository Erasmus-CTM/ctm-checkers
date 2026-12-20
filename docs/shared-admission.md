# Shared STACK expression admission (M4a)

The STACK page payload exposes `CTMCheckersStack.admission`, a synchronous,
immutable API usable without starting Pyodide or Maxima. Node can load the
same generated `ctm-checkers-stack.js` payload; browser workers can use their
existing `importScripts` path. The standalone factory and policy also ship
in the STACK wheel as `ctm_checkers/stack/admission.js` and
`admission-data.json`. The base math-exercise wheel/payload gains no STACK
code. Runtime-v3 and its release/archive formats are unchanged.

```js
const result = CTMCheckersStack.admission.admitExpression('2×π−α', {
  insertstars: 0,
  questionVariables: ['k', 'ta'],
  authorNames: ['k', 'ta', 'feedback_variable']
});
// result.status === 'admitted'
// result.normalized === result.canonical === '2*pi-alpha'
```

The caller supplies trusted author context: `questionVariables` are the
question environment keys; `authorNames` includes those keys and every PRT's
feedback variables. Those arrays default to empty only for context-free
expression comparison. A question adapter must supply its complete context.
`insertstars` is 0 or 1; malformed configuration raises `TypeError` and is an
author/integration failure. Malformed learner text returns a JSON result.

Every result contains `schema: 1`, the exact `stackCommit`, `status`,
`normalized`, `canonical`, `tree` and `feedback`. Status is `admitted`,
`invalid` or `unsupported`; rejected results have null canonical/tree.
Normalization is null if Unicode/character admission failed. A tree has
`kind`, `value` and `children`; source grouping/order, decimals, repeated
terms and identity operations survive canonical printing. The supported
syntax and 1,200-character/350-token/40-depth/100-digit bounds match the
existing Python subset. Unsupported constructs stay explicit, including
chained equations, plus/minus alternatives and unsupported insertstars modes
(the latter are configuration failures).

## Units inputs (STACK PHP parity, batch 8)

`admitExpression` takes two more options, both off by default (so the boundary above is unchanged outside a units input): `units: true`
reads the answer as STACK reads the answer of a units input (the security of a units context), and `xMultiplication: true` applies the
filter that STACK adds for number and units inputs, which refuses the letter x used as a multiplication sign (`523.2 x 10^2 m`).
With `units: true` the units that STACK permits (the units with and without an SI prefix and the units of its list, `stack_units_data.py`)
are readable and the filter that splits a run of letters into single letters leaves them whole; a unit written in another case or
under a synonym (`hz`, `days`, `mols`) gets STACK's message that names the unit to use. The data is read from the pinned STACK by
`tools/stack_native/stack_input_data.py` (checked in CI), and the behaviour is compared with the unmodified PHP classes by ctm-stack's
`tests/native/test_php_parity_units.py` and with a golden file of their results here (`tests/stack/test_units_admission.py`).
One difference is recorded: where the mode does not accept spaces (`insertstars` 1 and 2) and an invalid answer has a fixed space, STACK's security check does not look inside the product that the space marked invalid, so it says less than the shared parser, which also reports the unit or the name inside that product (the answer is invalid in both; only the text differs).
When the filter 410 splits the name `x10` (`insertstars` 2 and 5) the answer stays valid and the message of the filter 210 goes with it: the
admitted result carries it as `notice` (its `feedback` stays empty) for a consumer that shows the messages of a valid answer. A name that ends in digits and is
followed by a number that starts with the decimal point (`ms0.5`, `x2.5`, `a1.5b`, `f1.5(x)`) is no decimal number, for every input and not only a units
input. Known difference of verdicts: where the mode inserts stars (`insertstars` 1, 2, 4 and 5) STACK accepts the answer (`x2*.5`) and the shared parser
refuses it with "Unexpected trailing text" (the filters that split the name would otherwise turn the last digit and the point into one number); where the
mode does not insert stars (0 and 3) the answer is invalid in both, with STACK's message ("You seem to be missing * characters. Perhaps you meant to
type x2*.5."). `tests/stack/data/php-units-admission.json.gz` lists the rows that it does not compare as `skipped`: the native
admission refuses every one of them, and a row that STACK refuses and the native admission accepts is never skipped.

## Equivalence reasoning lines (STACK PHP parity, batch 9b)

`admitEquiv(text, options)` reads the response of an equivalence reasoning input (stack_equiv_input) line by line, each line as an algebraic answer
of the input (`insertstars`, the question's variables, the forbidden and allowed words as for `admitExpression`, with the extended grammar, no
semicolon and no keys). The response is cut at the line feed, every line is trimmed of PHP's white space (space, tab, line feed, carriage return, NUL,
vertical tab) and a line with nothing in it is no line; a response with no line is `blank` (the input's `allowempty` is the host's to apply).
A line is one of four kinds (`lines[i].kind`): an `expression`, `= expression` (`prefixEquals`, the line that continues the one before it),
`let name = value` (`let`) and, with the option `comments`, a text in double quotes (`comment`). `+-` is the operator `#pm#` on these lines only
(`admitExpression` takes `plusMinus: true` for it; every other caller still gets "Plus/minus input requires explicit alternatives"). The result is
`{status: 'blank' | 'admitted' | 'invalid', lines: [{index, raw, kind, status, canonical, tree, feedback}], feedback}`; `lines` holds every line
with its own verdict, so a consumer can show the message beside the line that caused it.

Limits: 32768 characters for the response (STACK's `maxinputlength`; a longer response is refused as a whole with "Your input is longer than permitted by
STACK."), 200 lines, comments of up to 200 characters. A control character anywhere refuses the response (the control characters other than tab, line feed and carriage return).
A tab at the start or the end of a line is trimmed with the other white space; a tab inside an expression line refuses that line (not the response) with "CAS commands may not contain the following characters: \t."; a tab inside a comment line (with the option `comments`) refuses that line with the comment-character message ("A comment may hold letters, digits, spaces and the characters ... only."). The control characters of the C1 range (U+0080 to U+009F, such as U+0085) and the no-break space are not control characters of the response check and are not trimmed: they refuse only the line that holds them (an expression line with the "CAS commands may not contain the following characters" message, a comment line with the comment-character message), and the other lines keep their own verdicts.

Known differences from STACK. Each is refused with a message here, except the last two, which are the only lines that this admission accepts and STACK refuses (`tests/stack/test_equiv_admission.py`
replays `tests/stack/data/php-equiv-admission.json.gz`, the verdicts of STACK's own PHP class, produced by `tests/native/test_php_parity_equiv.py` of
ctm-stack; the rows that differ on purpose are listed there as `skipped`, with what the shared admission said):

- A comment holds letters (of any language), digits, spaces and `. , ; : ! ? ' ( ) [ ] + - = * / @` only. A comment is shown in a TeX text box, and a
  backslash, a brace, a dollar sign, a percent sign, `#`, `^`, `_`, `~` or an angle bracket in it would be TeX or markup for the host. STACK takes any text.
- A text in double quotes is a line of its own, a comment, and nothing else: inside an expression (`x+"ab"=0`, `"a"+1`, `let x="a"`) it is refused with
  "A text in quotes is a comment, and a comment is a line of its own: it cannot be part of an expression." STACK accepts such a line and cannot grade it.
- A function of Maxima's string library, which gives a text back, is refused in an expression for the same reason (`x+ascii(65)=0`, `x=ascii(92)`,
  `ascii(123)=ascii(125)`, a line that is only `ascii(65)`): "The function ascii makes a text, and a text is a comment: it cannot be part of an
  expression." The security map of STACK marks no return types, so the list is of the functions of the library that a student may call there (`ascii`,
  `charat`, `charlist`, `sinvertcase`, `smake`, `sinsert`, `substring`, `supcase`) and of those that it does not let a student call (`sconcat`, `string`, ...:
  they are refused as functions). A function that is on neither list is still stopped before the grade: the engine of ctm-stack looks at every line that the
  CAS has evaluated for a text. STACK accepts these lines and gives the typesetter whatever characters they make.
- A number in scientific notation (`1e10`, `2.5E-3`, `x*1e3`) is refused with STACK's own words (`Forbidden function: displaysci`) and a hint to write
  the number out; STACK refuses it too (its filter `displaysci`), and this keeps the two the same on a form that is easy to meet.
- `let` needs `name = value`; STACK reads `let` followed by any statement (and fails in its own code on a `let` line without an assignment). A `let`
  line after a leading `=` (`= let x=1`) is refused, as STACK refuses it.
- An assignment (`a:3`), the question mark (`x=?`), an unbalanced double quote and any control character are refused. STACK reads the first as the
  value of the line, the second as a placeholder for the answer box, and the unbalanced quote as a product of letters and a string.
- The trigonometric power (`cos^2 x`) is refused, as for every input (the first function of the power names the message).
- With `insertstars` 5, an operator word without its right-hand side (`x and`, `x or`, `x^2 and`) is read as a name between stars (`x*and`); STACK
  refuses it ("Expected ... received "and""). The same holds for every input of the shared admission and was left as it is on main. Without
  `insertstars` the line is refused. `tests/native/test_php_parity_equiv.py` of ctm-stack lists this accepted difference (the
  operator word) and fails on any other line that this admission accepts and STACK refuses.

`tools/mutate_equiv_admission.py` is the mutation check of `admitEquiv`: it changes one rule at a time in a scratch copy and runs the test file (48 mutants, 46 killed; the other two change no behaviour: a refused result carries no tree whatever the line says, and the flag of `+-` is set again on entry of every call; the summary line counts the two apart from the killed ones).

Admission here means **text and syntax admitted**, before CAS evaluation.
For example, `0^0` is admitted syntax and still fails Maxima/SymPy CAS
validation with the existing error. This API does not determine mathematical
validity, input type, forbidwords/allowedwords options, teacher-answer type,
preview LaTeX, grades, PRTs or question-state isolation. It preserves CTM's
bounded grammar and current text-rule approximations; it does not implement
the full STACK PHP parser or certify every STACK input option. In particular,
the grammar's existing function inventory includes author mathematical
helpers: native consumers must enforce their supported learner-call and
input-option contract before evaluating an admitted tree. No Maxima card
backend is enabled by loading this API.

The Python grader remains active and unchanged. Adapters/build producers
will adopt the shared boundary in a subsequent change with installed
component tests. Python admission is retained until those consumers prove
runtime and build conformance; this slice supplies the reusable implementation
and its evidence, without switching either existing backend silently.

`tools/stack_native/admission_data.py` generates the JSON from the pinned
STACK security/Unicode data and the existing grammar's constants and function
inventory. `--check` catches stale generation. The generated payload embeds
the exact JS/policy resources from its wheel; its existing wheel SHA and
development dependency version cover both resources. Released records stay
immutable, and no descriptor/archive layout changes are required.

`tests/stack/test_shared_admission.py` compares source and wheel resources,
plus the published payload, against Python's actual `_parse_answer` boundary.
Inputs include learner text extracted from the 6,193 frozen STACK rows,
every upstream identifier/replacement, the frozen native PHP S-13 messages,
S-01 contexts, prototype-property names, controls/Unicode, syntax bounds,
form-sensitive grouping and seeded expression/malformed-input cases. The
comparison covers status, exact message, normalized text, AST and canonical
form; it does not mistake an admission result for a golden grading verdict.
The manually gated acceptance workflow runs Node 22/24 and Chromium/Firefox/WebKit
(both page and actual dedicated-worker contexts), then
publishes comparison counts and the deterministic vector digest. No server,
CAS, model or external service participates in JS admission tests.

Reproduce with:

```sh
python tools/stack_native/admission_data.py --check
pytest -q tests/stack/test_shared_admission.py
# After installing Playwright and its browsers:
CTM_ADMISSION_BROWSER=all pytest -q tests/stack/test_shared_admission.py
```

Use `CTM_CHECKERS_WHEEL` as in the normal wheel test job to test installed
wheel resources. `CTM_ADMISSION_REPORT=/path/to/results` writes a JSON summary of each platform's comparison.
The default Python 3.12 source/wheel gate includes Node conformance; the
additional runtime/browser acceptance follows `docs/ci-policy.md` and does
not add an automatic compatibility matrix.
