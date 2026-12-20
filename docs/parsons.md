# Drag-and-drop answers (`ctm_checkers.parsons`)

Standard library only; in the base wheel. Used by math-exercise's `parsons` input (page call `parsons.check`) and by the
tests of ctm-stack. ctm-stack grades the same JSON natively, in Maxima, with STACK's `proof.mac`.

## The learner's JSON

The text that ctm-libs' `ParsonsInput` writes (`editor.read().json`), STACK's own format:

| Mode | Question | `used` | Example |
|---|---|---|---|
| ordering (a proof) | no `columns` | 1 column x 1 list x any number of keys | `[[{"used": [[["a","b"]]], "available": ["c"]}, 1]]` |
| grouping | `columns` n | n columns x 1 list x any | `[[{"used": [[["a"]], [["b","c"]]], "available": []}, 1]]` |
| matching | `columns` n and `rows` m | n columns x m cells x 0 or 1 key (`[]` is an empty cell) | `[[{"used": [[["a"],[]], [["b"],["c"]]], "available": []}, 1]]` |

`read_answer(text, keys, columns, rows, clone, log)` is the strict reader: well-formed JSON without repeated object keys,
nested at most 8 deep and at most 262144 characters; a state is `[{"used": ..., "available": [...]}, seconds]` and nothing
else; only text keys of at most 200 characters, only the question's keys, no key twice (unless the input clones); exactly one
state unless `log` (then at most 200, newest first). Anything else raises `AnswerError`. The same vectors run in JavaScript
(ctm-libs) and in the STACK engine (ctm-stack).

STACK's own keys are Base64 of the author's key; math-exercise keeps its keys as written (`hashed=False`).

## Ports of STACK's functions

`parsons_answer`, `match_answer`, `group_answer`, `parsons_decode`, `match_decode`, `parsons_encode`, `proof_flatten`,
`proof_normal`, `proof_validatep`, `proof_keys_sub`, `proof_keys_int`, `proof_alternatives`, `proof_assessment`,
`proof_assessment_dag`, `damerau_levenshtein` (`proof_damerau_levenstein`), `match_transpose`, `match_column_set`,
`match_row_set`, `match_set_column`, `match_set_row`, and `maxima_cmp`/`maxima_sorted`/`maxima_set` for the order of Maxima's sets.
Proof trees are `Proof(op, args)` (`proof`, `proof_c`, `proof_opt`, `proof_iff`, `proof_cases`, `proof_goal`, `proof_ind`) and
keys (`str`). An error of the Maxima function is a `ValueError` here; `proof_alternatives` stops at 20000 alternatives and a
commuting node with more than 8 parts (the algorithm is factorial; use a dependency graph for long interchangeable runs).

The cross-test (`python tools/parsons_crosstest.py live --image DIR --stack-source STACK`) builds each case as a Maxima
expression and as a Python call, and compares the printed texts: 10702 cases (ordering of sets, trees, alternatives, edit
distances with actions, assessments, dependency problems, model answers, decoding of the input's JSON, the whole path from the JSON to
the assessment), among them a key used more than once (an input that clones), an `opt()` on top (Maxima's `nullproof`), step
numbers that index no step (0, negative, past the end: an error, no wrap-round) and decoders that are given the shape of another input. Where the Python decoders differ from Maxima is on malformed JSON that no host produces: they refuse an extra object key, a missing `available` and a missing or negative timestamp,, and they decode the wrapped log form `[[{...},1]]`, which the Maxima decoders refuse. `record` writes `tests/parsons/golden.json.gz`, which `tests/test_parsons.py` replays without Maxima.

## The checker (`check`, call `parsons.check`)

Request: `{"mode": "parsons", "student": <the JSON>, "parsons": {"keys": [...], "columns": n|null, "rows": m|null, "headers": [...]|null, "clone": false},
"answer": <notation>, "depends": <chains>|"", "partial": true, "compare": ""}`. Result:
`{"status": "correct"|"partial"|"wrong", "score": 0..1, "feedback": text, "assessment": {...}}`; a text that is not an answer of
this input is an error.

**Clone.** With `"clone": true` (the input's `clone` option, which math-exercise sends with the request) every item may be used any
number of times: the learner's list may repeat a key, a grouping's model answer may too, and the widget's `available` list holds every
key. Without it a key used twice is an error, in the learner's list and in the model answer of an ordering and of a grouping. An ordering that
clones is graded against every alternative, so its work is bounded: the items placed times the steps of all alternatives may not pass 1 000 000,
and over it the answer is an error that asks for fewer copies. The decoders `parsons_decode` and `match_decode` do as the Maxima functions do and
read a repeated key without complaint (`clone=False` asks for the strict reading), and read the first list of the first column, or the
first cell of each column, of whatever shape the JSON has. The `#| tests:` of a question with `clone` build the learner's JSON as the
widget does (`available` holds every key).

**Ordering.** The learner's list is compared with every alternative of the model proof by the Damerau-Levenshtein distance
(`proof_assessment`); correct at distance 0, partial credit `1 - distance / length` (all or nothing with `partial: false`).
With `depends` (chains of keys, `[[a, b, d], [a, c, d]]`) it is `proof_assessment_dag`: the steps must be exactly those of the chains
and each chain in order; partial credit `1 - problems / steps`.

**Grouping and matching.** The answer is `{Column: [keys top down], ...}` (columns by header or by number; `-` is an empty cell), compared as
`compare` says: `cells` (the default of a matching), `column-sets` (the default of a grouping; the order in a column is ignored),
`row-sets`, `set-columns`, `set-rows` (the matchlib helpers of the same names; the `set-*` ways are all or nothing).
Partial credit is keys in the right place less keys in a wrong place, over the keys of the model.

**The model answer at build time.** Before the `#| tests:` of a question run, the model answer of each input is checked as a
learner's answer: `learner_json` places its keys as the widget would, and `check` grades them with the request the page sends
(`require_model_answers` in `authored.py`). An answer that is not graded correct, or that the checker refuses (a key used twice
without `clone`, an unknown key, the wrong number of columns, more cells than rows, an order that breaks `depends`), stops the build
with the input's name. An input with only `depends` has no model answer to check. A question in mode custom is not checked this
way: its checker grades, and the author's tests are the check. A question without tests runs no native Python when the page is
built, so its model answers are checked only when a caller passes it to the question command (`question-tests.py --stdin`).

## Notation of an answer (`syntax.py`)

```
[a, b, c]                       a proof
[a, iff([b, c], [d, e]), f]     nested: the call's name is the type: proof, c, opt, iff, cases, goal, ind (also proof_c, ...)
cases(g, [h], [i])              the first part justifies the cases, which may come in any order
c(b, c)                         the parts may come in any order
opt(b)                          the step may be left out
{Even: [a, c], Odd: [b]}        a grouping or matching
[[a, b, d], [a, c, d]]          chains of a dependency graph
```
A key is letters, digits and `_ . : -` (or text in quotes). Nothing is evaluated.
