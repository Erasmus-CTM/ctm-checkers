"""The build-time check of a drag-and-drop question: the model answer of each input is graded as a learner's answer, with the
request the page sends, before the author's tests run. Inputs authored here: AGPL-3.0-or-later."""
import io
import json

import pytest

from ctm_checkers.math_exercise.authored import main, run_question
from ctm_checkers.parsons.authored import require_model_answers
from ctm_checkers.parsons.proof import proof_flatten
from ctm_checkers.parsons.syntax import parse_proof


def options(spec, mode=None, tests=None):
    """The options math-exercise passes for a question with the one input `spec`; the test gives the model answer as a learner
    would place it (the keys of an ordering in one of its orders)."""
    if tests is None:
        answer = spec["answer"]
        if spec.get("columns") is None:
            answer = "[%s]" % ", ".join(proof_flatten(parse_proof(answer)).args)
        tests = "- name: the model answer\n  answers: {%s: %s}\n  expect: correct\n" % (spec["name"], answer)
    out = {"parsons": json.dumps([spec]), "tests": tests}
    if mode:
        out["mode"] = mode
    return out


VALID = [
    {"name": "proof", "keys": ["a", "b", "c", "x"], "answer": "[a, b, c]"},
    {"name": "iff", "keys": ["a", "b", "c", "d", "e"], "answer": "iff([a, b], [c, d, e])"},
    {"name": "any", "keys": ["a", "b", "c", "d"], "answer": "[c(a, b), c, d]"},
    {"name": "opt", "keys": ["a", "b", "c"], "answer": "[a, opt(b), c]"},
    {"name": "cases", "keys": ["g", "h", "i"], "answer": "cases(g, [h], [i])"},
    {"name": "goal", "keys": ["b", "c", "g"], "answer": "goal(b, c, g)"},
    {"name": "ind", "keys": ["b", "c", "d", "e"], "answer": "ind(b, [c], [d], e)"},
    {"name": "word", "keys": ["b", "a", "n"], "clone": True, "answer": "[b, a, n, a, n, a]"},
    {"name": "chains", "keys": ["a", "b", "c", "d"], "answer": "[a, c, b, d]", "depends": "[[a, b, d], [a, c, d]]"},
    {"name": "sort", "keys": ["a", "b", "c", "d"], "columns": 2, "headers": ["Even", "Odd"], "answer": "{Odd: [b, d], Even: [a, c]}"},
    {"name": "twice", "keys": ["a", "b"], "columns": 2, "clone": True, "answer": "{1: [a, a], 2: [b]}"},
    {"name": "pairs", "keys": ["f1", "f2", "d1", "d2"], "columns": 2, "rows": 2, "headers": ["Function", "Derivative"],
     "answer": "{Function: [f1, f2], Derivative: [d1, d2]}", "compare": "set-rows"},
    {"name": "gaps", "keys": ["p", "q", "r"], "columns": 2, "rows": 2, "answer": "{1: [p, q], 2: [r, -]}"},
]


@pytest.mark.parametrize("spec", VALID, ids=[spec["name"] for spec in VALID])
def test_a_model_answer_that_earns_full_credit_passes(spec):
    require_model_answers([spec])
    assert [r["passed"] for r in run_question(options(spec), ".")] == [True]


def test_an_input_graded_by_its_dependencies_alone_has_no_model_answer_to_check():
    spec = {"name": "chains", "keys": ["a", "b", "c", "d"], "answer": "", "depends": "[[a, b, d], [a, c, d]]"}
    require_model_answers([spec])
    assert run_question(options(spec, tests="- name: one order\n  answers: {chains: [a, b, c, d]}\n  expect: correct\n"), ".")[0]["passed"]


INVALID = {
    "a key twice without clone": ({"name": "steps", "keys": ["a", "b", "n"], "answer": "[a, a, b]"}, "used twice"),
    "a key twice in a grouping": ({"name": "groups", "keys": ["a", "b"], "columns": 2, "answer": "{1: [a, a], 2: [b]}"}, "used twice"),
    "an unknown key": ({"name": "steps", "keys": ["a", "b"], "answer": "[a, z]"}, "unknown key 'z'"),
    "an unknown key in a grouping": ({"name": "groups", "keys": ["a", "b"], "columns": 2, "answer": "{1: [a], 2: [z]}"}, "unknown key 'z'"),
    "an order the dependencies forbid": ({"name": "steps", "keys": ["a", "b", "c", "d"], "answer": "[a, d, b, c]",
                                         "depends": "[[a, b, d], [a, c, d]]"}, r"\(wrong, score 0\)"),
    "a column missing": ({"name": "groups", "keys": ["a", "b"], "columns": 2, "answer": "{1: [a, b]}"}, "needs 2 columns, it has 1"),
    "a column named twice": ({"name": "groups", "keys": ["a", "b"], "columns": 2, "headers": ["X", "Y"], "answer": "{Y: [a], 2: [b]}"},
                             "names a column twice"),
    "only an optional step": ({"name": "steps", "keys": ["a", "b"], "answer": "opt(a)"}, r"single opt\(\)"),
    "more cells than rows": ({"name": "cells", "keys": ["a", "b", "c"], "columns": 1, "rows": 2, "answer": "{1: [a, b, c]}"}, "more than 2 cells"),
}


@pytest.mark.parametrize("spec,found", INVALID.values(), ids=INVALID.keys())
def test_a_model_answer_that_does_not_earn_full_credit_stops_the_build(spec, found):
    expected = r"The model answer of %s \(.+\) does not earn full credit .*%s" % (spec["name"], found)
    with pytest.raises(ValueError, match=expected):
        require_model_answers([spec])
    # before any of the author's tests, even one that expects the answer to be wrong
    with pytest.raises(ValueError, match=expected):
        run_question(options(spec, tests="- name: anything\n  answers: {%s: []}\n  expect: wrong\n" % spec["name"]), ".")


def test_every_input_of_a_question_is_checked():
    good, bad = VALID[0], {"name": "groups", "keys": ["a", "b"], "columns": 2, "answer": "{1: [a], 2: [z]}"}
    with pytest.raises(ValueError, match="model answer of groups"):
        require_model_answers([good, bad])


def test_mode_custom_is_left_to_the_authors_checker_and_tests():
    # The checker decides what is right, so the model answer is not graded at build: here it repeats a key.
    spec = {"name": "steps", "keys": ["a", "b", "n"], "answer": "[a, a, b]"}
    checker = "def check(response, symbols):\n    return 1.0 if response['inputs']['steps']['order'][:1] == ['a'] else 0.0\n"
    custom = dict(options(spec, mode="custom", tests="- name: starts with a\n  answers: {steps: [a, b]}\n  expect: correct\n"), checker=checker)
    assert [r["passed"] for r in run_question(custom, ".")] == [True]


def test_the_question_command_checks_the_model_answer_of_a_question_without_tests(monkeypatch, capsys):
    def run(spec, mode=None):
        question = dict(options(spec, mode=mode), label="sort-these")
        del question["tests"]
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(question)))
        return main(["--stdin"])
    assert run(VALID[9]) == 0
    assert run({"name": "groups", "keys": ["a", "b"], "columns": 2, "answer": "{1: [a], 2: [z]}"}) == 1
    message = capsys.readouterr().err
    assert "sort-these" in message and "The model answer of groups" in message and "unknown key 'z'" in message
    # a question in mode custom without tests is counted as untested, as before
    assert run({"name": "steps", "keys": ["a", "b"], "answer": "[a, a]"}, mode="custom") == 0
