# Authored question tests

The shared runner is ctm_checkers.testing.run_declarative. A component supplies
its real grading callback; the runner resolves inputs and checks expectations.
It imports neither math-exercise nor STACK. Math uses its existing check and
check_custom, with the existing learner admission rule. Grading code and golden
rows are unchanged. STACK's XML qtests are unchanged; H1 can use the same
format with its own CAS resolver and grading adapter.

For ordinary math-exercise blocks:

    #| partial-credit: true
    #| field-labels: derivative,tangent
    #| tests:
    #|   - name: a sign error
    #|     answers: [raw("-2*x"), raw("2*x+1")]
    #|     expect: [wrong, correct]
    #|     score: 0.5
    #|     partial: true

answers can instead be a mapping using the field labels exactly. The list
form follows rendered field order; unlabelled ordinary fields use their
one-based ordinal as a string in mappings. Labels must be unique. Teacher
keys come from scalar, vector and fixed-matrix answer markers; resolved
variants can pass the same runner a teacher mapping and exact question
variables. This PR does not replace the existing variant generator.

Each test needs a unique name, answers or response, and an expectation.
expect is an overall verdict, a field-order list, a mapping by field name,
or an object with status, score, partial and/or answer-note. Field values
can also be such objects. A top-level score/partial checks the overall
result in addition to field expectations. Scores compare within 1e-9.
Unknown keys and mismatched fields fail the build. Invalid, error or empty
outcomes need an explicit matching verdict, overall or in each asserted
invalid field; score zero or partial false never means invalid implicitly.
The partial flag checks the actual verdict, with native form/exact details
reported as partial when the browser reports them that way.

For built-in maths checks, a blank or unreadable field earns zero. Other
fields keep their marks with partial credit. Without it, one such field
makes the overall answer wrong. If no field can be graded, the overall
verdict is invalid. For example, use this test for two fields with keys
1 and 2.

    #| partial-credit: true
    #| tests:
    #|   - name: one answer still unfinished
    #|     answers: [raw("1"), raw("7+")]
    #|     expect: [correct, invalid]
    #|     score: 0.5

Use `empty` for a blank field. If a numerical key cannot be evaluated or
read to the requested precision, its field is left out of the average.
The build reports the key error unless the test explicitly expects
`invalid` or `error` for that field.

Expressions use the question's symbols and resolved variables, exact rational
arithmetic and SymPy functions such as diff, factor, sqrt and Matrix. They
are computed before being written in student input syntax. Use raw("...")
for the exact text a student types, including spelling, spaces and unreduced
fractions. Literal strings are never passed to sympify. Custom graphical
fixtures use response with nested values evaluated in the same environment;
literal text values use raw("..."). Numeric JSON leaves cross the same finite
IEEE754 boundary as browser JSON; resolved question variables and teacher
answers stay exact. Field verdicts for custom graders require
the real checker's assessment.fields; an overall verdict always works.

The Python test(check, symbols) form and sidecar .py files retain their existing
contract. No legacy custom runner is unified here.

Run the component's direct script, never python -m:

    python _extensions/math-exercise/question-tests.py lesson.qmd

Native declarative YAML needs SymPy and PyYAML on the render machine. The
browser wheel does not import PyYAML. The direct command and Quarto's --stdin
path use the same adapter. A failed test stops the build with the exercise
label and test name. Exercises without tests still need no native Python.

The direct command also checks static answer keys on exercises without tests.
It grades each key against itself with the exercise's options, including
numeric precision, variable assumptions, domains and written form. An answer
that cannot earn full credit stops the check. So does a key with a `Sum`,
`Integral` or `Limit` that has no value, such as `Sum((-1)**n, (n, 0, oo))`:
it matches its own text, but no other answer can be compared with it. (A sum that
SymPy could only read by adding up many terms, such as `Sum(sin(n)/n, (n, 1, oo))`, is not
worked out for this check, and is kept.) `forbid-calls` is the one option
this check ignores: a key may call `integrate` while students may not. Question tests grade with it, so a
test answer such as `raw("diff(x^2, x)")` under `forbid-calls: diff` expects `rejected` for its field (or
`wrong` for the question). The variants adapter checks
resolved teacher answers when it generates the variants.

The check of the teacher's own answers covers the modes equivalent, exact,
numeric, set, string and string_ci, and drag-and-drop inputs
(docs/parsons.md). The model answer of each drag-and-drop input is checked
as a student's answer, with the request the page sends, before the
question's tests run. An answer that repeats an item without `clone`, uses a
key that is not an item, or breaks `depends` stops the build. An input with
only `depends` has no model answer to check. A question without tests runs
no native Python, so give it at least one test to have its model answers
checked when the page is built. Mode custom is excluded: its checker decides
what is right, so the author's tests are the only check.

For an exact answer, keep the key within the learner input limits of 4,096
characters and 2,048 tokens. Numeric key literals support up to 10,000 digits.
A number written with an exponent above 100000 (`1e100001`) cannot be checked:
such a key stops the build. A power whose exponent is beyond the range of a
floating-point number (`9^9^9^9`) is not computed, so it matches only an answer
with the same expression.
For `lowest_terms` and exact answers, sparse polynomials can be checked against an integer divisor by combining
coefficients. A linear divisor can be tested by substitution. If a common factor cannot
be checked within the expansion limit, simplify the fraction in the key.

Code and the newly authored fixtures are AGPL-3.0-or-later. No course-derived
golden rows or third-party question fixtures are copied by this change.
