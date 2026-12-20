"""Small and exact constants, divergent keys and numbers beyond the range of a float in the typed-answer
checks. AGPL-3.0-or-later."""
import json
import os
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = os.environ.get("CTM_CHECKERS_WHEEL") or str(ROOT / "src")
sys.path[:0] = SOURCE.split(os.pathsep)
from ctm_checkers.math_exercise.checks import check

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='',
            partial_credit=False, form_credit=0.5, vars='')


def status(mode, student, correct, **more):
    return check({**BASE, 'mode': mode, 'student': student, 'correct': correct, **more})['status']


def statuses_within(seconds, cases):
    """The statuses of checks (mode, student, key, more) run one after the other in a process of its own that is
    stopped after the given seconds in all: 'timeout' for every case if it does not finish."""
    requests = [{**BASE, 'mode': mode, 'student': student, 'correct': correct, **more} for mode, student, correct, more in cases]
    program = ('import json, sys; from ctm_checkers.math_exercise.checks import check; '
               'print(json.dumps([check(r)["status"] for r in json.load(sys.stdin)]))')
    try:
        done = subprocess.run([sys.executable, '-c', program], input=json.dumps(requests), capture_output=True, text=True,
                              timeout=seconds, env=dict(os.environ, PYTHONPATH=SOURCE))
    except subprocess.TimeoutExpired:
        return ['timeout'] * len(cases)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return [done.stderr.strip()[-200:]] * len(cases)


class ExactConstantsTests(unittest.TestCase):
    """An exact key and an exact answer are the same number or they are not: a small difference is a difference."""

    def test_a_small_exact_difference_is_wrong_in_equivalent_and_exact_mode(self):
        for mode in ('equivalent', 'exact'):
            for student, key in [('0', '(1/2)**40'), ('(1/2)**41', '(1/2)**40'), ('-(1/2)**40', '(1/2)**40'),
                                 ('0', '(1/6)**20'), ('1/2**49', 'binomial(50,50)/2**50'),
                                 ('0', 'exp(-30)'), ('exp(-31)', 'exp(-30)'), ('1 + 10**-40', '1'),
                                 ('sqrt(2) + 10**-30', 'sqrt(2)')]:
                with self.subTest(mode=mode, student=student, key=key):
                    self.assertEqual(status(mode, student, key), 'wrong')

    def test_the_same_small_exact_number_in_other_spellings_is_right(self):
        for student, key in [('2**-40', '(1/2)**40'), ('1/1099511627776', '(1/2)**40'), ('exp(-15)**2', 'exp(-30)'),
                             ('sqrt(2)*sqrt(3)', 'sqrt(6)'), ('sqrt(3 + 2*sqrt(2))', '1 + sqrt(2)'),
                             ('sin(x)**2 + cos(x)**2', '1')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('equivalent', student, key, vars='x'), 'correct')

    def test_a_small_exact_difference_is_wrong_in_set_mode(self):
        self.assertEqual(status('set', '0, 1', '(1/2)**40, 1'), 'wrong')
        self.assertEqual(status('set', '(1/2)**40, 1', '1, 2**-40'), 'correct')

    def test_decimal_numbers_keep_their_noise_but_never_an_absolute_amount(self):
        self.assertEqual(status('equivalent', '0.1 + 0.2', '0.3'), 'correct')
        self.assertEqual(status('equivalent', '0.33333333333333', '1/3'), 'correct')
        self.assertEqual(status('equivalent', '1.602*10**(-19)', '1.602e-19'), 'correct')
        self.assertEqual(status('equivalent', '1.602*10**(-19)', '-1.602*10**(-19)'), 'wrong')
        self.assertEqual(status('equivalent', '0', '9.11*10**(-31)'), 'wrong')
        self.assertEqual(status('equivalent', '1.0000001', '1'), 'wrong')
        self.assertEqual(status('set', '0, 1', '9.11*10**(-31), 1'), 'wrong')
        self.assertEqual(status('set', '0.30000000000000004, 1', '0.3, 1'), 'correct')

    def test_a_free_symbol_that_cancels_does_not_widen_the_comparison(self):
        self.assertEqual(status('equivalent', 'x + 2**-40', 'x', vars='x'), 'wrong')
        self.assertEqual(status('equivalent', 'x + 1e-19', 'x', vars='x'), 'wrong')
        self.assertEqual(status('equivalent', 'x + 0.5', 'x + 0.5000000000001', vars='x'), 'correct')

    def test_a_sum_of_decimal_numbers_that_comes_to_zero_is_zero(self):
        for key in ('0.1 + 0.2 - 0.3', '2*0.3 - 3*0.2', '1.1*3 - 3.3', '0.7*3 - 2.1', '4.2 - 4.1 - 0.1'):
            for mode in ('equivalent', 'set', 'numeric'):
                with self.subTest(key=key, mode=mode):
                    self.assertEqual(status(mode, '0', key), 'correct')
                    self.assertEqual(status(mode, key, '0'), 'correct')   # exactly 0 as written
            with self.subTest(key=key, small='1e-9'):
                self.assertEqual(status('equivalent', '1e-9', key), 'wrong')
                self.assertEqual(status('numeric', '0.001', key), 'wrong')

    def test_exact_numbers_that_are_zero_without_being_simplified_are_zero_in_numeric_mode(self):
        for key in ('cos(2*pi/7) + cos(4*pi/7) + cos(6*pi/7) + 1/2', 'sqrt(2) + sqrt(3) - sqrt(5 + 2*sqrt(6))'):
            with self.subTest(key=key):
                self.assertEqual(status('numeric', '0', key), 'correct')
                self.assertEqual(status('numeric', key, '0'), 'correct')
                self.assertEqual(status('numeric', '0', key, tolerance='0.01'), 'correct')
                self.assertEqual(status('numeric', '0.00001', key), 'wrong')
        self.assertEqual(status('numeric', '0', 'exp(-1000)'), 'wrong')

    def test_large_decimal_values_are_compared_in_proportion_to_themselves(self):
        self.assertEqual(status('equivalent', '6.022e23', '6.022*10**23'), 'correct')
        self.assertEqual(status('equivalent', '6.022*10**23', '6.022e23'), 'correct')
        self.assertEqual(status('equivalent', '6.0221e23', '6.022e23'), 'wrong')

    def test_a_decimal_coefficient_that_is_only_noise_is_noise(self):
        self.assertEqual(status('equivalent', '0.1*x + 0.2*x', '0.3*x', vars='x'), 'correct')
        self.assertEqual(status('equivalent', '0.1*x + 0.2*x', '0.31*x', vars='x'), 'wrong')

    def test_rounding_uses_the_size_of_each_coefficient_independently(self):
        for mode in ('equivalent', 'set'):
            for key, answer in [('0.3*x+1e-12*y', '0.30000000000000004*x+1e-12*y'),
                                ('0.3+1e-12*y', '0.30000000000000004+1e-12*y'),
                                ('0.3*x+1e-12*y', '0.30000000000000004*x+1.00000000000001e-12*y'),
                                ('0.3*x+1e-12*x^2', '0.30000000000000004*x+1e-12*x^2')]:
                with self.subTest(mode=mode, key=key, answer=answer):
                    self.assertEqual(status(mode, answer, key, vars='x y'), 'correct')
                    self.assertEqual(status(mode, answer, key, vars='x y', decimals='exact'), 'wrong')
            for answer in ('0.30000000000000004*x+2e-12*y', '0.3*x-1e-12*y', '0.3*x', '0.31*x+1e-12*y'):
                with self.subTest(mode=mode, answer=answer):
                    self.assertEqual(status(mode, answer, '0.3*x+1e-12*y', vars='x y'), 'wrong')

    def test_rounding_uses_the_same_constant_for_a_product_and_its_expansion(self):
        for mode in ('equivalent', 'set'):
            for key, answer in [('(x+1)^2', 'x^2+2*x+1.0000000000000002'),
                                ('(x+1)*(x+2)', 'x^2+3*x+2.0000000000000004'),
                                ('(sin(x)+1)^2', 'sin(x)^2+2*sin(x)+1.0000000000000002')]:
                with self.subTest(mode=mode, key=key, answer=answer):
                    self.assertEqual(status(mode, answer, key, vars='x'), 'correct')
                    self.assertEqual(status(mode, answer, key, vars='x', decimals='exact'), 'wrong')
            for key, answer in [('(x+1)^2-1+1e-12', 'x^2+2*x'),
                                ('(x+1)^2-2*x+1e-12*x', '(x+1)^2-2*x')]:
                with self.subTest(mode=mode, key=key, answer=answer):
                    self.assertEqual(status(mode, answer, key, vars='x'), 'wrong')

    def test_a_small_coefficient_cannot_disappear_beside_a_larger_decimal(self):
        for mode in ('equivalent', 'set'):
            for key, answer in [('1.0 + 1e-12*x', '1'), ('1.0*x + 1e-12', 'x'),
                                ('1.0*x + 1e-12*y', 'x - 1e-12*y'),
                                ('x + 1.0*10**-12*y', 'x'), ('1', '1 + 1e-12*x'),
                                ('x', 'x + 1e-12*y'), ('x', 'x + 1e-12*sin(x)'),
                                ('x', 'x + 1e-12*x^2'), ('1.0*x + 1e-12*x^2', 'x'),
                                ('1.0*x + 1e-12*sin(x)', 'x')]:
                with self.subTest(mode=mode, key=key, answer=answer):
                    self.assertEqual(status(mode, answer, key, vars='x y'), 'wrong')
            self.assertEqual(status(mode, '1 + 1.00000000000001e-12*x', '1.0 + 1e-12*x', vars='x'), 'correct')
            self.assertEqual(status(mode, '1 + 0.30000000000000004*x', '1.0 + 0.3*x', vars='x'), 'correct')
            self.assertEqual(status(mode, '1 + 0.0*x', '1', vars='x'), 'correct')
            self.assertEqual(status(mode, '0.333333333333333*(x+1)^2', '(x^2+2*x+1)/3', vars='x'), 'correct')

    def test_an_answer_cannot_widen_the_comparison_by_adding_and_subtracting_a_huge_decimal(self):
        for mode in ('numeric', 'equivalent'):
            for student, key in [('3 + 1.0e300 - 1.0e300', '7'), ('1.0e300 - 1.0e300', '7'), ('1.0e300 - 1.0e300', '(1/2)**40'),
                                 ('3 + 1.0e20 - 1.0e20', 'pi')]:
                with self.subTest(mode=mode, student=student, key=key):
                    self.assertEqual(status(mode, student, key), 'wrong')
        self.assertEqual(status('equivalent', '1.5*x + 1.0e20 - 1.0e20', 'x', vars='x'), 'wrong')
        self.assertEqual(status('set', '3 + 1.0e20 - 1.0e20, 1', '7, 1'), 'wrong')

    def test_appending_a_cancelling_decimal_never_makes_a_wrong_answer_correct(self):
        # (For the key 0 no answer is listed: 1 + 1.0e20 - 1.0e20 is the float 0.0 before any check sees it.)
        wrong = [('7', '3'), ('pi', '3.14'), ('(1/2)**40', '0'), ('x', '1.5*x'), ('0.3', '0.31'), ('1e-9', '0')]
        for exponent in (0, 5, 15, 20, 100, 300):
            for key, answer in wrong:
                for mode in ('numeric', 'equivalent', 'set'):
                    student = '%s + 1.0e%d - 1.0e%d' % (answer, exponent, exponent)
                    with self.subTest(mode=mode, student=student, key=key):
                        self.assertNotEqual(status(mode, student, key, vars='x'), 'correct')

    def test_a_key_that_is_a_sum_of_decimals_accepts_its_noise(self):
        self.assertEqual(status('equivalent', '0', '0.1 + 0.2 - 0.3'), 'correct')
        self.assertEqual(status('equivalent', '1', '1.0e15 + 0.3 - 1.0e15'), 'correct')   # the author's choice: the noise of the key

    SUFFIXES = ('1.0e300*(sin(1)**2+cos(1)**2-1)', '1.0e300*(sin(x)**2+cos(x)**2-1)', '1.0e300*(q-q)', '1.0e20*(q-q)', '1.0e5*(qq-qq)')

    def test_a_suffix_that_is_zero_but_not_seen_to_be_zero_is_not_a_free_pass(self):
        # an answer 0 + 1.0e300*(something that is 0) is 0: it is wrong for every key that is not 0, in every mode
        for key in ('7', '123456', '2/3', 'exp(-30)', 'pi', 'sqrt(2)', 'x**2+1', 'sin(x)'):
            for suffix in self.SUFFIXES[::2]:
                for mode in ('equivalent', 'exact', 'set'):
                    with self.subTest(mode=mode, key=key, suffix=suffix):
                        self.assertEqual(status(mode, '0 + ' + suffix, key, vars='x'), 'wrong')
        self.assertEqual(status('set', '0 + 1.0e300*(q-q), 1', '1, 2'), 'wrong')

    def test_a_wrong_answer_with_a_zero_suffix_stays_wrong(self):
        for wrong, key in [('3', '7'), ('3.14', 'pi'), ('0', '(1/2)**40'), ('1.5*x', 'x'), ('0.31', '0.3')]:
            for exponent in (5, 300):
                for suffix in ('1.0e%d*(sin(1)**2+cos(1)**2-1)' % exponent, '1.0e%d*(q-q)' % exponent):
                    for mode in ('equivalent', 'set', 'exact'):
                        with self.subTest(mode=mode, key=key, answer=wrong + ' + ' + suffix):
                            self.assertNotIn(status(mode, wrong + ' + ' + suffix, key, vars='x'), ('correct', 'not_exact'))

    def test_decimal_spellings_of_the_key_stay_right(self):
        for student, key in [('0.1+0.2-0.3', '0'), ('2*0.3-3*0.2', '0'), ('0.3', '0.1+0.2'), ('0.1+0.2', '0.3'), ('pi', '3.14159265358979'),
                             ('1/3', '0.3333333333333333'), ('6.022e23', '6.022*10**23'), ('0.1*x+0.2*x', '0.3*x'),
                             ('exp(-30)', '9.357622968840175e-14'), ('x', '1.0*x'), ('1e400', '10**400')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('equivalent', student, key, vars='x'), 'correct')
                self.assertEqual(status('set', student + ', 1', key + ', 1', vars='x'), 'correct')
        for student, key in [('0', '(1/2)**40'), ('-1.602e-19', '1.602e-19'), ('x + 1e-12', 'x')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('equivalent', student, key, vars='x'), 'wrong')

    def test_a_key_that_cannot_be_evaluated_says_so(self):
        request = {**BASE, 'mode': 'numeric', 'student': '1', 'correct': 'Integral(x*sin(pi*x)**2, (x, 0, oo))', 'vars': 'x'}
        result = check(request)
        self.assertEqual(result['status'], 'error')
        self.assertNotIn('Cannot convert', result['message'])


class NumericDefaultToleranceTests(unittest.TestCase):
    """Numeric mode with no rule allows a difference of 1e-8 of the key, not an absolute amount."""

    def test_small_keys_are_compared_by_their_own_size(self):
        for student, key in [('1.602e-19', '-1.602e-19'), ('0', '-1.602e-19'), ('0', '6.626e-34'), ('6.626e-35', '6.626e-34'),
                             ('0', '3.2e-9'), ('5e-9', '0'), ('1e-12', '0')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('numeric', student, key), 'wrong')

    def test_the_noise_of_a_float_is_still_allowed(self):
        for student, key in [('3.2e-9', '3.2e-9'), ('3.2000000001e-9', '3.2e-9'), ('1.0000000005', '1'),
                             ('0.1 + 0.2', '0.3'), ('1000000.005', '1000000'), ('0', '0'), ('6.626e-34', '6.626e-34')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('numeric', student, key), 'correct')
        for student, key in [('1.00000002', '1'), ('1000000.5', '1000000'), ('3.2000001e-9', '3.2e-9')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('numeric', student, key), 'wrong')

    def test_a_tiny_imaginary_part_is_not_ignored_next_to_a_tiny_value(self):
        self.assertEqual(status('numeric', '1e-19*I', '0'), 'wrong')
        self.assertEqual(status('numeric', '1 + 1e-12*I', '1'), 'wrong')       # an imaginary part that was written is never noise
        self.assertEqual(status('numeric', '1 + 1e-6*I', '1'), 'wrong')
        self.assertEqual(status('numeric', 'exp(I*pi) + 1', '0'), 'correct')     # the noise of a real value is


class DivergentKeysInNumericModeTests(unittest.TestCase):
    KEYS = [('Limit(x**2, x, oo)', 'x'), ('Sum(n, (n, 1, oo))', 'n'), ('Sum(1/n, (n, 1, oo))', 'n'),
            ('Integral(x, (x, 0, oo))', 'x'), ('Integral(1/x, (x, 1, oo))', 'x'), ('Integral(exp(x), (x, 0, oo))', 'x')]

    def test_a_divergent_key_is_the_infinity_it_stands_for(self):
        cases = [('numeric', student, key, {'vars': variables, **more})
                 for key, variables in self.KEYS
                 for student, more in [('oo', {}), ('oo', {'tolerance': '5%'}), ('oo', {'sigfigs': '3'}),
                                       ('-oo', {}), ('19', {}), ('1e400', {}), ('zoo', {}), ('19', {'tolerance': '5%'})]]
        expected = ['correct' if student == 'oo' else 'wrong' for _, student, _, _ in cases]
        self.assertEqual(statuses_within(120, cases), expected)

    def test_a_divergent_key_with_a_tolerance_returns_quickly(self):
        self.assertEqual(statuses_within(60, [('numeric', '19', 'Integral(1/x, (x, 1, oo))', {'vars': 'x', 'tolerance': '5%'})]), ['wrong'])
        self.assertEqual(statuses_within(60, [('numeric', '19', 'Sum(n, (n, 1, oo))', {'vars': 'n', 'tolerance': '0.5'})]), ['wrong'])

    def test_a_convergent_key_is_still_a_number(self):
        cases = [('numeric', '0.8862', 'Integral(exp(-x**2), (x, 0, oo))', {'vars': 'x', 'tolerance': '0.001'}),
                 ('numeric', 'sqrt(pi)/2', 'Integral(exp(-x**2), (x, 0, oo))', {'vars': 'x', 'tolerance': '0'}),
                 ('numeric', '2', 'Sum(1/2**n, (n, 0, oo))', {'vars': 'n', 'tolerance': '0'}),
                 ('numeric', '0.5', 'Integral(x, (x, 0, 1))', {'vars': 'x'}),
                 ('numeric', '0.9', 'Integral(exp(-x**2), (x, 0, oo))', {'vars': 'x', 'tolerance': '0.001'})]
        self.assertEqual(statuses_within(120, cases), ['correct'] * 4 + ['wrong'])

    def test_a_convergent_key_that_has_no_closed_form_is_still_a_number(self):
        keys = [('Integral(x/(exp(x) - 1), (x, 0, oo))', 'pi**2/6'), ('Integral(x**3/(exp(x) - 1), (x, 0, oo))', 'pi**4/15'),
                ('Integral(x**2/(exp(x) + 1), (x, 0, oo))', '3*zeta(3)/2'),
                ('Integral(exp(-x)*sin(x)**10, (x, 0, oo))', '0.17575498530653')]
        cases = []
        for key, value in keys:
            cases += [('numeric', value, key, {'vars': 'x'}), ('numeric', value, key, {'vars': 'x', 'tolerance': '0.001'}),
                      ('numeric', value + ' + 0.1', key, {'vars': 'x'}), ('numeric', 'oo', key, {'vars': 'x'})]
        self.assertEqual(statuses_within(60, cases), ['correct', 'correct', 'wrong', 'wrong'] * len(keys))

    def test_an_integrand_that_vanishes_at_whole_numbers_is_not_taken_for_one_that_decays(self):
        cases = [('numeric', 'pi/2', 'Integral(sin(pi*x)/x, (x, 0, oo))', {'vars': 'x'}),
                 ('numeric', 'oo', 'Integral(sin(pi*x)**2, (x, 0, oo))', {'vars': 'x'}),
                 ('numeric', 'oo', 'Integral(sin(pi*x)**2/x, (x, 1, oo))', {'vars': 'x'}),
                 ('numeric', '5', 'Integral(sin(pi*x)**2, (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'}),
                 ('numeric', '5', 'Integral(cos(2*x)**2, (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'})]
        self.assertEqual(statuses_within(120, cases), ['correct', 'correct', 'correct', 'wrong', 'wrong'])

    def test_a_percent_tolerance_on_a_decaying_improper_integral_returns_quickly(self):
        cases = [('numeric', '0.2888', 'Integral(exp(-x)*sin(pi*x), (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'}),
                 ('numeric', '0.3', 'Integral(exp(-x)*sin(pi*x), (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'}),
                 ('numeric', '1.645', 'Integral(x/(exp(x) - 1), (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'}),
                 ('numeric', '1.7', 'Integral(x/(exp(x) - 1), (x, 0, oo))', {'vars': 'x', 'tolerance': '1%'})]
        self.assertEqual(statuses_within(30, cases), ['correct', 'wrong', 'correct', 'wrong'])


class BeyondTheRangeOfAFloatTests(unittest.TestCase):
    def test_a_tolerance_below_the_fifteenth_digit_of_a_huge_key_is_kept(self):
        key, student = '10**400', '10**400 + 10**380'
        for tolerance in ('0', '1', '1e379'):
            with self.subTest(tolerance=tolerance):
                self.assertEqual(status('numeric', student, key, tolerance=tolerance), 'wrong')
        for tolerance in ('1e380', '1e381', '0.01%'):
            with self.subTest(tolerance=tolerance):
                self.assertEqual(status('numeric', student, key, tolerance=tolerance), 'correct')
        self.assertEqual(status('numeric', '2**1024 + 10**290', '2**1024', tolerance='1'), 'wrong')
        self.assertEqual(status('numeric', '2**1024 + 10**290', '2**1024', tolerance='1e290'), 'correct')

    def test_values_below_the_smallest_normal_float_are_compared_in_full(self):
        self.assertEqual(status('numeric', '1.001e-322', '1e-322'), 'wrong')
        self.assertEqual(status('numeric', '1e-322', '1e-322'), 'correct')

    def test_tiny_values_are_not_turned_into_zero(self):
        for student, key, more in [('0', '1e-400', {'tolerance': '1%'}), ('0', '1e-400', {}), ('1e-400', '0', {}),
                                   ('1e-400', '0', {'tolerance': '1%'}), ('0', '1e-400', {'sigfigs': '3'}),
                                   ('2e-375', '1/factorial(200)', {'tolerance': '1%'}), ('1.1e-400', '1e-400', {}),
                                   ('1.1e-400', '1e-400', {'tolerance': '1%'}), ('1e-400', '-1e-400', {})]:
            with self.subTest(student=student, key=key, more=more):
                self.assertEqual(status('numeric', student, key, **more), 'wrong')
        for student, key, more in [('1e-400', '1e-400', {}), ('1.001e-400', '1e-400', {'tolerance': '1%'}),
                                   ('0', '1e-400', {'tolerance': '1e-300'}), ('1e-400', '0', {'tolerance': '1e-399'}),
                                   ('1.0004e-400', '1e-400', {'sigfigs': '3'}), ('0', '1e-400', {'decplaces': '2'}),
                                   ('1e-400', '0', {'decplaces': '2'}), ('1/factorial(200)', '1/factorial(200)', {'tolerance': '1%'})]:
            with self.subTest(student=student, key=key, more=more):
                self.assertEqual(status('numeric', student, key, **more), 'correct')

    def test_above_the_exponent_cap_numbers_are_equal_only_to_15_digits(self):
        self.assertEqual(status('numeric', '1e20000', '1e20000', tolerance='1%'), 'correct')
        self.assertEqual(status('numeric', '1.0000000000000000001e20000', '1e20000'), 'correct')
        self.assertEqual(status('numeric', '1.001e20000', '1e20000', tolerance='1%'), 'wrong')
        self.assertEqual(status('numeric', '1.001e20000', '1e20000', sigfigs='2'), 'wrong')


def timed_results(cases, seconds):
    """(result, seconds taken) for each check (mode, student, key, more), run one after the other in a process of its own. The
    process is stopped when the checks together take longer than `seconds` each: ({'status': 'timeout'}, seconds) for every
    case then."""
    requests = [{**BASE, 'mode': mode, 'student': student, 'correct': correct, **more} for mode, student, correct, more in cases]
    program = ('import json, sys, time; from ctm_checkers.math_exercise.checks import check; out = []\n'
               'for r in json.load(sys.stdin):\n'
               '    start = time.perf_counter(); s = check(r); out.append([s, time.perf_counter() - start])\n'
               'print(json.dumps(out))')
    try:
        done = subprocess.run([sys.executable, '-c', program], input=json.dumps(requests), capture_output=True, text=True,
                              timeout=30 + seconds * len(cases), env=dict(os.environ, PYTHONPATH=SOURCE))
    except subprocess.TimeoutExpired:
        return [({'status': 'timeout'}, seconds)] * len(cases)
    try:
        return [tuple(pair) for pair in json.loads(done.stdout)]
    except ValueError:
        return [({'status': done.stderr.strip()[-200:]}, 0)] * len(cases)


class QuickTestCase(unittest.TestCase):
    def assertQuick(self, cases, expected):
        """Each check gives its expected status in less than 2 seconds; returns the results."""
        done = timed_results(cases, 2)
        self.assertEqual([result['status'] for result, _ in done], expected, done)
        for (_, seconds), case in zip(done, cases):
            self.assertLess(seconds, 2, case)
        return [result for result, _ in done]


class NumbersTooLargeToReadTests(QuickTestCase):
    """An answer whose value would take hours to compute is graded at once: a number written with an exponent above 100000 is
    wrong, and a power whose exponent (or a function whose argument) is beyond the range of a float is right only when it is
    written as the key is."""

    def test_a_number_with_a_huge_written_exponent_is_wrong(self):
        answers = ['1e999999999', '1e999_999_999', '-2.5E-200000', '1e100001 + 1', '2e99999999j', '1.e999999999']
        cases = [(mode, answer, '5', {}) for mode in ('numeric', 'equivalent', 'exact') for answer in answers]
        cases += [('set', '1e999999999, 5', '5, 6', {})]
        self.assertQuick(cases, ['wrong'] * len(cases))

    def test_a_power_tower_is_wrong(self):
        answers = ['9^9^9^9', '9^9^9^9^9', '2^(9^9^9^9)', '1^(9^9^9^9)', 'exp(9^9^9^9)', '9^(10^(10^4))', 'exp(10^(10^4))',
                   'sin(10^(10^6))', '9^9^9^9 + 0.5']
        cases = [(mode, answer, '5', {}) for mode in ('numeric', 'equivalent', 'exact') for answer in answers]
        cases += [('set', '9^9^9^9, 5', '5, 6', {})]
        self.assertQuick(cases, ['wrong'] * len(cases))

    def test_a_power_tower_inside_a_function_is_wrong(self):
        answers = ['factorial(9^9^9^9)', 'gamma(9^9^9^9)', 'zeta(9^9^9^9)', 'harmonic(9^9^9^9)', 'binomial(9^9^9^9, 2)',
                   'rf(2, 9^9^9^9)', 'Max(9^9^9^9, 1)', 'Min(9^9^9^9, 1)', 'Float(10)**999999999']
        cases = [(mode, answer, '5', {}) for mode in ('numeric', 'equivalent') for answer in answers]
        cases += [('set', 'factorial(9^9^9^9), 5', '5, 6', {}), ('exact', 'Max(9^9^9^9, 1)', '5', {})]
        self.assertQuick(cases, ['wrong'] * len(cases))
        # (Max and Min of numbers that can be read are worked out as before)
        self.assertQuick([('equivalent', 'Max(2, 5)', '5', {}), ('numeric', 'Min(9^9, 10^9)', '387420489', {}),
                          ('equivalent', 'Max(x, 2)', 'Max(2, x)', {'vars': 'x'})], ['correct'] * 3)

    def test_such_a_number_is_right_only_written_as_the_key(self):
        cases = [(mode, '9^9^9^9', '9^9^9^9', {}) for mode in ('numeric', 'equivalent', 'exact')]
        cases += [('numeric', 'sin(10^(10^6))', 'sin(10^(10^6))', {}), ('numeric', '5', '9^9^9^9', {}),
                  ('numeric', '9^9^9^9', '9^9^9^9 + 1', {})]
        self.assertQuick(cases, ['correct'] * 4 + ['wrong'] * 2)

    def test_large_numbers_that_can_be_read_keep_their_rules(self):
        cases = [('numeric', '1e100000', '5', {}), ('numeric', '1e20000', '1e20000', {}), ('numeric', '9^387420489', '9^(9^9)', {}),
                 ('numeric', '2^(10^7)', '2^10000000', {}), ('numeric', 'log(10^500)', '1151.29', {'tolerance': '0.01'}),
                 ('numeric', 'sin(10^300)', 'sin(10^300)', {'tolerance': '1%'})]
        self.assertQuick(cases, ['wrong'] + ['correct'] * 5)

    def test_a_key_with_a_huge_written_exponent_is_an_author_error(self):
        cases = [(mode, student, '1e999999999', {}) for student in ('5', '') for mode in ('numeric', 'equivalent')]
        for result in self.assertQuick(cases, ['error'] * len(cases)):
            self.assertEqual(result['message'], 'This answer cannot be checked: a number has an exponent outside the supported range.')

    def test_names_and_other_bases_are_not_read_as_exponents(self):
        from ctm_checkers.math_exercise.checks import huge_exponent
        for text in ('x1e999999999', '0x1e999999999', 'e999999999', '1e100000', '1e-100000', '2*10^999999999'):
            with self.subTest(text=text):
                self.assertFalse(huge_exponent(text))
        for text in ('1e100001', '1E+999999999', '.5e-999999999', '3*1e999999999', '1e0000999999999'):
            with self.subTest(text=text):
                self.assertTrue(huge_exponent(text))


class ScreeningTests(QuickTestCase):
    """Two formulas that differ at one of a few fixed points of their variables are different: simplify is not started. With a
    large whole number in a trigonometric function, simplify took 35 seconds and ran out of memory."""

    def test_formulas_with_a_large_frequency_that_differ_are_wrong_at_once(self):
        pairs = [('cos(10**8*t)/101', 'cos(10**8*t)/100'), ('cos(10**6*t)/101', 'cos(10**6*t)/100'),
                 ('sin(10**8*t)/100', 'cos(10**8*t)/100'), ('cos(10**8*t + 1)/100', 'cos(10**8*t)/100')]
        cases = [('equivalent', answer, key, {'vars': 't'}) for answer, key in pairs]
        cases += [('equivalent', answer, key, {'vars': 't', 'decimals': 'exact'}) for answer, key in pairs[:2]]
        cases += [('exact', answer, key, {'vars': 't'}) for answer, key in pairs[:2]]
        cases += [('set', answer + ', 1', key + ', 1', {'vars': 't'}) for answer, key in pairs[:2]]
        self.assertQuick(cases, ['wrong'] * len(cases))

    def test_the_same_formula_in_another_form_is_still_right(self):
        import sympy
        expanded = str(sympy.expand((sympy.Symbol('x') - 1) ** 60))
        cases = [('equivalent', 'sin(9*t)*cos(9*t)', 'sin(18*t)/2', {'vars': 't'}),
                 ('equivalent', 'cos(10**8*t)/100', 'cos(10**8*t)/100', {'vars': 't'}),
                 ('equivalent', expanded, '(x - 1)**60', {'vars': 'x'}),
                 ('equivalent', '(x**2 - 1)/(x - 1)', 'x + 1', {'vars': 'x'}),
                 ('equivalent', 'tan(x)', 'sin(x)/cos(x)', {'vars': 'x'})]
        self.assertQuick(cases, ['correct'] * len(cases))

    # Formulas undefined at one of the points (3*x - 2 is 0 at x = 2/3, 4*x + 7 at x = -7/4, 10*x - 17 at x = 17/10)
    UNDEFINED_AT_A_POINT = [
        ('1/(x - 2/3)', '3/(3*x - 2)', 'x'), ('-3/(2 - 3*x)', '3/(3*x - 2)', 'x'), ('2 + 7/(3*x - 2)', '(6*x + 3)/(3*x - 2)', 'x'),
        ('1/(9*x^2 - 12*x + 4)', '1/(3*x - 2)^2', 'x'), ('1/4 - 7/(4*(4*x + 7))', 'x/(4*x + 7)', 'x'),
        ('2*cos(x)/(8*x + 14)', 'cos(x)/(4*x + 7)', 'x'), ('-exp(x)/(2 - 3*x)', 'exp(x)/(3*x - 2)', 'x'),
        ('2*sin(t)/(6*t - 4)', 'sin(t)/(3*t - 2)', 't'), ('sin(10*x - 17)/(10*x - 17)', 'sin(17 - 10*x)/(17 - 10*x)', 'x'),
        ('tan(3*x - 2)/(3*x - 2)', 'sin(3*x - 2)/(cos(3*x - 2)*(3*x - 2))', 'x')]

    def test_a_point_where_the_formula_is_undefined_decides_nothing(self):
        cases = [('equivalent', answer, key, {'vars': v}) for answer, key, v in self.UNDEFINED_AT_A_POINT]
        cases += [('set', answer + ', 1', key + ', 1', {'vars': v}) for answer, key, v in self.UNDEFINED_AT_A_POINT]
        cases += [('equivalent', answer, key, {'vars': v, 'decimals': 'exact'}) for answer, key, v in self.UNDEFINED_AT_A_POINT]
        # (with a decimal in it, `decimals: exact` compares the rationals the decimals are written as)
        cases += [('equivalent', '1.5/(1.5*x - 1)', '3/(3*x - 2)', {'vars': 'x', 'decimals': 'exact'}),
                  ('equivalent', '-0.5/(2/3 - x)', '1.5/(3*x - 2)', {'vars': 'x', 'decimals': 'exact'}),
                  ('equivalent', '1.5/(1.5*x - 1)', '3/(3*x - 2)', {'vars': 'x'})]
        self.assertQuick(cases, ['correct'] * len(cases))

    def test_a_formula_of_very_many_digits_at_a_point_is_still_read_quickly(self):
        tower = '((x**2 + 1)**10000 + 1)**10000'
        cases = [('equivalent', tower + '/(3*x - 2)', '-' + tower + '/(2 - 3*x)', {'vars': 'x'}),
                 ('equivalent', tower + '/(3*x - 2)', 'x', {'vars': 'x'}), ('equivalent', tower, 'x', {'vars': 'x'})]
        self.assertQuick(cases, ['correct', 'wrong', 'wrong'])

    def test_the_points_respect_what_is_known_about_a_variable(self):
        cases = [('equivalent', 'x', 'sqrt(x**2)', {'vars': 'x positive'}), ('equivalent', 'Abs(x)', 'sqrt(x**2)', {'vars': 'x real'}),
                 ('equivalent', '1', '(-1)**(2*n)', {'vars': 'n integer'}), ('equivalent', '0', 'sin(pi*n)', {'vars': 'n integer'}),
                 ('equivalent', 'x', 'sqrt(x**2)', {'vars': 'x'}), ('equivalent', 'x', 'sqrt(x**2)', {'vars': 'x real'})]
        self.assertQuick(cases, ['correct'] * 4 + ['wrong'] * 2)

    def test_points_that_decide_nothing_are_skipped(self):
        from sympy import Symbol, cos, expand, sqrt
        from ctm_checkers.math_exercise.checks import differ_at_points
        x = Symbol('x')
        self.assertFalse(differ_at_points(expand((x - 1) ** 200), (x - 1) ** 200))       # a cancellation of 60 digits
        self.assertFalse(differ_at_points((x ** 2 - 1) / (x - 1), x + 1))
        self.assertFalse(differ_at_points(sqrt(x ** 2), abs(x)))         # (no real point tells these apart: simplify decides)
        self.assertFalse(differ_at_points(cos(10 ** 400 * x) + 1, cos(10 ** 400 * x) + 2))       # an argument too large to read
        self.assertTrue(differ_at_points(x * (1 + Symbol('y') / 10 ** 15), x))

VARS = dict(vars='m r v E t q x')


class ExactDecidingTests(unittest.TestCase):
    """The decimals SymPy holds, the size of a key, powers of many digits, limits."""

    def test_a_decimal_held_by_sympy_is_read_as_the_number_it_holds(self):
        # N(sin(1)) has 15 digits, so the sum below is about 1e4 from 0, not the 0 that 1e20 times a symbolic zero is
        cancelling = '7 + 1e20*(N(sin(1))**2 + N(cos(1))**2 - 1)'
        for mode in ('equivalent', 'set', 'exact'):
            with self.subTest(mode=mode):
                self.assertEqual(status(mode, cancelling, '7'), 'wrong')
        for more in ({'tolerance': '0.1'}, {'tolerance': '1%'}):
            for key in ('7', '1234', '-3/4'):
                with self.subTest(more=more, key=key):
                    self.assertEqual(status('numeric', key + ' + 1e20*(N(sin(1))**2 + N(cos(1))**2 - 1)', key, **more), 'wrong')

    def test_a_decimal_with_a_precision_is_its_own_value(self):
        self.assertEqual(status('equivalent', 'Float(7, 3)', '7'), 'correct')
        self.assertEqual(status('equivalent', 'Float(7, 3)', '7/3'), 'wrong')
        self.assertEqual(status('equivalent', '7 + Float(pi, 20)', '7'), 'wrong')

    def test_a_decimal_beyond_the_bounds_is_never_compared_in_floating_point(self):
        self.assertEqual(status('equivalent', '7 + 0*1e10001', '7'), 'correct')   # the same expression after the zero is dropped
        self.assertEqual(status('equivalent', '7 + 1e10001', '7'), 'wrong')
        self.assertEqual(status('equivalent', '7 + 1.' + '0' * 70 + '1e-20', '7'), 'wrong')
        self.assertEqual(status('equivalent', '7 + 0.' + '0' * 70 + '1', '7'), 'wrong')

    def test_a_key_beyond_the_range_of_a_float_has_no_infinite_allowance(self):
        for student, key in [('2**1024 + 0.5', '2**1024'), ('10**400 + 0.5', '10**400'), ('factorial(200) + 0.5', 'factorial(200)'),
                             ('2**2000 + 0.5', '2**2000')]:
            with self.subTest(student=student):
                self.assertEqual(status('equivalent', student, key), 'correct')      # 0.5 of 1e300: noise
        self.assertEqual(status('equivalent', '2**1024 + 1e300', '2**1024'), 'wrong')
        self.assertEqual(status('equivalent', '0.5*x', '10**400*x', **VARS), 'wrong')
        self.assertEqual(status('equivalent', 'x + 0.5', 'x + 10**400', **VARS), 'wrong')
        self.assertEqual(status('equivalent', '1e400', '1e400'), 'correct')
        self.assertEqual(status('equivalent', '1e400 + 1e390', '1e400'), 'wrong')

    def test_the_size_of_a_formula_is_its_smallest_coefficient(self):
        key_and_wrong = [('6.674e-11*m/r**2', '6.674e-11*m/r'), ('6.674e-11*m/r**2', '6.674e-11*m*r**2'),
                         ('9.11e-31*v**2/2', '9.11e-31*v**2'), ('1.602e-19*E*t**2', '1.602e-19*E*t'),
                         ('8.85e-12*q/(4*pi)', '8.85e-12*q'), ('1e-12*x**2', '1e-12*x**3'),
                         ('6.674e-11*m/r**2 + 1e-11', '6.674e-11*m/r**2'), ('6.674e-11*m/r**2', '6.674e-11*m/r**2 + 1e-11')]
        for key, student in key_and_wrong:
            for mode in ('equivalent', 'set'):
                with self.subTest(key=key, student=student, mode=mode):
                    self.assertNotEqual(status(mode, student, key, **VARS), 'correct')
        self.assertEqual(status('equivalent', '0.30000000000000004*x', '0.3*x', **VARS), 'correct')
        self.assertEqual(status('equivalent', '0.3*x', '0.30000000000000004*x', **VARS), 'correct')
        self.assertEqual(status('equivalent', '0.333333333333333*x', 'x/3', **VARS), 'correct')
        self.assertEqual(status('equivalent', 'x/3', '0.333333333333333*x', **VARS), 'correct')

    def test_powers_of_many_digits_are_read_in_time(self):
        cases = [('equivalent', s + ' + 0.1', s, {}) for s in ('1.000001**1000000', '1.1**(10**6)', '2.0**1e20', '10.0**10.0**10.0',
                                                           '(1 + 1e-9999)**1e9999', 'binomial(1e6, 5e5)', 'x**1e9999')]
        cases += [('equivalent', s, '1', {}) for s in ('1.000001**1000000', '2.0**1e20', 'binomial(1e6, 5e5)', '(1 + 1e-9999)**1e9999')]
        cases += [('numeric', '1.000001**1000000', '1.000001**1000000', {'tolerance': '1%'}),
                  ('numeric', '1.000001**1000000 + 0.1', '1.000001**1000000', {'tolerance': '1%'})]
        cases = [(m, s, c, dict(more, **VARS)) for m, s, c, more in cases]
        done = statuses_within(100, cases)
        self.assertNotIn('timeout', done)
        self.assertTrue(all(d in ('correct', 'wrong') for d in done), done)
        self.assertEqual(done[len(cases) - 2], 'correct')
        self.assertEqual(done[len(cases) - 1], 'wrong')

    def test_typical_powers_are_still_decided_exactly_and_quickly(self):
        cases = [('equivalent', '1.05**10000', '1.05**10000', {}), ('equivalent', '1.05**10000 + 100', '1.05**10000', {}),
                 ('equivalent', '1000*(1 + 0.05/365)**(365*30)', '1000*(1 + 0.05/365)**(365*30)', {}),
                 ('equivalent', '1.05**100000', '1.05**100000', {})]
        self.assertEqual(statuses_within(100, cases), ['correct'] * 4)

    def test_a_limit_is_evaluated_before_the_difference_is_read(self):
        for student, key in [('1.0', 'Limit(sin(x)/x, x, 0)'), ('Limit(sin(x)/x, x, 0)*1.0', '1'), ('Limit(sin(x)/(2*x), x, 0)', '0.5'),
                             ('1/2', 'Limit(sin(0.5*x)/x, x, 0)')]:
            with self.subTest(student=student, key=key):
                self.assertEqual(status('equivalent', student, key, **VARS), 'correct')
        self.assertEqual(status('equivalent', '2.0', 'Limit(sin(x)/x, x, 0)', **VARS), 'wrong')

    def test_numeric_with_no_rule_counts_the_noise_of_a_decimal_sum(self):
        self.assertEqual(status('numeric', '0.1 + 0.2 - 0.3', '0'), 'correct')
        self.assertEqual(status('numeric', '0', '0.1 + 0.2 - 0.3'), 'correct')
        self.assertEqual(status('numeric', '0.001', '0'), 'wrong')
        self.assertEqual(status('numeric', '0.1', '0'), 'wrong')
        self.assertEqual(status('numeric', '0.1 + 0.2 - 0.3', '0', tolerance='0.01'), 'correct')

    def test_a_rounded_decimal_is_right_within_a_relative_1e_10(self):
        self.assertEqual(status('equivalent', '0.3333333333', '1/3'), 'correct')      # exactly the allowance
        self.assertEqual(status('equivalent', '0.0010000000001', '1/1000'), 'correct')
        self.assertEqual(status('equivalent', '0.1428571429', '1/7'), 'wrong')
        self.assertEqual(status('equivalent', '0.3333333332', '1/3'), 'wrong')

    def test_an_exact_zero_with_a_decimal_in_it_is_zero(self):
        zeros = ['sin(1)**2 + cos(1)**2 - 1.0', 'sin(pi/7)**2 + cos(pi/7)**2 - 1.0', 'log(2.5) + log(4) - log(10)',
                 '0.5*(cos(2*pi/7) + cos(4*pi/7) + cos(6*pi/7) + 1/2)', '1e20*(sin(1)**2 + cos(1)**2 - 1)',
                 'N(10**20)*(sin(1)**2 + cos(1)**2 - 1)',
                 'atan(0.5) + atan(2) - pi/2']      # (this one is not proved zero by SymPy: it is read at 50 digits)
        for answer in zeros:
            for mode in ('equivalent', 'set', 'numeric'):
                with self.subTest(answer=answer, mode=mode):
                    self.assertEqual(status(mode, answer, '0'), 'correct')
        self.assertEqual(status('equivalent', 'sin(1)**2 + cos(1)**2 - 1', '0.0'), 'correct')
        self.assertEqual(status('equivalent', '7 + 10**300*(sin(1)**2 + cos(1)**2 - 1.0)', '7'), 'wrong')
        self.assertEqual(status('equivalent', '7 + 1e-3*(sin(1)**2 + cos(1)**2 - 1.0) + 0.5', '7'), 'wrong')

    def test_calls_that_would_build_huge_numbers_are_read_in_time(self):
        answers = ['pow(1.000001, 1000000)', 'Pow(1.000001, 1000000)', 'rf(1.5, 1e6)', 'ff(2.5, 1e6)', 'gamma(1e7)',
                   'polygamma(1, 1e7)', 'uppergamma(1e6, 1)', 'lowergamma(1e6, 1)', '(1.000001**1000)**1000',
                   'exp(1e6*log(1.000001))', 'root(1.000001, 1e-6)', '(1 + 1/10**6)**(10**6)', '1.000001**1000000']
        cases = [('equivalent', a, '7', {}) for a in answers] + [('set', a, '7', {}) for a in answers[:3]]
        done = statuses_within(110, cases)
        self.assertNotIn('timeout', done)
        self.assertTrue(all(d == 'wrong' for d in done), done)

    def test_an_estimate_of_e_by_a_big_power_is_graded_by_value(self):
        cases = [('numeric', '(1+1/1000000)**1000000', 'E', {'tolerance': '0.01'}),
                 ('numeric', '(1+1/10**6)**(10**6)', 'E', {'tolerance': '1%'}),
                 ('numeric', '(1+1/10**6)**(10**6)', 'E', {'tolerance': '0.0000001'}),
                 ('numeric', '(1+1/1000)**1000', 'E', {'tolerance': '0.0001'}),
                 ('equivalent', '(1+1/1000000)**1000000', 'E', {})]
        self.assertEqual(statuses_within(100, cases), ['correct', 'correct', 'wrong', 'wrong', 'wrong'])

    def test_a_power_with_a_symbol_is_never_built_as_a_number(self):
        self.assertEqual(status('equivalent', 'x**1600/2', '0.5*x**1600', **VARS), 'correct')
        self.assertEqual(status('equivalent', '(x + 1/2)**2000', '(x + 0.5)**2000', **VARS), 'correct')

    def test_a_large_exact_zero_added_by_the_answer_does_not_start_a_slow_simplify(self):
        cases = [(mode, answer, key, {}) for mode in ('equivalent', 'numeric') for key in ('0.0', '7.0')
                 for answer in ('10**30*(log(2) + log(3) - log(6)) + 7', '0.5 + 10**30*(log(2) + log(3) - log(6))')]
        done = statuses_within(110, cases)
        self.assertNotIn('timeout', done)
        self.assertEqual(done, ['wrong', 'wrong', 'correct', 'wrong'] * 2)

    def test_big_integers_and_fractions_are_compared_by_value(self):
        same = [('2**100000', '4**50000'), ('2**100000', '2*2**99999'), ('10**100000', '100**50000'), ('3**70000', '9**35000'),
                ('factorial(20000)', '20000*factorial(19999)'), ('(3/2)**30000', '3**30000/2**30000')]
        cases = [(mode, a, k, {}) for mode in ('equivalent', 'set') for k, a in same]
        cases += [('equivalent', '10**(10**5) + 1', '10**(10**5)', {}), ('equivalent', '2**100000 + 1', '4**50000', {})]
        done = statuses_within(110, cases)
        self.assertEqual(done, ['correct'] * (2 * len(same)) + ['wrong', 'wrong'])
        # exact mode: a number of more than 4300 digits is compared by its value, and by how it is written: the same text is correct,
        # and the same value written another way (4**50000 for 2**100000) is not the required form
        cases = [('exact', '3**50000', '3**50000', {}), ('exact', 'factorial(20000)', 'factorial(20000)', {}),
                 ('exact', '4**50000', '2**100000', {}), ('exact', '2*2**99999', '2**100000', {}), ('exact', '2**100001', '2**100000', {})]
        self.assertEqual(statuses_within(100, cases), ['correct', 'correct', 'not_exact', 'not_exact', 'wrong'])

    def test_more_calls_that_would_freeze_are_held_back(self):
        answers = ['zeta(1e6)', 'E**(1e6*log(1.000001))', 'exp(1e6*log(1.000001) + 1)', 'tribonacci(1e5)', 'bernoulli(1e6)',
                   'euler(1e6)', 'partition(1e9)', 'exp(log(1.000001)*1e6)']
        cases = [('equivalent', a, '7', {}) for a in answers]
        done = statuses_within(110, cases)
        self.assertNotIn('timeout', done)
        self.assertTrue(all(d in ('wrong', 'error') for d in done), done)

    def test_calls_that_cost_more_than_their_size_are_held_back(self):
        answers = ['harmonic(300000)', 'bell(20000)', 'subfactorial(300000)', 'catalan(300000)', 'polygamma(0, 300000)',
                   'rf(3, 400000)', 'uppergamma(300000, 1)', 'binomial(300000, 150000)', 'bell(9999)', 'lowergamma(9999, 1)',
                   'binomial(10**100, 9999)', 'ff(10**100, 9999)', 'binomial(10**20, 9999)', 'exp(1e6*(log(1.000001) + 1))',
                   'E**(1e6*(log(1.000001) + 1))']
        done = statuses_within(110, [('equivalent', a, '7', {}) for a in answers])
        self.assertNotIn('timeout', done)
        self.assertTrue(all(d == 'wrong' for d in done), done)
        self.assertEqual(statuses_within(60, [('equivalent', 'factorial(20000)', '20000*factorial(19999)', {})]), ['correct'])

    def test_small_calls_with_one_large_argument_are_compared_by_value(self):
        pairs = [('binomial(20000, 2)', '199990000'), ('199990000', 'binomial(20000, 2)'), ('binomial(20000, 2)', '20000*19999/2'),
                 ('binomial(20000, 2)', 'binomial(20000, 19998)'), ('binomial(10001, 3)', '166666665000'),
                 ('binomial(100000, 1)', '100000'), ('binomial(10**6, 9999)', 'binomial(10**6, 10**6 - 9999)'), ('binomial(12000, 12000)', '1'), ('binomial(9999, 2)', '49985001'),
                 ('binomial(20000,2)*binomial(30000,1)/binomial(50000,3)', '119994000/416641667'),
                 ('binomial(15000, 5)/binomial(20000, 5)', '421678151249/1777244493332'),
                 ('rf(10001, 2)', '10001*10002'), ('ff(20000, 2)', '20000*19999'), ('catalan(5)', '42')]
        cases = [(mode, answer, key, {}) for mode in ('equivalent', 'exact', 'set') for key, answer in pairs]
        # (in exact mode the value is right and the answer is written another way than the key, so it is not the required form)
        self.assertEqual(statuses_within(110, cases), ['correct'] * len(pairs) + ['not_exact'] * len(pairs) + ['correct'] * len(pairs))
        # (harmonic(20000) - harmonic(19999) is held back on its argument: it takes 30 to 50 seconds to build)

    def test_sets_and_matrices_are_graded_as_they_were(self):
        self.assertEqual(status('equivalent', '{1, 2}', '{1, 3}'), 'wrong')
        self.assertEqual(status('equivalent', 'Matrix([[1.0]])', 'Matrix([[2.0]])'), 'wrong')


if __name__ == '__main__':
    unittest.main()
