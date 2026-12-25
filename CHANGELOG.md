# Changelog

Versions follow semantic versioning; while `0.x`, a release that changes any
verdict (a golden row) or the API is a MINOR release, everything else a PATCH
release. Every grading change is listed under "Grading changes" with the
finding or decision it implements, its test and the summary of its golden
diff (docs/goldens.md).

## 0.24.0 (Unreleased)

### Grading changes

- **ANSWER-NOTATION.** Mathematics fields accept Euler's number as `e`, the imaginary unit as `i` or `j`, explicit `%e`, `%i` and `%pi`, `lg`, `log_10`, `cosec`, one-argument `root`, wrapped sets and matrix notation. Declared variables keep their meaning. Scientific literals and existing `E`, `I` and `exp` still work. Removed the misleading Euler hint. See `tests/test_euler.py` and `tests/test_hints.py`. One golden row changed in `math_exercise/requests-math-exercise.jsonl`. Row `b70f4c942d0afc74` now awards 1 instead of 0 for `3e^(3x)` against `3*exp(3*x)`. No rows were added or removed. STACK verdicts are unchanged.

## 0.23.0 (Unreleased)

### Grading changes

- A list of functions to avoid now leaves constants such as pi alone. A sum or integral that uses e as a local variable no longer suggests writing Euler’s number. Three more divergent sums are recognised without adding their terms.

- **Formulas that differ are found before simplification.** In the equivalent, exact and set modes, the answer and the key are first compared at six fixed points of their variables. If they clearly differ at one point, the answer is wrong at once. Before, `cos(10^8*t)/101` against the key `cos(10^8*t)/100` ran for about 35 seconds and then ran out of memory. A variable declared `positive`, `nonnegative` or `integer` only takes points of that kind. The points are put in exactly, so a formula is undefined where one of its factors is 0 (`3/(3*x-2)` at x = 2/3). Points where either formula is undefined, or cannot be read to about 20 digits, are skipped, so `-3/(2-3*x)` is still right for `3/(3*x-2)`. Otherwise simplification decides, as before; for an answer that equals the key and has a very large coefficient, such as `(cos(t)^2+sin(t)^2)*cos(10^8*t)/100`, that can still take long. See `tests/test_constants_and_range.py`.
- **Sums, integrals and limits that have no value.** An answer such as `Sum((-1)**n, (n, 0, oo))`, `Integral(1/x, (x, -1, 1))` or `Limit(sin(x), x, oo)` is now wrong instead of an error. This holds in the numeric, equivalent, exact and set modes, also when the key holds a sum, integral or limit that has a value (`Integral(exp(-x), (x, 0, oo))`). A key like this is now refused when the page is built, even though it matches its own text. So is a sum whose terms change sign and do not tend to 0, such as `Sum((-1)**n*n, (n, 1, oo))` or `Sum((-1)**n*n/(n+1), (n, 1, oo))`, at once and in every mode; as an answer, such a sum is wrong at once. On the page, most answers to a key like this give the error "the key could not be evaluated"; a blank answer is graded blank, since the page does not work out the key's sums for it (in numeric mode it gives the same error). When the ratio of two neighbouring terms of a sum is a fraction of polynomials in n, that ratio alone shows whether the sum has a value, so the build does not work out a key such as `Sum((-1)**n/(n+20), (n, 0, oo))`, also when the term has a zero or a pole beyond n = 10000, as in `Sum((-1)**n*n/((n-20000)*(n+20)), (n, 20001, oo))`. A sum that SymPy could only read by adding up many terms (`Sum(sin(n)/n, (n, 1, oo))`) is not worked out for this test and is never refused: that took seconds, and up to minutes when the page was built. The same holds for a sum whose term has a factorial, binomial or gamma with a number above 250 added in it, or with n times a number above 25 (`binomial(n, 1000)`, `factorial(n+3000)`, `factorial(100*n)`), and for a sum whose term has a zero or a pole beyond n = 10000 and also such a function or a power such as `2**n` (`Sum((-1)**n*factorial(n)/(n-20000), (n, 20001, oo))`), or is infinite there (`Sum(1/(n-20000)**2, (n, 0, oo))`). Working these out took from seconds to without end; an answer with such a term may still take a long time to check. Such a key is kept at once, as before the build checked keys. Sums, integrals and limits that SymPy works out to an infinity are still read as that infinity. A sum whose terms keep one sign and do not get small fast enough, such as `Sum(factorial(n), (n, 0, oo))` or `Sum(binomial(2*n, n)/4**n, (n, 0, oo))`, tends to an infinity too and is not refused in the equivalent, exact and set modes, as before. SymPy cannot work these two out, though. Numeric mode refuses such a key. In the other modes, an answer to such a key, other than a blank one, gives an error on the page or does not finish, as before, so write the key as `oo`. As an answer, `Sum(factorial(n), (n, 0, oo))` is wrong for the key `oo`, while `Sum(binomial(2*n, n)/4**n, (n, 0, oo))` still does not finish. See `tests/test_infinity.py`.
- **Answers too large to compute are graded at once.** Before, such an answer kept the check running for minutes or hours, until the student pressed Stop. A number typed with an exponent above 100000, such as `1e999999999`, is now wrong in the numeric, equivalent, exact and set modes. In a key it gives the error "This answer cannot be checked". In numeric mode, numbers such as `1e20000` are still compared by their first 15 digits. A power whose exponent is beyond the range of a floating-point number (above about 10^308), such as `9^9^9^9`, is no longer computed. The same holds for a function such as `sin` whose argument is that large, but not for `log`. Such a power inside `factorial(9^9^9^9)`, `gamma`, `zeta`, `harmonic`, `binomial(9^9^9^9, 2)`, `rf(2, 9^9^9^9)`, `Max(9^9^9^9, 1)` or `Min` is not computed either, nor is `Float(10)**999999999`. Such an answer is correct only when it is the same expression as the key. Some other functions, such as `Mod`, `floor`, `ceiling`, `frac`, `Heaviside`, `loggamma`, `polylog`, `besselj`, `besseli`, `isprime` and `hyper`, still work out such an argument and can take very long. See `tests/test_constants_and_range.py`. These three changes leave all 9,500 recorded results unchanged.
- **WRONG-ANSWER-HINTS. A wrong answer that SymPy read in another way than the student meant says why.** The grade is the same; the result of a wrong answer gains a field that math-exercise shows as a sentence in the student's language. `e^x` for the key `exp(x)` reads `e` as a variable: the result carries `"hint": "euler-e"` (write Euler's number as `E` or `exp(…)`). `xsin(x)` for `x*sin(x)` reads `xsin` as one name: the result carries `"hint": "missing-times", "name": "xsin"` (put `*` between the factors). The second hint covers a variable of the exercise joined to a function (`tcos(t)`, `xexp(x)`, `xln(x)`) or to another variable that SymPy does not split off (`x_1x_2`, `rtheta`; `xy` is already read as `x*y`). There is at most one hint; the one for `e` comes first. There is none when the exercise has a variable `e` or `E` (an energy, say), when the key has the same name, or for a correct, partial, empty, rejected or unreadable answer. In the set, numeric, equivalent and exact modes; in numeric mode an answer such as `e^2` has no value and stays an error, as before. See `tests/test_hints.py`.

Two of the 9,500 golden records change, in `math_exercise/requests-math-exercise`, by a hint only (score and status are the same): `3e^(3x)` for the key `3*exp(3*x)` now carries `"hint": "euler-e"`, and `2xsin(x)+x^2cos(x)` for `2*x*sin(x)+x^2*cos(x)` carries `"hint": "missing-times", "name": "xsin"`. No STACK results change.

### Features

- **`forbid-calls`: a teacher can stop SymPy from doing the student's work. API level 1.3. No verdict changes unless a request sets it (no golden row changes).** In an exercise that asks for a derivative, `diff(x^2, x)` used to be accepted for `2*x`, because SymPy carried out the call. With the request field `forbid_calls` (`"diff, integrate"`, or a list of names), such an answer is now refused before it is compared with the key: `{"status": "rejected", "score": 0.0, "reason": "forbidden-call", "call": "diff"}`. It holds in the set, numeric, equivalent and exact modes, for a call with or without brackets. Listing `diff` also refuses `Derivative(...)`, `idiff(...)` and `differentiate_finite(...)`; likewise `integrate`, `Integral` and `line_integrate`, `limit`, `Limit` and `limit_seq`, `sum`, `summation` and `Sum`, `product` and `Product`. A listed name that is not a function is accepted and never matches. The key is never checked against the option, and the build's check of the teacher's own answers ignores it, so a key may still call `integrate`. Question tests grade with it (`forbid-calls` in the exercise's options). An older ctm-checkers ignores the field, so math-exercise must require API 1.3 when a page uses it. See `tests/test_forbid_calls.py`.
- **A computed key that disagrees with the model's answer has a fixed marker.** In generated practice, the error now starts with `[ctm:key-mismatch] `, followed by the same English text as before. math-exercise can recognise it without depending on the wording. Code that catches `ValueError` keeps working. See `tests/test_generated_keys.py`.

### Fixes

- **The model answer of a drag-and-drop input is checked when the page is built. No verdict changes (no golden row changes).** Before, the build ran only the teacher's tests of a drag-and-drop question. A model answer that the page cannot accept was found only when a student pressed Check: an item used twice without `clone`, a key that is not an item, a column too few, more cells than rows, or an order that breaks `depends`. Now the model answer of each input is graded as a student's answer, with the request the page sends, before the tests run. If it does not earn full credit, the build stops and names the input. An input with only `depends` has no model answer to check. Mode custom is still left to the teacher's checker and tests. A question without tests runs no native Python, so give it at least one test to have it checked. A test answer that names a column twice now gives a clear error instead of a crash. See `tests/test_parsons_authored.py`.

### Notices

- **The modules that hold STACK's data or a port of its code are licensed `AGPL-3.0-or-later AND GPL-3.0-or-later`** (decision of AC,
  20 December 2026; 0.13.0 had tagged them `AGPL-3.0-or-later` alone). `stack_data.py`, `stack_forbidden_data.py`, `stack_protected_data.py`,
  `stack_units_data.py`, `qtest.py`, `forbidden.py` and `admission.js` carry `SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later`
  and say that the terms of both licences apply. The STACK wheel and `ctm-checkers-stack.js`, which hold them, have the same licence (the
  wheel's METADATA names both and has the GPL classifier again). The base wheel, `ctm-checkers.js` and the other modules stay
  `AGPL-3.0-or-later`. STACK's copyright lines, the pin and `GPL-3.0-STACK.txt` are unchanged. `tools/stack_native/stack_input_data.py`
  writes the new headers (`--check` agrees); NOTICE and the README say which files carry which licence; `tests/test_notices.py` and
  `tests/test_build.py` keep the headers, NOTICE and the wheels' metadata in step. No grading changes; the STACK wheel and its page script
  are rebuilt.
- **Comments, READMEs and tool messages say what the code and its test data do, not which review a change came from.** The file headers in
  `src/`, `tests/` and `tools/` that named a finding now give the version that brought the behaviour (for example "Since ctm-checkers 0.9.0,
  `checkanswertype` refuses an answer of another type"), and so do the headers of the generated STACK data modules
  (`tools/stack_native/stack_input_data.py --check` agrees). `tools/stack_native/check_reference_migration.py` names its function `check` and
  prints "Migration checked"; its step in `native-stack.yml` is "Check the STACK 4.14 reference migration against original source", and
  the steps that check STACK's input data and validation name the versions that brought them (0.3.0 and 0.6.0). The
  READMEs of `examples/stack/` and the provenance of the golden tables describe the probes as an earlier set written in October 2026
  (`tests/golden/PROVENANCE.md` is rewritten by `tools/golden.py`). The new `tests/test_public_text.py` reads every text file in Git, except
  this CHANGELOG and stack-sympy's port regression cases (a byte-for-byte copy), and fails on the name of a review or a finding label. No
  behaviour changes; the STACK wheel and its page script are rebuilt because module headers are in them.

## 0.22.0 (Unreleased)

### Grading changes

- **Roots and their domains.** With `check-domain`, `((x^2-3*x+2)^(1/2))^2` and `sqrt(x^2-3*x+2)^2` both lose the interval between 1 and 2. The gap matters for real variables. It contains no integers. See `tests/test_assumptions_domain_exact_value.py`.
- **Real variables.** The checker accepts `Abs(x-1)` for `sqrt(x^2-2*x+1)` and `2*log(Abs(x))` for `log(x^2)` when `x` is real. It checks the signs before combining square roots. These extra checks cover short linear expressions. See `tests/test_assumptions_domain_exact_value.py`.
- **Fractions with roots.** Both `single_fraction` and `lowest_terms` count `x^(-1/2)` as `1/sqrt(x)`. Write `(sqrt(x)+1)/sqrt(x)` to give the sum `1+x^(-1/2)` as one fraction. See `tests/test_written_form.py`.

- **Rounding irrational values close to a midpoint.** The checker subtracts the exact half unit before deciding which way to round a close value. At two decimal places `1.005 + sqrt(2)*1e-110` rounds to `1.01`. Numeric literals up to 10,000 digits retain their digits even when Python limits integer text conversion. A longer literal in a key gives a precision error. See `tests/test_numeric_set_grading.py`.
- **Written fractions and long exact answers.** The checker compares sparse polynomial coefficients with an integer divisor and tests large factors at a linear divisor's root. It reports an inconclusive check instead of expanding the fraction. Long sums and products keep their written form. Exact keys that exceed learner input limits give an author error. See `tests/test_written_form.py`.
- **Question tests check built-in keys against themselves.** The direct question command checks static keys even without authored cases. Resolved variants use their own teacher answers. See `tests/test_question_tests.py`. These three changes leave all 9,500 recorded results unchanged.

- Decimal coefficients and small rational values keep their exact domain exclusions. See `tests/test_assumptions_domain_exact_value.py`.
- A faulty teacher key is excluded from a mixed question even when its field is blank or unreadable. An explicitly rejected answer cannot earn credit for its form. See `tests/test_question_tests.py` and `tests/test_written_form.py`. These changes leave the 9,500 recorded results unchanged.

- **Question tests give the same marks for unfinished answers as the page.** A blank or unreadable field earns zero while other fields keep their share with partial credit. If no field can be graded, the attempt is invalid. A numerical key the page cannot check is left out of the score and reported at build time. See `tests/test_question_tests.py`.
- **POLYNOMIAL-FORM. Expansion and factorisation take account of what the student wrote.** For example, `2*(x+1)` is factored and `2*x+2` is expanded. A change of sign in both factors or inside a square can still be fully factored. A command such as `expand((x+1)^2)` does not provide the requested written form. Fractions such as `0/5` must be reduced to zero. See `tests/test_written_form.py`.
- **A small coefficient in a formula keeps its significance.** For the key `1.0+1e-12*x`, the constant answer `1` is wrong. Rounding can still change the last digits of a coefficient. See `tests/test_constants_and_range.py`.

One of the 9,500 golden records changes. For the key `(x+1)*(x+2)`, the factored answer `(-x-1)*(-x-2)` now earns full marks (previously `not_form`, zero marks). No STACK results change.

## 0.21.0 (Unreleased)

### Features

- **Three opt-in grading options for exercises where ordinary equivalence is not what the task asks. API level 1.2. No verdict changes unless a request sets one (no golden row changes).**
  The request fields are optional and every exercise that does not use them leaves them out. An older ctm-checkers ignores them, so math-exercise requires API 1.2 when a page uses them.
  - A kind word in `vars`, or the request field `var_kinds` (`x real, n integer`): what is known about a variable, for the key and the answer alike. `real`, `positive`, `nonnegative` and `integer` follow their variable
    (`vars: x real, y positive`); a variable with no word may be any complex number, as before. Kinds are used for equivalent, exact and set checks; numeric mode ignores them. With `x real`, the key `sqrt(x^2)` accepts `Abs(x)`; with `x positive`, it accepts `x`. A kind word with no variable before it, two
    kinds for one variable are errors with a plain message. Only the four lowercase words are kinds, so every other name reads as before (`x_real`, `rel`, `Real`, `theta` stay variables); a misspelt kind (`x reals`) is caught by the math-exercise build, which names the word to write. `build_locals(vars, kinds="")`, `parse_vars`, `parse_kinds` in `parsing.py` read it.
    The written form (`reject`, `mode: exact`, `form`) is judged on the answer and the key parsed with no kind: SymPy rewrites `sqrt(x**2)` as `Abs(x)` (or `x`) while parsing under a kind, and a copy of the task would look like the answer.
  - `check_domain` (a boolean): after the answer is equivalent to the key, it must also be defined at the same real points. `x+1` no longer accepts `(x^2-1)/(x-1)`, and `(x^2-1)/(x-1)` no longer accepts `x+1`. The two expressions are
    parsed without simplification, so that `(x-1)*(x+1)/(x-1)` keeps its gap, and compared at real points where they are most likely to differ: the real zeros that can be found of every denominator, of every root or logarithm
    argument and of the cosine or sine under a tangent or cotangent, with a point on each side and between neighbouring zeros, and a few ordinary points. The zeros of a rational function are found exactly, on the whole real line, up to degree 24.
    The zeros of any other base (and of a polynomial of higher degree, which is searched only out to ±300) are looked for by a sign change, refined to 40 digits: closely between -30 and 30, more coarsely out to 300, and out to 3000 for a base with exp or log. A step is defined when it is a finite real number
    (`sqrt(x)**2` is not defined for negative `x`). It respects the kinds in `vars`. It cannot prove that two domains are equal: a zero that is not found is not seen (a zero outside that scan, one where the base does not change sign, as `cos(x-1/3)-1`, two zeros
    closer than the scan step, or a base of more than 150 operations). At most 12 bases are taken, those in only one of the two expressions first. SymPy's solver is not used and the work is bounded (a few seconds at most).
    When it refuses an answer the result names the difference nearest to 0 and only the variables it depends on (a short decimal such as 3.14 is written as that decimal, a simple fraction as a fraction, a multiple of π with π, anything else with "≈"): `{"status": "wrong", "domain": {"point": [["x", "1"]], "answer_defined": false}}`. New module `domain.py`. Used in the equivalent, exact and set modes.
  - `decimals` (`close`, the default, or `exact`): with `exact` there is no allowance for the noise of a decimal number. Every decimal is the rational it is written as and the difference must be exactly 0, so `0.33333333333` is not `1/3`
    and `0.3*x` is not `0.30000000000000004*x`, while `0.5` is `1/2` and `0.1+0.2` is `0.3`. Where SymPy cannot decide whether a difference is 0 (`cos(2*pi/7)+cos(4*pi/7)+cos(6*pi/7)` and `-0.5`), the 50-digit reading that exact answers
    without decimals get decides. Used in the equivalent, exact and set modes. It asks for no written form. Another value is an error.
  Tests: `tests/test_assumptions_domain_exact_value.py` (correct and incorrect answers, SymPy 1.13.3; it also pins how `x^0.5` and `sqrt(x)` are graded in each mode).


### Grading changes

- **STACK with SymPy requires a new approval when a grading variable changes.** The record now includes resolved variable options for numerical and factorisation tests, and the variables a custom Python checker can read. Existing approvals for those affected questions may need renewal. Scores and golden rows are unchanged. See `tests/test_stack_variant_component.py`.

- With `check_domain`, cancelling a factor such as `1-sin(x)`, `1+cos(x)` or `(exp(x)-2)^2` can lose a point of the domain.
  The scan now tests those zeros even though the factor never changes sign. The original expressions decide the verdict at each point.
  Tests in `tests/test_assumptions_domain_exact_value.py` cover both directions and nearby expressions that have no gap. No golden rows change.

## 0.20.0 (Unreleased)

### Fixes

- Two different generated questions with the same label can no longer share a review history. The build stops before changing the history and names both questions and the page that owns any saved history. Use a different label for each generated question in a project; the same unchanged question may share its history across pages. Translated copies need their own labels.
- Project scans follow render lists, profiles, book chapters and included pages. Wildcard and folder selections ignore hidden and private folders and generated Markdown; explicit page paths still work. A scan that exceeds the file limit tells the teacher to move unrelated files out of the course folder. The scan cache is tied to the implementation and the page versions. Existing histories retain their approvals and record an owner the next time they are saved. A history with an owner needs this version or newer; update the checker library and both exercise extensions together. Tests: `tests/test_variants_identity.py`.

## 0.19.0 (Unreleased)

Builds on 0.16.0 (the `ctm_checkers.basis` module).

### Grading changes

- **STACK-BASIS-FEEDBACK: the feedback of the STACK `basis` predicate names the rows or columns it means and does not rely on colour; 40 golden rows of `stack/questions-course` change in
  their `feedback` text only (scores, statuses and verdicts are the same).** It said "Remove or replace the red columns" and named no column. It now writes
  the same sentences as the `#| checker:` function of 0.16.0 (BASIS-FEEDBACK), by calling `ctm_checkers.basis.assess_basis` and not by a copy of its text: for example
  "Column 2 is not in the null space. Remove or replace it. Then add independent columns until the family spans the whole null space.", or "Columns 1 and 2 belong to the null space,
  but together they are linearly dependent." A zero vector is told apart from a vector outside the space, and a student matrix whose columns (or rows) have the wrong number of
  entries is told "Each column needs 3 entries, but yours have 2. Change the number of rows so that each column has 3 entries." (before: every column "zero or outside"). `ctm_checkers.matrix.assess_basis`
  is not changed (its body is still the pinned original); only the `basis` predicate calls the new function, and
  `tests/test_golden_tables.py` records that difference: the first statement of `basis` is the import and its call passes `vector_length=int(ambient)`.
  Tests: `tests/stack/test_python_basis.py`, `tests/test_basis.py`.
## 0.18.0 (Unreleased)

### Grading changes

- **WRITTEN-FORM: exact mode, `lowest_terms`, `single_fraction` and `reject` read the answer as the student typed it; five golden rows change
  (`math_exercise/requests-math-exercise` `80b3ac1fb916fb8e` and `b32a48571f82ff7b`, `lowest_terms`, key `2/3`, answers `(84)/126` and `84/(126)`, and
  `math_exercise/requests-supplement` `564d7333c4e257aa`, `lowest_terms`, key `1/2`, answer `x/(2*x)`: correct 1.0 before, not_form 0.0 now;
  `math_exercise/requests-math-exercise` `8bb1a5ddb89e4cdd` and `e4234dfee09f4392`, `single_fraction`, answers `(2x+2y)/(2xy)` and `(2x+1)/(x^2+x)`, each one fraction:
  not_form 0.0 before, correct 1.0 now). The new rules are tested in `tests/test_written_form.py`.**
  These rules read SymPy's parse, which has already combined `3.1+0.04` into `3.14`, `(3)/(12)` into `1/4` and `1/x+1/x` into `2/x`. The value is
  still compared on that parse. The form is now read from a second parse that combines nothing and keeps every number as typed
  (`math_exercise/written.py`).
  - `exact` mode: with the key `3.14`, the answers `3.1+0.04`, `3.14/1`, `3.1400`, `3.14e0`, `3.14+0` and `314/100` are the right value in
    another written form (`not_exact`, and the form credit with `partial-credit`). The same text in another order, spacing or notation of the
    product (`2x`, `2*x`, `x*2`; `.5` for `0.5`) still counts. A fraction that is not reduced is refused anywhere in the answer, in brackets
    (`(2)/(4)`) and with symbols (`2*x/4`) too. Other modes do not read the form.
  - `lowest_terms`: `(3)/(12)` and `2.5/10` for the key `1/4`, and `2*x/(4*y)`, `3*x/(6*y)` and `x*y/(2*y*y)` for `x/(2*y)`, have a factor
    (a whole number, or an expression) in common above and below the line, or a decimal number in a fraction: `not_form`. `0.25` is
    still accepted for `1/4`.
  - `single_fraction`: `1/x+1/x` for `2/x`, `1/2+1/3` for `5/6` and `1+1/x` for `(x+1)/x` have a sum with a fraction in it: `not_form`.
  - `reject`: the rejected expression is matched as written (any order of the terms and factors, any spacing), no longer by its value, so
    `4*x` is correct for `reject: 2*x+2*x` and only `2*x+2*x` (and `x*2+2*x`) is refused.
  - The written form is read with every function left uncomputed (`integrate`, `diff`, `gcd`, `Integer(0)` are read, not run), so none of them
    hides a form or takes time; `ln` is `log`, `abs` is `Abs`, and `exp(a)` is `E**a` (also `E` and `exp(1)`). These pairs are the same notation: `sqrt(x)` and
    `x^(1/2)`, `1/x` and `x^(-1)` (also `2^(-1)` and `1/2`), `-3/4` and `3/(-4)`. A `1` typed as a numerator in
    a product (`1/2*x` for `x/2`) or beside a minus sign (`-1*x` for `-x`) does not make another form. Everything else stays another form:
    `x+x` for `2*x`, `x*x` for `x^2`, `0.50` for `0.5`, `x2` for `2*x`. In exact mode an answer that cannot be
    read this way is not the required form when the key can be read.
  - `lowest_terms` also finds a whole number or factor that a numerator or denominator shares with a sum (`(2*x+2)/4` for `(x+1)/2`), and the
    same base above and below the line (`(x+1)**3000/(x+1)**2999`) without writing it out. It refuses what is not one fraction: a fraction of
    fractions (`(3/5)/(4/5)` for `3/4`), a chain of divisions (`x/2/y` for `x/(2*y)`) and a mixed number written as a sum (`1+1/4` for `5/4`).
    The written reading decides; SymPy's `cancel` is used only for a factor that is too large to compare (more than 64 terms once written
    out), so `(x+1)**2/(x+2)` is accepted.
  - `single_fraction` no longer asks for SymPy's `together` form when the written form decides, so `(x+1)/2`, `(5*x+3)/6`, `-(x+1)/2` and
    `(3*x+1)/(x^2+x)` are accepted; a division inside a function or an exponent (`(sin(x/2)+1)/x`, `(exp(-x)+1)/x`) is not a written division, so it is not a sum of fractions.
  - `reject` also refuses the trivial rewrites it refused before (`(1+x)*(1+x)` and `(x+1)(x+1)` for `(x+1)**2`), and the rejected expression with
    a term `0` or a factor `1` added (`2*x+2*x+0`), but never an answer written like the key; so `4*x` is correct for `reject: 2*x+2*x`.
  - More notation counts as the same in exact mode: `root(x,n)` and `x^(1/n)` (`root(x,2)` and `sqrt(x)`), `1/sqrt(x)` and `x^(-1/2)`, `1/exp(x)`,
    `exp(-x)` and `E^(-x)`. `(-3)/(-4)` is not `3/4`: a double minus is not simplified. `lowest_terms` also refuses a decimal number in the sums, products and
    bases of a numerator or denominator (`(x+1.0)/(x+2)`, `(x+0.5)/2`), not in a function or an exponent (`exp(0.1*x)/2`, `x^0.5/2`). Exact mode counts only
    whole-number fractions as unreduced (`1.5/x`, `x/2.5`, `0.5*x/2` are correct as keys). `reject` uses the plain comparison of the parsed values when an answer is too long to read.
  - Limits that stay: a factor of more than 64 terms once written out is left to SymPy's `cancel`, which can refuse a correct reduced answer such as
    `((x+1)^7+1)/(x+2)`; and an exact-mode or lowest_terms key made of hundreds of linear factors takes several seconds to compare.
  - Question tests (`question-tests.py`, `#| tests:`, also for a question without tests) grade each key as an answer to itself: a key that
    `reject` refuses (equivalent and exact mode), that `form` does not accept (`x+1/2` for `lowest_terms`) or that exact mode does not accept as written (`6/8`) is reported. Other modes are not read.

## 0.17.0 (Unreleased)

### Grading changes

- **NUMERIC-EXACT: `numeric` mode grades the exact value of what was typed, and `set` mode no longer depends on the order of the answers; one golden row changes
  (`math_exercise/requests-supplement` `aa9ac731ecc9c07c`, `numeric` mode, no rule, key `1`, answer `1 + 1e-10*I`: correct 1.0 before, wrong 0.0 now).**
  - **Default tolerance.** With no `tolerance`, `decplaces` or `sigfigs`, the answer may differ from the key by 1e-8 of the key's size,
    boundary included on both sides, read on the exact values as an explicit tolerance is: for the key `1`, `0.99999999` and
    `1.00000001` are correct and `1.00000001000000001` is wrong (`0.99999999` was wrong and `1.00000001000000001` correct, in binary floating point).
  - **Decimal places and significant figures** round the exact value, half away from zero, never a 15-digit reading: for the key
    `5.394999999999999`, `5.39` is correct at `decplaces: 2` and at `sigfigs: 3` (it was wrong). A number such as `sqrt(2)` is read at
    many digits first, and the reading is repeated at a higher precision to be sure of the rounding. A decimal that `N(...)` or
    `Float(...)` made is rounded by the digits it prints (`N(2.675)` rounds to 2.68 at `decplaces: 2`, as `2.675` does). A number typed
    with more than 64 digits is read in full (pi to 100 places at `decplaces: 100`).
  - **Decimal places of large numbers count from the decimal point.** For the key `1e20` at `decplaces: 0`, `100000000000000000001` is
    wrong; for the key `1e400` at `decplaces: 2`, `1.000000000000001e400` is wrong (both were correct, the number was compared in
    proportion to its size). A key that cannot be read to the places asked for (`exp(100000)` at `decplaces: 2`) gives the status
    `error` and the message "This answer cannot be checked", for every answer: it is a problem of the key, which a question test of
    the key shows. An answer that cannot be read where the key can is wrong. A number below half a unit of the last place rounds to 0
    (`exp(-100000)` at `decplaces: 2`), and significant figures compare mantissa and exponent, so the key `exp(100000)` can be checked at `sigfigs: 3` against answers that SymPy can evaluate (a huge number typed in scientific form, such as `2.81e43429`, is above the bound of 10000 digits and cannot match).
  - **A zero key allows nothing but zero.** The allowance depends on the exact value of the key, not on the size of the decimals in it:
    for the keys `0.1+0.2-0.3` and `1000000.1-1000000.1` (both exactly 0), `1e-11` and `1e-8` are wrong (they were correct), and
    `0.1+0.2-0.3` is still correct for the key `0`. A key that is made with `N(...)`, `Float(...)` or `evalf` keeps the noise of its 15
    digits, as before (`N(sin(1))**2 + N(cos(1))**2 - 1` is 0); an `N(...)` in the student's answer loosens nothing.
  - **An imaginary part that was written is not accepted in `numeric` mode.** `4 + 1e-10*I` for the key `4` is wrong, whatever the rule,
    and so are `4 + 1e-31*I`, `sqrt(2) + 1e-100*I` and `10**40 + I`: when SymPy knows that the number is not real, the imaginary part was
    written, however small it is. Only a number that SymPy cannot place (a real value reached through complex steps such as
    `exp(I*pi/3) + exp(-I*pi/3)`) is read at 50 digits, and its imaginary part counts as noise below 1e-30 (1e-14 when the key is made with
    `N(...)`). `numeric` mode is for real numbers: a key or an answer with a nonzero imaginary part is wrong, as before. The default
    (`equivalent`) mode is not changed here.
  - **`set` mode does not depend on the order of the answers.** (Each item is still compared as before, with the allowance of
    `set` mode.) Each answer is paired with a different item of the key by a largest possible pairing, and the full and the partial
    marks are both counted from it. For the key `1,1.000000015`, `1.000000007,1` and `1,1.000000007` are both correct (the first was
    wrong). Answers in the key's order still need one comparison each.

## 0.16.0 (Unreleased)

### Grading changes

- **BASIS-FEEDBACK: the feedback of `assess_basis` in `#| checker:` code (`ctm_checkers.basis.assess_basis`) names the rows or columns it means, and does not rely on colour; 153 golden rows change in
  their `feedback` text only (`math_exercise/custom-probes-math-exercise` 147, `authored-math-exercise` 5, `requests-supplement` 1; scores, statuses
  and verdicts are the same).** The feedback said "Remove or replace the red columns" and named no column, so a student who cannot tell the
  colours apart had nothing to go on. It now says, for example, "Column 2 is the zero vector. Remove or replace it." or "Column 3 is not in the plane. Remove it." (a zero vector and a vector outside the space are told apart; "Remove it" when the other vectors already span the space) or "Columns 1, 3
  and 4 belong to the plane, but together they are linearly dependent." Numbers count from 1; the sentences give no count of the basis and no
  colour. A new optional `vector_length` says how many entries each vector needs; a basis of the wrong size is then marked wrong and told
  "Each column needs 3 entries, but yours have 2. Change the number of rows so that each column has 3 entries." `ctm_checkers.matrix.assess_basis` and the STACK `basis` predicate that
  uses it keep their earlier wording for now, so no STACK golden row changes here (H2); their wording follows in a change of its own.
  Tests: `tests/test_basis.py`.

## 0.15.0 (Unreleased)

### Grading changes

- **SMALL-VALUES: small exact numbers and constants are no longer the same as zero or as each other; one golden row changes
  (`math_exercise/requests-supplement` `3681105d367c1848`, `numeric` mode, no rule, key `0`, answer `5e-9`: correct 1.0 before, wrong 0.0 now).**
  Three checks treated any difference below a fixed absolute amount as "the same number", which made a small key accept nearly anything small.
  - `equivalent` and `exact` mode: when the key and the answer have no decimal numbers in them (exact fractions, powers, `exp`, roots), the
    difference decides. A difference that SymPy proves nonzero is a different number however small: `(1/2)**40` no longer accepts `0`,
    `(1/2)**41` or `-(1/2)**40`; `exp(-30)` no longer accepts `0` or `exp(-31)`. Only a difference that SymPy can neither reduce to zero
    nor prove nonzero (an identity it does not know) is read at 50 digits and counts as zero below 1e-30 of the size of the two values.
  - When a decimal number is in the key or the answer (written, or made by `N(...)` or `Float(...)`), `equivalent`, `exact` and `set` mode
    take the difference on the exact values: every decimal is read as the rational it is written as (`0.1` is 1/10, by a reading of the
    number's own text, before SymPy sees it) and every decimal that SymPy holds is read as the rational it holds. The binary noise of a
    decimal number is still allowed, as a difference of at most 1e-10 (in `set` mode 1e-8) times the size of the KEY when that size is
    below 1, and never less than 1e-14 of that size, so `-1.602*10**(-19)` no longer accepts `1.602*10**(-19)`, `0` no longer accepts
    `9.11*10**(-31)`, and `6.022e23` and `6.022*10**23` are the same number (before, the allowance was below the resolution of a float).
    The size is that of the key alone, never of the answer: an answer such as `0 + 1.0e300*(sin(1)**2+cos(1)**2-1)` (which is 0) was read as
    the key itself, and was correct for every key, and `7 + 1e20*(N(sin(1))**2+N(cos(1))**2-1)` is no longer 7. For a key with a symbol the
    size is its smallest nonzero coefficient, so the constant of a formula is never taken for noise: `6.674e-11*m/r**2` no longer accepts
    `6.674e-11*m/r`, `9.11e-31*v**2/2` no longer accepts `9.11e-31*v**2`, and `1e-12*x**2` no longer accepts `1e-12*x**3`, while
    `0.30000000000000004*x` and `0.3*x`, and `0.333333333333333*x` and `x/3`, are the same. A key that is a sum of decimal numbers coming
    to zero accepts `0`: `0.1+0.2-0.3`, `2*0.3-3*0.2`, `1.1*3-3.3`, `0.7*3-2.1` and `4.2-4.1-0.1` (the allowance is scaled by the largest
    decimal the key adds or subtracts, not by its value `5.5e-17`), and `0.1+0.2-0.3` typed for the key `0` is exactly 0, so it is right. A key
    that is itself a sum with a huge decimal (`1.0e15+0.3-1.0e15`) accepts what its noise allows (`1`). The sizes are SymPy numbers, so a
    key beyond the range of a float (`2**2000`) has an allowance of its own size, not an infinite one. A `Limit` or `Derivative` in
    the key or the answer is evaluated before the difference is read. The allowance is relative, so a rounded decimal is accepted when it is
    within 1e-10 of the key (`0.3333333333` for `1/3`, `0.0010000000001` for `1/1000`) and not beyond it (`0.1428571429` for `1/7`).
  - These exact values are bounded: a decimal number of more than 64 digits or with an exponent above 10000, or a digit separator in a
    number (`1_000`, refused at admission), is not read exactly, and then only the same expression is the same number; nothing is compared
    in floating point. Powers and calls that would build a very large number are not built, in every mode, also
    when the plain parse would build them (`(1+1/10**6)**(10**6)` for the key `E` with a tolerance is read by its value):
    - With a decimal number in the key or the answer, the bound is about 100,000 bits (`1.000001**1000000`, `2.0**1e20`,
      `pow(1.000001, 10**6)`, `(1.000001**1000)**1000`, `exp(1e6*log(1.000001))`, `E**(1e6*log(1.000001) + 1)`, `binomial(1e6, 5e5)`,
      `gamma(1e7)`); the two values are then compared at 30 digits, with the noise allowance above.
    - With none (integers and fractions), the bound is about 10 million bits: `2**100000` and `4**50000`, `3**70000` and `9**35000`,
      `factorial(20000)` and `20000*factorial(19999)`, `(3/2)**30000` and `3**30000/2**30000` are the same number. Above it only the same
      expression is the same number (`10**(10**5)+1` is not `10**(10**5)`), and nothing else is compared.
    - A call that takes long for a large argument even though its value is small (`zeta(1e6)`, `tribonacci(1e5)`, `bernoulli(1e6)`,
      `partition(1e9)`) is held back too, when an argument is above 10000. A power with a symbol in it is never built as a number.
    - The zero fallback (an exact zero that a 30-digit read leaves with no digit, as `sin(1)**2+cos(1)**2-1.0`) runs only for such a
      read; a difference that the 30 digits resolved is not simplified, so `10**30*(log(2)+log(3)-log(6)) + 7` is simply wrong for `0.0`.
  - `numeric` mode: an exact key and an exact answer that are the same number are right under any rule, though a float reads their difference
    as noise: `cos(2*pi/7)+cos(4*pi/7)+cos(6*pi/7)+1/2` and `sqrt(2)+sqrt(3)-sqrt(5+2*sqrt(6))` are `0`, and `exp(-1000)` is not. A percent tolerance on a key that holds an integral, sum or limit that SymPy cannot solve is decided in floating point at once, not by a 60-digit read.
  - A key that SymPy cannot evaluate (an integral or sum it cannot decide) gives the error "the key could not be evaluated", not "Cannot convert expression to float".
  - A number below the smallest normal float (`1e-322`) is compared in full, as the other tiny numbers are: `1.001e-322` is no longer
    accepted for `1e-322` with no rule.
  - `set` mode uses the same rule for each pair of items.
  - `numeric` mode with no rule: the allowance is 1e-8 times the key, not 1e-8 times the larger of 1 and the key. For a key below 1 this is
    stricter: `-1.602e-19` no longer accepts `1.602e-19` or `0`, and `6.626e-34` no longer accepts `0` or `6.626e-35`. A key of `0` accepts only
    `0`, except that a sum of decimal numbers coming to zero (above) carries its noise: `0.1+0.2-0.3` is right for the key `0`, as it is in the other modes. Keys of size
    1 and above are graded as before. The imaginary part that `numeric` mode ignores (1e-9) is likewise scaled by the size of the
    value when that is below 1, so `1e-19*I` is no longer `0`.
  Tests: `tests/test_constants_and_range.py` (all fail before, except the checks that pin what stays right).
  Golden diff: one row, as above; the other 9,499 of 9,500 rows reproduce.
- **`numeric` mode grades a key that diverges as the infinity it stands for.** A `Sum`, `Integral` or `Limit` that reaches infinity is
  evaluated first, as in the other modes, so `Limit(x**2, x, oo)`, `Sum(n, (n, 1, oo))`, `Sum(1/n, (n, 1, oo))` and `Integral(x, (x, 0, oo))`
  with the answer `oo` are correct (they were an error or wrong), and any other answer is wrong. A key such as `Integral(1/x, (x, 1, oo))` with
  `tolerance: 5%` no longer keeps the page busy for minutes: a margin that is infinite, or that holds a `Sum`, `Integral` or `Limit` that SymPy
  cannot evaluate, is not evaluated to 60 digits, and the values decide in floating point. Convergent keys are graded as before, also those
  that SymPy cannot integrate in closed form (`Integral(x/(exp(x)-1), (x, 0, oo))` is `pi**2/6`; they are read numerically), and an integral
  whose integrand, at three large points that are not whole numbers, falls off faster than `1/x**1.5` is not integrated symbolically first (`Integral(exp(-x)*sin(x)**10, (x, 0, oo))` took 37 s). Tests:
  `tests/test_constants_and_range.py`. No golden row changes.
- **`numeric` mode, numbers beyond the range of a float.** (1) An absolute tolerance on a number of more than 15 digits that SymPy keeps
  finite but a float cannot hold (`1e400`, `10**400`) is compared exactly from the values as written, not from their 15-digit prints:
  `10**400 + 10**380` is wrong for the key `10**400` at `tolerance: 0` and `tolerance: 1` (and `2**1024 + 10**290` for `2**1024` at
  `tolerance: 1`), and right at `tolerance: 1e380`. (2) A value below the range of a float (`1e-400`, `1/factorial(200)`) is no longer turned
  into `0`: `1e-400` against `0` is wrong at `tolerance: 1%`, with significant figures and with no rule, right at an absolute tolerance of `1e-300`
  and, with `decplaces: 2`, right (both round to 0.00). (3) Unchanged and now written down: a number with an exponent above 10000 is not
  compared by tolerance, `decplaces` or `sigfigs`; it is right only when it equals the key to the 15 digits SymPy keeps of it (`1.001e20000`
  is wrong for `1e20000` at 1%). The exponent bound also keeps `exp(10**9)` and a tolerance of `1e999999999` from hanging the page. Tests:
  `tests/test_constants_and_range.py`. No golden row changes.

### Features

- **Agent approval of generated variants: a new level `approval: agent`.** Besides `required` (only decisions made by a person count, still
  the default) and `optional`, the level `agent` publishes a variant that a person or an agent approved. Every decision now records who made
  it: an agent's decision carries `by: agent`, the agent's name (`agent`) and a reason, which is required for approvals and rejections alike;
  all earlier decisions are a person's, keep their content hashes and their files, and are not rewritten. A person's decision on a variant
  always wins over an agent's: an agent cannot replace it, and a person's decision replaces an agent's. A changed question makes an agent
  decision stale, as it does a person's. The review tool has an agent path with no API key: `ctm-variants.py request.json --agent-export
  proposals.json` writes the proposals as JSON (values, model answer, worked solution, feedback, test results, earlier decisions), and
  `--agent NAME --decisions decisions.json` records one decision with a reason per variant through the same leased writer, so the
  approval files are never edited by hand; `--agent NAME --approve-again` is the bulk action "Approve again: changed, answers unchanged",
  recorded as the agent's. The review page marks agent decisions with the agent's name, date and reason, and can show only those, so a
  person can override them. The approval levels are checked in one place (`ctm_variants.history.APPROVAL_LEVELS`). The wrappers of math-exercise
  and ctm-stack and the settings schema of ctm-libs follow in their own changes. The pull request checklist gives a person a tick for a variant that an agent decided, and the bulk actions of the checklist and the review page leave those out; the strict check of pull requests follows the optional `"approval"` (`required` or `agent`) of `.github/ctm-variants.json`. In an agent session, `ctm-variants.py` refuses a plain decide request. No grading changes and no golden row changes. See
  `docs/agent-approval.md`. Tests: `tests/test_variants_agent_approval.py` (including a manifest written by the previous version,
  `tests/old_records_manifest.json`).

### Fixes

- **At `approval: agent`, "approved by an agent only" is a note, not a warning.** The level was chosen on purpose, so the message
  "N of N published variants were approved by an agent only" no longer counts as a warning, and a strict build (`ctm-assessment: strict: true`)
  no longer stops on it. `history.publication` now returns `notes` (information only) beside `warnings`; the ctm-stack card result carries the
  notes too, and the strict check of pull requests prints them under `notes`. At `required` the warning stays, because those variants are
  left out, and the other warnings (too few approved variants, unapproved variants shown in optional or review mode) are unchanged.
  Tests: `tests/test_variants_agent_approval.py`.
- **The README links to the new documentation site** (documentation only, no change to the code). The README points to the new documentation (draft).
- **Calls that cost far more than their size are held back, no golden row changes.** Only `factorial`, `factorial2`, `gamma`, `fibonacci` and
  `lucas` are sized by the number of bits of their value (so `factorial(20000)` and `20000*factorial(19999)` are still the same number). The
  others are sized by what they cost: `binomial(n, k)` and `rf(x, k)`, `ff(x, k)` by the smaller of `k` and `n - k` (or by `k`), so
  `binomial(20000, 2)` is `199990000` and `rf(10001, 2)` is `10001*10002`, and they are not built when that is above 10000
  (`binomial(300000, 150000)` took 7 to 18 seconds), or when their value would have more than about 400,000 bits (`binomial(10**20, 9999)` takes 1.6 seconds, `binomial(10**100, 9999)` 20); `harmonic`, `subfactorial`, `catalan` and `polygamma` by their argument, held above
  10000; `bell`, `uppergamma` and `lowergamma` held above 1000 (`bell(9999)` does not finish). The exponent of `exp` or `E**` is expanded
  before it is sized (`exp(1e6*(log(1.000001) + 1))`). Tests: `tests/test_constants_and_range.py`.
- **The question tests of a `.qmd` file find the bare fence ```` ```math-exercise ````** that the filter renders, as well as ```` ```{.math-exercise} ````
  and the older ```` ```{math-exercise} ````. Before, an exercise written with the bare fence was rendered and graded but its `#| tests:` never ran
  from `question-tests.py lesson.qmd`. Only the bare word `math-exercise` counts (as for Pandoc, ```` ```math-exercise-notes ```` and
  ```` ```math-exercise extra ```` are not exercises). Test: `tests/test_authored.py`.

- **A card-level Python check that rejects an answer now shows its message to the student, no golden row changes.** On a STACK card
  graded with SymPy, a check written for the whole card that returns `{"valid": False, "feedback": "..."}` gave the student only "Check
  the input and try again.", because the card shows the feedback of response trees and of inputs but ignores the top-level `feedback`
  of the result. The engine now also fills the `checker` response tree with the message (escaped), which the card shows in the
  `[[feedback:checker]]` place of the question, or in the result box when the question has no such place. No input is marked invalid.
  Tests: `tests/stack/test_python_checker.py` (the card-level tests fail before; the test of the response-tree check passes before and after).

## 0.14.0 (Unreleased)

### Grading changes

- **GR-INF: infinity in typed answers: `oo`, `inf` and `-oo` are graded as themselves in every mode; one golden row changes (`math_exercise/requests-supplement` `003c31fb9902bd60`, equivalent mode, answer `inf` for the key `oo`: wrong 0.0 before, correct 1.0 now).** The in-page input
  help lists `oo` and `inf`, but the answer `oo` for the expected `oo` was marked wrong in `equivalent`, `exact`, `numeric` and `set` modes
  (the difference of two infinities is not a number), and `numeric` mode accepted `1` for an expected `oo` and `oo` for `-oo` (the
  comparison `inf <= 1e-8 * inf` held). Now, when the usual test (the difference is zero, or a float comparison) cannot decide because an
  infinity is involved, the two answers are compared as SymPy evaluates them: `oo`, `inf` and `-oo` equal only themselves, and so does `zoo`
  (`1/0` is accepted for the key `zoo`); SymPy's evaluated forms count as the same value (`2*oo`, `oo + 1` and `exp(oo)` are `oo`); `oo - oo`
  (nan) is never accepted. A `Sum`, `Integral` or `Limit` whose bound is `oo` is still graded by its value, as before (`Sum(1/2**n, (n, 0, oo))`
  equals `2`; a key that diverges, such as `Limit(x**2, x, oo)`, `Sum(n, (n, 1, oo))` or `Integral(x, (x, 0, oo))`, is evaluated first and equals `oo`).
  An answer with a free variable is accepted only in the same written form (`x + oo` for `oo + x`, not `oo*x + oo` for `oo*(x + 1)`). A matrix
  is graded by the usual test only. The `reject` and `form` rules apply to `oo` as to any answer. In `numeric` mode a number beyond the
  range of a float (`1e400`, `2**2000`, `1.8e308`) is compared in SymPy too, by the same tolerance (absolute or in percent), `decplaces` and
  `sigfigs` rules as other numbers: it equals itself, and `1.79e308` is within 1% of `1.8e308`, but not `1`, `1e308` or `oo`.
  Tests: `tests/test_infinity.py` (the infinity tests fail before; the `Sum`, `Integral` and `Limit` tests with a value pass before and after).
- **`assess_basis` does not double the article.** `space_name="the plane"` gave "the the plane" in the feedback, because the sentences add
  "the". A leading "the", "a" or "an" of the name is dropped. Test: `tests/test_matrix.py`.

## 0.13.0 (Unreleased)

### Grading changes

- **The power of a trigonometric function is refused, no golden row changes.** The admission (`admission.js` and its
  Python mirror in `student_input.py`) refuses `sin^2(x)`, `sin^-2(x)`, `2sin^2(x)` and `sin^y(x)` (a trigonometric name, a `^`, and then a
  bare group or a call) with the message "You cannot take a power of a trig function by writing sin^. The square of the value of \(\sin(x)\)
  is typed in as sin(x)^2.  The inverse of \(\sin(x)\) is written asin(x) and not \(\sin^{-1}(x)\) .", one message for each name, in every
  `insertstars` mode. Before, the modes that split a name into letters (2, 5 and 7) admitted `sin^2(x)` as the product `s*i*n^2*x` and the
  answer was graded and penalised. The names are the trigonometric functions of the security map (`TRIG_FUNCTIONS`). The message follows
  the messages about missing stars and spaces and comes before the message about a space after a trigonometric function. Texts in which the
  group is followed by an operator that takes it as an operand (`sin^2(x)/y`, `sin^2(x)^2`, `sin^2(x)*y`) are not flagged, as before. Three
  differences in the star filters that the comparison with the PHP validation found are fixed with it: a space before a sign that follows `^`,
  `**` or `not` (`a^ -2b`) and a space at the start of the text (` 2b`; not the space that follows the `=` of an equivalence reasoning line, `= 10h`, which stays a space that a star has seen, as STACK reads it: `tests/stack/test_equiv_admission.py`) are not spaces between two terms, and whitespace between a number and a
  list (`3 [1]`, `b/3 [1]`) is a fixed space (it was admitted as `3[1]` in the modes that accept no spaces). The statement of
  "Limits that the engine's grammar keeps" in the batch-2 entry below ("a power of a trigonometric function is not refused by the admission
  itself") no longer holds. Tests: `tests/stack/test_trig_power.py` (495 cases in Python and JavaScript; 157 of the first 463 fail on the admission
  of this version's parent). The Python reader answers the learners of `cas: sympy` cards, so the texts that only the extended grammar reads
  (`sin**2(x)`, `not sin^2(x)`, `sin^y(x)^2`, `sin^y(x) and z`, ...) now go through it as well (all but the factorial, which its grammar has no
  token for), and an index after the name (`sin[1]^2(x)`) is a case of both readers. ctm-stack compares the Python reader with PHP over the
  sweep of answers in every mode (`tests/native/test_php_parity_inputs.py`).

- **Wording only.** The comments, docstrings, tests and notes that described how the native code treats the names of
  question variables, feedback variables and answers now say only what the native code does (`engine.py`, `student_input.py`,
  `tools/stack_native/check_validation.py`, `tools/stack_native/validation.php`, `tests/stack/test_forbidden_variables.py`,
  `tests/stack/test_nested_collections.py`, `docs/api.md`, `docs/goldens.md`, `README.md` and this file). No behaviour changes.

- **Equivalence reasoning input (`equiv`), no golden row changes:** `admitEquiv` in the shared admission (`admission.js`): the lines of the
  response of STACK's equiv input, each admitted as an algebraic answer of the input, with `= expression`, `let name = value`, `+-` (the
  operator `#pm#`, on these lines only) and, with `comments`, a text in double quotes limited to plain characters; limits of 32768 characters, 200
  lines and 200 characters per comment; docs/shared-admission.md lists the differences from STACK. The importer reads the input type `equiv` for
  the native engine (`EQUIV_TYPES`; options `hideanswer`, `allowempty`, `nounits`, `hideequiv`, `hidedomain`, `firstline`, `comments`, `assume_pos`,
  `assume_real`, `calculus`, `checkvars`, `align`, `monospace`; `consolidatesubscripts` and `manualgraded:true` stop the build). Tests:
  `tests/stack/test_equiv_admission.py` with `tests/stack/data/php-equiv-admission.json.gz` (the verdicts of STACK's PHP class) and
  `tools/mutate_equiv_admission.py` (the mutation check). A text in quotes inside an expression, a number in scientific notation and `= let ...`
  are refused (STACK refuses the last two, and cannot grade the first); the golden file was written again and the test
  lists the line that this admission accepts and STACK refuses (an operator word without an operand); the trigonometric power, which this admission accepted when the entry was written, is refused on a line since the entry on the power of a trigonometric function above (the golden file was written again: eight rows).
  A further case: a call of a function of Maxima's string library in an expression (`x+ascii(65)=0`, `x=ascii(92)`) is refused with the same
  reason (a text in an expression is a comment that is not on a line of its own); the mutation script counts its equivalent mutants apart
  from the killed ones (48 mutants, 46 killed, 2 equivalent).

- **PHP-9 (STACK PHP parity, batch 9): information items, no golden row changes.** The native import (`import_xml(..., native=True)`) reads a
  question with no input and no response tree (a STACK information item) instead of refusing it with "requires unique inputs" and
  "requires response trees". Only that empty case is read: a tree with no input, an input with no tree and a block checker with no input are still
  refused with the same messages, by the native import too. The other importers refuse an information item as before
  (`tests/stack/test_importer.py::InformationItemTests`, 5 tests: one fails on the importer of batch 8 (the information item is read); the
  others pin the refusals that stay, and two of them fail on a version of this change that read a tree without input). `admission.js` is unchanged.

- **Drag-and-drop input (Parsons, grouping, matching), no golden row changes:** `ctm_checkers.parsons` (standard library only, in the
  base wheel, so math-exercise pages carry it without the STACK engine): the strict reader of the learner's JSON
  (`read_answer`, the vectors of ctm-libs' `tests/parsons-vectors.json`), Python ports of STACK's `parsons_answer`, `match_answer`,
  `group_answer`, `parsons_decode`, `match_decode`, `parsons_encode`, `proof_flatten`, `proof_normal`, `proof_validatep`,
  `proof_keys_sub`, `proof_keys_int`, `proof_alternatives`, `proof_assessment` (Damerau-Levenshtein with the swap actions),
  `proof_assessment_dag` and the matchlib helpers (`match_transpose`, `match_column_set`, `match_row_set`, `match_set_column`,
  `match_set_row`), and `check`, the checker of math-exercise's input (docs/parsons.md; the page call `parsons.check`).
  The ports were cross-tested against Maxima running STACK's own `proof.mac`, `prooflib.mac` and `matchlib.mac` at the STACK pin
  on 10702 generated cases (`tools/parsons_crosstest.py`, with a key used more than once, an `opt()` on top, step numbers that index no
  step and decoders given other inputs' shapes; every case gave the same text; recorded in `tests/parsons/golden.json.gz` and
  replayed by `tests/test_parsons.py` in every run; the manual workflow `native-stack.yml` re-runs it against Maxima). The importer
  reads the input type `parsons` for the native engine (`PARSONS_TYPES`; options `hideanswer` and `allowempty`).
  `check` honours the input's `clone` option (every item may be used any number of times: repeated keys in the learner's list and in
  a grouping's model answer; the request's `parsons.clone`), and the `#| tests:` of such a question build the widget's own state
  (`available` holds every key). The decoders and `proof_keys_sub` follow Maxima on the points the cross-test covers: a repeated key
  is decoded, a step number of 0, below 0 or past the end is an error (not Python's wrap-round), an `opt()` on top gives
  `[inner, nullproof]` in `proof_alternatives` (and is refused as an answer by `check`). They differ from Maxima on malformed JSON that no
  host produces: they refuse an extra object key, a missing `available` and a missing or negative timestamp, and they decode the wrapped log form
  `[[{...},1]]` that Maxima's decoders refuse; malformed arguments (a step that is neither a number, a key nor a proof; a cell that is not a text) are a `ValueError`.
  Without `clone` a key used twice in an ordering answer is an error, as it is in a grouping's; with `clone` the grading of an ordering is
  bounded (the items placed times the steps of all alternatives, at most 1 000 000) and an arrangement over it is an error that asks for
  fewer copies.

- **PHP-8 (STACK PHP parity, batch 8): the units input, no golden row changes.** The importer reads the input type `units` for the native
  engine (`UNITS_TYPES`; `EXTRA_OPTIONS["units"]` is `stack_units_input::$extraoptions`; the options the engine applies are `hideanswer`,
  `allowempty` (refused by the compiler as for the other number inputs), `negpow`, `mindp`, `maxdp`, `minsf`, `maxsf`, `align` and
  `monospace`; `simp`, `validator`, `feedback`, `consolidatesubscripts` and `manualgraded:true` stop the build with their name) and the
  answer tests `Units`, `UnitsStrict`, `UnitsAbsolute`, `UnitsStrictAbsolute`, `UnitsRelative` and `UnitsStrictRelative`
  (`NATIVE_TESTS`). The shared admission (`admission.js`, `admitExpression` options `units` and `xMultiplication`) reads an answer of a
  units input as STACK's student filters do: the units (`stack_units_data.py`, read from `casstring.units.class.php` by
  `tools/stack_native/stack_input_data.py --check`, with `admission-data.json` carrying them) are readable and kept whole by the filter 410,
  a unit that is written with another case or spelling gets STACK's two messages (`unitssynonym`, `unknownUnitsCase`), and the filter 210
  (the letter x used as a multiplication sign, `523.2 x 10^2 m`) is applied as the parsed answer shows it (a product nests to the right and
  a division to the left; the filter stops at the first thing it marks). It is compared with the unmodified PHP classes in ctm-stack
  (`tests/native/test_php_parity_units.py`) and, in this repository, against the rows of `tests/stack/data/php-units-admission.json.gz`
  (`tests/stack/test_units_admission.py`). The default boundary is unchanged: neither option is set outside a units input.
  Known difference, recorded in the tests: where the mode does not accept spaces (`insertstars` 1 and 2) and an invalid answer has a fixed space, STACK's security check does not look inside the product that the space marked invalid, so it says less than the shared parser, which also reports the unit or the name inside that product (the answer is invalid in both; only the text differs).
  Follow-up fixes: (1) the message of the filter 210 now reaches a valid answer: when the filter 410 splits the name `x10` (`insertstars` 2 and 5)
  the answer stays valid, and `admitExpression` carries the message as `notice` on the admitted result (its `feedback` stays empty), as STACK shows it with
  the interpretation of the valid answer; the golden rows hold it and the tests compare the messages of valid rows too. (2) A name that ends in digits and is followed
  by a number that starts with the decimal point (`ms0.5`, `ab2.5`, `x2.5`, `a1.5b`, `f1.5(x)`) is no decimal number, for every input and not only a units input:
  in the modes that split the name (2 and 5) the answer was accepted and the last digit and the point were made one number (`m*s*0.5` where STACK has
  `m*s*0*.5`). Listed difference of verdicts: where the mode inserts stars (`insertstars` 1, 2, 4 and 5) STACK accepts `x2.5` (`x2*.5`) and the shared
  parser refuses it with "Unexpected trailing text"; where the mode does not insert stars (0 and 3) both refuse, and the message is STACK's ("You seem to be
  missing * characters. Perhaps you meant to type x2*.5."; it was the trailing text there too). The golden file moved 24 rows from `skipped` to the compared rows. (3) The golden file lists the rows that it skips (`skipped`: STACK accepts
  and the grammar refuses, or both refuse and the text differs, with what each side said) and its tests check that the native admission refuses every one:
  a row that STACK refuses and the native admission accepts is never skipped. The file is produced by `python tests/native/test_php_parity_units.py FILE`
  of ctm-stack (the units' tests: `tests/stack/test_units_admission.py`).
  The message of the free text input that STACK would grade by hand now says that `manualgraded:false` has the input graded automatically.

- **PHP-7 (STACK PHP parity, batch 7), no golden row changes:** the importer reads the input types `freetext`, `singlechar`,
  `textarea`, `notes` and `varmatrix` for the native engine (`TEXT_TYPES`, `NATIVE_INPUT_TYPES`), with the options that STACK
  gives them (`EXTRA_OPTIONS`); `NATIVE_OPTIONS` lists the ones the native engine applies (`hideanswer`, `allowempty`, `nounits`,
  and `align` and `monospace`, which are accepted and cosmetic as for the algebraic input; `allowempty` is not applied by the single
  character input and is refused there, as the compiler refuses it). The others (`validator`, `simp`, `checkvars`, ...) stop the
  import as before. `manualgraded`: a free text is graded by hand by default (`freetext.class.php`; a question with
  such an input is not graded by the engine), so a free text whose `manualgraded` is not given, or is true, stops the import with the
  `manualgraded` refusal that any input has when the option is true; an explicit `manualgraded:false` is accepted on every input type that
  has the option (it is the default there, and is not stored). The SymPy engine still refuses all five types.
  `admission.js` takes an opt-in option `extended` (the default boundary is byte for byte the same, and `student_input.py` is
  still its oracle): relations (`<`, `>`, `<=`, `>=`, `#`, not chained), the postfix `!` and `!!`, strings in double quotes, and
  calls of names that a student may call (`isCallable`, the same word lists as before); the tree of such an answer carries the
  new node kinds `compare`, `postfix` and `string`. The native engine passes it. Test: `tests/stack/test_importer.py`
  (`NativeTextInputTests`), `tests/stack/test_shared_admission.py` (`test_the_extended_grammar_is_opt_in_...`); the canonical text of an extended answer keeps the brackets of `(a<b)<c`
  and `(a=b)=c` and is read back as the same tree (`test_the_canonical_text_of_an_extended_answer_is_read_back_as_the_same_tree`).
  `tools/golden.py` and `tools/golden_stack.py` no longer name the retired `record` command.

- **PHP-6 (STACK PHP parity, batch 6), no golden row changes:** the first node of a response tree is the one node that no
  branch of another node leads to (`questiontype.php:380-402`), not the node named 0: a tree whose nodes are named 1, 2, ...
  (a library that deleted its first node) imports, and the SymPy engine and the plan check start there. A tree with no such
  node (a cycle through every node) or with several is still refused, with a message that says which.

- **PHP-6 (STACK PHP parity, batch 6), no golden row changes:** an input's `allowwords` is read as STACK reads it
  (`cassecurity.class.php`: `list_to_map` expansion, `is_allowed_to_call`, `is_allowed_to_read`, `get_case_variants`, and
  filter 402 does not split an allowed word). It was refused before; it now imports (`allowwords` in the model, optional list
  of strings in the plan) and the SymPy engine and the shared admission (`admission.js`, option `allowedWords`) apply it.
  Limit: an allowed word used as a function call is still refused where the grammar itself rejects the function name.

- **Security fixes for the PHP-6 admission, no golden row changes:** a function that STACK's security map marks forbidden (`f`,
  `stack_forbidden_data.FORBIDDEN_FUNCTIONS`, 486 names) is never callable by a student, not even when an input allows the word
  (`is_allowed_to_call`; `isCallable` in `admission.js` and `_callable` in `student_input.py`). An allowed word that names a
  function or a variable that the native engine never runs (`stack/unsafe_words.py`, written by ctm-stack's
  `scripts/native-unsafe-symbols.mjs`) stops the import (`unsafe_allowed_words`, also in `validate_plan`) and is ignored at
  admission in Python and in JavaScript (`isUnsafeWord`); the words of a keyword list that are in that list are ignored too.
  The admission data (`admission-data.json`) carries both lists. Comment wording changes in `student_input.py` and `admission.js`.

- **Security fixes for the PHP-6 admission, second part, no golden row changes:** the names that an input's `allowwords` can never unlock
  (`stack/unsafe_words.py`, `admission-data.json`) now include the functions of the security map that change the Maxima context
  (`stack_linear_algebra_declare`, `stack_unit_si_declare`, `stack_chemistry_declare`, `stack_matrix_col`, `stack_reset_vars`,
  `stack_include`, `stack_include_contrib`) and the library functions that set state outside the question block (the unit
  functions, `make_complexJ`, `make_multsgn`, `make_logic`, `make_arccos`, `stack_disp_fractions`, `stack_matrix_disp`,
  `texput_decimal`, `texput_scientificnotation`). The list is generated from ctm-stack's compiler; the page script and the wheel
  are rebuilt.

- **PHP-5 (STACK PHP parity, batch 5), no golden row changes:**
  - `import_question(..., native=True)` accepts the input types `dropdown`, `checkbox`, `radio` and `boolean`, and the options
    of a numerical input that the native engine now applies (`mindp`, `maxdp`, `minsf`, `maxsf`, `intnum`, `floatnum`,
    `rationalnum`, `realnum`, `novars`, `hideanswer`, `allowempty` and, for the choice inputs, the display option of the
    teacher's list). STACK's own checks of an option (`validate_extra_options`: an integer where one is wanted, `mindp`
    not above `maxdp`, `dp` and `sf` together) give its messages. An option that the engine does not apply still stops the
    build with a message. The model of a choice input carries `choice: {display, notanswered}`.
  - The nine modes of `insertstars` (0 to 7) follow `stack_input_factory::convert_legacy_insert_stars` and STACK's filters
    402, 403, 406, 407 and 410 (the stars that STACK inserts), 030 (a trigonometric function before a space), 990, 991 and 999
    (what a mode lets through) and the security check that skips the products those mark invalid. The admission of the
    shared JavaScript (`admission.js`) and the Python reference (`student_input.fix_stars`) agree on every vector of
    `tests/stack/test_shared_admission.py`, which now runs the eight modes. A mode 0 answer that needs a star is refused
    with STACK's own message ("You seem to be missing * characters. Perhaps you meant to type 2*x."). The data of the
    protected variables and functions that the filters need is generated from STACK's security map
    (`tools/stack_native/stack_input_data.py`: `PROTECTED_VARIABLES`, `PROTECTED_FUNCTIONS`). A call of an unknown name
    of three letters or more is "Forbidden function: name." Limits that the engine's grammar keeps: a call of a function the
    grammar does not know (`f(x)`) is still refused outside the modes that read it as a product (6 and 7), and a power of
    a trigonometric function (`cos^2 x`, STACK's filter 025) is not refused by the admission itself.
  - Follow-up fixes: the identifiers that the star filters do not split are generated into `stack_protected_data.py` (`stack_data.py`
    is unchanged, as the check of the 4.14 migration requires). Identifiers are read as STACK's lexer reads them
    (`[%_A-Za-z][%_A-Za-z0-9]*`, so `x%pi` is one name and `%pix` is `%pi*x` in the modes that split names); a list, a set or a
    closing bracket followed by a name, a number or `{` is a product (`[1]x`, `{1}x`), a number before `[` too, and a space
    after `]` or `}` before a name makes a fixed space, but a list or set followed by `(` is kept as written. A choice word
    with an argument (`latex:x`) is no option, as STACK switches on the whole option text. The Python
    `numerical_messages`, `decimal_digits` and `is_integer_answer` are used by no engine (the browser engine has its own); they are the
    reference for the comparison with PHP.
  - `student_input.decimal_digits`, `is_integer_answer` and `numerical_messages` are the port of `get_decimal_digits`,
    `is_int` and the accuracy part of `validation_display`; `tests/stack/data/php-numerical-options.json.gz` records what
    STACK prints for 2772 answers and option sets (`tests/stack/test_numerical_options.py`).
  The golden tables reproduce unchanged (`tools/golden.py verify --adapter src`). Tests: `tests/stack/test_importer.py`,
  `test_shared_admission.py`, `test_numerical_options.py`; the comparison with STACK's PHP over generated answers is in
  ctm-stack (`tests/native/test_php_parity_inputs.py`).
- **PHP-4 (STACK PHP parity, batch 4), no grading change:** `import_question(..., native=True)` accepts
  `feedbackstyle` 0 (formative), 2 (compact) and 3 (symbolic) of a response tree and carries it as `feedbackstyle` in
  the prt model; the key is absent for style 1, so no existing model or golden row changes. Without `native=True`
  a style other than 1 is still refused. The native engine renders the symbol of the score for 2 and 3. Test:
  `tests/stack/test_importer.py`.
- **PHP-3 (STACK PHP parity, batch 3), no grading change:** `import_question(..., native=True)`
  accepts the answer tests whose result the native engine now computes as STACK's
  `stack_ans_test_controller` does (`Diff`, `Int`, `Antidiff`, `AddConst`, `CasEqual`,
  `AlgEquivNouns`, `EqualComAssRules`, `SubstEquiv`, `SysEquiv`, `Expanded`, `PartFrac`,
  `CompSquare`, `PropLogic`, `Equiv`, `EquivFirst`, `GT`, `GTE`, `SigFigsStrict`,
  `NumSigFigs`, `NumDecPlacesWrong`, `String`, `StringSloppy`, `Levenshtein`, `SRegExp`) and
  keeps a branch-specific penalty (`prt.class.php`: a number as written after
  `fix_approximate_thirds`, any other text as a CAS expression). Without `native=True`
  both are still refused, so no golden row changes. A penalty is a number when PHP's `is_numeric` says so (ASCII
  digits and blanks only; an Arabic-Indic digit is text, so a CAS expression). `Validator` stays unsupported because it
  applies a function that the teacher names. Test: `tests/stack/test_importer.py`.
- **PHP-2 (STACK PHP parity, batch 2), no grading change:** a question-test input
  written `RAW:text` is the student's text unchanged for the native engine (a
  computed test input of STACK goes through `stack_dispvalue`, so `17.50` is
  written `17.5`); the importer without `native=True` reads the text after the
  prefix. `examples/stack/numerical-measurement.xml` uses it for its `17.50`
  input. Test: `tests/stack/test_importer.py`.
- **PHP-1 (STACK PHP parity, batch 1):** the STACK engine follows STACK's PHP
  (commit 3338304) where it differed silently. Forbidden words are the exact,
  case sensitive identifiers of `stack_cas_security::list_to_map`: `[[BASIC-ALGEBRA]]`,
  `[[BASIC-TRIG]]`, `[[BASIC-CALCULUS]]` and `[[BASIC-MATRIX]]` stand for their
  function lists, `int` also forbids `integrate`, an operator can be
  forbidden ("Forbidden operator: +."; STACK also counts `(` and `)` for a
  call or a bracketed group, `[` and `]` for a list or an index, `{` and `}`
  for a set and `,` for a call, list or set of more than one item, lists them
  before the other operators, and the answer is refused when the input forbids
  one of them: forbidden words `(, )` refuse `2*(x+1)` and `sin(x)`, not
  `x^2+3*x`; tested against STACK's own PHP) and a function is named
  ("Forbidden function: sin."); before, the match was case insensitive and
  only for words. Question tests compare as `stack_question_test_result`: an
  empty expected penalty is the question's penalty (default 0.1), -1 for a
  score or penalty ignores it, scores and penalties are fixed to a continued
  fraction of accuracy 4 and rounded to 3 places, `[`/`]`/`(`/`)` in the
  expected note anchor as in `test_answer_note`; a missing expected score is
  not zero; a test whose inputs are all empty and whose expected notes are all
  NULL does not pass (`emptytestcase`); the question penalty and an expected
  penalty near a third are stored as 0.3333333 and 0.6666667
  (`fix_approximate_thirds`). The importer reads mustverify as 1 and showvalidation as 1 when
  absent. The importer option `native=True` (used by ctm-stack) reads the
  question and input options of the native engine; the SymPy engine keeps
  refusing them. Tests: `tests/stack/test_forbidden.py`, `test_qtest.py`,
  `test_importer.py`. Golden diff: 56 rows changed, none added or removed:
  4 forbidden-operator verdicts (bodmas.xml), 1 case-sensitive forbidden word
  (`input-rules.xml`, `sin(x)` is allowed by the word `SIN` as in STACK) and
  51 question-test rows.

### CI and tools

- **The question tests and the native variants producer find `{.math-exercise}` blocks as well as `{math-exercise}`** (no grading change).
  math-exercise accepts the dot form, which every Quarto leaves for filters, while newer Quarto reads the older form's name as the language
  `math` and sends the page to Jupyter. `ctm_checkers.math_exercise.authored` (the `question-tests.py` runner) takes ` ```{.math-exercise}`
  (the class may come with other attributes in any order, as in the filter: `{#q .math-exercise}`, `{.exam .math-exercise key=value}`; fences of
  more than three backticks, tildes and a space after the fence are found too) and ` ```{math-exercise}`; the producer's source discovery
  takes a code block with the class `math-exercise` or `{math-exercise}`. Tests: `tests/test_authored.py`, `tests/test_variants_producer.py`.
  The built wheels and `ctm-checkers.js` are rebuilt.

- The legacy golden replay was retired after the consolidation (the nightly step of `Tests`, the step of `Pyodide`, the
  legacy adapter and the commands that only it served in `tools/golden.py`). The golden tables are still verified with the
  built wheels, and the mutation tests still run nightly.

### Notices

- **`NOTICE`** lists what ctm-checkers took from other projects (STACK's Maxima proof and matching libraries, its PHP and JSON data, its sample
  questions and test fixtures, recorded output of STACK and Maxima) with the upstream file, copyright line, licence statement and pinned
  commit. `ctm_checkers/parsons/proof.py` and `match.py` carry the upstream copyright lines (Chris Sangwin 2023, Salvatore Mercuri 2024), name the
  ported files and the pin, and state that the ports are AGPL-3.0-or-later. No behaviour changes; the wheels are rebuilt because the two
  module headers are in them. `tests/test_notices.py` keeps the headers and the NOTICE in step.
- **Everything is AGPL-3.0-or-later** (decision of AC). The headers of `stack_*_data.py`, `qtest.py`, `forbidden.py` and `admission.js` carry
  `SPDX-License-Identifier: AGPL-3.0-or-later` and no longer speak of a combination "under section 13 of both licences"; they keep STACK's
  copyright, the pin and the source files. The STACK wheel's licence is `AGPL-3.0-or-later` (it was `AGPL-3.0-or-later AND GPL-3.0-or-later`;
  the GPL classifier is gone) and it still holds STACK's licence text as an attribution. `tools/stack_native/stack_input_data.py` writes the new
  headers (`--check` agrees). `_extensions/ctm-checkers/` now also holds `LICENSE`, `NOTICE` and `GPL-3.0-STACK.txt`, because `quarto add` copies
  only that folder; each wheel holds `LICENSE` and `NOTICE` in its dist-info. The wheels and both page scripts are rebuilt
  (`python tools/build.py`; a rebuild from nothing gives the same bytes).
- **Header wording follows each upstream file.** `stack_data.py`, `stack_forbidden_data.py` and `stack_protected_data.py` come from STACK's JSON
  files, which have no header: their headers now quote STACK's Readme ("Licensed under the GNU General Public, License Version 3.") as NOTICE
  does; `stack_units_data.py` comes from a PHP file and says what its header says ("version 3 ... or any later version").
- `tools/stack_native/check_reference_migration.py` (the check of the 4.14 migration, a step of `native-stack.yml`) compared the whole text of
  `stack_data.py` with its text before the migration; the new licence header made that fail. It now compares the data from `STACK_COMMIT` on
  (only the commit differs there) and requires that the header names the pinned commit.
- Where an upstream file has no header, the headers of `admission.js`, the STACK page script (`tools/build.py`) and `README.md` no longer say that STACK
  "states GPL version 3 or later": they name STACK's Readme (GPL Version 3) or point to NOTICE. `docs/shared-admission.md` also says what a tab in a
  comment line and a C1 control or no-break space do (they refuse only their line; tested).
- `docs/shared-admission.md` states what the equivalence admission does with a tab: trimmed at the ends of a line, a refused line inside one
  (`tests/stack/test_equiv_admission.py` pins it).

## 0.12.0 (Unreleased)

### Grading changes

- **Numeric tolerance decided exactly:** in `numeric` mode a tolerance is now
  inclusive on both sides of the key, decided exactly: the answer and the key
  are parsed again with decimal literals as rationals (1.1 is 11/10) and
  compared with the tolerance as written, absolute or a percentage of the
  key; an irrational difference is compared at 60 digits. In binary floating
  point `1.1 - 1` is `0.10000000000000009`, so `1.1` was wrong and `0.9`
  correct for key 1 and tolerance 0.1. A first version read values at 15
  significant digits, which loosened keys of more than 15 digits; the exact
  comparison replaces it. Literals of more
  than 64 digits or exponents, and values that are not finite real numbers,
  keep the floating-point comparison. `compute_key` follows the same rule.
  Test: `tests/test_tolerance_boundary.py`. Golden diff: no row changes;
  9,500 of 9,500 rows reproduce.

### Security

- **Learner answers are admitted by token, never evaluated:** see
  "Admission" in docs/api.md. Before, only `__` was refused, so an answer
  box could run `eval`, `getattr`, string literals and attribute access in
  the grading interpreter, also in exam builds. Verdicts are unchanged: all
  619 distinct learner strings of the golden tables and the umbrella's parity
  answers are admitted, and the 9,500 golden rows reproduce. The text checked
  is the stripped text that parse_expr evaluates, and text that does not
  tokenize is refused: a first version let Python through with one leading
  control character (`\x0b`). Not addressed:
  answers whose evaluation is slow (`9^9^9^9`); the page's Stop ends such a
  check. Test: `tests/test_learner_admission.py`.

- **Generated mathematics:** `parse_math` accepts `ln` as the natural
  logarithm, and `bind_data` reads `e` in a generated given as Euler's number,
  also where the exercise declares `e` as a variable for learners. A model
  writing `x^2*ln(x)` or `x0 = e` for a logarithms exercise was rejected.
- **Generated keys:** in `numeric` mode `compute_key` compares the model's
  answer with the computed key under the field's tolerance, decimal places or
  significant figures (passed in the request). Before, a rounded answer such
  as 0.61 for 6.0/9.81 was rejected even in a field with 2 % tolerance.
- **Givens:** `check_custom`, `bind_data` and the declarative runner accept an
  exercise's `givens` (`name = expression` lines in the restricted grammar) and
  build the exact question context from them, so a custom checker can read its
  data without variants.

- **Similar problems:** add `math_exercise.bind_data` (also a browser call).
  It binds model-proposed givens to the number and expression variables that
  an authored custom checker declares open to generation, through the
  restricted generated-mathematics grammar and the exact-value codec, keeping
  each value's kind and the original Symbols. math-exercise's `similar-data`
  uses it so a generated problem can change the givens of a custom-checked
  exercise (for example the function and point of a tangent problem).
  Existing verdicts and grading goldens are unchanged.

- **M4d:** add the result-only `stack.test-results` endpoint. Native backends
  resolve authored answers and run their actual grader, then pass results to
  the existing common declarative expectation verifier. The endpoint never
  evaluates expressions, instantiates questions or grades mathematics.
  Existing verdicts and grading goldens are unchanged.

- **M4a input admission:** add a pin-bound, synchronous JavaScript expression
  admission API to the STACK payload and actual wheel resources. Node and
  browser workers use the same implementation for Unicode/text rules, the
  bounded grammar, diagnostics and canonical written tree. Python remains
  the active grader and conformance oracle in this slice; no grading golden
  rows change. CAS/input-option validation and backend adoption are separate.
  See `docs/shared-admission.md` and the dedicated Node/browser CI evidence.

- **Native reference / M4a:** align input-security data, official fixtures,
  native oracle and the 35-question corpus with STACK 4.14.0 (`3338304`), the
  source-loaded library of runtime-v3. Input data and all 2,303 fixture rows
  are unchanged. Corpus XML updates carry upstream metadata only; teaching
  corrections are preserved. Existing grading goldens are retained and
  replayed. Prepared backend metadata now reports the new exact STACK pin;
  source-bound variant hashes require the ordinary review process again.

### Grading changes

- **H1 / step 6:** STACK `checker:` uses `core/custom.py` and the common
  `check(response, symbols)` contract, including scores, named matrix
  assessment, explicit invalid attempts and author-error envelopes. Its
  implicit response tree is weighted by `checker-value` (default 1).
  `PythonChecker` nodes call `check` as a predicate or a shared matrix library
  predicate. The API-v1 registry and value module retire without aliases.
  Declarative tests run through the real grader for every variant.
  Publication rechecks the assigned `n`, `id` and `hash` under the same
  per-seed deadline before writing review decisions.
  Library predicates use the same text-only continuation, including named
  matrix assessments. Canonical printing preserves admitted flat expressions
  without widening learner admission limits.
  Tests: `tests/stack/test_python_checker.py`, `test_python_basis.py`,
  `tests/test_custom_core.py` and the source-bound variant tests.
  Golden diff against C6v: **59 rows changed, none added or removed; no
  existing validation verdict or numeric score changes**. The changes remove
  API-v1 source descriptors, add the implicit checker tree and its feedback,
  and update the source-bound card hashes. Historical row identities remain
  intact for direct comparison.

  | Table | Changed | Added | Removed |
  |---|---|---|---|
  | `stack/questions-course.jsonl` | 4 | 0 | 0 |
  | `stack/questions-project.jsonl` | 55 | 0 | 0 |

## 0.11.0 (Unreleased)

- **Authoring:** reject cross-scope question/input/feedback names before STACK
  production preparation, with source and scope diagnostics; legacy grading
  and explicit inert diagnostic previews remain unchanged.

- **C6 / step 6:** additive API 1.1, a JSON-only `stack.cli prepare`
  interface for the Lua-owned card shell, origin-aware author envelopes and
  structured presentation messages. API-1 math consumers remain compatible.
  The previous `render` command stays for the documentation-site transition.
  Its string error remains intact; typed metadata is additive `errorDetail`.
  Prepared-plan types and teacher/frozen-environment domains are checked before
  learner parsing, and unexpected parser faults remain runtime exceptions.
  Ordered `feedbackParts` separates authored CASText from localizable stock
  messages without searching or changing legacy feedback text.

### Grading changes


- **C6:** no verdict, validity, score, branch or answer-note change. Golden
  outputs record additive message data and the S-20 presentation correction:
  answer-test feedback is escaped, and collection elements render as LaTeX
  instead of Python syntax. Original English fallback text is retained.
  Changed rows (none added/removed): compliance 7, probe-questions 30, probes 2,
  questions-course 52, questions-helm 44, questions-library 93,
  questions-project 422, regressions 8, supplement 35 (693 total).

## 0.10.1 (previous unreleased development)

STACK: a valid answer that an answer test does not compare or cannot decide
is not an error of the question: the test is false and the response tree
takes its false branch (S-11; step-2 design §9, order 7). A MINOR release
(verdicts change); math-exercise's tables do not change (H2).

### Grading changes

- **Authored numerical overflow remains an author error.** Oversized teacher
  values and tolerances raise `Unsupported` rather than taking the student's
  undecided false branch. Non-rational tolerance validation precedes student
  applicability; exact Rational comparisons retain their existing path.
  Regressions: `test_numerical_author_overflow_is_an_error_not_student_undecided`
  and `test_large_exact_rational_comparison_does_not_gain_decimal_bounds`.
  The existing golden corpus is unchanged.

- **S-11: valid answers that stopped the grading.** Before, the answer
  `x=1` or `a and b` for a SameType node, `x=1` for an EqualComAss, FacForm
  or SingleFrac node, a hyperbolic answer that exceeds the equivalence's
  expansion bound (`cosh(x)^20-((exp(x)+exp(-x))/2)^20+x+1`), a FacForm
  answer outside its domain (`x/x`, `x^2-1+0*x^(-1)`) and a list or a matrix
  for FacForm, SingleFrac or LowestTerms raised `Unsupported`; the engine
  raised `UnsupportedQuestion` and the page showed "Could not check this
  answer: crash: prt[prt1]/node[0]: SameType supports scalar expressions
  and collections". A number too large to evaluate
  (`exp(exp(exp(exp(10))))` in NumAbsolute) raised `OverflowError` (or, for
  `exp(exp(100))`, `decimal.InvalidOperation`), uncaught, and the page showed
  a Python traceback. Now `answer_test` returns a result for them, `valid`
  true, `correct` false and `cas_valid` false, and the response tree takes
  its false branch (`assessment.answer_test`, `expressions.Undecided`):
  - **SameType** is STACK's rule (the types of S-10's validation,
    `collections.type_mismatch`): an equation or a logical expression is
    decided: `x=1`, `x=1 or x=2`, `a and b`, `[1,2]` are not the type of
    `x+1`; `true` and `a and b`, `x=1` and `y=2` are of one type.
  - **EqualComAss, FacForm and SingleFrac** with an answer that is not an
    expression (an equation, a logical expression, a list, a set, a matrix)
    and an expression as the teacher's answer: note
    `ATAlgEquiv_TA_not_equation` (an equation, EqualComAss) or
    `ATAlgEquiv_SA_not_expression`, `ATFacForm_SA_not_expression`,
    `ATSingleFrac_SA_not_expression`, with STACK's message.
  - **Everything else the engine cannot decide**: note `<test>_undecided`
    (`FacForm_undecided`) and the message "This answer could not be checked
    automatically.": an answer outside a bound (FacForm's domain, the
    equivalence's expansion and rewrite bounds, the logic's bounds), a type
    of answer a test does not compare (LowestTerms on a list, an equation
    or a matrix), a number too large (`OverflowError`, `decimal`'s errors).
  - **Errors of the author stay errors** (`Unsupported`): a test the engine
    does not have, an option (the tolerance or places of a numerical test, the
    variable of FacForm), a teacher's answer that the test does not compare
    (a collection with NumAbsolute; an equation with EqualComAss) or that is
    outside its bounds (`The teacher's answer: …`).
  - An answer with a number too large for the engine's input rules is still
    refused as input (`Exponent too large`); a number that passes them but
    overflows while the input is evaluated is refused with "This number is
    too large" (before, a traceback).

  Tests: `tests/stack/test_undecided.py` (SameType, the notes of the three
  tests, what is undecided, the numbers, the errors of the author, the earlier probe set's
  `crash.xml` and `numabs-branch.xml` probes through `grade`, the refusal
  of a number too large) and `tests/stack/test_assessment.py` (FacForm's
  domain); mutations (docs/goldens.md): `Undecided` not caught (13 rows),
  `OverflowError` (3) and `decimal`'s errors (2) not caught, SameType true
  (29), the three notes (7, 1, 3), and four more that only the tests catch
  (the teacher's answer of the logic and of FacForm, a collection as the
  teacher's answer, the refusal in the input).
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results.
    `crash.xml` with 9 answers: for `x=1`, `a and b`, `x=1 or x=2`, `[1,2]`,
    `{1}`, `matrix([1,2])` and `true` STACK takes the false branch of the
    first node (score 0, answer notes `prt1-1-F`, "Give an expression."); the
    engine gives the same score, notes and feedback. `x+1` scores 1 in both.
    The hyperbolic answer scores 0 in both (SameType true, EqualComAss false,
    notes `prt1-1-T`, `prt1-2-F`; STACK adds the answer note `ATEqualComAss
    (AlgEquiv-true).`, the engine the message above). Answer tests, 29
    cases (`tools/stack_native/dual.py`, 4.13.1): 26 verdicts agree: SameType
    (7 cases), EqualComAss, FacForm and SingleFrac (15 cases; the notes above
    are STACK's last notes), AlgEquiv (4, unchanged). Three differ and
    are not changed to STACK's: LowestTerms of `x=1`, `[1,2]` and `a and
    b` is true in STACK, false here (`LowestTerms_undecided`). And two
    results that the cases do not show: AlgEquiv of the hyperbolic answers
    (`cosh(x)^20` and `((exp(x)+exp(-x))/2)^20`) is true in STACK and false
    here (`AlgEquiv_undecided`, until S-12 gives the equivalence its budgets),
    and for `exp(exp(exp(exp(10))))` and its negative STACK has no verdict (its
    response tree stops with the CAS error `inpart: invalid index 1 of list
    or matrix`), the engine's tree takes the false branch.
  - **Golden diff** (`tools/golden.py diff --base 2cfb03e`, with
    `update --change S-11 --drop-stale`): 11 rows changed and 35 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 4 | 6 | 0 |
    | `stack/probes.jsonl` | 4 | 0 | 0 |
    | `stack/questions-library.jsonl` | 2 | 0 | 0 |
    | `stack/supplement.jsonl` | 1 | 29 | 0 |

    - `probe-questions` (4 changed, 6 added): `crash.xml`'s answers `x=1`,
      `a and b` and the hyperbolic one (raised, now graded 0.0; 6 added
      answers: `x=1 or x=2`, `[1,2]`, `{1}`, `matrix([1,2])`, `true`) and
      `numabs-branch.xml`'s `exp(exp(exp(exp(10))))` (raised, now graded
      0.0; `exp(exp(100))` added).
    - `probes` (4): SameType of `1` for `x=1` (raised, now false) and of
      `x=1` for `y=2` (now true), which agree with the rows' native verdicts;
      NumRelative `exp(exp(exp(exp(10))))` (raised, now false); AlgEquiv
      `cosh(x)^20` against `((exp(x)+exp(-x))/2)^20` (raised, now false).
    - `questions-library` (2): `π` in `corpus/AlgMap-10-1.xml` and
      `AlgMap-13-1-.xml` (seeds 1910622122, 1874421384), raised, now graded
      0.0 (answers of the generated answer sets).
    - `supplement` (1 changed, 29 added): AlgEquiv of `sin(x)^20` against
      `((1-cos(2*x))/2)^10*(1+1/100000)` (raised, now false) and 29 answer-test
      rows of the cases above.
    No `stack.card`, `stack.tests`, `stack.instantiate` row, teacher's answer
    or question test of an example question changes; the math-exercise tables
    do not change. The rows that differ from the legacy code name S-11.


The S-11 behaviour and AC decisions above are preserved while combining
the current shared checker and native authoring foundations. Recorded
release hashes remain unchanged; this combined payload is 0.10.1.dev0.


## 0.10.0 (21 October 2026)

STACK: a valid answer that an answer test does not compare or cannot decide
is not an error of the question: the test is false and the response tree
takes its false branch (S-11; step-2 design §9, order 7). A MINOR release
(verdicts change); math-exercise's tables do not change (H2).

### Grading changes

- **S-11: valid answers that stopped the grading.** Before, the answer
  `x=1` or `a and b` for a SameType node, `x=1` for an EqualComAss, FacForm
  or SingleFrac node, a hyperbolic answer that exceeds the equivalence's
  expansion bound (`cosh(x)^20-((exp(x)+exp(-x))/2)^20+x+1`), a FacForm
  answer outside its domain (`x/x`, `x^2-1+0*x^(-1)`) and a list or a matrix
  for FacForm, SingleFrac or LowestTerms raised `Unsupported`; the engine
  raised `UnsupportedQuestion` and the page showed "Could not check this
  answer: crash: prt[prt1]/node[0]: SameType supports scalar expressions
  and collections". A number too large to evaluate
  (`exp(exp(exp(exp(10))))` in NumAbsolute) raised `OverflowError` (or, for
  `exp(exp(100))`, `decimal.InvalidOperation`), uncaught, and the page showed
  a Python traceback. Now `answer_test` returns a result for them, `valid`
  true, `correct` false and `cas_valid` false, and the response tree takes
  its false branch (`assessment.answer_test`, `expressions.Undecided`):
  - **SameType** is STACK's rule (the types of S-10's validation,
    `collections.type_mismatch`): an equation or a logical expression is
    decided: `x=1`, `x=1 or x=2`, `a and b`, `[1,2]` are not the type of
    `x+1`; `true` and `a and b`, `x=1` and `y=2` are of one type.
  - **EqualComAss, FacForm and SingleFrac** with an answer that is not an
    expression (an equation, a logical expression, a list, a set, a matrix)
    and an expression as the teacher's answer: note
    `ATAlgEquiv_TA_not_equation` (an equation, EqualComAss) or
    `ATAlgEquiv_SA_not_expression`, `ATFacForm_SA_not_expression`,
    `ATSingleFrac_SA_not_expression`, with STACK's message.
  - **Everything else the engine cannot decide**: note `<test>_undecided`
    (`FacForm_undecided`) and the message "This answer could not be checked
    automatically.": an answer outside a bound (FacForm's domain, the
    equivalence's expansion and rewrite bounds, the logic's bounds), a type
    of answer a test does not compare (LowestTerms on a list, an equation
    or a matrix), a number too large (`OverflowError`, `decimal`'s errors).
  - **Errors of the author stay errors** (`Unsupported`): a test the engine
    does not have, an option (the tolerance or places of a numerical test, the
    variable of FacForm), a teacher's answer that the test does not compare
    (a collection with NumAbsolute; an equation with EqualComAss) or that is
    outside its bounds (`The teacher's answer: …`).
  - An answer with a number too large for the engine's input rules is still
    refused as input (`Exponent too large`); a number that passes them but
    overflows while the input is evaluated is refused with "This number is
    too large" (before, a traceback).

  Tests: `tests/stack/test_undecided.py` (SameType, the notes of the three
  tests, what is undecided, the numbers, the errors of the author, the earlier probe set's
  `crash.xml` and `numabs-branch.xml` probes through `grade`, the refusal
  of a number too large) and `tests/stack/test_assessment.py` (FacForm's
  domain); mutations (docs/goldens.md): `Undecided` not caught (13 rows),
  `OverflowError` (3) and `decimal`'s errors (2) not caught, SameType true
  (29), the three notes (7, 1, 3), and four more that only the tests catch
  (the teacher's answer of the logic and of FacForm, a collection as the
  teacher's answer, the refusal in the input).
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results.
    `crash.xml` with 9 answers: for `x=1`, `a and b`, `x=1 or x=2`, `[1,2]`,
    `{1}`, `matrix([1,2])` and `true` STACK takes the false branch of the
    first node (score 0, answer notes `prt1-1-F`, "Give an expression."); the
    engine gives the same score, notes and feedback. `x+1` scores 1 in both.
    The hyperbolic answer scores 0 in both (SameType true, EqualComAss false,
    notes `prt1-1-T`, `prt1-2-F`; STACK adds the answer note `ATEqualComAss
    (AlgEquiv-true).`, the engine the message above). Answer tests, 29
    cases (`tools/stack_native/dual.py`, 4.13.1): 26 verdicts agree: SameType
    (7 cases), EqualComAss, FacForm and SingleFrac (15 cases; the notes above
    are STACK's last notes), AlgEquiv (4, unchanged). Three differ and
    are not changed to STACK's: LowestTerms of `x=1`, `[1,2]` and `a and
    b` is true in STACK, false here (`LowestTerms_undecided`). And two
    results that the cases do not show: AlgEquiv of the hyperbolic answers
    (`cosh(x)^20` and `((exp(x)+exp(-x))/2)^20`) is true in STACK and false
    here (`AlgEquiv_undecided`, until S-12 gives the equivalence its budgets),
    and for `exp(exp(exp(exp(10))))` and its negative STACK has no verdict (its
    response tree stops with the CAS error `inpart: invalid index 1 of list
    or matrix`), the engine's tree takes the false branch.
  - **Golden diff** (`tools/golden.py diff --base 2cfb03e`, with
    `update --change S-11 --drop-stale`): 11 rows changed and 35 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 4 | 6 | 0 |
    | `stack/probes.jsonl` | 4 | 0 | 0 |
    | `stack/questions-library.jsonl` | 2 | 0 | 0 |
    | `stack/supplement.jsonl` | 1 | 29 | 0 |

    - `probe-questions` (4 changed, 6 added): `crash.xml`'s answers `x=1`,
      `a and b` and the hyperbolic one (raised, now graded 0.0; 6 added
      answers: `x=1 or x=2`, `[1,2]`, `{1}`, `matrix([1,2])`, `true`) and
      `numabs-branch.xml`'s `exp(exp(exp(exp(10))))` (raised, now graded
      0.0; `exp(exp(100))` added).
    - `probes` (4): SameType of `1` for `x=1` (raised, now false) and of
      `x=1` for `y=2` (now true), which agree with the rows' native verdicts;
      NumRelative `exp(exp(exp(exp(10))))` (raised, now false); AlgEquiv
      `cosh(x)^20` against `((exp(x)+exp(-x))/2)^20` (raised, now false).
    - `questions-library` (2): `π` in `corpus/AlgMap-10-1.xml` and
      `AlgMap-13-1-.xml` (seeds 1910622122, 1874421384), raised, now graded
      0.0 (answers of the generated answer sets).
    - `supplement` (1 changed, 29 added): AlgEquiv of `sin(x)^20` against
      `((1-cos(2*x))/2)^10*(1+1/100000)` (raised, now false) and 29 answer-test
      rows of the cases above.
    No `stack.card`, `stack.tests`, `stack.instantiate` row, teacher's answer
    or question test of an example question changes; the math-exercise tables
    do not change. The rows that differ from the legacy code name S-11.


## 0.9.1 (Unreleased)

STACK: the input option `checkanswertype` refuses an answer of another type
than the teacher's answer, with STACK's messages (S-10; step-2 design §9,
order 6). A MINOR release (verdicts change); math-exercise's tables do not
change (H2).

### Grading changes

- **S-10: `checkanswertype`.** Before, an input with `checkanswertype`
  refused only a collection of another kind than the teacher's (a list, a
  set or a matrix for a scalar or for another kind; the message "Use the
  same collection type as the teacher answer"). The answer `2*x+1` for the
  teacher's answer `y=2*x+1` was valid and graded 0; `x=1 or x=2` for an
  expression was valid too. Now the input is invalid, with no score and with the
  message of the type of the teacher's answer
  (`collections.type_mismatch`, called by `engine._input_validation`):

  | Teacher's answer | Answer | Message |
  |---|---|---|
  | an expression | an equation | "You have entered an equation, but an equation is not expected here. You may have typed something like "y=2*x+1" when you only needed to type "2*x+1"." |
  | an expression | a list, a set, a matrix, a logical expression | "Your answer should be an expression, not an equation, inequality, list, set or matrix." |
  | an equation | an expression, a list, a set, a matrix | "Your answer should be an equation, but is not." (an equation or a logical expression is valid) |
  | a logical expression with equations (`x=1 or x=2`) | an expression, a list, a set, a matrix | "Your answer should be an equation, inequality or a logical combination of many of these, but is not." |
  | a logical expression (`a and b`) | an expression, a list, a set, a matrix | "Your answer should be an inequality, but is not." |
  | a logical expression | an equation | the first message of the table |
  | a list, a set, a matrix | another type | "Your answer should be a list (a set, a matrix), but is not." with the syntax of a list or a set |

  A list of the teacher's length whose entries are not of the teacher's
  types is refused with the earlier message "Use the same collection type as
  the teacher answer". An absent or false `checkanswertype` checks nothing,
  as before. The answer test SameType does not change. Tests:
  `tests/stack/test_checkanswertype.py` (13 answers in 8 types of teacher's
  answer with the native verdicts and messages, the earlier probe set's `eqtype.xml`,
  the option off, the question tests of the probe); mutations
  (docs/goldens.md): the check removed (43 rows), five rules of the table
  (14, 1, 1, 12 and 15 rows), the list message (19), the entries of a list
  (2), and six messages that only the tests catch.
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results. Validation, the
    question `examples/stack/supplement/checkanswertype.xml` (8 inputs with
    `checkanswertype`, one for each type of teacher's answer) with 13
    answers in each, 104 pairs: the engine agrees on the verdict of every
    pair and on the message of 102; the two others are lists whose entries
    have another type than the teacher's (`[1,2]` for `[1,[2,3]]`, and
    `[1,[2,3]]` for `[1,2]`), where STACK adds the entries underlined in red
    and a display of the answer to the message. `eqtype.xml` (the earlier probe set's
    probe), 6 answers: `2*x+1`, `x` and `[1,2]` are invalid with "Your
    answer should be an equation, but is not." and no score; `y=2*x+1`
    scores 1; `x=1 or x=2` is valid and scores 0 (answer note
    `ATEquation_default`); the engine agrees on all; `{y=2*x+1}` (a set of
    equations) is invalid in both, with another message here (the engine
    does not support a set of equations).
  - **Golden diff** (`tools/golden.py diff --base b3f7c5c`, with
    `update --change S-10 --drop-stale`): 23 rows changed and 143 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 2 | 0 | 0 |
    | `stack/questions-library.jsonl` | 1 | 0 | 0 |
    | `stack/questions-project.jsonl` | 20 | 0 | 0 |
    | `stack/supplement.jsonl` | 0 | 143 | 0 |

    - `probe-questions` (2): the answers `2*x+1` (the earlier probe set's) and `π` of
      `eqtype.xml` (graded 0.0, now invalid: "Your answer should be an
      equation, but is not.").
    - `questions-project` (20): answers of the generated answer sets only.
      4 were graded 0.0 and are invalid: `π` in `zero-product.xml` (an
      equation is the teacher's answer; seeds 1 and 17) and in
      `boolean-equivalence.xml` (a logical expression: "Your answer should
      be an inequality, but is not."). 16 were invalid and have STACK's
      message: `π` in an input with a list or a set as the teacher's answer
      (`finite-collections.xml`, `finite-author-helpers.xml`,
      `nested-collections.xml`, seeds 1 and 17).
    - `questions-library` (1): `π` in `Complex_Convert_1.xml` (seed
      817828831), invalid, the new message.
    - `supplement` (143 added): the import, 3 variants, 3 question-test runs
      and 136 answers of `checkanswertype.xml`; the teacher's answers of
      its 8 inputs are valid.
    No `stack.card`, `stack.tests`, `stack.instantiate` row or teacher's
    answer of an example question changes (the teacher's answers and the
    question tests of the example questions are valid); the math-exercise
    tables do not change. The rows that differ from the legacy code name
    S-10.


The S-10 behaviour and AC decisions above are preserved while combining
the current shared checker and native authoring foundations. Recorded
release hashes remain unchanged; this combined payload is 0.9.1.dev0.


## 0.9.0 (21 October 2026)

STACK: the input option `checkanswertype` refuses an answer of another type
than the teacher's answer, with STACK's messages (S-10; step-2 design §9,
order 6). A MINOR release (verdicts change); math-exercise's tables do not
change (H2).

### Grading changes

- **S-10: `checkanswertype`.** Before, an input with `checkanswertype`
  refused only a collection of another kind than the teacher's (a list, a
  set or a matrix for a scalar or for another kind; the message "Use the
  same collection type as the teacher answer"). The answer `2*x+1` for the
  teacher's answer `y=2*x+1` was valid and graded 0; `x=1 or x=2` for an
  expression was valid too. Now the input is invalid, with no score and with the
  message of the type of the teacher's answer
  (`collections.type_mismatch`, called by `engine._input_validation`):

  | Teacher's answer | Answer | Message |
  |---|---|---|
  | an expression | an equation | "You have entered an equation, but an equation is not expected here. You may have typed something like "y=2*x+1" when you only needed to type "2*x+1"." |
  | an expression | a list, a set, a matrix, a logical expression | "Your answer should be an expression, not an equation, inequality, list, set or matrix." |
  | an equation | an expression, a list, a set, a matrix | "Your answer should be an equation, but is not." (an equation or a logical expression is valid) |
  | a logical expression with equations (`x=1 or x=2`) | an expression, a list, a set, a matrix | "Your answer should be an equation, inequality or a logical combination of many of these, but is not." |
  | a logical expression (`a and b`) | an expression, a list, a set, a matrix | "Your answer should be an inequality, but is not." |
  | a logical expression | an equation | the first message of the table |
  | a list, a set, a matrix | another type | "Your answer should be a list (a set, a matrix), but is not." with the syntax of a list or a set |

  A list of the teacher's length whose entries are not of the teacher's
  types is refused with the earlier message "Use the same collection type as
  the teacher answer". An absent or false `checkanswertype` checks nothing,
  as before. The answer test SameType does not change. Tests:
  `tests/stack/test_checkanswertype.py` (13 answers in 8 types of teacher's
  answer with the native verdicts and messages, the earlier probe set's `eqtype.xml`,
  the option off, the question tests of the probe); mutations
  (docs/goldens.md): the check removed (43 rows), five rules of the table
  (14, 1, 1, 12 and 15 rows), the list message (19), the entries of a list
  (2), and six messages that only the tests catch.
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results. Validation, the
    question `examples/stack/supplement/checkanswertype.xml` (8 inputs with
    `checkanswertype`, one for each type of teacher's answer) with 13
    answers in each, 104 pairs: the engine agrees on the verdict of every
    pair and on the message of 102; the two others are lists whose entries
    have another type than the teacher's (`[1,2]` for `[1,[2,3]]`, and
    `[1,[2,3]]` for `[1,2]`), where STACK adds the entries underlined in red
    and a display of the answer to the message. `eqtype.xml` (the earlier probe set's
    probe), 6 answers: `2*x+1`, `x` and `[1,2]` are invalid with "Your
    answer should be an equation, but is not." and no score; `y=2*x+1`
    scores 1; `x=1 or x=2` is valid and scores 0 (answer note
    `ATEquation_default`); the engine agrees on all; `{y=2*x+1}` (a set of
    equations) is invalid in both, with another message here (the engine
    does not support a set of equations).
  - **Golden diff** (`tools/golden.py diff --base b3f7c5c`, with
    `update --change S-10 --drop-stale`): 23 rows changed and 143 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 2 | 0 | 0 |
    | `stack/questions-library.jsonl` | 1 | 0 | 0 |
    | `stack/questions-project.jsonl` | 20 | 0 | 0 |
    | `stack/supplement.jsonl` | 0 | 143 | 0 |

    - `probe-questions` (2): the answers `2*x+1` (the earlier probe set's) and `π` of
      `eqtype.xml` (graded 0.0, now invalid: "Your answer should be an
      equation, but is not.").
    - `questions-project` (20): answers of the generated answer sets only.
      4 were graded 0.0 and are invalid: `π` in `zero-product.xml` (an
      equation is the teacher's answer; seeds 1 and 17) and in
      `boolean-equivalence.xml` (a logical expression: "Your answer should
      be an inequality, but is not."). 16 were invalid and have STACK's
      message: `π` in an input with a list or a set as the teacher's answer
      (`finite-collections.xml`, `finite-author-helpers.xml`,
      `nested-collections.xml`, seeds 1 and 17).
    - `questions-library` (1): `π` in `Complex_Convert_1.xml` (seed
      817828831), invalid, the new message.
    - `supplement` (143 added): the import, 3 variants, 3 question-test runs
      and 136 answers of `checkanswertype.xml`; the teacher's answers of
      its 8 inputs are valid.
    No `stack.card`, `stack.tests`, `stack.instantiate` row or teacher's
    answer of an example question changes (the teacher's answers and the
    question tests of the example questions are valid); the math-exercise
    tables do not change. The rows that differ from the legacy code name
    S-10.


## 0.8.1 (Unreleased)

STACK: a numerical answer test that cannot be applied to an answer because
it is not a number is false, and the response tree takes its false branch
(S-05; step-2 design §9, order 5). A MINOR release (verdicts change);
math-exercise's tables do not change (H2).

### Grading changes

- **S-05: NumAbsolute, NumRelative and NumDecPlaces on an answer that is
  not a number.** Before, the answer `45*x` (or `x`, `3+4*%i`, `inf`) was
  an "invalid" test (`valid` false, note `invalid`): the response tree
  stopped there, its other nodes were not reached and the question's score
  was 0 with no feedback. For a list, a set, a matrix, an equation or a
  logical expression the test raised an author error. Now the test is
  applicable-or-false: it returns `valid` true, `correct` false and
  `cas_valid` false, with a note and a message, and the response tree takes
  the false branch (`assessment.NUMERICAL_TESTS`, `answer_test`):

  | Test | Answer is not a number | Teacher's answer is not a number |
  |---|---|---|
  | NumAbsolute, NumRelative | `ATNumerical_SA_not_number`: "Your answer should be a floating point number, but is not." | `ATNumerical_SB_not_number` |
  | NumDecPlaces | `ATNumDecPlaces_SA_Not_num`: "Your answer must be a floating point number, but is not." | invalid, as before |

  "Not a number" is anything that is not a finite real number: a symbol, a
  complex number, `inf`, a list, a set, a matrix, an equation, a logical
  expression. NumDecPlaces also needs a decimal literal: `1`, `1/2`,
  `sqrt(2)`, `0.5+0.25` are not (its note is then `SA_Not_num`; before,
  `invalid`). The option of the test comes first, as before: a tolerance
  or a number of places that is not a number is an author error whatever
  the answer is. A teacher's answer that is a list, a set, a matrix or an
  equation stays unsupported (the engine does not compare collections with
  these tests). Tests: `tests/stack/test_numerical_applicability.py` (each
  kind of answer for each test, the numbers unchanged, the teacher's
  answer, the options before the answer, the three response trees of
  `examples/stack/supplement/numerical-applicability.xml` with the scores
  and notes below, the earlier probe set's `numabs-branch.xml` and its question
  tests); mutations (docs/goldens.md): the check removed (37 rows), the
  teacher's answer not named (2), `cas_valid` true (27), the three notes
  (12, 3, 10), NumDecPlaces invalid for what is not a decimal literal
  (104); two more that only the tests catch (the option checked after the
  answer, a collection as the teacher's answer made applicable).
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results. Question level,
    `numerical-applicability.xml` with 19 answers (a number, the decimal
    literals of NumDecPlaces, and a symbol, a complex number, a list, a
    set, a matrix, an equation, a logical expression, `inf`, `pi`, `1/2`)
    through the three response trees: every score, node note and the false
    branch agree (`prt1-F`, `prt2-F`, `prt3-F` with the answer notes
    `ATNumerical_SA_not_number.`, `ATNumDecPlaces_SA_Not_num.`);
    `numabs-branch.xml`: `45*x` scores 0.5 in both versions and in the
    engine, notes `ATNumerical_SA_not_number.`, `prt1-1-F`, `prt1-2-T`.
    `numerical-measurement.xml` (`reported` = `35/2`, the text of its
    teacher's answer): 0.7 in both versions and in the engine. Answer-test
    level (34 cases): 30 verdicts agree; four differ and are not changed by
    this release: a list or an equation as the teacher's answer
    (unsupported here; STACK `ATNumerical_SA_not_list`, `SB_not_number`),
    `{0.5}` as the answer of NumDecPlaces and a teacher's answer `x`
    there (here invalid; STACK `SA_Not_num` and correct). The note of a
    NumDecPlaces answer that is a float written as an expression
    (`0.5+0.25`) is `SA_Not_num` here and `Wrong_DPs` in STACK: the same
    branch. The message of a node's test comes after the node's feedback
    here and before it in STACK (S-08).
  - **Golden diff** (`tools/golden.py diff --base 794ea36`, with
    `update --change S-05 --drop-stale`): 89 rows changed and 74 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 6 | 0 | 0 |
    | `stack/probes.jsonl` | 3 | 0 | 0 |
    | `stack/questions-helm.jsonl` | 36 | 0 | 0 |
    | `stack/questions-project.jsonl` | 44 | 0 | 0 |
    | `stack/supplement.jsonl` | 0 | 74 | 0 |

    - `probe-questions` (6): the 3 question tests of `numabs-branch.xml`
      (failed, now passed) and its answer `45*x` for seeds 1 to 3 (invalid
      0.0, now graded 0.5, as native STACK).
    - `probes` (3): NumAbsolute `x` and `sqrt(-2)` and NumDecPlaces `3`
      (note `invalid`, now the notes above, `valid` true; the rows' `native`
      data hold the same notes and `cas_valid` false).
    - `questions-helm` (36) and `questions-project` (44): answers of the
      generated answer sets only (no `stack.card`, `stack.tests`,
      `stack.instantiate` row and no teacher's answer of a question test
      changes). In `upstream/rounding-three-dp.xml` (seed 47) one answer is
      altered at a time (a fraction, `pi`, `(x)+1`, `2*(x)`, `-(x)`) and
      NumDecPlaces now takes the false branch where it was invalid: 0.0,
      now 0.8333333333 (the other five answers are right). In
      `numerical-measurement.xml` (seeds 1 to 3 and 47) the same for
      NumAbsolute (`perimeter`), NumRelative (`area`) and NumDecPlaces
      (`reported`): 0.0, now 0.3, 0.4 or 0.7 (the two other trees score).
      4 of these rows (one for each seed) are the generated answer set made
      of the text of the question's `tans` expressions (`area` = `35/2`,
      `perimeter` = `24`, `reported` = `35/2`): `35/2` is not a decimal
      literal, so `reported` takes the false branch and the set scores 0.7
      (native STACK the same, above) where it was invalid; this is not a
      question test and not the teacher's answer of one: the question's
      tests, which type `17.50`, still score 1.
    - `supplement` (74 added): 27 answer-test rows, and for
      `numerical-applicability.xml` its import, 3 variants, 3 question-test
      runs and 40 answers.
    No `stack.card`, teacher's answer or question test of the example
    questions changes; the math-exercise tables do not change. The rows that
    differ from the legacy code name S-05.


The S-05 behaviour and AC decisions above are preserved while combining
the current shared checker and native authoring foundations. Recorded
release hashes remain unchanged; this combined payload is 0.8.1.dev0.


## 0.8.0 (21 October 2026)

STACK: a numerical answer test that cannot be applied to an answer because
it is not a number is false, and the response tree takes its false branch
(S-05; step-2 design §9, order 5). A MINOR release (verdicts change);
math-exercise's tables do not change (H2).

### Grading changes

- **S-05: NumAbsolute, NumRelative and NumDecPlaces on an answer that is
  not a number.** Before, the answer `45*x` (or `x`, `3+4*%i`, `inf`) was
  an "invalid" test (`valid` false, note `invalid`): the response tree
  stopped there, its other nodes were not reached and the question's score
  was 0 with no feedback. For a list, a set, a matrix, an equation or a
  logical expression the test raised an author error. Now the test is
  applicable-or-false: it returns `valid` true, `correct` false and
  `cas_valid` false, with a note and a message, and the response tree takes
  the false branch (`assessment.NUMERICAL_TESTS`, `answer_test`):

  | Test | Answer is not a number | Teacher's answer is not a number |
  |---|---|---|
  | NumAbsolute, NumRelative | `ATNumerical_SA_not_number`: "Your answer should be a floating point number, but is not." | `ATNumerical_SB_not_number` |
  | NumDecPlaces | `ATNumDecPlaces_SA_Not_num`: "Your answer must be a floating point number, but is not." | invalid, as before |

  "Not a number" is anything that is not a finite real number: a symbol, a
  complex number, `inf`, a list, a set, a matrix, an equation, a logical
  expression. NumDecPlaces also needs a decimal literal: `1`, `1/2`,
  `sqrt(2)`, `0.5+0.25` are not (its note is then `SA_Not_num`; before,
  `invalid`). The option of the test comes first, as before: a tolerance
  or a number of places that is not a number is an author error whatever
  the answer is. A teacher's answer that is a list, a set, a matrix or an
  equation stays unsupported (the engine does not compare collections with
  these tests). Tests: `tests/stack/test_numerical_applicability.py` (each
  kind of answer for each test, the numbers unchanged, the teacher's
  answer, the options before the answer, the three response trees of
  `examples/stack/supplement/numerical-applicability.xml` with the scores
  and notes below, the earlier probe set's `numabs-branch.xml` and its question
  tests); mutations (docs/goldens.md): the check removed (37 rows), the
  teacher's answer not named (2), `cas_valid` true (27), the three notes
  (12, 3, 10), NumDecPlaces invalid for what is not a decimal literal
  (104); two more that only the tests catch (the option checked after the
  answer, a collection as the teacher's answer made applicable).
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46): both versions give the same results. Question level,
    `numerical-applicability.xml` with 19 answers (a number, the decimal
    literals of NumDecPlaces, and a symbol, a complex number, a list, a
    set, a matrix, an equation, a logical expression, `inf`, `pi`, `1/2`)
    through the three response trees: every score, node note and the false
    branch agree (`prt1-F`, `prt2-F`, `prt3-F` with the answer notes
    `ATNumerical_SA_not_number.`, `ATNumDecPlaces_SA_Not_num.`);
    `numabs-branch.xml`: `45*x` scores 0.5 in both versions and in the
    engine, notes `ATNumerical_SA_not_number.`, `prt1-1-F`, `prt1-2-T`.
    `numerical-measurement.xml` (`reported` = `35/2`, the text of its
    teacher's answer): 0.7 in both versions and in the engine. Answer-test
    level (34 cases): 30 verdicts agree; four differ and are not changed by
    this release: a list or an equation as the teacher's answer
    (unsupported here; STACK `ATNumerical_SA_not_list`, `SB_not_number`),
    `{0.5}` as the answer of NumDecPlaces and a teacher's answer `x`
    there (here invalid; STACK `SA_Not_num` and correct). The note of a
    NumDecPlaces answer that is a float written as an expression
    (`0.5+0.25`) is `SA_Not_num` here and `Wrong_DPs` in STACK: the same
    branch. The message of a node's test comes after the node's feedback
    here and before it in STACK (S-08).
  - **Golden diff** (`tools/golden.py diff --base 794ea36`, with
    `update --change S-05 --drop-stale`): 89 rows changed and 74 added:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 6 | 0 | 0 |
    | `stack/probes.jsonl` | 3 | 0 | 0 |
    | `stack/questions-helm.jsonl` | 36 | 0 | 0 |
    | `stack/questions-project.jsonl` | 44 | 0 | 0 |
    | `stack/supplement.jsonl` | 0 | 74 | 0 |

    - `probe-questions` (6): the 3 question tests of `numabs-branch.xml`
      (failed, now passed) and its answer `45*x` for seeds 1 to 3 (invalid
      0.0, now graded 0.5, as native STACK).
    - `probes` (3): NumAbsolute `x` and `sqrt(-2)` and NumDecPlaces `3`
      (note `invalid`, now the notes above, `valid` true; the rows' `native`
      data hold the same notes and `cas_valid` false).
    - `questions-helm` (36) and `questions-project` (44): answers of the
      generated answer sets only (no `stack.card`, `stack.tests`,
      `stack.instantiate` row and no teacher's answer of a question test
      changes). In `upstream/rounding-three-dp.xml` (seed 47) one answer is
      altered at a time (a fraction, `pi`, `(x)+1`, `2*(x)`, `-(x)`) and
      NumDecPlaces now takes the false branch where it was invalid: 0.0,
      now 0.8333333333 (the other five answers are right). In
      `numerical-measurement.xml` (seeds 1 to 3 and 47) the same for
      NumAbsolute (`perimeter`), NumRelative (`area`) and NumDecPlaces
      (`reported`): 0.0, now 0.3, 0.4 or 0.7 (the two other trees score).
      4 of these rows (one for each seed) are the generated answer set made
      of the text of the question's `tans` expressions (`area` = `35/2`,
      `perimeter` = `24`, `reported` = `35/2`): `35/2` is not a decimal
      literal, so `reported` takes the false branch and the set scores 0.7
      (native STACK the same, above) where it was invalid; this is not a
      question test and not the teacher's answer of one: the question's
      tests, which type `17.50`, still score 1.
    - `supplement` (74 added): 27 answer-test rows, and for
      `numerical-applicability.xml` its import, 3 variants, 3 question-test
      runs and 40 answers.
    No `stack.card`, teacher's answer or question test of the example
    questions changes; the math-exercise tables do not change. The rows that
    differ from the legacy code name S-05.


## 0.7.1 (Unreleased)

Reconcile S-07 with the shared checker and native authoring foundations.
The recorded 0.7.0 release hashes remain unchanged; the combined payload
uses development version 0.7.1.dev0.

### Grading changes

S-07 is unchanged from 0.7.0 below: unsupported question options stop
the build; the approved presentation options remain accepted. The
same options.xml import and 28 removed rows are documented there.

Removed row IDs: `00b89a4d9c5de703`, `041f95019c53c82b`, `0ab645d9ed430a14`, `1bc88e949573f3c0`, `1ed4457307e9d688`, `30b35293ba813fc2`, `327601d53c9c18f7`, `32f406e85cd07c12`, `3dd2f1b592447208`, `42c0a3bffabb3f58`, `45efc312f1eb7310`, `46a93e77698d2859`, `5637f3fb40713734`, `56f7fc3d18493e7e`, `6371aea80d980bd5`, `68312522e2fcfd1e`, `68c5111183c15449`, `69b5c9c03a498a54`, `79c787795ae55bc9`, `7a29e8439fe1622f`, `7ed364c40fdc7709`, `8cb6c21a5aaf1498`, `8fc77c34ab08473d`, `959d5ed9f805ad56`, `be2f74d80bc70f1f`, `cbf4feed0850110d`, `d9c002449277573b`, `f8b0d389e8863f40`, `14f2d3ad4ac8d581`, `36390a37664587ff`, `92f8385572a53c93`, `050ba53f680ce59e`, `4e71a326b3e06f72`, `53d744a9d65e6e45`, `5e4e7516bbd0a644`, `692fd246817edfc0`, `7dae19be97bc25d3`, `8ee6cb6ae290a136`, `99c14c7573f31a4e`, `9b11a94694b72fa3`, `c49d744dc2a79af0`, `c6336b0451a7d363`, `cd7fcbc23844c51f`, `d1e8bf2caf6991a5`, `d9e714a332e95974`, `00d769b134f50e34`, `0bcea440e57bfe06`, `1ee8935d85b575bb`, `20e4ae7a8beae768`, `238238804237bb85`, `2ba8193d62fc62f1`, `3f7d165681ba47cf`, `42b964a621bb50a5`, `4e974eb94a09631e`, `53dc73f028976551`, `56eecf40c84de7c6`, `5edf4c66266a4a13`, `61f296029afddc3e`, `62261255b0d5696a`, `747f50145806d931`, `751bcb56560fcf0b`, `7da47c0df9c45a41`, `89a79858d43d10a3`, `8f1eb4aecda78ff9`, `a7200147f979efbc`, `a80b05095d453277`, `b41b363e2f1eb831`, `c0c8c57136e60bbb`, `d816a5290fe77926`, `e58c237563333898`, `f4ac380fe9772913`, `f5b937299d5b45ec`, `fa1c85838dd83ff2`.

- Custom-checker execution lives in the engine-neutral core. Math retains its
  response preparation, namespace, output, errors and result contract unchanged.
  This is the shared H1 foundation; no STACK adapter or new syntax is added.
- Shared declarative authored question tests use the real math-exercise
  graders in every mode, with named/positional fields, exact expressions,
  raw student strings, per-field or overall expectations and scores.
  Legacy custom assertions remain supported. No grading/golden changes.

## 0.7.0 (21 October 2026)

STACK: a question that sets a question option the engine does not read
stops the build (S-07; step-2 design §9, order 4). A MINOR release (a
question that built now fails to build); math-exercise's tables do not
change (H2).

### Grading changes

- **S-07: question options.** Before, `importer._question` read the
  question-level `questionsimplify`, `assumepositive` and `assumereal` and
  none of the other options of a STACK question: `complexno`, `decimals`,
  `scientificnotation`, `inversetrig`, `logicsymbol`, `sqrtsign`,
  `multiplicationsign` and `matrixparens`. A question that set one of them
  built, and was graded as if it had not: with `<complexno>j</complexno>`
  the answer `3+4*j` scored 0 (the engine reads `j` as a variable), and
  with `<decimals>,</decimals>` the answer `3,5` was refused. Now the build
  stops, with the question's name, the first option and every option that
  is not supported with its value and the values that are
  (`importer.QUESTION_OPTIONS`):
  `complexno-j: question/complexno: unsupported question options: complexno is 'j', the engine supports 'i'; decimals is ',', the engine supports '.'. The engine does not read these options, so the question would be graded as if they were not set`.
  An absent option is its default. Supported: `complexno` `i`, `decimals`
  `.`, `scientificnotation` `*10`, `inversetrig` `cos-1`, `logicsymbol`
  `lang`, `sqrtsign` `1`; `multiplicationsign` `dot` and `none` and
  `matrixparens` `[` and `(` also, because they only change how a question
  writes products and matrices, which the engine writes in its own way, and
  21 example questions use them (20 `none`, one `(`): none of them changes
  its import, variants, answers or question tests. Any other value,
  including an empty one, stops the build. Tests: `tests/stack/test_importer.py`
  (`QuestionOptionTests`: the defaults, every option with another value and
  its message, the two values above, all unsupported options named in one
  message, the earlier probe set's `examples/stack/probes/options.xml`); mutations
  (docs/goldens.md): the check not called (1 row), `complexno` (1) and
  `decimals` (1) not in the table, `none` (1,205) and `(` not accepted;
  six more that only the tests catch (the other four options, an empty
  value accepted, only the first option named).
  - **Native STACK** (STACK `10d3233` = 4.13.1 and 4.14.0 `3338304`, PHP and
    Maxima 5.46; `oracle/run.sh`-style runs of `options.xml` with its four
    answers): both versions honour the options. With `complexno` `j` the
    answers `3+4*j` and `3+4*%i` score 1 and `3+4*i` scores 0 (answer note
    `prt1-1-F`); with `decimals` `,` the answer `3,5` is read as 3.5 (and is
    refused, as a float, by this input's `forbidfloat`). The engine before
    graded `3+4*j` 0 and refused `3,5` for another reason; now it stops
    before an answer is graded. 4.13.1 and 4.14.0 give the same results.
  - **Golden diff** (`tools/golden.py diff --base 9e042dc`, with
    `update --change S-07 --drop-stale`): 1 row changed and 28 removed, in
    `stack/probe-questions` only (the probe `examples/stack/probes/options.xml`):

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 1 | 0 | 28 |

    | Table | Before | After | Rows |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | value | raised | 1 |

    The changed row is the import of `options.xml` (a question, now
    `UnsupportedQuestion: complexno-j: question/complexno: …`). The removed
    rows are what the stopped build no longer gives: its 3 variants
    (seeds 1 to 3), its 3 question-test runs (no test cases) and its 22
    answer rows; 10 of them held the result of an earlier grading change (S-01 1,
    S-02 5 including 3 variants, S-13 4); the same answers are in the other
    probes' rows. Ids: `00b89a4d9c5de703`, `041f95019c53c82b`,
    `0ab645d9ed430a14`, `1bc88e949573f3c0`, `1ed4457307e9d688`,
    `30b35293ba813fc2`, `327601d53c9c18f7`, `32f406e85cd07c12`,
    `3dd2f1b592447208`, `42c0a3bffabb3f58`, `45efc312f1eb7310`,
    `46a93e77698d2859`, `5637f3fb40713734`, `56f7fc3d18493e7e`,
    `6371aea80d980bd5`, `68312522e2fcfd1e`, `68c5111183c15449`,
    `69b5c9c03a498a54`, `79c787795ae55bc9`, `7a29e8439fe1622f`,
    `7ed364c40fdc7709`, `8cb6c21a5aaf1498`, `8fc77c34ab08473d`,
    `959d5ed9f805ad56`, `be2f74d80bc70f1f`, `cbf4feed0850110d`,
    `d9c002449277573b`, `f8b0d389e8863f40`. No other table changes: no
    `stack.card`, `stack.tests`, `stack.instantiate` or `stack.answer`
    row of any other question, so no card, teacher's answer or question test
    of the example questions changes; the math-exercise tables do not
    change. The 1 row that differs from the legacy code names S-07.

## 0.6.0 (21 October 2026)

STACK: an answer follows STACK's rules for its text, with STACK's messages
(S-13; step-2 design §9, order 3), and the inverse trigonometric functions
are allowed. A MINOR release (verdicts change); math-exercise's tables do
not change (H2). The STACK wheel carries STACK's data for these rules
(`ctm_checkers/stack/stack_data.py`, GPL-3.0-or-later, with its copyright
notice and the GPL's text; the wheel's licence is `AGPL-3.0-or-later AND
GPL-3.0-or-later`): it grows from 65 to 105 kB, its page script
`ctm-checkers-stack.js` from 91 to 145 kB; math pages do not load it.

### Grading changes

- **S-13: STACK's input rules.** Before, the engine accepted what STACK
  rejects (`sinx` and other names of three letters or more, `sin*x`,
  `Sin(x)` and `SQRT(x)`, whose names it lower-cased, `0^0` as 1) and
  rejected with technical text what STACK converts or explains (`x²`, `π`:
  "Unexpected character …"; `3,5`, `2 x`: "Unexpected trailing text");
  `atan(1)` got "use atan*(...) for multiplication". Now
  `ctm_checkers.stack.student_input` applies STACK's own rules before an
  answer is parsed, with STACK's messages (STACK `10d3233`:
  `maximaparser/corrective_parser.php`,
  `cas/parsingrules/998_security.filter.php`, `cassecurity.class.php`):
  - Unicode: the letters and symbols STACK replaces are replaced (`π`: pi,
    `α`: alpha, `−`: -, `×`: *); any other character outside STACK's set
    is "CAS commands may not contain the following characters: ²." (the
    first one, as STACK).
  - Spaces between two terms (`2 x`, `sin x`, `(x+1) (x-1)`, `sin (x)`):
    "Illegal spaces found in expression 2_x." (with or without
    insertstars), and for a trigonometric function STACK's hint.
  - A comma between terms (`3,5`): STACK's message on decimal commas.
  - Names: a student may use a name of one or two letters (not a function
    name: `ln*x` is forbidden), one ending in a digit, or one STACK knows
    (`alpha`, `theta`, `pi`, `inf`, …); any other is "Forbidden variable
    or constant: sinx." (`sin*x`: sin), part by part at underscores
    (`ta_perimeter`: perimeter; before: ta_perimeter). Case:
    `Sin(x)`, `SQRT(x)`, `Diff(x)` ("Input is case sensitive: Sin is an
    unknown function. Did you mean sin?"), `PI`, `XI`, `ALPHA` (… unknown
    variable …), `In(x)` (STACK's "Lima November" message). The names of
    question and feedback variables are forbidden (S-01).
  - `0^0` (also `(x-x)^0`, `0.0^0`): Maxima's error "expt: undefined: 0^0",
    STACK's validation error (SymPy's 0**0 is 1).
  - The inverse trigonometric functions (`asin`, `acos`, `atan`, `asec`,
    `acsc`, `acot` and their hyperbolic forms) for students and authors,
    and STACK's other names for them (`arcsin`, `arsinh`, `arccosec`, …),
    which STACK replaces.
  - **Question tests** (AC's decision of 21 October): their inputs are
    computed as STACK computes them (`questiontest.php`, `compute_response`)
    and the computed value is a student's answer. Every input's name is
    bound to its teacher's answer (`ans1: ta`, in the order of the inputs),
    then each test input is computed with the question variables and these
    values: `ans1+1` is the teacher's answer plus 1, `ans1-x^2+x^2` is the
    teacher's answer. The computed value then goes through the input's
    validation like a student's answer, by S-01 and S-13: `sinx` is
    invalid, and so is `abc*0+ta`, whose unsimplified value (STACK computes
    with `simp:false`) keeps `abc`; a test that expects a score then fails as
    invalid. Both the unsimplified text and the text that is graded are
    validated; the exemption of the question tests' inputs that this
    release had before is gone. The computed value is written as a student
    writes it: `abs(x-1)` and `mod(x,3)`, not SymPy's `Abs(x - 1)` and
    `Mod(x, 3)`, which the case rule rejects (native STACK passes a test
    whose input is `abs(x-1)`, `ta` or `ans1`, with the teacher's answer
    `abs(x-1)`, or `mod(x,3)` with `mod(x,3)`); this also writes frozen
    variants and every other value the engine reads back that way. Corpus `AlgMap-1-6.xml` types `ans+1`, the
    input's own name: its inputs are now 9, 9 and 17 (it was `ans + 1`, a
    name a student may not type) and its question tests pass at the three
    deployed seeds; no other question test of `examples/stack/` changes its
    inputs or its outcome (363 runs at seeds 1 to 3 compared before and
    after: 3 differ, in the inputs of `AlgMap-1-6.xml` only; and the golden
    rows of all of them, below). Native STACK computes the same outcomes for the test
    question in `tests/stack/test_question_test_inputs.py` (`ta`,
    `ans1-x^2+x^2` and `ans1+1` pass; `abc*0+ta` and `sinx` are invalid).
  STACK's data for these rules (the identifiers by their security, the
  case variants, the Unicode replacements) is generated from STACK's own
  files by `tools/stack_native/stack_input_data.py` into
  `ctm_checkers/stack/stack_data.py` (STACK's data, copyright the
  University of Edinburgh, Aalto University and STACK's other contributors,
  GPL-3.0-or-later, combined under section 13 of the GPL and the AGPL: the
  STACK wheel's metadata licence is `AGPL-3.0-or-later AND GPL-3.0-or-later`
  and the wheel holds the GPL's text, `dist-info/licenses/GPL-3.0-STACK.txt`;
  README, "Licence"); `native-stack.yml` checks it is current. Tests:
  `tests/stack/test_input_text.py` (57 answers with native STACK's verdict
  and message, `0^0`, the inverse functions; the globally forbidden names
  `error` and `lisp`, `do`, and the question variables `a_b`, `alpha`,
  `v_0`), `tests/stack/test_question_test_inputs.py` (with `abs` and `mod`); question
  `examples/stack/supplement/input-text.xml`; twelve mutations of the
  golden tables and eight that pytest catches (docs/goldens.md, which counts
  every STACK mutation's rows anew); S-01's mutations follow the names' new
  home in `student_input`. The three S-13 entries added to
  `tests/stack/native_compliance/policy.json` (STACK's own fixtures mark
  them -3, as expected failures that the port shares) carry no question for
  STACK: the compliance report shows one only where a discussion has one.
  - **Native STACK** (`tools/stack_native/check_validation.py`, now on every
    golden answer: STACK `10d3233`'s PHP input validation; the S-13 rows
    are those that name S-13): of the 1,000 inputs of the answer rows that
    name S-13, 958 get STACK's verdict and message; 37 are valid for
    STACK's PHP and invalid here by a rule of the CAS side, which PHP alone
    does not decide (`0^0`, 3: Maxima's error, checked natively; `π` in a
    matrix or collection input, 34: "Enter a matrix", "Use the same
    collection type …"); 4 are invalid for both with this engine's message
    for a rule outside S-13 (`x+`, `sin(`, an apostrophe, an oversized
    answer); 1 adds STACK's error for a forbidden operator (HELM's
    `bodmas.xml` forbids `*`, a rule outside S-13); 0 disagree. Of all
    5,174 golden answers: 4,455 agree, 439 the other rules, 269 after
    STACK's PHP, 5 S-01 names (listed apart), 2 other message
    (two rules at once), 4 valid here but invalid for STACK by its
    forbidden operators (bodmas.xml, as before), 0 disagree. S-01's
    answers: 376 of 382 agree in verdict and message (in 0.4.0: 356 of
    376); the 14 `ta_perimeter` and `ta_area` answers now give the same
    message; `d+0*f` and the 5 feedback-variable answers stay as in 0.4.0.
  - **Golden diff** (`tools/golden.py diff --base` the 0.5.0 head; `update
    --change S-13 --drop-stale`): 446 rows changed, 80 added, 3 removed:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/compliance.jsonl` | 3 | 0 | 0 |
    | `stack/probe-questions.jsonl` | 44 | 0 | 0 |
    | `stack/probes.jsonl` | 2 | 0 | 0 |
    | `stack/questions-course.jsonl` | 32 | 0 | 0 |
    | `stack/questions-helm.jsonl` | 28 | 0 | 0 |
    | `stack/questions-library.jsonl` | 127 | 3 | 3 |
    | `stack/questions-project.jsonl` | 177 | 0 | 0 |
    | `stack/supplement.jsonl` | 33 | 77 | 0 |

    | Table | Before | After | Rows |
    |---|---|---|---|
    | `stack/compliance.jsonl` | other | false | 3 |
    | `stack/probe-questions.jsonl` | invalid 0.0 | graded 0.0 | 6 |
    | `stack/probe-questions.jsonl` | invalid 0.0 | graded 0.5 | 2 |
    | `stack/probe-questions.jsonl` | invalid 0.0 | graded 0.6666666 | 3 |
    | `stack/probe-questions.jsonl` | invalid 0.0 | invalid 0.0 | 33 |
    | `stack/probes.jsonl` | invalid | true | 1 |
    | `stack/probes.jsonl` | true | invalid | 1 |
    | `stack/questions-course.jsonl` | invalid 0.0 | graded 0.5 | 2 |
    | `stack/questions-course.jsonl` | invalid 0.0 | invalid 0.0 | 30 |
    | `stack/questions-helm.jsonl` | invalid 0.0 | graded 0.0 | 1 |
    | `stack/questions-helm.jsonl` | invalid 0.0 | invalid 0.0 | 27 |
    | `stack/questions-library.jsonl` | (new) | graded 0.0 | 3 |
    | `stack/questions-library.jsonl` | invalid 0.0 | graded 0.0 | 19 |
    | `stack/questions-library.jsonl` | invalid 0.0 | graded 0.5 | 2 |
    | `stack/questions-library.jsonl` | invalid 0.0 | graded 1.0 | 1 |
    | `stack/questions-library.jsonl` | invalid 0.0 | invalid 0.0 | 100 |
    | `stack/questions-library.jsonl` | invalid 0.0 | raised | 2 |
    | `stack/questions-library.jsonl` | passed | passed | 3 |
    | `stack/questions-project.jsonl` | invalid 0.0 | graded 0.0 | 10 |
    | `stack/questions-project.jsonl` | invalid 0.0 | graded 0.6666666667 | 2 |
    | `stack/questions-project.jsonl` | invalid 0.0 | invalid 0.0 | 165 |
    | `stack/supplement.jsonl` | (new) | value | 1 |
    | `stack/supplement.jsonl` | invalid 0.0 | graded 0.0 | 1 |
    | `stack/supplement.jsonl` | invalid 0.0 | graded 0.5 | 2 |
    | `stack/supplement.jsonl` | invalid 0.0 | graded 0.8 | 5 |
    | `stack/supplement.jsonl` | invalid 0.0 | invalid 0.0 | 25 |
    | `stack/supplement.jsonl` | raised (legacy code) | graded 0.0 | 23 |
    | `stack/supplement.jsonl` | raised (legacy code) | graded 1.0 | 6 |
    | `stack/supplement.jsonl` | raised (legacy code) | invalid 0.0 | 41 |
    | `stack/supplement.jsonl` | raised (legacy code) | other | 3 |
    | `stack/supplement.jsonl` | raised (legacy code) | passed | 3 |

    By rule (inputs of changed answer rows): `x²` 106 (the new message),
    `3,5` 106, `2 x` 106, `π` 106 (valid: 72; then a matrix or collection
    input's rule: 34), `ta_perimeter` and `ta_area` 14 (the part of the name that the message gives),
    `x+SIN` 1 (`input-rules.xml`:
    STACK's message instead of "Contains a forbidden word"). Two answers
    `π` in corpus `AlgMap-10-1.xml` and `AlgMap-13-1-.xml` now reach the
    response tree and raise "FacForm supports univariate rational
    polynomials", as `pi` did before (S-11). Answer tests: STACK's fixture
    rows with inverse trigonometric functions (compliance 3: from
    "unsupported" to false, as STACK, which its fixture marks -3, an
    expected mathematical failure; `tests/stack/native_compliance/
    policy.json` lists them, its scope pinned anew, and the test that the
    moved fixtures are stack-sympy's allows exactly these three entries;
    `native-stack.yml` allows 15 s a case: the third takes about 3 s), `AlgEquiv(atan(x),
    atan(x))` (probes: invalid → true), `AlgEquiv(0^0, 1)` (true →
    invalid, as STACK's CAS error). `input-text.xml` adds 77 rows.
    Question tests (above): corpus `AlgMap-1-6.xml`'s three `stack.tests`
    rows (`questions-library`, seeds 1536647851, 1858711800, 891319547) keep
    their outcome (`passed`) and change their inputs, `ans + 1` to 9, 9 and
    17; so its three answer rows with the question test's input typed as an
    answer (`ans + 1`, which S-13 made invalid because `ans` is a name a
    student may not type) are no longer generated and are removed (ids
    `14f2d3ad4ac8d581`, `36390a37664587ff`, `92f8385572a53c93`), and the
    answers 9, 9 and 17 are added (graded 0.0, as in the legacy code). No
    other question test, teacher's answer, variant or card of the corpus
    changes.

## 0.5.0 (21 October 2026)

STACK: only `e`, `pi`, `Pi`, `PI` and `i` (and Maxima's `%e`, `%pi`, `%i`)
are constants; `E` and `I` are variables, as in STACK (S-02; step-2 design
§9, order 2). A MINOR release (verdicts change); math-exercise's tables do
not change (H2).

### Grading changes

- **S-02: `E` and `I`.** Before, the engine read `I` as the imaginary unit
  and `E` as Euler's number (`expressions.py` `_NAMES`), so for
  P = I²R the answer `-R` scored 1 (the earlier probe set's
  `examples/stack/probes/physics-I.xml`), and `E` equalled `exp(1)`. STACK
  binds only `e: exp(1)`, `pi`, `Pi`, `PI` (`%pi`) and `i: %i`
  (`stackmaxima.mac:45-50`); `E` and `I` are a student's or an author's
  variables (an energy, a current). Now they are here too, in answers and
  in question variables (an author may assign `E` and `I`; `e`, `i`, `pi`
  stay reserved). Values that the engine writes as text and reads back
  (frozen variants, the question tests' inputs) write Euler's number and
  the imaginary unit as `%e` and `%i` (`expressions.source_text`): before,
  SymPy's `E` and `I`, which would now be read as the variables.
  `log(I*x)` is an ordinary logarithm now (the rule for symbolic complex
  logarithms names `i` and `%i`), and so is the rationalized-denominator
  rule's imaginary unit. Tests: `tests/stack/test_constants.py` (the
  verdicts of native STACK, the physics probe, frozen complex values);
  question `examples/stack/supplement/constants.xml` (teacher's answers
  `2*%e*x+E` and `3*%i+I`, with answers that write e and i in every way);
  four mutations (docs/goldens.md: `E` constant 42 rows, `I` constant 63,
  values written with `E` 22, with `I` 40).
  - **Native STACK** (`tools/stack_native/dual.py`, STACK `10d3233`, Maxima
    5.46): 44 answer tests with `E`, `I`, `e`, `i`, `%e`, `%i`, `pi`, `Pi`,
    `PI` (the physics probe, the earlier probe set's `E` rows, the supplement's
    answers, complex numbers): the same verdict in all 42 AlgEquiv,
    SameType, EqualComAss and FacForm tests; the two numerical tests of a
    variable (`E`, `I` in NumAbsolute/NumRelative) are invalid here and
    false there, which is S-05, not S-02. STACK adds the answer note
    `ATAlgEquiv_WrongCase` where an answer equals the teacher's up to case
    (`3+4*I` for `3+4*%i`), which this engine does not write (as before for
    `X` and `x`; the compliance table's two such rows). In
    `stack/probes`, 3 rows now agree with native STACK
    (`AlgEquiv(-R, I^2*R)`, `AlgEquiv(E, exp(1))`, `AlgEquiv(E*x, %e*x)`:
    false), none disagree: 131 of the 162 rows with a native verdict agree
    (before 128).
  - **Golden diff** (`tools/golden.py diff --base` the 0.4.0 head, with
    `update --change S-02 --drop-stale`): 29 rows changed, 100 added, 42
    removed, in four STACK tables:

    | Table | Changed | Added | Removed |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | 14 | 18 | 14 |
    | `stack/probes.jsonl` | 3 | 0 | 0 |
    | `stack/questions-library.jsonl` | 4 | 0 | 0 |
    | `stack/questions-project.jsonl` | 8 | 30 | 28 |
    | `stack/supplement.jsonl` | 0 | 52 | 0 |

    | Table | Before | After | Rows |
    |---|---|---|---|
    | `stack/probe-questions.jsonl` | (new) | graded 0.0 | 6 |
    | `stack/probe-questions.jsonl` | (new) | graded 1.0 | 3 |
    | `stack/probe-questions.jsonl` | failed | passed | 3 |
    | `stack/probe-questions.jsonl` | graded 0.0 (legacy code) | graded 0.0 | 6 |
    | `stack/probe-questions.jsonl` | graded 1.0 | graded 0.0 | 5 |
    | `stack/probe-questions.jsonl` | graded 1.0 (legacy code) | graded 1.0 | 3 |
    | `stack/probe-questions.jsonl` | other | other | 6 |
    | `stack/probes.jsonl` | true | false | 3 |
    | `stack/questions-library.jsonl` | other | other | 4 |
    | `stack/questions-project.jsonl` | (new) | graded 0.0 | 12 |
    | `stack/questions-project.jsonl` | (new) | graded 0.5 | 6 |
    | `stack/questions-project.jsonl` | (new) | graded 1.0 | 12 |
    | `stack/questions-project.jsonl` | graded 1.0 | invalid 0.0 | 2 |
    | `stack/questions-project.jsonl` | passed | passed | 6 |
    | `stack/supplement.jsonl` | (new) | value | 1 |
    | `stack/supplement.jsonl` | failed (legacy code) | passed | 3 |
    | `stack/supplement.jsonl` | graded 0.5 (legacy code) | graded 0.5 | 12 |
    | `stack/supplement.jsonl` | graded 0.5 (legacy code) | invalid 0.0 | 2 |
    | `stack/supplement.jsonl` | graded 1.0 (legacy code) | graded 0.0 | 5 |
    | `stack/supplement.jsonl` | graded 1.0 (legacy code) | graded 1.0 | 6 |
    | `stack/supplement.jsonl` | graded 1.0 (legacy code) | invalid 0.0 | 2 |
    | `stack/supplement.jsonl` | invalid 0.0 (legacy code) | invalid 0.0 | 18 |
    | `stack/supplement.jsonl` | other (legacy code) | other | 3 |

    Changed: the physics probe (`-R`: graded 1.0 → 0.0 at seeds 1-3; its
    variants `ta: -R` → `I**2*R`; its question tests now pass: failed →
    passed, 3), `options.xml` (`j: %i`; the answers `3 + 4*I`,
    `3.0 + 4.0*I`: 1.0 → 0.0, as STACK; its variants `3 + 4*I` →
    `3 + 4*%i`), `symmetric-positive-definite.xml` and its `-prt` twin (the
    answer `matrix([2,I],[-I,2])`: graded 1.0 → invalid "Use integers or
    exact fractions for the real and imaginary parts."; the question
    tests' inputs written `%i` instead of `I`, still passed), corpus
    `Complex_Convert_1.xml` (its variants' `z1` written with `%i`: 3
    `stack.instantiate` rows and 1 card; same values, same verdicts), and
    the three probes above. Added: the answer sets now generated with `%i`
    and the physics probe's new teacher's answer, the answers above that
    write `I` (`PROBE_ANSWERS`), and `constants.xml` (52 rows; its 4
    answers `ta`, `tb` are invalid by S-01 and name S-01 and S-02).
    Removed:
    the 42 answer rows generated from text that wrote the imaginary unit
    `I` or from the old `-R` (`options.xml` 8, `physics-I.xml` 6,
    `symmetric-positive-definite*.xml` 28); their answers now come as the
    `%i` rows with the same verdicts, and `3 + 4*I`,
    `matrix([2,I],[-I,2])` stay as answers of their own (above).
    No qtest outcome and no teacher's answer of the corpus changes
    (`examples/stack/corpus`, `corrected`, `upstream`): only
    `Complex_Convert_1.xml`'s frozen text.
    Removed rows (ids): `stack/probe-questions.jsonl` `050ba53f680ce59e`,
    `4e71a326b3e06f72`, `53d744a9d65e6e45`, `5e4e7516bbd0a644`,
    `692fd246817edfc0`, `7dae19be97bc25d3`, `8ee6cb6ae290a136`,
    `99c14c7573f31a4e`, `9b11a94694b72fa3`, `c49d744dc2a79af0`,
    `c6336b0451a7d363`, `cd7fcbc23844c51f`, `d1e8bf2caf6991a5`,
    `d9e714a332e95974`; `stack/questions-project.jsonl`
    `00d769b134f50e34`, `0bcea440e57bfe06`, `1ee8935d85b575bb`,
    `20e4ae7a8beae768`, `238238804237bb85`, `2ba8193d62fc62f1`,
    `3f7d165681ba47cf`, `42b964a621bb50a5`, `4e974eb94a09631e`,
    `53dc73f028976551`, `56eecf40c84de7c6`, `5edf4c66266a4a13`,
    `61f296029afddc3e`, `62261255b0d5696a`, `747f50145806d931`,
    `751bcb56560fcf0b`, `7da47c0df9c45a41`, `89a79858d43d10a3`,
    `8f1eb4aecda78ff9`, `a7200147f979efbc`, `a80b05095d453277`,
    `b41b363e2f1eb831`, `c0c8c57136e60bbb`, `d816a5290fe77926`,
    `e58c237563333898`, `f4ac380fe9772913`, `f5b937299d5b45ec`,
    `fa1c85838dd83ff2`.

- `tools/golden.py update --drop-stale`: removes the rows that today's
  inputs no longer give and lists them (the CHANGELOG names them;
  check-changelog).

## 0.4.0 (21 October 2026)

S-01 (0.3.0), follow-ups in ctm-checkers (step-2 design
§9; the first of the set S-01 follow-ups, S-02, S-13). A MINOR release: a
question whose teacher's answer no student could enter now stops the build
(a new author error), and the STACK tables gain rows. No verdict of an
existing row changes; math-exercise's tables do not change (H2).

### Grading changes

- **S-01, follow-ups (second and third follow-up).**
  - A teacher's answer that uses the name of a question or feedback
    variable cannot be entered by any student, since 0.3.0 forbids such
    names in answers: `instantiate` now stops the build with
    "input[…]/tans: the teacher's answer uses t, the name of a question or
    feedback variable, which a student may not type (S-01): no student could
    enter this answer". Before, the build noticed only if a question test
    happened to cover it (the code before 0.3.0 misgraded such questions
    instead). No question of `examples/stack/` has such an answer: every
    `stack.import`, `stack.instantiate`, `stack.tests` and `stack.card` row
    is unchanged. Test: `tests/stack/test_forbidden_variables.py`
    (`test_a_teacher_answer_a_student_cannot_type_stops_the_build`, also in
    collections and matrices); question
    `examples/stack/supplement/teacher-answer-clash.xml`.
  - The feedback variables of every response tree, separated by
    semicolons or newlines, are forbidden (0.3.0 did so; no row or test
    reached a second tree or a newline, so reading only the first tree, or
    splitting at semicolons only, went unnoticed). Their names now come from
    the one grammar of the assignments
    (`expressions.assignment_statements`, which `assignments` uses too)
    instead of a pattern of their own. Tests:
    `test_the_feedback_variables_of_every_response_tree`,
    `test_assignment_statements`; question
    `examples/stack/supplement/forbidden-variables-prts.xml` (its answers
    `w`, `zz`, `sa+zz`; `ANSWERS_ONLY`).
  - Mutations (`tests/test_mutations.py`, docs/goldens.md): only the first
    response tree's feedback variables (3 rows), the assignments split at
    semicolons only (180), no check of the teacher's answers (3); the S-01
    mutation of the feedback variables follows the new code (9 rows).
  - **Native STACK** (`tools/stack_native/check_validation.py`, STACK
    `10d3233`): 376 answers name a question or feedback variable: 356 agree
    in verdict and message, 15 agree in verdict with another list of names in
    the message (S-13, as in 0.3.0), 5 name only feedback variables (`d`,
    `sa`, and the new `w`, `zz`, `sa+zz`; listed apart, S-01); 0 disagree.
  - **Golden diff** (`tools/golden.py diff --base be8caa3`): 7 rows added
    to `stack/supplement`, none changed or removed. The 3 answers of
    `forbidden-variables-prts.xml` are invalid (the legacy code graded `w`
    0.5, `zz` and `sa+zz` 0.0); `teacher-answer-clash.xml`'s import (as
    the legacy code's) and its 3 variants (seeds 1 to 3: raised; the legacy
    code built them). The 6 rows that differ from the legacy code name S-01.

- Tools (first follow-up): `golden.py check-changelog` also
  fails a pull request that removes a golden row, or changes a row in
  another field than its result (`tags`, `native`), unless the CHANGELOG
  section of the version names the row by its id; `golden.py diff` lists
  such rows. `manifest.json` keeps the first version of a grading change
  and lists every version that wrote rows naming it (`versions`); the
  STACK tables' lines of `PROVENANCE.md` say how many rows hold
  ctm-checkers' result after a grading change (should-fix 5).
- Docs (should-fix 5): docs/goldens.md no longer says that
  `course-b-rank-pivots.xml` accepts `r` and `P` as answers.

## 0.3.0 (21 October 2026)

STACK: a student answer may no longer name a question variable or a
feedback variable (step-2
design §9, order 1). A MINOR release, as every release that changes a
verdict while `0.x`; stack-sympy pins it. math-exercise's tables do not
change (H2).

### Grading changes

- **S-01: the names of question and feedback variables in student
  answers.** Before, student input read the question's frozen variables
  (`expressions.py` `evaluate`, `engine.py` `_input_validation`): `ta` in
  `polynomial-expansion.xml` previewed as `x^2+7x+12` and scored 1, as did
  `r` and `P` in `course-b-rank-pivots.xml`, `T` in `determinant-one.xml`
  and `d` in `python-checker.xml`; a feedback variable leaked the same way
  through the answer tests (`d` in the new supplement question scored 1).
  Now validation rejects such an answer before evaluating it: the input is
  invalid with the message "Forbidden variable or constant: ta." for each name, in order,
  with no preview and no response tree. Question tests still resolve the
  names on the author's side (`_qtest_answer`): no `stack.tests` row
  changes. Feedback variables are forbidden too: this engine's answer tests
  evaluate the student's expression where they are defined.
  Tests: `tests/stack/test_forbidden_variables.py` (the earlier probe set's leak cases,
  their question tests, feedback variables, names inside expressions,
  names that only look alike, every golden answer row); five mutations
  (`tests/test_mutations.py`, docs/goldens.md).
  - **Native STACK.** `tools/stack_native/check_validation.py` (new; the
    `native` job of `native-stack.yml`) validates every golden answer that
    names a variable with STACK's own PHP input validation (STACK
    `10d3233`, PHP 8, no Maxima): of 373 such inputs, 356 get the same
    verdict and message; 15 the same verdict (`forbiddenVariable`) with
    another list of names in the message (14 S-13 cases, such as
    `ta_perimeter`; and `d+0*f`, which names a feedback variable); 2 name only a
    feedback variable: invalid here (S-01), listed apart.
  - **Golden diff** (`tools/golden.py diff --base 8c3db5e`): 366 rows
    changed and 6 added, all `stack.answer` rows in which an answer names a
    question or feedback variable (the generated answer sets have every
    question variable's name in each input since 0.2.0, and leak.py's
    answers); no row removed, no other call, no `math_exercise` table.
    372 rows name S-01 (`changes`) and keep stack-sympy's result as
    `legacy`.

    | Table | Changed | Added | Before → after (rows) |
    |---|---|---|---|
    | `stack/questions-project` | 127 | 0 | graded 1.0 → invalid 27; graded 0.6666666667 → invalid 14; graded 0.0 → invalid 8; invalid → invalid 78 |
    | `stack/questions-library` | 140 | 0 | graded 1.0 → invalid 37; graded 0.5 → invalid 2; graded 0.0 → invalid 63; invalid → invalid 38 |
    | `stack/questions-helm` | 64 | 0 | graded 1.0 → invalid 1; graded 0.0 → invalid 3; invalid → invalid 60 |
    | `stack/questions-course` | 16 | 0 | graded 1.0 → invalid 4; graded 0.0 → invalid 2; invalid → invalid 10 |
    | `stack/probe-questions` | 13 | 0 | graded 1.0 → invalid 8; graded 0.6666666 → invalid 3; graded 0.5 → invalid 2 |
    | `stack/supplement` | 6 | 6 | graded 1.0 → invalid 2; graded 0.8 → invalid 3; invalid → invalid 1; new: invalid (the legacy code: graded 1.0 5, graded 0.0 1) |

    In the 367 inputs that changed, 265 were valid and previewed the
    variable's value; 102 were invalid with a message computed from that
    value, which told the student something about it too ("Enter a
    matrix", "Use the same collection type as the teacher answer", the
    matrix dimensions, "Enter a numerical answer"). Each is now
    "Forbidden variable or constant: …". The "invalid → invalid" rows had
    such an input, or another input that was invalid already. By question
    file (rows; the names typed; the result before):

    | Table | File (examples/stack/) | Rows | Names typed | Before |
    |---|---|---|---|---|
    | `probe-questions` | `probes/thirds.xml` | 3 | `ta` | graded 0.6666666 ×3 |
    | `probe-questions` | `probes/quiet.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `probe-questions` | `probes/twoparts.xml` | 4 | `a`, `b` | graded 0.5 ×2, graded 1.0 ×2 |
    | `probe-questions` | `probes/numabs-branch.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `probe-questions` | `probes/options.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `probe-questions` | `probes/eqtype.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `probe-questions` | `probes/physics-I.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `probe-questions` | `probes/crash.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `questions-course` | `course-b-rank-pivots.xml` | 12 | `B`, `P`, `r` | graded 1.0 ×4, invalid 0.0 ×8 |
    | `questions-course` | `course-b-nullspace.xml` | 2 | `A` | graded 0.0 ×2 |
    | `questions-course` | `course-c-nullspace.xml` | 2 | `A` | invalid 0.0 ×2 |
    | `questions-helm` | `upstream/rounding-three-dp.xml` | 60 | `a1`, `a2`, `a3`, `a4`, `ta1`, `ta2`, `ta3`, `ta4`, `ta5`, `ta6` | invalid 0.0 ×60 |
    | `questions-helm` | `upstream/bodmas.xml` | 4 | `a1`, `a2`, `a3`, `ta` | graded 0.0 ×3, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-4-13.xml` | 6 | `A`, `B`, `C`, `D`, `p`, `ta` | graded 0.0 ×4, graded 1.0 ×2 |
    | `questions-library` | `corrected/AlgMap-6-4.xml` | 2 | `p`, `ta` | graded 0.0 ×1, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-11-8.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `questions-library` | `corrected/7-3-26-(Write-sim-eqns-with-matrices).xml` | 28 | `a1`, `a2`, `a3`, `a4`, `a5`, `a6`, `a7`, `a8`, `a9`, `b1`, `b2`, `b3`, `ta1`, `ta2` | graded 1.0 ×2, invalid 0.0 ×26 |
    | `questions-library` | `corpus/AlgMap-8-10.xml` | 8 | `a`, `b`, `c`, `d`, `fta`, `ta`, `u`, `v` | graded 0.0 ×6, graded 1.0 ×2 |
    | `questions-library` | `corpus/AlgMap-13-1-.xml` | 6 | `a`, `b`, `cf1`, `cf2`, `ta`, `v` | graded 0.0 ×5, graded 1.0 ×1 |
    | `questions-library` | `corpus/Complex_Convert_1.xml` | 9 | `argset`, `argsol`, `modsol`, `n1`, `principaltheta`, `rval`, `x`, `y`, `z1` | graded 0.0 ×1, invalid 0.0 ×8 |
    | `questions-library` | `corpus/LinearAlgebra_elementary_3.xml` | 3 | `avar`, `correctanswer`, `wronganswer1` | graded 0.0 ×1, graded 1.0 ×1, invalid 0.0 ×1 |
    | `questions-library` | `corpus/AlgMap-9-6.xml` | 2 | `ta`, `v` | graded 0.0 ×1, graded 1.0 ×1 |
    | `questions-library` | `corpus/Logs_1.xml` | 5 | `a`, `correctanswer`, `n`, `wronganswer1`, `wronganswer2` | graded 0.0 ×4, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-4-1.xml` | 4 | `a`, `b`, `c`, `ta` | graded 0.0 ×3, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-1-5.xml` | 4 | `a`, `b`, `p`, `ta` | graded 0.0 ×2, graded 1.0 ×2 |
    | `questions-library` | `corpus/AlgMap-14-1.xml` | 7 | `cf1`, `cf2`, `f`, `k1`, `ta`, `ta2`, `v` | graded 0.0 ×5, graded 1.0 ×2 |
    | `questions-library` | `corpus/AlgMap-9-1.xml` | 5 | `cf1`, `k1`, `k2`, `ta`, `v` | graded 0.0 ×4, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-10-1.xml` | 5 | `cf1`, `fac`, `k1`, `ta`, `v` | graded 0.0 ×4, graded 1.0 ×1 |
    | `questions-library` | `corrected/AlgMap-1-5.xml` | 4 | `a`, `b`, `p`, `ta` | graded 0.0 ×2, graded 1.0 ×2 |
    | `questions-library` | `corpus/AlgMap-11-1.xml` | 4 | `ta1`, `ta2` | graded 0.5 ×2, graded 1.0 ×2 |
    | `questions-library` | `corpus/AlgMap-2-1.xml` | 2 | `n`, `ta` | graded 0.0 ×2 |
    | `questions-library` | `corpus/AlgMap-6-7.xml` | 4 | `a`, `b`, `ta`, `v` | graded 0.0 ×3, graded 1.0 ×1 |
    | `questions-library` | `corpus/LinearAlgebra_elementary_1.xml` | 3 | `avar`, `correctanswer`, `wronganswer1` | graded 0.0 ×1, graded 1.0 ×1, invalid 0.0 ×1 |
    | `questions-library` | `upstream/algmap-6-1.xml` | 5 | `a`, `b`, `c`, `d`, `ta` | graded 0.0 ×4, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-1-6.xml` | 4 | `a`, `b`, `c`, `ta` | graded 0.0 ×3, graded 1.0 ×1 |
    | `questions-library` | `corrected/AlgMap-2-5.xml` | 4 | `a`, `b`, `c`, `ta` | graded 0.0 ×3, graded 1.0 ×1 |
    | `questions-library` | `corpus/LinearAlgebra_elementary_4.xml` | 3 | `avar`, `correctanswer`, `wronganswer1` | graded 0.0 ×1, graded 1.0 ×1, invalid 0.0 ×1 |
    | `questions-library` | `corpus/LinearAlgebra_elementary_2.xml` | 3 | `avar`, `correctanswer`, `wronganswer1` | graded 0.0 ×1, graded 1.0 ×1, invalid 0.0 ×1 |
    | `questions-library` | `corpus/AlgMap-2-5.xml` | 4 | `a`, `b`, `c`, `ta` | graded 1.0 ×4 |
    | `questions-library` | `corpus/AlgMap-7-1.xml` | 2 | `a`, `ta1` | graded 0.0 ×1, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-6-4.xml` | 2 | `p`, `ta` | graded 0.0 ×1, graded 1.0 ×1 |
    | `questions-library` | `corpus/AlgMap-8-5.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `questions-project` | `finite-author-helpers.xml` | 54 | `a`, `common`, `converted`, `difference`, `ordered`, `present`, `size`, `sub`, `unordered` | graded 0.6666666667 ×12, graded 1.0 ×6, invalid 0.0 ×36 |
    | `questions-project` | `determinant-one.xml` | 2 | `T` | graded 1.0 ×2 |
    | `questions-project` | `rational-equivalence.xml` | 6 | `m`, `n`, `ta` | graded 0.0 ×4, graded 1.0 ×2 |
    | `questions-project` | `numerical-measurement.xml` | 25 | `p`, `q`, `ta_area`, `ta_perimeter` | invalid 0.0 ×25 |
    | `questions-project` | `finite-collections.xml` | 18 | `a`, `ordered`, `unordered` | graded 1.0 ×6, invalid 0.0 ×12 |
    | `questions-project` | `nested-collections.xml` | 6 | `a` | graded 0.6666666667 ×2, invalid 0.0 ×4 |
    | `questions-project` | `python-checker.xml` | 2 | `d` | graded 1.0 ×2 |
    | `questions-project` | `zero-product.xml` | 2 | `ta` | graded 1.0 ×2 |
    | `questions-project` | `hyperbolic-equivalence.xml` | 2 | `ta` | graded 1.0 ×2 |
    | `questions-project` | `polynomial-expansion.xml` | 6 | `a`, `b`, `ta` | graded 0.0 ×4, graded 1.0 ×2 |
    | `questions-project` | `boolean-equivalence.xml` | 2 | `ta` | graded 1.0 ×2 |
    | `questions-project` | `bounded-matrices.xml` | 2 | `M`, `a` | graded 1.0 ×1, invalid 0.0 ×1 |
    | `supplement` | `supplement/input-rules.xml` | 5 | `M` | graded 0.8 ×3, graded 1.0 ×1, invalid 0.0 ×1 |
    | `supplement` | `supplement/score-modes.xml` | 1 | `ta` | graded 1.0 ×1 |
    | `supplement` | `supplement/forbidden-variables.xml` | 6 (new) | `d`, `f`, `k`, `sa`, `ta` | graded 0.0 ×1, graded 1.0 ×5 |

    The new rows are S-01's own question,
    `examples/stack/supplement/forbidden-variables.xml` (question variables
    `k`, `f`, `ta`; feedback variables `d`, `sa`): only its six answers,
    each naming a variable (`ta`, `d`, `sa`, `2ta-ta`, `k*2*x+1`, `d+0*f`),
    so that the diff holds no other row (`golden_stack.ANSWERS_ONLY`).

- Tools for grading changes (docs/goldens.md, "Grading changes"):
  `tools/golden.py update --change NAME` runs every row with `src/` and
  writes what changed, a changed row keeping the legacy code's result as
  `legacy` (what the legacy adapter verifies) and naming the change in
  `changes`; `diff --base REF [--rows]` writes the golden diff;
  `check-changelog --base REF` (CI, on pull requests) holds a pull request to
  the rules: STACK's and math-exercise's rows never change together (H2),
  each changed result names its change, a new MINOR version (0.x), the change
  under "Grading changes" here. `manifest.json` and `PROVENANCE.md` name
  the change and its version.
- `tools/stack_native/check_validation.py` and `validation.php`: STACK's
  own input validation as an oracle (above), with STACK's Moodle emulation
  of its API.
- Test edit: `tests/stack/test_nested_collections.py`'s learner answers
  `[d]`, `[[alias]]` and `{d}` name question variables; they are still
  invalid, now with S-01's message instead of the rule on decimal author
  aliases, which a learner can no longer reach.

## 0.2.0 (20 October 2026)

stack-sympy's STACK engine moves here (consolidation step 2, C3): its Python
code as it was at stack-sympy `f450bcd`, relicensed AGPL-3.0-or-later by the
CTM team, its authors. No grading changes: every golden row is reproduced
as before, the STACK tables recorded from stack-sympy's own code included.

- `ctm_checkers.stack`: stack-sympy's `stack_sympy` package (its 14 modules
  but `basis_helper.py`, whose `assess_basis` is `ctm_checkers.matrix`'s,
  the same function), with its build-time command line
  (`python -m ctm_checkers.stack.cli render|test`, the card's HTML as
  before) and the page's calls `stack.validate`, `stack.grade` and
  `stack.tests` of `browser.call` (stack-sympy's worker requests, with their
  envelope; `ctm_checkers.stack.page`).
- A wheel and a page script of its own for the STACK engine
  (`ctm_checkers_stack-<version>-py3-none-any.whl`, `ctm-checkers-stack.js`
  with `CTMCheckersStack.install(py)`, `checkers.json` `parts.stack`), so
  that pages with math-exercise never carry it (design §13 item 5);
  ctm-libs' load of the installed package (`pkgutil.walk_packages`) sees no
  STACK module there. `ctm_checkers/__init__.py` joins the two wheels on
  `sys.path` (`pkgutil.extend_path`); pip installs them as `ctm-checkers` and
  `ctm-checkers-stack`. The page scripts give their URL (`scriptURL`) for
  workers that load them.
- `examples/stack/`: the STACK question XML, its one home (stack-sympy's
  `questions/`, which its site now copies from here), with each folder's
  licence; `matrix-checkers.py` imports `ctm_checkers.matrix`.
- `tests/stack/`: 24 of stack-sympy's 26 test modules (not its render test,
  nor the corpus-page test, which stay with its site), its fixtures, and its
  browser tests of the report's pages (`test_report_ui.py`, run by
  `native-stack.yml` after the report);
  `tools/stack_native/`: its native STACK comparison, compliance report,
  corpus replay and fixture import, and the earlier probe set's `dual.py`;
  `reports/stack-compliance/`: the report's Quarto project;
  `.github/workflows/native-stack.yml`: its CI (reusable: stack-sympy's site
  calls it at its pin and publishes the report). The report's browser parity
  runs in Pyodide 0.28.3 (ctm-libs' page runtime, which stack-sympy's worker
  now uses; before: 0.27.2) and installs the engine with the page scripts.
- Golden tables: the STACK tables are verified with ctm_checkers.stack too
  (from `src/`, the wheels, and the page scripts in Pyodide); 25 mutations
  of the STACK engine and its basis checks must fail them
  (`tests/test_mutations.py`; six of them only the course-material table
  reaches), and
  `stack/supplement` (153 rows, recorded with stack-sympy's code) reaches the
  rules that only mutations reached: NumAbsolute's and NumRelative's bounds,
  AlgEquiv's numeric rejection screen, response-tree scores outside [0, 1],
  and input rules (forbidden words in any case, the numerical input's type,
  lowest terms with two negative numbers, and/or precedence in the
  validation's LaTeX, the 64-entry matrix limit). `tests/stack/test_page.py`
  tests the page's calls (`stack/page.py`).
- The corpus baseline (`examples/stack/corpus/baseline.json`) names the
  engine it was recorded with: only its `engine_revision`,
  `adapter_source_sha256` and `python_version` changed.

- The page's call text is ctm-libs' (`MathExerciseRuntime.callCheckers`),
  documented exactly in docs/api.md:
  `import builtins as _ctm_builtins` and then
  `_ctm_builtins.__import__("ctm_checkers.browser", fromlist=["call"]).call(name, _ctm_builtins.globals())`.
  It looks up no name in the page's namespace, which learner code shares (a
  learner's `__import__ = None` stopped every check of math-exercise 0.10.0).
  The install code leaves no name in the namespace: the `_ctm_import` and
  `_ctm_globals` that 0.1.0 (`4bd916d`, in CTM Assessment 0.10.0) left are
  gone (ctm-libs removes them after an install of 0.1.0 and keeps doing so),
  and `browser.call` without `_ctm_request` raises a
  `RuntimeError` naming the call instead of running an empty request.
- STACK golden tables (`tests/golden/stack/`, 5,821 rows in ten tables;
  docs/goldens.md), recorded from stack-sympy `f450bcd` with its own code
  before its engine moves here: STACK's answer-test fixtures through the
  compliance runner, stack-sympy's port regressions and reference cases,
  every example question (import, the cards of stack-sympy's site, variants
  at the site's seeds and, for CTM's own and the course's questions, at 1 to
  3, question tests and generated answers), and the probes of the
  earlier answer-test probes with their native verdicts. The legacy
  adapter (`golden.py verify --stack-legacy`, CI on Python 3.9 to 3.13 and in
  Pyodide 0.27.2 and 0.28.3) reproduces every row. The inputs: STACK's
  example questions in `examples/stack/` (their one home from now on,
  stack-sympy's `questions/`) and its fixtures in `tests/stack/`.
- Licences of the STACK test data (AC, 20 October 2026), each with its
  notice in `tests/golden/PROVENANCE.md`, README and `examples/stack/README.md`;
  the code is AGPL-3.0-or-later whatever the licence of a table, and no
  wheel or page script contains test data:
  - `stack/questions-course` (232 rows) is course material, labelled as
    such: the three questions derived from the course ingmat3a_ntnu
    (Andrey Chesnokov), among them S-01's test case
    `course-b-rank-pivots.xml`, under CC BY-SA 4.0 with their source record;
    as in `stack/questions-project`, the checker file they use
    (`examples/stack/matrix-checkers.py`) and the generated answers are
    AGPL-3.0-or-later.
    No other table holds course rows (design §13 item 7 still holds for
    the math tables and for rows generated from course repositories).
  - `stack/questions-helm` (179 rows) and the two HELM questions are
    CC BY-NC 4.0 (NonCommercial), kept as test data only.
  - The CTM-authored example XML keeps CC BY-SA 4.0.
- Golden tables: three supplementary requests (88 in all) for rules that
  only mutations reached in the second round: an imaginary part
  between 1e-9 and 1e-3, boolean graph node identifiers, and how
  `_math_response_json` spells numbers (positional from 1e-6 to below
  1e21, as JSON.stringify); `tests/test_mutations.py` has 24 mutations.
- Tools: `build.py --check --released-base <commit>` (CI: the base commit)
  requires the releases recorded on the base branch unchanged, so a pull
  request cannot rewrite a released entry together with the code;
  `golden.py` resolves a relative `CTM_UMBRELLA` where it starts; the
  umbrella pin is ctm-assessment's merge of PR #14 (`9ed46a4`).

## 0.1.0 (19 October 2026)

The checker code of math-exercise, moved verbatim from math-exercise 0.10.0
(consolidation step 2, design in ctm-assessment
`docs/consolidation/2026-10-step2.md`). No grading changes: the built wheel
reproduces every golden row on Python 3.9 to 3.13 and in Pyodide 0.27.2 and
0.28.3, and so does math-exercise 0.10.0's own code. STACK's engine follows
in 0.2.0.

- Golden verdict tables for math-exercise, recorded from math-exercise 0.10.0
  before any code moved: every grading call of math-exercise's own examples as
  the umbrella's parity harness captured it at the runtime boundary (672
  requests, 932 custom-checker requests, 33 authored questions; capture of
  ctm-assessment 10f8c9d), the `#| checker:` namespace, 85 supplementary
  requests and the rounding rule (1020 rows, and 561 through variants.py),
  with results for every Python from 3.9 to 3.13. `tools/golden.py` verifies
  them against the legacy code or ctm-checkers, natively and in Pyodide
  (`tools/pyodide/verify.cjs`), records authored rows with the harness's own
  recorder (`authored_record.py` of the pinned umbrella commit), and imports
  a new capture with one command.
  The captured tables alone fail on both numeric mutations of the step-2
  design (rounding half to even; tolerance `<`), and the tables fail on all
  21 mutations of the checks in `tests/test_mutations.py`.
- `ctm_checkers.math_exercise`: `check`, `check_custom`, `namespace` (the
  names a `#| checker:` sees, as before), `learner_strings` and `admit` (the
  dunder rule), `round_places`, `sigfigs_round` and `parse_tolerance`
  (standard library only), the authored question tests (`authored`, with
  question-tests.py's command line), `symbols(vars)`;
  `core.result.normalize_result`, `matrix.assess_basis`,
  `graph.graph_from_response`, `testing.run_tests(check, symbols, tests, *,
  namespace, base)`.
- `ctm_checkers.browser.call(name, caller)`: the single entry from the page,
  one JSON request (`_ctm_request`) instead of thirteen `_math_*` globals.
- `_extensions/ctm-checkers/`, generated by `tools/build.py`: the wheel and
  the page script `ctm-checkers.js`, which carries the wheel and its own
  install code (`CTMCheckers.install(py)`, only `globals.set` and
  `runPythonAsync`; it looks up no name in the page's namespace, and each
  install has its own payload variable).
- `tools/released.json`: a released version never changes (`build.py
  --check`), so its HTML dependency path always holds the same script.
