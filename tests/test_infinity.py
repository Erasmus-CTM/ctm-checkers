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
    def test_alternating_sums_with_moderate_factorial_offsets(self):
        for term in ('binomial(n,250)', 'factorial(n+250)', 'binomial(25*n,n)'):
            with self.subTest(term=term):
                self.assertEqual(status('equivalent', f'Sum((-1)**n*{term},(n,0,oo))', '1'), 'wrong')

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

    def test_large_numbers_follow_the_tolerance_and_rounding_rules(self):
        self.assertEqual(status('numeric', '1.79e308', '1.8e308', tolerance='1%'), 'correct')
        self.assertEqual(status('numeric', '1.5e308', '1.8e308', tolerance='1%'), 'wrong')
        self.assertEqual(status('numeric', '1.148e602', '2**2000', tolerance='1%'), 'correct')
        self.assertEqual(status('numeric', '1.2e602', '2**2000', tolerance='1%'), 'wrong')
        self.assertEqual(status('numeric', '1.01e400', '1e400', tolerance='1%'), 'correct')
        self.assertEqual(status('numeric', '1.02e400', '1e400', tolerance='1%'), 'wrong')
        self.assertEqual(status('numeric', '1.000001e400', '1e400', tolerance='1e394'), 'correct')
        self.assertEqual(status('numeric', '1.1e400', '1e400', tolerance='1e394'), 'wrong')
        self.assertEqual(status('numeric', '1.15e602', '2**2000', sigfigs='3'), 'correct')
        self.assertEqual(status('numeric', '1.16e602', '2**2000', sigfigs='3'), 'wrong')
        self.assertEqual(status('numeric', '1e400', '1e400', decplaces='2'), 'correct')
        self.assertEqual(status('numeric', '1e400', '-1e400', sigfigs='3'), 'wrong')

    def test_large_numbers_still_reject_other_values(self):
        for student in ('1', '1e308', 'oo'):
            for more in ({}, {'tolerance': '1%'}, {'sigfigs': '3'}):
                with self.subTest(student=student, more=more):
                    self.assertEqual(status('numeric', student, '1e400', **more), 'wrong')

    def test_a_divergent_unevaluated_key_is_infinity(self):
        for key, variables in [('Limit(x**2, x, oo)', 'x'), ('Sum(n, (n, 1, oo))', 'n'), ('Integral(x, (x, 0, oo))', 'x')]:
            for mode in ('equivalent', 'set'):
                with self.subTest(key=key, mode=mode):
                    self.assertEqual(status(mode, 'oo', key, vars=variables), 'correct')
                    self.assertEqual(status(mode, '-oo', key, vars=variables), 'wrong')
                    self.assertEqual(status(mode, 'zoo', key, vars=variables), 'wrong')

    def test_infinity_in_a_matrix_is_graded_like_any_matrix(self):
        for text in ('Matrix([1, 2])', 'Matrix([[oo, 1]])'):
            with self.subTest(text=text):
                self.assertEqual(status('equivalent', text, text), status('equivalent', 'Matrix([1, 2])', 'Matrix([1, 2])'))
        self.assertEqual(status('equivalent', 'Matrix([[oo, 1]])', 'Matrix([[oo, 2]])'), 'wrong')

    def test_a_variable_with_infinity_is_accepted_only_in_the_same_form(self):
        self.assertEqual(status('equivalent', 'x + oo', 'oo + x', vars='x'), 'correct')
        self.assertEqual(status('equivalent', 'oo*(x + 1)', 'oo*x + oo', vars='x'), 'wrong')

    def test_the_reject_and_form_rules_apply_to_infinity(self):
        self.assertEqual(status('equivalent', 'oo', 'oo', reject='oo'), 'rejected')
        self.assertEqual(status('equivalent', 'oo', 'oo', form='factored'), 'correct')

    def test_huge_exponents_and_tolerances_return_at_once(self):
        import time
        for student, correct, more in [('exp(10**9)', '5', {'tolerance': '0.1'}), ('exp(10**8)', '5', {'tolerance': '1%'}),
                                       ('exp(10**9)', 'exp(10**9)', {'tolerance': '1%'}),
                                       ('1e400', '1e400', {'tolerance': '1e999999999'}), ('1e400', '1e400', {'tolerance': '1e999999999%'})]:
            with self.subTest(student=student, more=more):
                start = time.time()
                result = status('numeric', student, correct, **more)
                self.assertLess(time.time() - start, 2)
                self.assertIn(result, ('wrong', 'correct', 'error'))
        self.assertEqual(status('numeric', 'exp(10**9)', '5', tolerance='0.1'), 'wrong')
        self.assertEqual(status('numeric', 'exp(10**8)', '5', tolerance='1%'), 'wrong')

    def test_an_answer_that_has_no_value_is_wrong(self):
        # a sum that diverges without tending to an infinity, an integral across a pole, a limit that oscillates
        oscillating = 'Sum((-1)**n, (n, 0, oo))'
        for mode in ('equivalent', 'exact', 'numeric'):
            with self.subTest(mode=mode):
                self.assertEqual(status(mode, oscillating, '1/2'), 'wrong')
        self.assertEqual(status('equivalent', oscillating, '1/2', vars='n'), 'wrong')
        self.assertEqual(status('numeric', oscillating, '1/2', tolerance='0.1'), 'wrong')
        self.assertEqual(status('set', oscillating + ', 1', '1/2, 1'), 'wrong')
        for answer in ('Integral(1/x, (x, -1, 1))', 'Limit(sin(x), x, oo)'):
            for mode in ('equivalent', 'numeric'):
                with self.subTest(answer=answer, mode=mode):
                    self.assertEqual(status(mode, answer, '0'), 'wrong')
        # (an answer with a variable in numeric mode is not a number: it keeps its message)
        self.assertEqual(check({**BASE, 'mode': 'numeric', 'student': 'x', 'correct': '1', 'vars': 'x'}),
                         {'status': 'error', 'message': 'the answer could not be evaluated'})

    def test_an_answer_that_has_no_value_is_wrong_when_the_key_has_a_sum_or_integral_with_a_value(self):
        key = 'Integral(exp(-x), (x, 0, oo))'
        for mode in ('equivalent', 'exact'):
            with self.subTest(mode=mode):
                self.assertEqual(status(mode, 'Sum((-1)**n, (n, 0, oo))', key), 'wrong')
        self.assertEqual(status('equivalent', 'Sum(1/2**n, (n, 1, oo))', key), 'correct')      # (a sum with the same value)
        self.assertEqual(status('set', 'Sum((-1)**n, (n, 0, oo)), 2', key + ', 2'), 'wrong')
        for answer in ('Integral(1/x, (x, -1, 1))', 'Limit(sin(x), x, oo)'):
            with self.subTest(answer=answer):
                self.assertEqual(status('equivalent', answer, 'Sum(1/2**n, (n, 1, oo))'), 'wrong')
        # (when the key has no value either, the key is what the teacher must fix)
        self.assertEqual(check({**BASE, 'mode': 'equivalent', 'student': '2*Sum((-1)**n, (n, 0, oo))',
                                'correct': 'Sum((-1)**n, (n, 0, oo))'}), {'status': 'error', 'message': 'the key could not be evaluated'})

    def test_a_key_that_has_no_value_is_an_error_for_every_answer(self):
        for mode in ('equivalent', 'numeric'):
            for student in ('3', '1/2'):
                with self.subTest(mode=mode, student=student):
                    self.assertEqual(check({**BASE, 'mode': mode, 'student': student, 'correct': 'Sum((-1)**n, (n, 0, oo))'}),
                                     {'status': 'error', 'message': 'the key could not be evaluated'})
        # A blank answer does not evaluate the key's sums in the equivalent, exact and set modes (the build has refused such a
        # key); numeric mode reads the key's value for every answer.
        self.assertEqual(status('equivalent', '', 'Sum((-1)**n, (n, 0, oo))'), 'empty')
        self.assertEqual(check({**BASE, 'mode': 'numeric', 'student': '', 'correct': 'Sum((-1)**n, (n, 0, oo))'}),
                         {'status': 'error', 'message': 'the key could not be evaluated'})

    def test_a_key_whose_sum_takes_long_to_read_is_not_read_for_a_blank_answer_or_at_the_build(self):
        import json
        import subprocess
        keys = ['Sum(sin(n)/n, (n, 1, oo))', 'Sum((-1)**n/sqrt(n), (n, 1, oo))', 'Sum((-1)**n/log(n), (n, 2, oo))',
                'Sum((-1)**n/log(n), (n, 2, 10**6))',
                # SymPy's own evaluation of these ran without end: their terms' ratio shows that they have a value
                'Sum((-1)**n/(n+20), (n, 0, oo))', 'Sum(1/(n+20000)**2, (n, 1, oo))',
                # (and of these: a term is built at n = 0 or past the last zero or pole of the ratio, never at n = 10**100)
                'Sum((-1)**n*n/((n-20000)*(n+20)), (n, 20001, oo))', 'Sum(1/2**n, (n, 10**100, oo))',
                # These are kept without being worked out, as before the build checked keys: SymPy's evaluation of the first two
                # ran without end, and working out the ratio of the terms of the last two took more than half a minute and 9 seconds.
                'Sum((-1)**n*2**n/(n-10**12), (n, 10**12+1, oo))', 'Sum(1/(n-20000)**2, (n, 0, oo))',
                'Sum((-1)**n*binomial(n, 3000), (n, 0, oo))', 'Sum(1/factorial(100*n), (n, 0, oo))']
        # Sums whose terms change sign and do not tend to 0 have no value and are refused at the build, at once: SymPy's
        # numerical reading of the first ran without end, and read the second as a number; its evaluation of the next four ran
        # without end; and the last would not finish if its term were built at n = 10**100, where the sum starts.
        no_value = ['Sum((-1)**n*n, (n, 1, oo))', 'Sum((-1)**n*n/(n+1), (n, 1, oo))', 'Sum((-1)**(n+1)*n, (n, 1, oo))',
                    'Sum((-1)**n*(n+1), (n, 0, oo))', 'Sum((-1)**n*n**2, (n, 1, oo))', 'Sum((-1)**n*n/(n+1000), (n, 1, oo))',
                    'Sum((-1)**n*(n+20001)/(n+20000), (n, 1, oo))', 'Sum((-1)**n*n/(n-20000), (n, 20001, oo))',
                    'Sum((-1)**n*(n-20000), (n, 0, oo))', 'Sum(factorial(n)*(-1)**n, (n, 10**100, oo))']
        program = ('import json, sys, time\n'
                   'from ctm_checkers.math_exercise.checks import check\n'
                   'from ctm_checkers.math_exercise.authored import refused_keys\n'
                   'base, keys, no_value, out = json.loads(sys.stdin.read()) + [[]]\n'
                   'for key in keys + no_value:\n'
                   '    start = time.perf_counter()\n'
                   '    blank = check(dict(base, mode="equivalent", student="", correct=key))["status"]\n'
                   '    wrong = check(dict(base, mode="equivalent", student="1e999999999", correct=key))["status"]\n'
                   '    refused = refused_keys({"mode": "equivalent"}, [key])\n'
                   '    if key in no_value:\n'
                   '        # (numeric mode reads the value of the key, and of the answer, numerically)\n'
                   '        refused += refused_keys({"mode": "numeric"}, [key])\n'
                   '        answers = [check(dict(base, mode=mode, student=key + more, correct="-1/4" + more))["status"]\n'
                   '                   for mode, more in (("numeric", ""), ("equivalent", ""), ("set", ", 1"))]\n'
                   '    else:\n'
                   '        answers = []\n'
                   '    out.append([blank, wrong, refused, answers, time.perf_counter() - start])\n'
                   'print(json.dumps(out))')
        source = os.environ.get("CTM_CHECKERS_WHEEL") or str(ROOT / "src")
        try:
            done = subprocess.run([sys.executable, '-c', program], input=json.dumps([BASE, keys, no_value]), capture_output=True,
                                  text=True, timeout=90, env=dict(os.environ, PYTHONPATH=source))
        except subprocess.TimeoutExpired:
            self.fail('the checks took more than a minute and a half')
        results = json.loads(done.stdout)
        self.assertEqual(len(results), len(keys + no_value))
        for key, (blank, wrong, refused, answers, seconds) in zip(keys + no_value, results):
            with self.subTest(key=key):
                self.assertEqual((blank, wrong), ('empty', 'wrong'))
                if key in no_value:
                    # refused in the equivalent and the numeric mode, and wrong as an answer in the numeric, equivalent and set modes
                    self.assertEqual((refused, answers), ([[key, 'error'], [key, 'error']], ['wrong', 'wrong', 'wrong']))
                    self.assertLess(seconds, 4)
                else:
                    self.assertEqual(refused, [])
                    self.assertLess(seconds, 2)
        # a sum of few terms, or one to infinity whose terms have a rational ratio, is still read (Sum((-1)**n*n, (n, 0, oo)) has
        # no value: its terms change sign and do not tend to 0)
        from ctm_checkers.math_exercise.authored import refused_keys
        self.assertEqual(refused_keys({'mode': 'equivalent'}, ['Sum(1/(n - 5), (n, 0, 10))', 'Sum((-1)**n*n, (n, 0, oo))']),
                         [('Sum(1/(n - 5), (n, 0, 10))', 'error'), ('Sum((-1)**n*n, (n, 0, oo))', 'error')])

    def test_a_key_that_has_no_value_is_refused_when_the_page_is_built(self):
        from ctm_checkers.math_exercise.authored import refused_keys
        # (the last two have an infinite term, 1/0 at n = 5 and at n = 20)
        for key in ('Sum((-1)**n,(n,0,oo))', 'Integral(1/x,(x,-1,1))', 'Limit(sin(x),x,oo)', 'Sum(1/(n-5)**2,(n,0,oo))',
                    'Sum((-1)**n/(n-20),(n,0,oo))'):
            for mode in ('equivalent', 'exact', 'numeric'):
                with self.subTest(key=key, mode=mode):
                    self.assertEqual(refused_keys({'mode': mode}, [key]), [(key, 'error')])
        self.assertEqual(refused_keys({'mode': 'set'}, ['Sum((-1)**n,(n,0,oo)), 1']), [('Sum((-1)**n,(n,0,oo)), 1', 'error')])
        # a key that has a value, or tends to an infinity, or holds a variable, is kept
        self.assertEqual(refused_keys({'mode': 'equivalent', 'vars': 'x'}, [
            'Sum(1/2**n,(n,0,oo))', 'Integral(exp(-x**2),(x,0,oo))', 'Limit(sin(x)/x,x,0)', 'Integral(cos(t),(t,0,x))',
            'Sum(n,(n,1,oo))', 'Integral(1/x,(x,1,oo))', 'Sum((-1)**n/n,(n,1,oo))', 'Sum((-1)**n*n/(n**2+1),(n,1,oo))',
            'Sum(1/n**2,(n,1,oo))',
            # (the terms keep one sign: these sums tend to an infinity, though SymPy cannot work them out)
            'Sum(factorial(n),(n,0,oo))', 'Sum(binomial(2*n,n)/4**n,(n,0,oo))']), [])
        # The terms of the first sum tend to 0 like n**(I - 1), and its partial sums circle without end; those of the second
        # fall like n**(I - 2), and it has a value.
        self.assertEqual(refused_keys({'mode': 'equivalent'}, ['Sum(binomial(n+I-1,n),(n,0,oo))', 'Sum(binomial(n+I-2,n),(n,0,oo))']),
                         [('Sum(binomial(n+I-1,n),(n,0,oo))', 'error')])

    def test_large_numbers_with_decplaces_count_places_from_the_decimal_point(self):
        # a place is an absolute place: 15 digits of a number of 400 digits say nothing about its integer part
        self.assertEqual(status('numeric', '3.33333333333333e400', '(10/3)*10**400', decplaces='0'), 'wrong')
        self.assertEqual(status('numeric', '1.14813069527425e602', '2**2000', decplaces='0'), 'wrong')
        self.assertEqual(status('numeric', '1.2e602', '2**2000', decplaces='0'), 'wrong')
        self.assertEqual(status('numeric', '2**2000', '2**2000', decplaces='0'), 'correct')
        self.assertEqual(status('numeric', '(10/3)*10**400', '(10/3)*10**400', decplaces='0'), 'correct')
        # significant figures scale with the number
        self.assertEqual(status('numeric', '3.33333333333333e400', '(10/3)*10**400', sigfigs='12'), 'correct')
        self.assertEqual(status('numeric', '1.14813069527425e602', '2**2000', sigfigs='12'), 'correct')
        self.assertEqual(status('numeric', '1.2e602', '2**2000', sigfigs='12'), 'wrong')


if __name__ == '__main__':
    unittest.main()
