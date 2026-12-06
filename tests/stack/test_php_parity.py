"""STACK PHP parity, batch 1 (commit 3338304): forbidden words, question-test comparison.

The expected values are the output of STACK's own PHP (stack_utils::fix_to_continued_fraction
and stack_cas_security::list_to_map), run with php 8.3 on the pinned sources."""

import unittest

from ctm_checkers.stack.forbidden import expand_forbidden_words, split_items
from ctm_checkers.stack.qtest import answer_note_matches, fix_to_continued_fraction, php_round, prt_outcome

CF = [(0.3333333, 0.3333333333333333, 0.333), (0.66667, 0.6666666666666666, 0.667), (0.1, 0.1, 0.1),
      (0.0005, 0.0005, 0.001), (0.99996, 1, 1), (0.12345, 0.12345679012345678, 0.123), (0.8, 0.8, 0.8),
      (1.0000049, 1, 1), (0.0004999, 0.0005, 0.001)]


class ContinuedFraction(unittest.TestCase):
    def test_values_of_php(self):
        for value, fixed, rounded in CF:
            with self.subTest(value=value):
                self.assertAlmostEqual(fix_to_continued_fraction(value, 4), fixed, places=15)
                self.assertEqual(php_round(fix_to_continued_fraction(value, 4), 3), rounded)


class ForbiddenWords(unittest.TestCase):
    def test_keyword_lists_are_expanded_in_any_case(self):
        self.assertEqual(expand_forbidden_words("[[BASIC-TRIG]]"), expand_forbidden_words("[[basic-trig]]"))
        self.assertIn("atan2", expand_forbidden_words("[[BASIC-TRIG]]"))
        self.assertIn("diff", expand_forbidden_words("[[BASIC-CALCULUS]]"))
        self.assertIn("transpose", expand_forbidden_words("[[BASIC-MATRIX]]"))
        self.assertIn("ratsimp", expand_forbidden_words("[[BASIC-ALGEBRA]]"))

    def test_aliases(self):
        self.assertEqual(expand_forbidden_words("int"), ["int", "integrate", "nounint"])
        self.assertEqual(expand_forbidden_words("pi"), ["%pi", "pi", "π"])

    def test_words_are_exact_and_case_sensitive(self):
        self.assertEqual(expand_forbidden_words("Sin"), ["Sin"])
        self.assertEqual(split_items(" a, b ,,c\\,d"), ["a", "b", "c" + "COMMA_TAG" + "d"])


class QuestionTestComparison(unittest.TestCase):
    ACTUAL = {"score": 0.3333333, "penalty": 0.1, "notes": ["prt1-1-F", "prt1-2-T"]}

    def outcome(self, expected, actual=ACTUAL, penalty=0.1):
        return prt_outcome("prt1", expected, actual, penalty)

    def test_a_score_is_fixed_to_a_continued_fraction_and_rounded(self):
        self.assertTrue(self.outcome({"score": "0.333", "penalty": "0.1", "note": "prt1-2-T"})[0])
        self.assertFalse(self.outcome({"score": "0.34", "penalty": "0.1", "note": "prt1-2-T"})[0])

    def test_an_empty_penalty_is_the_question_penalty(self):
        self.assertTrue(self.outcome({"score": "0.333", "penalty": None, "note": "prt1-2-T"})[0])
        self.assertFalse(self.outcome({"score": "0.333", "penalty": None, "note": "prt1-2-T"}, penalty=0.2)[0])

    def test_minus_one_ignores_a_score_or_a_penalty(self):
        self.assertTrue(self.outcome({"score": "-1", "penalty": "-1", "note": "prt1-2-T"})[0])

    def test_a_missing_score_does_not_match_a_score(self):
        self.assertFalse(self.outcome({"score": None, "penalty": "0.1", "note": "prt1-2-T"})[0])

    def test_a_prt_that_was_not_evaluated_matches_only_a_null_note(self):
        self.assertTrue(prt_outcome("prt1", {"score": None, "penalty": None, "note": "NULL"}, None, 0.1)[0])
        self.assertFalse(prt_outcome("prt1", {"score": "0", "penalty": "0", "note": "prt1-1-T"}, None, 0.1)[0])

    def test_answer_note_anchors(self):
        notes = ["a", "b", "c"]
        self.assertTrue(answer_note_matches("[a|b|c]", notes)[0])
        self.assertTrue(answer_note_matches("a|c", notes)[0])
        self.assertFalse(answer_note_matches("[b|c]", notes)[0])
        self.assertTrue(answer_note_matches("(a|b)", notes)[0])
        self.assertFalse(answer_note_matches("c|a", notes)[0])
        self.assertTrue(answer_note_matches("()", notes)[0])
        self.assertFalse(answer_note_matches("", notes)[0])


if __name__ == "__main__":
    unittest.main()


# (answer, forbidden words, forbidden operators that STACK reports, in its order); the expected lists are the
# errors of stack_cas_security / 998_security.filter.php run with php 8.3 on the pinned sources.
OPERATORS = [
    ('2*(x+1)', '(, )', ['(', ')']),
    ('(x+1)^2', '(, )', ['(', ')']),
    ('sin(x)', '(, )', ['(', ')']),
    ('sqrt(x)', '(, )', ['(', ')']),
    ('x^2+3*x', '(, )', []),
    ('[1,2]', '(, )', []),
    ('[x]', '(, )', []),
    ('{1,2}', '(, )', []),
    ('{x}', '(, )', []),
    ('sin(x)+2', '(, )', ['(', ')']),
    ('a[1]', '(, )', []),
    ('x*(y+1)+2*z', '(, )', ['(', ')']),
    ('(x+1)*(x-1)', '(, )', ['(', ')']),
    ('[1,2]+[3]', '(, )', []),
    ('-(x+1)', '(, )', ['(', ')']),
    ('x=(y+1)', '(, )', ['(', ')']),
    ('1+2', '(, )', []),
    ('x', '(, )', []),
    ('2*x+3', '(, )', []),
    ('x*y+2*(z+1)', '(, )', ['(', ')']),
    ('[1,2]*(x+1)', '(, )', ['(', ')']),
    ('x^2*(a+b)+c', '(, )', ['(', ')']),
    ('a and (b or c)', '(, )', ['(', ')']),
    ('2*(x+1)', '[, ]', []),
    ('(x+1)^2', '[, ]', []),
    ('sin(x)', '[, ]', []),
    ('sqrt(x)', '[, ]', []),
    ('x^2+3*x', '[, ]', []),
    ('[1,2]', '[, ]', ['[', ']']),
    ('[x]', '[, ]', ['[', ']']),
    ('{1,2}', '[, ]', []),
    ('{x}', '[, ]', []),
    ('sin(x)+2', '[, ]', []),
    ('a[1]', '[, ]', ['[', ']']),
    ('x*(y+1)+2*z', '[, ]', []),
    ('(x+1)*(x-1)', '[, ]', []),
    ('[1,2]+[3]', '[, ]', ['[', ']']),
    ('-(x+1)', '[, ]', []),
    ('x=(y+1)', '[, ]', []),
    ('1+2', '[, ]', []),
    ('x', '[, ]', []),
    ('2*x+3', '[, ]', []),
    ('x*y+2*(z+1)', '[, ]', []),
    ('[1,2]*(x+1)', '[, ]', ['[', ']']),
    ('x^2*(a+b)+c', '[, ]', []),
    ('a and (b or c)', '[, ]', []),
    ('2*(x+1)', '{, }', []),
    ('(x+1)^2', '{, }', []),
    ('sin(x)', '{, }', []),
    ('sqrt(x)', '{, }', []),
    ('x^2+3*x', '{, }', []),
    ('[1,2]', '{, }', []),
    ('[x]', '{, }', []),
    ('{1,2}', '{, }', ['{', '}']),
    ('{x}', '{, }', ['{', '}']),
    ('sin(x)+2', '{, }', []),
    ('a[1]', '{, }', []),
    ('x*(y+1)+2*z', '{, }', []),
    ('(x+1)*(x-1)', '{, }', []),
    ('[1,2]+[3]', '{, }', []),
    ('-(x+1)', '{, }', []),
    ('x=(y+1)', '{, }', []),
    ('1+2', '{, }', []),
    ('x', '{, }', []),
    ('2*x+3', '{, }', []),
    ('x*y+2*(z+1)', '{, }', []),
    ('[1,2]*(x+1)', '{, }', []),
    ('x^2*(a+b)+c', '{, }', []),
    ('a and (b or c)', '{, }', []),
    ('2*(x+1)', '\\,', []),
    ('(x+1)^2', '\\,', []),
    ('sin(x)', '\\,', []),
    ('sqrt(x)', '\\,', []),
    ('x^2+3*x', '\\,', []),
    ('[1,2]', '\\,', [',']),
    ('[x]', '\\,', []),
    ('{1,2}', '\\,', [',']),
    ('{x}', '\\,', []),
    ('sin(x)+2', '\\,', []),
    ('a[1]', '\\,', []),
    ('x*(y+1)+2*z', '\\,', []),
    ('(x+1)*(x-1)', '\\,', []),
    ('[1,2]+[3]', '\\,', [',']),
    ('-(x+1)', '\\,', []),
    ('x=(y+1)', '\\,', []),
    ('1+2', '\\,', []),
    ('x', '\\,', []),
    ('2*x+3', '\\,', []),
    ('x*y+2*(z+1)', '\\,', []),
    ('[1,2]*(x+1)', '\\,', [',']),
    ('x^2*(a+b)+c', '\\,', []),
    ('a and (b or c)', '\\,', []),
    ('2*(x+1)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('(x+1)^2', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('sin(x)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('sqrt(x)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('x^2+3*x', '\\,, (, ), [, ], {, }', []),
    ('[1,2]', '\\,, (, ), [, ], {, }', [',', '[', ']']),
    ('[x]', '\\,, (, ), [, ], {, }', ['[', ']']),
    ('{1,2}', '\\,, (, ), [, ], {, }', [',', '{', '}']),
    ('{x}', '\\,, (, ), [, ], {, }', ['{', '}']),
    ('sin(x)+2', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('a[1]', '\\,, (, ), [, ], {, }', ['[', ']']),
    ('x*(y+1)+2*z', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('(x+1)*(x-1)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('[1,2]+[3]', '\\,, (, ), [, ], {, }', [',', '[', ']']),
    ('-(x+1)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('x=(y+1)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('1+2', '\\,, (, ), [, ], {, }', []),
    ('x', '\\,, (, ), [, ], {, }', []),
    ('2*x+3', '\\,, (, ), [, ], {, }', []),
    ('x*y+2*(z+1)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('[1,2]*(x+1)', '\\,, (, ), [, ], {, }', [',', '(', ')', '[', ']']),
    ('x^2*(a+b)+c', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('a and (b or c)', '\\,, (, ), [, ], {, }', ['(', ')']),
    ('2*(x+1)', '+, *, (, ), \\,', ['(', ')', '*', '+']),
    ('(x+1)^2', '+, *, (, ), \\,', ['(', ')', '+']),
    ('sin(x)', '+, *, (, ), \\,', ['(', ')']),
    ('sqrt(x)', '+, *, (, ), \\,', ['(', ')']),
    ('x^2+3*x', '+, *, (, ), \\,', ['+', '*']),
    ('[1,2]', '+, *, (, ), \\,', [',']),
    ('[x]', '+, *, (, ), \\,', []),
    ('{1,2}', '+, *, (, ), \\,', [',']),
    ('{x}', '+, *, (, ), \\,', []),
    ('sin(x)+2', '+, *, (, ), \\,', ['(', ')', '+']),
    ('a[1]', '+, *, (, ), \\,', []),
    ('x*(y+1)+2*z', '+, *, (, ), \\,', ['(', ')', '+', '*']),
    ('(x+1)*(x-1)', '+, *, (, ), \\,', ['(', ')', '*', '+']),
    ('[1,2]+[3]', '+, *, (, ), \\,', [',', '+']),
    ('-(x+1)', '+, *, (, ), \\,', ['(', ')', '+']),
    ('x=(y+1)', '+, *, (, ), \\,', ['(', ')', '+']),
    ('1+2', '+, *, (, ), \\,', ['+']),
    ('x', '+, *, (, ), \\,', []),
    ('2*x+3', '+, *, (, ), \\,', ['+', '*']),
    ('x*y+2*(z+1)', '+, *, (, ), \\,', ['(', ')', '+', '*']),
    ('[1,2]*(x+1)', '+, *, (, ), \\,', [',', '(', ')', '*', '+']),
    ('x^2*(a+b)+c', '+, *, (, ), \\,', ['(', ')', '+', '*']),
    ('a and (b or c)', '+, *, (, ), \\,', ['(', ')']),
    ('2*(x+1)', '*, +, ^, =', ['*', '+']),
    ('(x+1)^2', '*, +, ^, =', ['^', '+']),
    ('sin(x)', '*, +, ^, =', []),
    ('sqrt(x)', '*, +, ^, =', []),
    ('x^2+3*x', '*, +, ^, =', ['+', '^', '*']),
    ('[1,2]', '*, +, ^, =', []),
    ('[x]', '*, +, ^, =', []),
    ('{1,2}', '*, +, ^, =', []),
    ('{x}', '*, +, ^, =', []),
    ('sin(x)+2', '*, +, ^, =', ['+']),
    ('a[1]', '*, +, ^, =', []),
    ('x*(y+1)+2*z', '*, +, ^, =', ['+', '*']),
    ('(x+1)*(x-1)', '*, +, ^, =', ['*', '+']),
    ('[1,2]+[3]', '*, +, ^, =', ['+']),
    ('-(x+1)', '*, +, ^, =', ['+']),
    ('x=(y+1)', '*, +, ^, =', ['=', '+']),
    ('1+2', '*, +, ^, =', ['+']),
    ('x', '*, +, ^, =', []),
    ('2*x+3', '*, +, ^, =', ['+', '*']),
    ('x*y+2*(z+1)', '*, +, ^, =', ['+', '*']),
    ('[1,2]*(x+1)', '*, +, ^, =', ['*', '+']),
    ('x^2*(a+b)+c', '*, +, ^, =', ['+', '*', '^']),
    ('a and (b or c)', '*, +, ^, =', []),
    ('2*(x+1)', '+', ['+']),
    ('(x+1)^2', '+', ['+']),
    ('sin(x)', '+', []),
    ('sqrt(x)', '+', []),
    ('x^2+3*x', '+', ['+']),
    ('[1,2]', '+', []),
    ('[x]', '+', []),
    ('{1,2}', '+', []),
    ('{x}', '+', []),
    ('sin(x)+2', '+', ['+']),
    ('a[1]', '+', []),
    ('x*(y+1)+2*z', '+', ['+']),
    ('(x+1)*(x-1)', '+', ['+']),
    ('[1,2]+[3]', '+', ['+']),
    ('-(x+1)', '+', ['+']),
    ('x=(y+1)', '+', ['+']),
    ('1+2', '+', ['+']),
    ('x', '+', []),
    ('2*x+3', '+', ['+']),
    ('x*y+2*(z+1)', '+', ['+']),
    ('[1,2]*(x+1)', '+', ['+']),
    ('x^2*(a+b)+c', '+', ['+']),
    ('a and (b or c)', '+', []),
]


class ForbiddenOperators(unittest.TestCase):
    def test_the_python_engine_names_the_operators_as_stack_does(self):
        from ctm_checkers.stack.expressions import parse
        from ctm_checkers.stack.student_input import operator_messages
        for answer, forbidden, expected in OPERATORS:
            with self.subTest(answer=answer, forbidden=forbidden):
                got = operator_messages(parse(answer), answer, frozenset(expand_forbidden_words(forbidden)))
                self.assertEqual(got, ["Forbidden operator: %s." % name for name in expected])

    def test_the_answer_is_rejected_with_those_messages(self):
        from ctm_checkers.stack import engine
        from ctm_checkers.stack.expressions import InvalidAnswer
        for answer, forbidden, expected in OPERATORS:
            if not expected:
                continue
            with self.subTest(answer=answer, forbidden=forbidden):
                with self.assertRaises(InvalidAnswer) as raised:
                    engine._parse_answer({"insertstars": 0, "forbidwords": forbidden}, answer, {"x": 0, "y": 0, "z": 0, "a": 0, "b": 0, "c": 0}, {"prts": []})
                self.assertTrue(str(raised.exception).startswith(" ".join("Forbidden operator: %s." % name for name in expected)),
                                str(raised.exception))


class ForbiddenOperatorsInNode(unittest.TestCase):
    def test_the_shared_admission_names_the_same_operators(self):
        import json, shutil, subprocess
        from pathlib import Path
        if not shutil.which("node"):
            self.fail("Node is required for the shared admission checks")
        folder = Path(__file__).resolve().parents[2] / "src/ctm_checkers/stack"
        program = """
const folder = process.argv[1], fs = require('node:fs');
const create = require(folder + '/admission.js');
const admission = create(JSON.parse(fs.readFileSync(folder + '/admission-data.json', 'utf8')));
const rows = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(rows.map(([answer, words]) => {
  const result = admission.admitExpression(answer, {forbiddenWords: words, questionVariables: ['x','y','z','a','b','c']});
  return [result.status, result.feedback];
})));
"""
        rows = [[answer, expand_forbidden_words(forbidden)] for answer, forbidden, _ in OPERATORS]
        done = subprocess.run(["node", "-e", program, str(folder)], input=json.dumps(rows), text=True, capture_output=True, check=True)
        for (answer, forbidden, expected), (status, feedback) in zip(OPERATORS, json.loads(done.stdout)):
            with self.subTest(answer=answer, forbidden=forbidden):
                if expected:
                    self.assertEqual(status, "invalid")
                    self.assertTrue(feedback.startswith(" ".join("Forbidden operator: %s." % name for name in expected)), feedback)
                else:
                    self.assertNotIn("Forbidden operator", feedback)


class EmptyTestCaseAndThirds(unittest.TestCase):
    """questiontest.php process_results (emptytestcase) and stack_utils::fix_approximate_thirds."""

    def test_an_empty_test_case_is_recognised(self):
        from ctm_checkers.stack.qtest import empty_test_case
        null = {"prt1": {"note": "NULL"}}
        self.assertTrue(empty_test_case({"ans1": ""}, [{"name": "ans1"}], null))
        self.assertTrue(empty_test_case({}, [{"name": "ans1"}], null))
        self.assertFalse(empty_test_case({"ans1": "x"}, [{"name": "ans1"}], null))
        self.assertFalse(empty_test_case({"ans1": ""}, [{"name": "ans1"}], {"prt1": {"note": "prt1-T"}}))
        # An input the question no longer has does not count; '0' is not empty.
        self.assertTrue(empty_test_case({"gone": "x"}, [{"name": "ans1"}], null))
        self.assertFalse(empty_test_case({"ans1": "0"}, [{"name": "ans1"}], null))
        self.assertFalse(empty_test_case({"ans1": ""}, [{"name": "ans1"}], {"a": {"note": "NULL"}, "b": {"note": "b-T"}}))

    def test_an_empty_test_case_does_not_pass(self):
        from ctm_checkers.stack.engine import run_question_tests
        from ctm_checkers.stack.importer import import_xml
        from tests.stack.test_question_test_inputs import HEAD, TEST
        tests = TEST.format(n=1, value="", score=0, penalty=0, note="F").replace("prt1-F", "NULL") \
            + TEST.format(n=2, value="ta", score=1, penalty=0, note="T")
        question = import_xml(HEAD.replace("{ta}", "k*x^2") + tests + "</question></quiz>")[0]
        results = run_question_tests(question, seeds=[1])["results"]
        self.assertTrue(results[0].get("empty"))
        self.assertFalse(results[0]["passed"])
        self.assertTrue(results[1]["passed"])

    def test_approximate_thirds_are_fixed(self):
        from ctm_checkers.stack.qtest import fix_approximate_thirds
        for value, wanted in ((0.33, 0.3333333), (0.34, 0.3333333), (0.335, 0.3333333), (0.66, 0.6666667), (0.67, 0.6666667),
                              (0.3, 0.3), (0.35, 0.35), (0.329, 0.329), (0.671, 0.671), (0.1, 0.1)):
            self.assertEqual(fix_approximate_thirds(value), wanted, value)

    def test_the_importer_fixes_the_penalties(self):
        from ctm_checkers.stack.importer import import_xml
        from tests.stack.test_question_test_inputs import HEAD, TEST
        xml = HEAD.replace("{ta}", "k*x^2").replace("<penalty>0.1</penalty>", "<penalty>0.33</penalty>") \
            + TEST.format(n=1, value="ta", score=0, penalty=0.34, note="F") + "</question></quiz>"
        question = import_xml(xml)[0]
        self.assertEqual(question["penalty"], 0.3333333)
        self.assertEqual(question["qtests"][0]["expected"]["prt1"]["penalty"], 0.3333333)
