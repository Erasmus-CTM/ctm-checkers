# Provenance of the golden tables

Written by `tools/golden.py`; do not edit.

Some large expected tables are stored as `.jsonl.gz`; their logical `.jsonl` names below are unchanged.
`table-storage.json` binds each compressed table to its reviewed raw SHA-256, byte count and row count.
These are static expected test cases, not uploaded test logs. Shared readers verify the raw identity before grading.

Captured rows come from math-exercise's own examples (licence: AGPL-3.0-or-later),
rendered at math-exercise `8ab1b253d8d49f7a02753f1a33c6fc578352bc7f` with CTM Assessment and graded by the umbrella's
parity harness (`ctm-assessment integration/pyodide-parity/run.cjs --capture`, ctm-assessment `10f8c9d01d519e81e61ec99fdf2cc78333824d24`) at the runtime
boundary of math-exercise.js under Pyodide 0.27.2 (Python 3.12.7, SymPy 1.13.3, PYTHONHASHSEED 0), Pyodide 0.28.3 (Python 3.13.2, SymPy 1.13.3, PYTHONHASHSEED 0).
No math_exercise table holds rows derived from courses or the umbrella's example site (step-2 design §13 item 7);
the one table of course material is STACK's `stack/questions-course.jsonl` (below).
Inputs: each captured request is what a rendered page of math-exercise's example site sent to the checker library;
the answers typed into the pages come from math-exercise itself (answer keys, authored tests, variant fixtures) or
were written for the harness in the umbrella under AGPL-3.0-or-later (probe sets and boundary probes,
challenge answers, teacher answers). The inputs of the recorded suites are written here (`tools/golden.py`).
Recorded suites and the per-version results of Python versions without a Pyodide build were recorded with
math-exercise's own code at `905d06fc89d173af224c6460139a32b12033867b`.

| File | Rows | Source | Licence |
|---|---|---|---|
| `math_exercise/authored-math-exercise.jsonl` | 33 | captured from math-exercise `8ab1b253d8d4` | AGPL-3.0-or-later |
| `math_exercise/custom-probes-math-exercise.jsonl` | 932 | captured from math-exercise `8ab1b253d8d4` | AGPL-3.0-or-later |
| `math_exercise/requests-math-exercise.jsonl` | 672 | captured from math-exercise `8ab1b253d8d4` | AGPL-3.0-or-later |
| `math_exercise/sources-math-exercise.jsonl` | 61 | captured from math-exercise `8ab1b253d8d4` | AGPL-3.0-or-later |
| `math_exercise/namespace.jsonl` | 1 | recorded with math-exercise `905d06fc89d1` (Python 3.9, 3.10, 3.11, 3.12, 3.13) | AGPL-3.0-or-later |
| `math_exercise/requests-supplement.jsonl` | 88 | recorded with math-exercise `905d06fc89d1` (Python 3.9, 3.10, 3.11, 3.12, 3.13) | AGPL-3.0-or-later |
| `math_exercise/rounding.jsonl` | 1020 | recorded with math-exercise `905d06fc89d1` (Python 3.9, 3.10, 3.11, 3.12, 3.13) | AGPL-3.0-or-later |
| `math_exercise/rounding-variants.jsonl` | 561 | recorded with math-exercise `905d06fc89d1` (Python 3.9, 3.10, 3.11, 3.12, 3.13) | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-column-space-basis.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-eigenspace-basis.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-hessian.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-nullspace-basis.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-point-rows.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-polynomial-basis.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/dynamic-row-space-basis.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/ex-jsxgraph-editable-freehand-monotonicity.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/ex-jsxgraph-freehand-monotonicity.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/jsxgraph-bipartite-construction.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/jsxgraph-euler-construction.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/jsxgraph-nonplanar-construction.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |
| `math_exercise/files/_includes/tests/jsxgraph-tree-construction.py` | — | math-exercise `8ab1b253d8d4`, named by an authored test | AGPL-3.0-or-later |

## STACK

The STACK tables were recorded with stack-sympy's own code at `f450bcd6adbd9a6fc23462ceeae6e27d3681bce5`
before its engine moved into `ctm_checkers.stack`; their inputs are written in
`tools/golden_stack.py` from the files named below. Each table holds rows derived from one kind of
source, under that source's licence; rows derived from course material are in `stack/questions-course.jsonl`
only (below). The tables are test data: neither wheel nor any page script holds them, and the licence
of a table is not the licence of ctm-checkers' code, which is AGPL-3.0-or-later.
Rows that ran longer than 20 s are listed in `stack/excluded.json`, not recorded.

| File | Rows | Source | Licence |
|---|---|---|---|
| `stack/compliance.jsonl` | 2303 | STACK answer-test fixture rows (tests/stack/native_compliance/fixtures.json: STACK 10d3233 tests/fixtures/answertestfixtures.class.php) through the compliance runner; recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 7 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 3 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | GPL-3.0-or-later (STACK); tests/stack/native_compliance/COPYING.txt |
| `stack/regressions.jsonl` | 170 | stack-sympy's port regression cases (tests/stack/port_regressions/fixtures.json); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 8 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes") | AGPL-3.0-or-later |
| `stack/reference.jsonl` | 65 | stack-sympy's reference cases for the native comparison (tests/stack/reference_cases.json); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13) | AGPL-3.0-or-later |
| `stack/questions-project.jsonl` | 1180 | stack-sympy's own example questions (examples/stack/*.xml) with their checker files, and the answers of an earlier probe of forbidden variables (leak.py); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 422 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 55 rows hold the result of ctm-checkers after H1 (0.12.0; their stack-sympy result in `legacy`; below, "Grading changes"); 18 rows hold the result of ctm-checkers after PHP-1 (0.13.0; their stack-sympy result in `legacy`; below, "Grading changes"); 127 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 8 rows hold the result of ctm-checkers after S-02 (0.5.0; their stack-sympy result in `legacy`; below, "Grading changes"); 44 rows hold the result of ctm-checkers after S-05 (0.8.0; their stack-sympy result in `legacy`; below, "Grading changes"); 20 rows hold the result of ctm-checkers after S-10 (0.9.0; their stack-sympy result in `legacy`; below, "Grading changes"); 177 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | the questions CC-BY-SA-4.0 as each file states (determinant-one.xml AGPL-3.0-or-later); the checker files and the answers AGPL-3.0-or-later |
| `stack/questions-library.jsonl` | 1049 | STACK sample questions: the corpus (examples/stack/corpus), the corrected teaching copies (examples/stack/corrected) and AlgMap-6.1 (examples/stack/upstream); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 93 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 20 rows hold the result of ctm-checkers after PHP-1 (0.13.0; their stack-sympy result in `legacy`; below, "Grading changes"); 140 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 4 rows hold the result of ctm-checkers after S-02 (0.5.0; their stack-sympy result in `legacy`; below, "Grading changes"); 1 rows hold the result of ctm-checkers after S-10 (0.9.0; their stack-sympy result in `legacy`; below, "Grading changes"); 2 rows hold the result of ctm-checkers after S-11 (0.10.0; their stack-sympy result in `legacy`; below, "Grading changes"); 127 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | CC-BY-SA-4.0; examples/stack/corpus/COPYING.txt, examples/stack/upstream/COPYING.txt |
| `stack/questions-helm.jsonl` | 179 | HELM sample questions from STACK (examples/stack/upstream/bodmas.xml, rounding-three-dp.xml); test data only, see below; recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 44 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 4 rows hold the result of ctm-checkers after PHP-1 (0.13.0; their stack-sympy result in `legacy`; below, "Grading changes"); 64 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 36 rows hold the result of ctm-checkers after S-05 (0.8.0; their stack-sympy result in `legacy`; below, "Grading changes"); 28 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | CC-BY-NC-4.0 (NonCommercial; test data only, not the AGPL-3.0-or-later of the code); examples/stack/upstream/HELM-COPYING.txt |
| `stack/questions-course.jsonl` | 232 | course material: the STACK questions derived from the course ingmat3a_ntnu (examples/stack/course-b-rank-pivots.xml, course-b-nullspace.xml, course-c-nullspace.xml); see below; recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 52 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 4 rows hold the result of ctm-checkers after H1 (0.12.0; their stack-sympy result in `legacy`; below, "Grading changes"); 16 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 32 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes"); 40 rows hold the result of ctm-checkers after STACK-BASIS-FEEDBACK (0.19.0; their stack-sympy result in `legacy`; below, "Grading changes") | the questions CC-BY-SA-4.0 (course material, Andrey Chesnokov; examples/stack/course-examples-provenance.json); the checker file examples/stack/matrix-checkers.py and the answers AGPL-3.0-or-later |
| `stack/probes.jsonl` | 207 | an earlier set of answer-test probes (ctm-assessment docs/consolidation/stack-sympy-audit-2026-10/probes: cases1-4.json, perf*.py) with the native verdicts of STACK 10d3233 and Maxima 5.46 (out1-4.json); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 2 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 3 rows hold the result of ctm-checkers after S-02 (0.5.0; their stack-sympy result in `legacy`; below, "Grading changes"); 3 rows hold the result of ctm-checkers after S-05 (0.8.0; their stack-sympy result in `legacy`; below, "Grading changes"); 4 rows hold the result of ctm-checkers after S-11 (0.10.0; their stack-sympy result in `legacy`; below, "Grading changes"); 2 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | AGPL-3.0-or-later; the "native" values are output of STACK (GPL-3.0-or-later) and Maxima |
| `stack/probe-questions.jsonl` | 267 | an earlier set of question probes (examples/stack/probes/*.xml with the answers of its qprobe.py, crash.py and overflow.cjs); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 30 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 6 rows hold the result of ctm-checkers after PHP-1 (0.13.0; their stack-sympy result in `legacy`; below, "Grading changes"); 12 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 18 rows hold the result of ctm-checkers after S-02 (0.5.0; their stack-sympy result in `legacy`; below, "Grading changes"); 6 rows hold the result of ctm-checkers after S-05 (0.8.0; their stack-sympy result in `legacy`; below, "Grading changes"); 1 rows hold the result of ctm-checkers after S-07 (0.7.0; their stack-sympy result in `legacy`; below, "Grading changes"); 2 rows hold the result of ctm-checkers after S-10 (0.9.0; their stack-sympy result in `legacy`; below, "Grading changes"); 7 rows hold the result of ctm-checkers after S-11 (0.10.0; their stack-sympy result in `legacy`; below, "Grading changes"); 40 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | AGPL-3.0-or-later |
| `stack/supplement.jsonl` | 541 | inputs written for these tables (tools/golden_stack.py SUPPLEMENT, examples/stack/supplement/): rules that no other row reached (the reviews of C3 and S-01); recorded with stack-sympy `f450bcd6adbd` (Python 3.9, 3.10, 3.11, 3.12, 3.13); 35 rows hold the result of ctm-checkers after C6 (0.11.0; their stack-sympy result in `legacy`; below, "Grading changes"); 8 rows hold the result of ctm-checkers after PHP-1 (0.13.0; their stack-sympy result in `legacy`; below, "Grading changes"); 18 rows hold the result of ctm-checkers after S-01 (0.3.0, 0.4.0; their stack-sympy result in `legacy`; below, "Grading changes"); 51 rows hold the result of ctm-checkers after S-02 (0.5.0; their stack-sympy result in `legacy`; below, "Grading changes"); 57 rows hold the result of ctm-checkers after S-05 (0.8.0; their stack-sympy result in `legacy`; below, "Grading changes"); 45 rows hold the result of ctm-checkers after S-10 (0.9.0; their stack-sympy result in `legacy`; below, "Grading changes"); 28 rows hold the result of ctm-checkers after S-11 (0.10.0; their stack-sympy result in `legacy`; below, "Grading changes"); 109 rows hold the result of ctm-checkers after S-13 (0.6.0; their stack-sympy result in `legacy`; below, "Grading changes") | AGPL-3.0-or-later |

### HELM samples, CC BY-NC 4.0: `stack/questions-helm.jsonl`

**This table is NonCommercial test data.** Its 179 rows are derived from two HELM questions of
STACK's sample library (`maths/moodle-qtype_stack` at `10d323311b7f`, `samplequestions/stacklibrary/HELM/Course_quiz_1_1-mathematical-notation-and-symbols/top/Default-for-1-1/1-1-4-T2-BODMAS.xml`, `samplequestions/stacklibrary/HELM/Course_quiz_1_1-mathematical-notation-and-symbols/top/Default-for-1-1/1-1-3-T1-Rounding-to-n-Decimal-Places.xml`),
copied unchanged as `examples/stack/upstream/bodmas.xml`, `examples/stack/upstream/rounding-three-dp.xml` (`examples/stack/upstream/sources.json`).
**Licence: CC-BY-NC-4.0** (Creative Commons Attribution-NonCommercial 4.0,
`examples/stack/upstream/HELM-COPYING.txt`), for the two questions and for the rows derived from them.
They are test data only: no wheel, page script or package of ctm-checkers contains them, and the
NonCommercial condition does not apply to ctm-checkers' code, which is AGPL-3.0-or-later. Whoever reuses
the two questions or these rows must respect CC BY-NC 4.0 (no commercial use; credit HELM and STACK).
AC decided on 20 October 2026 to keep them, clearly labelled.

### Course material: `stack/questions-course.jsonl`

**This table is course material.** Its 232 rows are derived from three STACK questions that CTM
wrote from the course `aacchhee/ingmat3a_ntnu` by Andrey Chesnokov (https://github.com/aacchhee/ingmat3a_ntnu/blob/b05dda5a9e8405d87e2b89668c63c81dc37b2a7a/_includes/linalg/uke3.md;
`examples/stack/course-sources/uke3-excerpts.md` holds the excerpts):
`examples/stack/course-b-rank-pivots.xml`, `examples/stack/course-b-nullspace.xml`, `examples/stack/course-c-nullspace.xml`.
`examples/stack/course-examples-provenance.json` records the source, its SHA-256 and every change.
**Licence: CC-BY-SA-4.0** (Creative Commons Attribution-ShareAlike 4.0), for the questions and for
what the rows derive from them; credit Andrey Chesnokov and the course when you reuse them. As in the
project table, the checker files (`examples/stack/matrix-checkers.py`), which rows name and whose
source the imports of the questions that use them hold, and the generated answers (`tools/golden_stack.py`) are
AGPL-3.0-or-later. CC BY-SA 4.0 is not the licence of ctm-checkers' code (AGPL-3.0-or-later).
AC decided on 20 October 2026 that these committed
files have a table of their own (`course-b-rank-pivots.xml` is S-01's test case). No other table holds rows
of course material, and rows generated from the course repositories themselves (ctm-demo, ingmat3a) stay
in the umbrella's parity harness (step-2 design §13 item 7).

## Grading changes

A grading change after the recording (CHANGELOG, "Grading changes") wrote the rows it changed with
ctm-checkers' own code (`tools/golden.py update`), and the rows it added; a row whose result changed
keeps its earlier result as `legacy` and names the change in `changes`. Inputs and licences are
those of the table.

- ANSWER-NOTATION: ctm-checkers 0.24.0 (Python 3.12); rows naming it: `math_exercise/requests-math-exercise.jsonl` 1.
- BASIS-FEEDBACK: ctm-checkers 0.16.0 (Python 3.13); rows naming it: `math_exercise/authored-math-exercise.jsonl` 5, `math_exercise/custom-probes-math-exercise.jsonl` 147, `math_exercise/requests-supplement.jsonl` 1.
- C6: ctm-checkers 0.11.0 (Python 3.12); rows naming it: `stack/compliance.jsonl` 7, `stack/probe-questions.jsonl` 30, `stack/probes.jsonl` 2, `stack/questions-course.jsonl` 52, `stack/questions-helm.jsonl` 44, `stack/questions-library.jsonl` 93, `stack/questions-project.jsonl` 422, `stack/regressions.jsonl` 8, `stack/supplement.jsonl` 35.
- GR-INF: ctm-checkers 0.14.0 (Python 3.13); rows naming it: `math_exercise/requests-supplement.jsonl` 1.
- H1: ctm-checkers 0.12.0 (Python 3.12); rows naming it: `stack/questions-course.jsonl` 4, `stack/questions-project.jsonl` 55.
- NUMERIC-EXACT: ctm-checkers 0.17.0 (Python 3.13); rows naming it: `math_exercise/requests-supplement.jsonl` 1.
- PHP-1: ctm-checkers 0.13.0 (Python 3.13); rows naming it: `stack/probe-questions.jsonl` 6, `stack/questions-helm.jsonl` 4, `stack/questions-library.jsonl` 20, `stack/questions-project.jsonl` 18, `stack/supplement.jsonl` 8.
- POLYNOMIAL-FORM: ctm-checkers 0.22.0 (Python 3.12); rows naming it: `math_exercise/requests-math-exercise.jsonl` 1.
- S-01: ctm-checkers 0.3.0, 0.4.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 12, `stack/questions-course.jsonl` 16, `stack/questions-helm.jsonl` 64, `stack/questions-library.jsonl` 140, `stack/questions-project.jsonl` 127, `stack/supplement.jsonl` 18.
- S-02: ctm-checkers 0.5.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 18, `stack/probes.jsonl` 3, `stack/questions-library.jsonl` 4, `stack/questions-project.jsonl` 8, `stack/supplement.jsonl` 51.
- S-05: ctm-checkers 0.8.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 6, `stack/probes.jsonl` 3, `stack/questions-helm.jsonl` 36, `stack/questions-project.jsonl` 44, `stack/supplement.jsonl` 57.
- S-07: ctm-checkers 0.7.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 1.
- S-10: ctm-checkers 0.9.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 2, `stack/questions-library.jsonl` 1, `stack/questions-project.jsonl` 20, `stack/supplement.jsonl` 45.
- S-11: ctm-checkers 0.10.0 (Python 3.12); rows naming it: `stack/probe-questions.jsonl` 7, `stack/probes.jsonl` 4, `stack/questions-library.jsonl` 2, `stack/supplement.jsonl` 28.
- S-13: ctm-checkers 0.6.0 (Python 3.12); rows naming it: `stack/compliance.jsonl` 3, `stack/probe-questions.jsonl` 40, `stack/probes.jsonl` 2, `stack/questions-course.jsonl` 32, `stack/questions-helm.jsonl` 28, `stack/questions-library.jsonl` 127, `stack/questions-project.jsonl` 177, `stack/supplement.jsonl` 109.
- SMALL-VALUES: ctm-checkers 0.15.0 (Python 3.13); rows naming it: `math_exercise/requests-supplement.jsonl` 1.
- STACK-BASIS-FEEDBACK: ctm-checkers 0.19.0 (Python 3.13); rows naming it: `stack/questions-course.jsonl` 40.
- WRITTEN-FORM: ctm-checkers 0.18.0 (Python 3.13); rows naming it: `math_exercise/requests-math-exercise.jsonl` 4, `math_exercise/requests-supplement.jsonl` 1.
- WRONG-ANSWER-HINTS: ctm-checkers 0.23.0 (Python 3.13); rows naming it: `math_exercise/requests-math-exercise.jsonl` 2.
