"""Numeric and set grading on the exact value of what is typed.

The default tolerance (1e-8 of the key, boundary included), rounding to decimal places and significant
figures, absolute decimal places of very large numbers, keys that are exactly zero, an imaginary part
that was written, and set answers in any order. AGPL-3.0-or-later.
"""
import itertools
import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = (os.environ.get("CTM_CHECKERS_WHEEL") or str(ROOT / "src")).split(os.pathsep)
from ctm_checkers.math_exercise.checks import check, maximum_matching

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='', partial_credit=False,
            form_credit=0.5, vars='', mode='numeric')


def grade(key, answer, mode='numeric', **extra):
    return check({**BASE, 'mode': mode, 'correct': key, 'student': answer, **extra})


def status(key, answer, mode='numeric', **extra):
    return grade(key, answer, mode, **extra)['status']


class DefaultToleranceTests(unittest.TestCase):
    def test_boundary_is_inclusive_on_both_sides(self):
        for answer in ('0.99999999', '1.00000001', '1.0000000099999999', '0.99999999000001'):
            with self.subTest(answer=answer):
                self.assertEqual(status('1', answer), 'correct')

    def test_just_outside_is_wrong(self):
        for answer in ('1.00000001000000001', '0.999999989999999999', '1.0000001', '0.9999999'):
            with self.subTest(answer=answer):
                self.assertEqual(status('1', answer), 'wrong')

    def test_default_agrees_with_the_same_tolerance_written_out(self):
        for key in ('1', '3', '-7', '0.3', '123456.789', '1e-5', '-2.5e10'):
            for factor in ('1', '-1'):
                for delta in ('0', '1e-8', '0.99999999e-8', '1.00000001e-8', '1.1e-8', '9e-9'):
                    answer = '({})*(1+{}*({}))'.format(key, factor, delta)
                    with self.subTest(key=key, answer=answer):
                        self.assertEqual(status(key, answer), status(key, answer, tolerance='0.000001%'))

    def test_negative_and_scaled_keys(self):
        self.assertEqual(status('-100', '-100.000001'), 'correct')      # 1e-8 of 100 is 1e-6
        self.assertEqual(status('-100', '-100.0000011'), 'wrong')
        self.assertEqual(status('1e20', '100000001000000000000'), 'correct')
        self.assertEqual(status('1e20', '100000001000000000001'), 'wrong')

    def test_irrational_values(self):
        self.assertEqual(status('sqrt(2)', '1.4142135623731'), 'correct')
        self.assertEqual(status('sqrt(2)', '1.4142136'), 'wrong')
        self.assertEqual(status('pi', '3.14159265'), 'correct')
        self.assertEqual(status('pi', '3.1415927'), 'wrong')


class RoundingTests(unittest.TestCase):
    def test_key_just_below_a_midpoint_rounds_down(self):
        self.assertEqual(status('5.394999999999999', '5.39', decplaces='2'), 'correct')
        self.assertEqual(status('5.394999999999999', '5.39', sigfigs='3'), 'correct')
        self.assertEqual(status('5.394999999999999', '5.40', decplaces='2'), 'wrong')
        self.assertEqual(status('5.394999999999999', '5.40', sigfigs='3'), 'wrong')

    def test_midpoints_and_neighbours_positive_and_negative(self):
        for sign, down, up in (('', '5.39', '5.40'), ('-', '-5.39', '-5.40')):
            below, mid, above = sign + '5.3949999999999999', sign + '5.395', sign + '5.3950000000000001'
            for places in (('decplaces', '2'), ('sigfigs', '3')):
                rule = {places[0]: places[1]}
                with self.subTest(sign=sign, rule=rule):
                    # school rounding: half away from zero
                    self.assertEqual(status(mid, up, **rule), 'correct')
                    self.assertEqual(status(mid, down, **rule), 'wrong')
                    self.assertEqual(status(above, up, **rule), 'correct')
                    self.assertEqual(status(above, down, **rule), 'wrong')
                    self.assertEqual(status(below, down, **rule), 'correct')
                    self.assertEqual(status(below, up, **rule), 'wrong')

    def test_the_answer_is_rounded_the_same_way(self):
        self.assertEqual(status('5.39', '5.3949999999999999', decplaces='2'), 'correct')
        self.assertEqual(status('5.39', '5.395', decplaces='2'), 'wrong')
        self.assertEqual(status('1/8', '0.13', decplaces='2'), 'correct')       # 0.125 -> 0.13
        self.assertEqual(status('1/8', '0.12', decplaces='2'), 'wrong')
        self.assertEqual(status('-1/8', '-0.13', decplaces='2'), 'correct')

    def test_irrational_values_are_rounded_from_many_digits(self):
        self.assertEqual(status('sqrt(2)', '1.41', decplaces='2'), 'correct')
        self.assertEqual(status('sqrt(2)', '1.42', decplaces='2'), 'wrong')
        self.assertEqual(status('pi', '3.14', sigfigs='3'), 'correct')
        self.assertEqual(status('pi', '3.15', sigfigs='3'), 'wrong')
        self.assertEqual(status('sin(pi/7)', '0.43', sigfigs='2'), 'correct')

    def test_rounding_to_tens_and_to_the_left_of_the_point(self):
        self.assertEqual(status('1250', '1300', decplaces='-2'), 'correct')
        self.assertEqual(status('1249.9999999999999', '1200', decplaces='-2'), 'correct')

    def test_zero_and_integers(self):
        self.assertEqual(status('0', '0.0000', sigfigs='3'), 'correct')
        self.assertEqual(status('0', '0.001', decplaces='2'), 'correct')
        self.assertEqual(status('0', '0.005', decplaces='2'), 'wrong')
        self.assertEqual(status('7', '7.0', decplaces='3'), 'correct')


class LargeNumberTests(unittest.TestCase):
    def test_irrational_term_decides_a_close_midpoint_on_either_side(self):
        for rule in (dict(decplaces='2'), dict(sigfigs='3')):
            for sign in ('', '-'):
                for midpoint, below, above in [('1.005', '1.00', '1.01'), ('9.995', '9.99', '10')]:
                    for op, right, wrong in [('+', above, below), ('-', below, above)]:
                        key = f'{sign}({midpoint}{op}sqrt(2)*1e-110)'
                        with self.subTest(key=key, rule=rule):
                            self.assertEqual(status(key, sign + right, **rule), 'correct')
                            self.assertEqual(status(key, sign + wrong, **rule), 'wrong')
                            self.assertEqual(status(sign + right, key, **rule), 'correct')
                            self.assertEqual(status(sign + wrong, key, **rule), 'wrong')
            self.assertEqual(status('1.005+sin(1)^2+cos(1)^2-1', '1.01', **rule), 'correct')
        self.assertEqual(status('0.005-sqrt(2)*1e-900', '0', decplaces='2'), 'correct')
        self.assertEqual(status('0.005+sqrt(2)*1e-900', '0.01', decplaces='2'), 'correct')

    def test_decimal_places_are_absolute_for_large_numbers(self):
        self.assertEqual(status('1e20', '100000000000000000000', decplaces='0'), 'correct')
        self.assertEqual(status('1e20', '100000000000000000001', decplaces='0'), 'wrong')
        self.assertEqual(status('1e20', '99999999999999999999', decplaces='0'), 'wrong')
        self.assertEqual(status('123456789012345678.4', '123456789012345678', decplaces='0'), 'correct')
        self.assertEqual(status('123456789012345678.6', '123456789012345678', decplaces='0'), 'wrong')

    def test_decimal_places_beyond_the_range_of_a_float(self):
        self.assertEqual(status('1e400', '1e400', decplaces='2'), 'correct')
        self.assertEqual(status('1e400', '1.000000000000001e400', decplaces='2'), 'wrong')
        self.assertEqual(status('1e400', '1e400+0.004', decplaces='2'), 'correct')
        self.assertEqual(status('1e400', '1e400+0.006', decplaces='2'), 'wrong')

    def test_significant_figures_still_scale(self):
        self.assertEqual(status('6.0221e23', '6.02e23', sigfigs='3'), 'correct')
        self.assertEqual(status('6.0221e23', '6.03e23', sigfigs='3'), 'wrong')
        self.assertEqual(status('1.2346e400', '1.23e400', sigfigs='3'), 'correct')
        self.assertEqual(status('1.2346e400', '1.24e400', sigfigs='3'), 'wrong')

    def test_a_number_that_cannot_be_read_gives_a_clear_message(self):
        result = grade('exp(100000)', 'exp(100000)', decplaces='2')
        self.assertEqual(result['status'], 'error')
        self.assertIn('cannot be checked', result['message'])


class ZeroKeyTests(unittest.TestCase):
    def test_the_allowance_follows_the_value_of_the_key(self):
        self.assertEqual(status('0.1+0.2-0.3', '1e-11'), 'wrong')
        self.assertEqual(status('1000000.1-1000000.1', '1e-8'), 'wrong')
        self.assertEqual(status('0', '1e-11'), 'wrong')
        self.assertEqual(status('0', '5e-9'), 'wrong')
        self.assertEqual(status('4.2-4.1-0.1', '1e-12'), 'wrong')

    def test_a_zero_key_accepts_zero_in_any_exact_form(self):
        for key in ('0', '0.1+0.2-0.3', '1000000.1-1000000.1', 'sin(1)**2+cos(1)**2-1'):
            for answer in ('0', '0.0', '0.1+0.2-0.3', '4.2-4.1-0.1', 'sin(2)**2+cos(2)**2-1'):
                with self.subTest(key=key, answer=answer):
                    self.assertEqual(status(key, answer), 'correct')

    def test_a_small_nonzero_key_keeps_its_own_size(self):
        self.assertEqual(status('1e-10', '1.00000001e-10'), 'correct')
        self.assertEqual(status('1e-10', '1.0001e-10'), 'wrong')
        self.assertEqual(status('1e-10', '0'), 'wrong')

    def test_decimals_made_by_n_keep_the_noise_of_their_digits(self):
        self.assertEqual(status('N(sin(1))**2+N(cos(1))**2-1', '0'), 'correct')
        self.assertEqual(status('N(sin(1))**2+N(cos(1))**2-1', '0', sigfigs='2'), 'correct')
        self.assertEqual(status('0', 'N(sin(1))**2+N(cos(1))**2-0.9999'), 'wrong')

    def test_only_the_key_may_use_n_to_loosen_the_check(self):
        self.assertEqual(status('0.1+0.2-0.3', 'N(1e-11)'), 'wrong')
        self.assertEqual(status('0.1+0.2-0.3', '1e-11+0*N(1)'), 'wrong')
        self.assertEqual(status('4', '4+N(1e-15)*I'), 'wrong')
        self.assertEqual(status('4', '4+1e-15*I'), 'wrong')


class WrittenDecimalTests(unittest.TestCase):
    """A decimal that N(), Float() or evalf made is rounded by its decimal digits, as a typed one is."""

    def test_keys_and_answers_made_by_n_round_half_up(self):
        for key, answer, rule in (('N(2.675)', '2.68', {'decplaces': '2'}), ('Float(2.675)', '2.68', {'decplaces': '2'}),
                                  ('N(1.005)', '1.01', {'decplaces': '2'}), ('N(5.395)', '5.40', {'sigfigs': '3'}),
                                  ('2.675', 'N(2.675)', {'decplaces': '2'}), ('N(2.675)', 'N(2.675)', {'decplaces': '2'})):
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **rule), 'correct')
        for key, answer, rule in (('N(2.675)', '2.67', {'decplaces': '2'}), ('N(1.005)', '1.00', {'decplaces': '2'}),
                                  ('N(5.395)', '5.39', {'sigfigs': '3'}), ('2.675', 'N(2.674)', {'decplaces': '2'})):
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **rule), 'wrong')

    def test_n_with_a_precision(self):
        self.assertEqual(status('N(pi, 5)', '3.1416'), 'correct')
        self.assertEqual(status('N(pi, 5)', '3.1417'), 'wrong')


class ImaginaryPartTests(unittest.TestCase):
    def test_a_written_imaginary_part_is_not_accepted(self):
        for answer in ('4+1e-10*I', '4+1e-20*I', '4-I/10**12', '4+1e-12*I'):
            with self.subTest(answer=answer):
                self.assertEqual(status('4', answer), 'wrong')
                self.assertEqual(status('4', answer, tolerance='0.5'), 'wrong')
                self.assertEqual(status('4', answer, decplaces='2'), 'wrong')

    def test_a_written_imaginary_part_is_refused_next_to_a_large_real_part_and_below_noise(self):
        for key, answer in (('10**40', '10**40+I'), ('10**40', '10**40+10**9*I'), ('4', '4+1e-31*I'), ('4', '4+I*10**-40'),
                            ('1e-40', '1e-40+1e-60*I'), ('sqrt(2)', 'sqrt(2)+1e-100*I')):
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer), 'wrong')

    def test_a_key_made_with_n_does_not_loosen_a_written_imaginary_part(self):
        self.assertEqual(status('N(4)', '4+1e-20*I'), 'wrong')
        self.assertEqual(status('N(pi)', 'pi+1e-15*I'), 'wrong')
        self.assertEqual(status('N(4)', '4'), 'correct')
        self.assertEqual(status('N(pi)', 'pi'), 'correct')

    def test_noise_below_1e_30_is_real_and_a_larger_part_is_not(self):
        noisy = 'exp(I*pi/3)+exp(-I*pi/3)'
        self.assertEqual(status('1', noisy + '+1e-20*I'), 'wrong')
        self.assertEqual(status('1', noisy + '+1e-40*I'), 'correct')

    def test_a_written_imaginary_key_is_not_a_real_number(self):
        self.assertEqual(status('4+1e-10*I', '4'), 'wrong')
        self.assertEqual(status('2+3*I', '2+3*I'), 'wrong')          # numeric mode is for real numbers

    def test_evaluation_noise_of_a_real_value_is_accepted(self):
        self.assertEqual(status('0', 'exp(I*pi)+1'), 'correct')
        self.assertEqual(status('4', 're(4+3*I)'), 'correct')
        self.assertEqual(status('1', 'exp(I*pi/3)+exp(-I*pi/3)'), 'correct')
        self.assertEqual(status('1', '(1+I)**2/(2*I)'), 'correct')
        self.assertEqual(status('1', 'exp(I*pi/7)**14*0+1'), 'correct')
        self.assertEqual(status('1', 'log(-1)/(I*pi)'), 'correct')
        self.assertEqual(status('1', 'N(exp(I*pi/3)+exp(-I*pi/3))'), 'correct')
        self.assertEqual(status('1', '(1+I)*(1-I)/2'), 'correct')
        self.assertEqual(status('0.5', 'cos(pi/3)+0*I'), 'correct')

    def test_real_value_reached_through_complex_steps(self):
        self.assertEqual(status('-8', '(-8)**(1/3)*exp(-I*pi/3)*0+(-8)'), 'correct')
        self.assertEqual(status('2', 'abs(2*exp(I*0.3))'), 'correct')


class UnreadableNumberTests(unittest.TestCase):
    def test_an_answer_that_cannot_be_read_is_wrong_when_the_key_can(self):
        for answer in ('exp(100000)', 'exp(-100000)', '10**20000'):
            for rule in ({'decplaces': '2'}, {'sigfigs': '3'}):
                with self.subTest(answer=answer, rule=rule):
                    self.assertEqual(status('3.14', answer, **rule), 'wrong')

    def test_a_key_that_cannot_be_read_gives_the_error_status(self):
        for answer in ('exp(100000)', '3.14'):
            result = grade('exp(100000)', answer, decplaces='2')
            self.assertEqual(result['status'], 'error')
            self.assertIn('cannot be checked', result['message'])
            self.assertNotIn('too large', result['message'])

    def test_significant_figures_compare_mantissa_and_exponent(self):
        self.assertEqual(status('exp(100000)', 'exp(100000)', sigfigs='3'), 'correct')
        self.assertEqual(status('exp(100000)', 'exp(100000)*1.0001', sigfigs='3'), 'correct')
        self.assertEqual(status('exp(100000)', 'exp(100000)*1.01', sigfigs='3'), 'wrong')
        self.assertEqual(status('exp(100000)', 'exp(100001)', sigfigs='3'), 'wrong')
        self.assertEqual(status('exp(-100000)', 'exp(-100000)', sigfigs='3'), 'correct')
        self.assertEqual(status('exp(-100000)', 'exp(-100000)*1.0001', sigfigs='3'), 'correct')
        self.assertEqual(status('exp(-100000)', 'exp(-100000)*2', sigfigs='3'), 'wrong')
        self.assertEqual(status('9.996', '10.0', sigfigs='3'), 'correct')
        self.assertEqual(status('10**20000', '10**20000', sigfigs='3'), 'correct')
        self.assertEqual(status('exp(100000)', '3.14', sigfigs='3'), 'wrong')

    def test_a_tiny_key_rounds_to_zero(self):
        self.assertEqual(status('exp(-100000)', 'exp(-100000)', decplaces='2'), 'correct')
        self.assertEqual(status('exp(-100000)', '0.00', decplaces='2'), 'correct')
        self.assertEqual(status('exp(-100000)', '0.01', decplaces='2'), 'wrong')
        self.assertEqual(status('0.004', 'exp(-100000)', decplaces='2'), 'correct')

    def test_long_typed_numbers(self):
        digits = '3.' + '1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679'
        rounded = digits[:-2] + '80'            # the 101st figure of pi is 8: pi to 100 places ends ...0680
        self.assertEqual(status('pi', rounded, decplaces='100'), 'correct')
        self.assertEqual(status('pi', digits, decplaces='100'), 'wrong')
        self.assertEqual(status('pi', digits, decplaces='99'), 'correct')
        self.assertEqual(status('1', '1.' + '0' * 65 + '1', decplaces='12'), 'correct')
        self.assertEqual(status('1', '1.' + '0' * 65 + '1', decplaces='70'), 'wrong')
        self.assertEqual(status('1', '1.' + '0' * 65 + '1', sigfigs='12'), 'correct')

    def test_long_literals_do_not_fall_back_to_fifteen_digits(self):
        # The last 9 leaves the number just below the boundary. Python's
        # decimal-to-integer limit can be well below the checker's limit.
        for length in (4301, 10000):
            key = '1.004' + '9' * (length - 4)
            for rule in (dict(decplaces='2'), dict(sigfigs='3')):
                self.assertEqual(status(key, '1.00', **rule), 'correct')
                self.assertEqual(status('1.01', key, **rule), 'wrong')
        self.assertEqual(status('1' + '0' * 9999, '10^9999', decplaces='0'), 'correct')

    def test_unreadable_literals_distinguish_the_key_from_the_answer(self):
        for literal in ('1.' + '0' * 10000, '1' + '0' * 10000, '1+0.' + '0' * 10000):
            for answer in ('', '1', literal):
                result = grade(literal, answer, decplaces='2')
                self.assertEqual(result['status'], 'error')
                self.assertIn('This answer cannot be checked:', result['message'])
            self.assertEqual(status('1', literal, decplaces='2'), 'wrong')


class SetOrderTests(unittest.TestCase):
    def test_close_values_in_either_order(self):
        self.assertEqual(status('1,1.000000015', '1.000000007,1', 'set'), 'correct')
        self.assertEqual(status('1,1.000000015', '1,1.000000007', 'set'), 'correct')
        self.assertEqual(status('1.000000015,1', '1.000000007,1', 'set'), 'correct')
        self.assertEqual(status('1.000000015,1', '1,1.000000007', 'set'), 'correct')

    def test_every_permutation_gets_the_same_grade(self):
        key = '1,1.000000015,1.00000003,5'
        answers = ('1.000000007', '1', '1.00000002', '5')
        grades = {status(key, ','.join(order), 'set') for order in itertools.permutations(answers)}
        self.assertEqual(grades, {'correct'})
        wrong = ('1.000000007', '1', '1.00000002', '6')
        grades = {status(key, ','.join(order), 'set') for order in itertools.permutations(wrong)}
        self.assertEqual(grades, {'wrong'})

    def test_partial_credit_does_not_depend_on_the_order(self):
        key = '1,1.000000015,5,7'
        for answers, expected in ((('1.000000007', '1', '5'), 0.75), (('1.000000007', '1', '5', '9'), 0.5),
                                  (('1.000000007', '1.0000000075', '5'), 0.75), (('1.000000007',), 0.25)):
            scores = {grade(key, ','.join(order), 'set', partial_credit=True)['score'] for order in itertools.permutations(answers)}
            with self.subTest(answers=answers):
                self.assertEqual(scores, {expected})

    def test_two_answers_close_to_one_item_count_once(self):
        key = '1,2,5,7'
        scores = {grade(key, ','.join(order), 'set', partial_credit=True)['score']
                  for order in itertools.permutations(('1', '1.000000001', '5'))}
        self.assertEqual(scores, {0.25})        # two items found, one extra answer

    def test_a_missing_or_extra_item_is_still_wrong(self):
        self.assertEqual(status('1,2,3', '1,2', 'set'), 'wrong')
        self.assertEqual(status('1,2,3', '1,2,3,4', 'set'), 'wrong')
        self.assertEqual(status('1,2,2', '1,2', 'set'), 'wrong')
        self.assertEqual(status('1,2,2', '2,1,2', 'set'), 'correct')
        self.assertEqual(status('1,1', '1,2', 'set'), 'wrong')

    def test_a_plain_order_needs_one_comparison_per_item(self):
        import ctm_checkers.math_exercise.checks as checks
        calls = []
        original = checks.agree
        checks.agree = lambda *args, **kwargs: (calls.append(1), original(*args, **kwargs))[1]
        try:
            items = [str(k) for k in range(1, 41)]
            self.assertEqual(status(','.join(items), ','.join(items), 'set'), 'correct')
            self.assertLessEqual(len(calls), 40)
            calls.clear()
            wrong_last = items[:-1] + ['99']
            self.assertEqual(status(','.join(items), ','.join(wrong_last), 'set'), 'wrong')
            self.assertLessEqual(len(calls), 40 + 40 + 5)
        finally:
            checks.agree = original

    def test_the_matching_helper_finds_the_largest_pairing(self):
        close = {(0, 0), (0, 1), (1, 0)}
        self.assertEqual(maximum_matching(2, 2, lambda i, j: (i, j) in close), 2)
        self.assertEqual(maximum_matching(3, 3, lambda i, j: j == 0), 1)
        self.assertEqual(maximum_matching(0, 3, lambda i, j: True), 0)
        for size in (1, 4, 9):
            self.assertEqual(maximum_matching(size, size, lambda i, j: abs(i - j) <= 1), size)
        chain = {(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3)}
        self.assertEqual(maximum_matching(4, 4, lambda i, j: (i, j) in chain), 4)


if __name__ == '__main__':
    unittest.main()
