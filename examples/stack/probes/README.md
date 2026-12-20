# Question probes

Small STACK questions written in October 2026 to test stack-sympy's engine
(now `ctm_checkers.stack`) against native STACK, copied unchanged from
ctm-assessment
([`probes/q/`](https://github.com/Erasmus-CTM/ctm-assessment/tree/5c5b855b346bd98938084b6ca359ad70073b717f/docs/consolidation/stack-sympy-audit-2026-10/probes/q)
at ctm-assessment `5c5b855`). Each tests one behaviour of a whole question:
a quiet node after a FacForm test (`quiet.xml`), NumAbsolute on an answer
that is not a number (`numabs-branch.xml`), question options the engine
does not read (`options.xml`), three scores of a third (`thirds.xml`), two
response trees (`twoparts.xml`), an expression for an equation
(`eqtype.xml`), answers that are not expressions (`crash.xml`) and the
current `I` of a physics formula (`physics-I.xml`). The golden table
`stack/probe-questions` grades them with the answers written with them
(`qprobe.py`, `crash.py` and `overflow.cjs`). Licence: AGPL-3.0-or-later.

Since ctm-checkers 0.7.0, `options.xml` no longer builds: it sets two
question options the engine does not read (`complexno`, `decimals`), and
the build stops with the diagnostic that names them; its golden rows are
the import's error (`stack/probe-questions`).

Since ctm-checkers 0.8.0, the answer `45*x` of `numabs-branch.xml`
takes the false branch of its first response node (NumAbsolute cannot be
applied to an answer that is not a number) and reaches the second node, so
the question's three question tests pass.

Since ctm-checkers 0.9.0, the answer `2*x+1` of `eqtype.xml`
(`checkanswertype`, the teacher's answer is the equation `y=2*x+1`) is
invalid: "Your answer should be an equation, but is not."

Since ctm-checkers 0.10.0, the answers `x=1`, `a and b` and the other
answers that are not expressions take the false branch of `crash.xml`'s first
node ("Give an expression."; before, "Could not check this answer"), the
hyperbolic answer reaches its second node (EqualComAss is false for it), and
`exp(exp(exp(exp(10))))` is graded by `numabs-branch.xml` (before, an
uncaught `OverflowError`); `crash.xml` and `numabs-branch.xml` also have the
answers `x=1 or x=2`, `[1,2]`, `{1}`, `matrix([1,2])`, `true` and
`exp(exp(100))` in the golden table.
