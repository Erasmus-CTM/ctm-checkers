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
