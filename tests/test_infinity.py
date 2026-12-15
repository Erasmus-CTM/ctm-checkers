"""Infinity in the typed-answer checks: `oo` and `inf` (as the in-page input help lists
them) and `-oo` are answers like any other, in every mode. AGPL-3.0-or-later."""
import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = (os.environ.get("CTM_CHECKERS_WHEEL") or str(ROOT / "src")).split(os.pathsep)
from ctm_checkers.math_exercise.checks import check

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='',
            partial_credit=False, form_credit=0.5, vars='')
MODES = ('equivalent', 'exact', 'numeric', 'set')


def status(mode, student, correct, **more):
    return check({**BASE, 'mode': mode, 'student': student, 'correct': correct, **more})['status']


class InfinityTests(unittest.TestCase):
    def test_an_infinity_equals_itself_in_every_mode(self):
        for mode in MODES:
            for student, correct in [('oo', 'oo'), ('inf', 'inf'), ('inf', 'oo'), ('oo', 'inf'),
                                     ('-oo', '-oo'), ('-inf', '-oo'), ('-inf', '-inf')]:
                with self.subTest(mode=mode, student=student, correct=correct):
                    self.assertEqual(status(mode, student, correct), 'correct')

    def test_different_infinities_and_numbers_are_wrong_in_every_mode(self):
        for mode in MODES:
            for student, correct in [('oo', '-oo'), ('-oo', 'oo'), ('1', 'oo'), ('oo', '1'),
                                     ('0', '-oo'), ('-oo', '0'), ('1000000', 'oo')]:
                with self.subTest(mode=mode, student=student, correct=correct):
                    self.assertEqual(status(mode, student, correct), 'wrong')

    def test_a_variable_named_inf_is_still_a_variable(self):
        self.assertEqual(status('equivalent', 'inf', 'inf', vars='inf'), 'correct')
        self.assertEqual(status('equivalent', 'inf', 'oo', vars='inf'), 'wrong')

    def test_sets_of_endpoints_with_infinity(self):
        self.assertEqual(status('set', '-oo, 3', '3, -oo'), 'correct')
        self.assertEqual(status('set', 'oo, 3', '-oo, 3'), 'wrong')

    def test_infinity_minus_infinity_is_never_accepted(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.assertNotEqual(status(mode, 'oo - oo', 'oo - oo'), 'correct')
                self.assertNotEqual(status(mode, 'oo - oo', '0'), 'correct')


class InfinityAsALimitTests(unittest.TestCase):
    """A Sum, Integral or Limit that only has oo as its bound is graded by its value, as before."""

    def test_series_integrals_and_limits_keep_their_value(self):
        series = 'Sum(1/2**n, (n, 0, oo))'
        for mode in ('equivalent', 'numeric', 'set'):
            with self.subTest(mode=mode):
                self.assertEqual(status(mode, '2', series), 'correct')
                self.assertEqual(status(mode, series, '2'), 'correct')
                self.assertEqual(status(mode, '3', series), 'wrong')
        self.assertEqual(status('equivalent', 'pi**2/6', 'Sum(1/n**2, (n, 1, oo))'), 'correct')
        self.assertEqual(status('numeric', '1.6449', 'Sum(1/n**2, (n, 1, oo))', tolerance='0.001'), 'correct')
        self.assertEqual(status('numeric', '1.6449', 'Sum(1/n**2, (n, 1, oo))', decplaces='3'), 'correct')
        self.assertEqual(status('equivalent', '1', 'Integral(exp(-x), (x, 0, oo))'), 'correct')
        self.assertEqual(status('equivalent', 'E', 'Limit((1+1/n)**n, n, oo)'), 'correct')
        self.assertEqual(status('equivalent', '2', 'Limit((1+1/n)**n, n, oo)'), 'wrong')

    def test_minus_infinity_and_complex_infinity(self):
        self.assertEqual(status('equivalent', '-oo', '-inf'), 'correct')
        self.assertEqual(status('equivalent', 'zoo', 'zoo'), 'correct')
        self.assertEqual(status('equivalent', 'zoo', 'oo'), 'wrong')
        self.assertEqual(status('equivalent', 'oo', 'zoo'), 'wrong')

    def test_numbers_beyond_the_range_of_a_float(self):
        self.assertEqual(status('numeric', '1e400', '1e400'), 'correct')
        self.assertEqual(status('numeric', '1', '1e400'), 'wrong')
        self.assertEqual(status('numeric', '1e308', '1e400'), 'wrong')
        self.assertEqual(status('numeric', '1e400', 'oo'), 'wrong')
        self.assertEqual(status('numeric', 'oo', '1e400'), 'wrong')


if __name__ == '__main__':
    unittest.main()
