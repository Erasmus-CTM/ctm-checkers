"""The written form of an answer is read from what the student typed, and the value is compared separately.

Exact mode, `lowest_terms`, `single_fraction` and `reject` used to read the parse that SymPy has already simplified, so
3.1+0.04 was 3.14, (3)/(12) was 1/4, 1/x+1/x was 2/x, and the reject rule for 2*x+2*x also refused the key 4*x.
AGPL-3.0-or-later.
"""
import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = (os.environ.get("CTM_CHECKERS_WHEEL") or str(ROOT / "src")).split(os.pathsep)
from ctm_checkers.math_exercise.checks import check
from ctm_checkers.math_exercise.written import same_written

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='',
            partial_credit=False, form_credit=0.5, vars='', mode='equivalent')


def verdict(key, student, **options):
    return check({**BASE, **options, 'correct': key, 'student': student})


def status(key, student, **options):
    return verdict(key, student, **options)['status']


class ExactModeTests(unittest.TestCase):
    def test_a_decimal_must_be_written_as_the_key_is(self):
        self.assertEqual(status('3.14', '3.14', mode='exact'), 'correct')
        for answer in ('3.1+0.04', '3.14/1', '3.1400', '3.14e0', '3.14+0', '314/100', '157/50', '1*3.14'):
            with self.subTest(answer=answer):
                self.assertEqual(status('3.14', answer, mode='exact'), 'not_exact')
                self.assertEqual(verdict('3.14', answer, mode='exact')['score'], 0.0)

    def test_a_wrong_value_is_wrong_not_a_form_problem(self):
        for answer in ('3.15', '3.1416', '22/7', '3.1+0.05'):
            with self.subTest(answer=answer):
                self.assertEqual(status('3.14', answer, mode='exact'), 'wrong')

    def test_harmless_notation_still_counts(self):
        self.assertEqual(status('3.14', ' 3.14 ', mode='exact'), 'correct')
        self.assertEqual(status('0.5', '.5', mode='exact'), 'correct')
        self.assertEqual(status('x^2+3*x+2', '3x+x**2+2', mode='exact', vars='x'), 'correct')
        self.assertEqual(status('2*x', 'x*2', mode='exact', vars='x'), 'correct')
        self.assertEqual(status('2*x', '2 x', mode='exact', vars='x'), 'correct')
        self.assertEqual(status('(x+1)*2', '2*(x+1)', mode='exact', vars='x'), 'correct')
        self.assertEqual(status('1/4+3/4', '3/4+1/4', mode='exact'), 'correct')

    def test_another_written_form_of_the_same_value_is_refused(self):
        cases = [('3/4', '0.75'), ('3/4', '6/8'), ('2*x', 'x+x'), ('1000', '1e3'), ('5*x', '2*x+3*x'),
                 ('3/4', '3/4+0'), ('0.50', '0.5'), ('0.5', '0.50')]
        for key, answer in cases:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, mode='exact', vars='x'), 'not_exact')

    def test_an_unreduced_fraction_is_refused_also_inside_brackets_and_with_symbols(self):
        self.assertEqual(status('1/4+2/4', '1/4+2/4', mode='exact'), 'not_exact')
        self.assertEqual(status('1/2', '(2)/(4)', mode='exact'), 'not_exact')
        self.assertEqual(status('x/2', '2*x/4', mode='exact', vars='x'), 'not_exact')
        self.assertEqual(status('x/2', 'x/2', mode='exact', vars='x'), 'correct')

    def test_partial_credit_for_the_form(self):
        got = verdict('3.14', '3.1400', mode='exact', partial_credit=True, form_credit=0.5)
        self.assertEqual((got['status'], got['score']), ('not_exact', 0.5))
        got = verdict('3.14', '3.14', mode='exact', partial_credit=True, form_credit=0.5)
        self.assertEqual((got['status'], got['score']), ('correct', 1.0))
        got = verdict('3.14', '3.15', mode='exact', partial_credit=True, form_credit=0.5)
        self.assertEqual((got['status'], got['score']), ('wrong', 0.0))

    def test_other_modes_do_not_read_the_form(self):
        for answer in ('3.1+0.04', '3.1400', '3.14/1', '3.14e0'):
            self.assertEqual(status('3.14', answer), 'correct')
            self.assertEqual(status('3.14', answer, mode='numeric'), 'correct')


class PolynomialFormTests(unittest.TestCase):
    def test_a_number_times_a_sum_needs_expanding(self):
        for key, answer in [('2*x+2', '2*(x+1)'), ('2*x+2', '(1+x)*2'), ('x/2+1/2', '(x+1)/2'),
                            ('2*x+2+y', '2*(x+1)+y'), ('x^2+2*x+1', 'expand((x+1)^2)')]:
            with self.subTest(key=key, answer=answer):
                opts = dict(vars='x y', form='expanded', partial_credit=True, form_credit=0.25)
                self.assertEqual(verdict(key, answer, **opts), {'status': 'not_form', 'score': 0.25})
                self.assertEqual(status(key, key, **opts), 'correct')
                self.assertEqual(status(key, answer, vars='x y'), 'correct')
        self.assertEqual(status('2*x+2', '2*(x-1)', vars='x', form='expanded'), 'wrong')

    def test_a_number_outside_a_sum_counts_as_a_factor(self):
        opts = dict(vars='x', form='factored')
        for key, answer in [('2*(x+1)', '2*(x+1)'), ('2*(x+1)', '(1+x)*2'),
                            ('2*(x-1)', '-2*(1-x)'), ('(x+1)/2', '1/2*(x+1)'),
                            ('0.5*(x+1)', '(x+1)*0.5'), ('-3*(x+1)', '3*(-x-1)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **opts), 'correct')
        for key, answer in [('2*(x+1)', '2*x+2'), ('4*(x+1)', '2*(2*x+2)'),
                            ('2*(x-1)*(x+1)', '2*(x^2-1)'), ('(x-1)*(x+1)', 'factor(x^2-1)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **opts), 'not_form')

    def test_each_factor_is_checked_before_numbers_are_distributed(self):
        opts = dict(vars='x', form='factored')
        for key, answer in [('2*(x+1)*(x+2)', '(x+2)*2*(x+1)'),
                            ('(x+1)/(-2)', '-(x+1)/2'),
                            ('2*(x+1)*x', 'x*2*(x+1)'),
                            ('2*(x+1)^2', '2*(x+1)*(x+1)'),
                            ('2*(1-x)*(2-x)', '2*(x-2)*(x-1)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, key, **opts), 'correct')
                self.assertEqual(status(key, answer, **opts), 'correct')
        for key, answer in [('4*(x+1)*(x+2)', '2*(2*x+2)*(x+2)'),
                            ('4*(x+1)*(x+2)', '2*(x+1)*(2*x+4)'),
                            ('2*(x+1)*(x-2)*(x+2)', '2*(x+1)*(x^2-4)'),
                            ('2*(x+1)*(x-2)^2*(x+2)^2', '2*(x+1)*(x^2-4)^2')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **opts), 'not_form')

    def test_factors_can_have_a_different_choice_of_sign(self):
        opts = dict(vars='x y', form='factored')
        for key, answer in [('(x-1)^2', '(1-x)^2'), ('-(x-1)^3', '(1-x)^3'),
                            ('-(x-1)*(x+1)', '(1-x)*(1+x)'), ('(x-1)*(x+1)', '(-x-1)*(1-x)'),
                            ('-(x-y)^2', '(x-y)*(y-x)'), ('(x+1)*(x+2)', '(-x-1)*(-x-2)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **opts), 'correct')
        self.assertEqual(status('(x-1)^3', '(1-x)^3', **opts), 'wrong')
        self.assertEqual(status('(x-1)^2', 'x^2-2*x+1', **opts), 'not_form')

    def test_polynomial_form_leaves_function_arguments_alone(self):
        for form in ('factored', 'expanded'):
            for answer in ('sin((x+1)^2)', 'cos(x*(x+1))', 'sin(2*(x+1))'):
                with self.subTest(form=form, answer=answer):
                    self.assertEqual(status(answer, answer, vars='x', form=form), 'correct')
        expanded = 'sin((x+1)^2)^2+sin((x+1)^2)'
        factored = 'sin((x+1)^2)*(1+sin((x+1)^2))'
        for form, right, wrong in [('expanded', expanded, factored), ('factored', factored, expanded)]:
            self.assertEqual(status(right, right, vars='x', form=form), 'correct')
            self.assertEqual(status(right, wrong, vars='x', form=form), 'not_form')


class LowestTermsTests(unittest.TestCase):
    def test_zero_is_reduced_only_over_a_unit(self):
        opts = dict(vars='x', form='lowest_terms')
        for answer in ('0', '0/1', '0/(-1)', '0.0'):
            with self.subTest(answer=answer):
                self.assertEqual(status('0', answer, **opts), 'correct')
        for answer in ('0/5', '-0/2', '(0)/(7)', '0/(x+1)', '0/(2*x)'):
            with self.subTest(answer=answer):
                self.assertEqual(status('0', answer, **opts), 'not_form')
                self.assertEqual(status(answer, answer, vars='x', mode='exact'), 'not_exact')

    def test_numeric_fractions(self):
        for answer in ('1/4', '0.25', '(1)/(4)', '.25'):
            with self.subTest(answer=answer):
                self.assertEqual(status('1/4', answer, form='lowest_terms'), 'correct')
        for answer in ('3/12', '(3)/(12)', '( 3 )/( 12 )', '2/8', '3/(12)', '(3)/12', '2.5/10', '0.5/2', '1/4*2/2'):
            with self.subTest(answer=answer):
                self.assertEqual(status('1/4', answer, form='lowest_terms'), 'not_form')

    def test_a_wrong_value_is_wrong_before_its_form_is_read(self):
        self.assertEqual(status('1/4', '(3)/(13)', form='lowest_terms'), 'wrong')

    def test_negative_fractions(self):
        self.assertEqual(status('-1/4', '-1/4', form='lowest_terms'), 'correct')
        self.assertEqual(status('-1/4', '-(1/4)', form='lowest_terms'), 'correct')
        self.assertEqual(status('-1/4', '-3/12', form='lowest_terms'), 'not_form')
        self.assertEqual(status('-1/4', '3/(-12)', form='lowest_terms'), 'not_form')

    def test_symbolic_fractions(self):
        v = dict(vars='x y', form='lowest_terms')
        self.assertEqual(status('x/(2*y)', 'x/(2*y)', **v), 'correct')
        self.assertEqual(status('x/(2*y)', 'x/y/2', **v), 'not_form')
        self.assertEqual(status('x/(2*y)', '2*x/(4*y)', **v), 'not_form')
        self.assertEqual(status('x/(2*y)', '(2*x)/(4*y)', **v), 'not_form')
        self.assertEqual(status('x/(2*y)', '3*x/(6*y)', **v), 'not_form')
        self.assertEqual(status('x/(2*y)', 'x*y/(2*y*y)', **v), 'not_form')
        self.assertEqual(status('x/2', '6*x/12', **v), 'not_form')
        self.assertEqual(status('1/(x+1)', '2/(2*x+2)', **v), 'not_form')
        self.assertEqual(status('(x+1)/(x+2)', '(x+1)*(x+3)/((x+2)*(x+3))', **v), 'not_form')
        self.assertEqual(status('(x+1)/(x+2)', '(x+1)/(x+2)', **v), 'correct')
        self.assertEqual(status('x/(2*y)', 'x/(2*x)', **v), 'wrong')

    def test_other_forms_and_modes_are_unchanged(self):
        self.assertEqual(status('1/4', '3/12'), 'correct')
        self.assertEqual(status('x/(2*y)', '2*x/(4*y)', vars='x y'), 'correct')

    def test_partial_credit(self):
        got = verdict('1/4', '(3)/(12)', form='lowest_terms', partial_credit=True, form_credit=0.25)
        self.assertEqual((got['status'], got['score']), ('not_form', 0.25))


class SingleFractionTests(unittest.TestCase):
    def test_a_sum_of_fractions_is_refused(self):
        v = dict(vars='x', form='single_fraction')
        self.assertEqual(status('2/x', '2/x', **v), 'correct')
        self.assertEqual(status('2/x', '1/x+1/x', **v), 'not_form')
        self.assertEqual(status('(x+1)/x', '1+1/x', **v), 'not_form')
        self.assertEqual(status('(x+1)/x', '(x+1)/x', **v), 'correct')
        self.assertEqual(status('(3*x+1)/(x*(x+1))', '1/x+2/(x+1)', **v), 'not_form')
        self.assertEqual(status('(3*x+1)/(x*(x+1))', '(3*x+1)/(x*(x+1))', **v), 'correct')
        self.assertEqual(status('x', '1/(1/x)', **v), 'not_form')
        self.assertEqual(status('2/x', 'x/2', **v), 'wrong')

    def test_numbers(self):
        self.assertEqual(status('5/6', '1/2+1/3', form='single_fraction'), 'not_form')
        self.assertEqual(status('5/6', '5/6', form='single_fraction'), 'correct')
        self.assertEqual(status('5/6', '10/12', form='single_fraction'), 'correct')

    def test_an_answer_with_no_fraction_in_it_is_one_expression(self):
        self.assertEqual(status('x+1', 'x+1', form='single_fraction', vars='x'), 'correct')
        self.assertEqual(status('x+1', '1+x', form='single_fraction', vars='x'), 'correct')

    def test_without_the_form_a_sum_of_fractions_is_correct(self):
        self.assertEqual(status('2/x', '1/x+1/x', vars='x'), 'correct')


class RejectTests(unittest.TestCase):
    def test_the_key_is_not_refused_for_its_value(self):
        self.assertEqual(status('4*x', '4*x', vars='x', reject='2*x+2*x'), 'correct')
        self.assertEqual(status('4*x', '2*x+2*x', vars='x', reject='2*x+2*x'), 'rejected')
        self.assertEqual(status('4*x', 'x*2+2*x', vars='x', reject='2*x+2*x'), 'rejected')
        self.assertEqual(status('4*x', '2 * x + 2 * x', vars='x', reject='2*x+2*x'), 'rejected')
        self.assertEqual(status('4*x', '2*x+x*2', vars='x', reject='2*x+2*x'), 'rejected')
        self.assertEqual(status('4*x', '4x', vars='x', reject='2*x+2*x'), 'correct')
        self.assertEqual(status('4*x', 'x+3*x', vars='x', reject='2*x+2*x'), 'correct')
        self.assertEqual(status('4*x', '5*x', vars='x', reject='2*x+2*x'), 'wrong')

    def test_the_documented_example(self):
        r = dict(vars='x', reject='(x^2-1)/(x-1)')
        self.assertEqual(status('x+1', 'x+1', **r), 'correct')
        self.assertEqual(status('x+1', '1+x', **r), 'correct')
        self.assertEqual(status('x+1', '(x^2-1)/(x-1)', **r), 'rejected')
        self.assertEqual(status('x+1', '(x^2 - 1) / (x - 1)', **r), 'rejected')
        self.assertEqual(status('x+1', '(x**2-1)/(x-1)', **r), 'rejected')
        self.assertEqual(status('x+1', '(-1+x^2)/(x-1)', **r), 'rejected')
        self.assertEqual(status('x+1', '(x-1)*(x+1)/(x-1)', **r), 'correct')

    def test_a_reject_that_has_the_key_value_but_another_form(self):
        self.assertEqual(status('x+1', '1+x', vars='x', reject='x+1'), 'rejected')
        self.assertEqual(status('x+1', 'x+1', vars='x', reject='(x+1)*1'), 'correct')

    def test_rejected_copy_earns_no_form_credit(self):
        key = '(x-3)*(x+3)'
        for rule in (dict(form='factored'), dict(mode='exact')):
            opts = dict(rule, vars='x', reject='x^2-9', partial_credit=True, form_credit=0.4)
            for copy in ('x^2-9', '-9+x^2'):
                self.assertEqual(verdict(key, copy, **opts), {'status': 'rejected', 'score': 0.0})
            self.assertEqual(verdict(key, key, **opts)['score'], 1)
            self.assertEqual(verdict(key, '(x-3)^2+6*(x-3)', **opts)['score'], 0.4)

    def test_reject_in_exact_mode(self):
        self.assertEqual(status('4*x', '4*x', mode='exact', vars='x', reject='2*x+2*x'), 'correct')
        self.assertEqual(status('2*x+2*x', '2*x+2*x', mode='exact', vars='x', reject='2*x+2*x'), 'rejected')


class WrittenReadingTests(unittest.TestCase):
    def test_same_written(self):
        self.assertTrue(same_written('3.14', ' 3.14 ', {}))
        self.assertFalse(same_written('3.14', '3.140', {}))
        self.assertTrue(same_written('1e3', '1E+3', {}))
        self.assertFalse(same_written('2', '2.0', {}))
        self.assertIsNone(same_written('3 +', '3', {}))


class NotationTests(unittest.TestCase):
    """Spellings that are the same notation in exact mode, and the ones that are not."""

    def same(self, key, answer, **options):
        return status(key, answer, mode='exact', vars=options.pop('vars', 'x'), **options)

    def test_e_to_a_and_exp(self):
        for key, answer in [('exp(x)', 'E^x'), ('E^x', 'exp(x)'), ('exp(2)', 'E^2'), ('E', 'exp(1)'), ('exp(1)', 'E'), ('exp(-x)', 'E**(-x)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(self.same(key, answer), 'correct')
        self.assertEqual(self.same('exp(x)', 'E^(2*x)'), 'wrong')
        self.assertEqual(self.same('exp(2)', 'E^3'), 'wrong')

    def test_a_typed_one_in_a_quotient_or_sign(self):
        for key, answer in [('x/2', '1/2*x'), ('x/2', '(1/2)x'), ('x/2', 'x*1/2'), ('x/2', '(1/2)(x)'), ('pi/4', '1/4*pi'),
                            ('pi/4', '(1/4)pi'), ('x^3/3', '1/3*x^3'), ('sqrt(2)/2', 'sqrt(2)*1/2'), ('-x', '-1*x'), ('-x', '(-1)x'),
                            ('-x', '-x'), ('1/2', '1/2'), ('1/x', '1/x')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(self.same(key, answer), 'correct')

    def test_a_typed_one_elsewhere_is_still_another_form(self):
        for key, answer in [('3.14', '1*3.14'), ('x', '1*x'), ('2*x', 'x+x'), ('x^2', 'x*x'), ('0.5', '0.50'), ('2*x', 'x2'), ('1/x^2', 'x^(-3)'), ('x/2', 'x*2/4'), ('x/2', '2/x')]:
            with self.subTest(key=key, answer=answer):
                self.assertNotEqual(self.same(key, answer), 'correct')

    def test_calls_are_read_and_not_computed(self):
        # none of these may run (integrate, diff, gcd), and none may stand for a number (Integer(0), Rational(0, 1), Float(...))
        for answer in ('3.1+0.04+Integer(0)', '3.1+0.04+Rational(0,1)', '3.1400*Integer(1)', 'Float(3.1400)', 'Float(3.14)', 'N(3.14)'):
            with self.subTest(answer=answer):
                self.assertEqual(status('3.14', answer, mode='exact'), 'not_exact')
        self.assertEqual(self.same('2*x', 'x+x+Integer(0)'), 'not_exact')
        self.assertEqual(self.same('2*x', 'diff(x^2, x)'), 'not_exact')
        self.assertEqual(self.same('6', 'gcd(12, 18)'), 'not_exact')
        self.assertEqual(self.same('sin(x)', 'sin(x)'), 'correct')
        self.assertEqual(self.same('ln(x)', 'log(x)'), 'correct')
        self.assertEqual(self.same('abs(x)', 'Abs(x)'), 'correct')
        self.assertEqual(self.same('integrate(x, x)', 'integrate(x, x)'), 'correct')
        self.assertEqual(self.same('x^2/2', 'integrate(x, x)'), 'not_exact')

    def test_an_unreadable_answer_is_not_the_form_when_the_key_is_readable(self):
        self.assertEqual(status('3.14', '3.14+0j', mode='exact'), 'not_exact')


class SizeTests(unittest.TestCase):
    """A short answer with a large power must not make the form check slow, and must still be graded."""

    def timed(self, key, answer, limit=2.0, **options):
        import time
        start = time.time()
        got = status(key, answer, **options)
        self.assertLess(time.time() - start, limit, (key, answer, options))
        return got

    def test_the_same_base_above_and_below(self):
        v = dict(vars='x', form='lowest_terms')
        self.assertEqual(self.timed('x+1', '(x+1)^3000/(x+1)^2999', **v), 'not_form')
        self.assertEqual(self.timed('x+1', '(x+1)^1000/(x+1)^999', **v), 'not_form')
        self.assertEqual(self.timed('x+1', '(x+1)^200/(x+1)^199', **v), 'not_form')
        self.assertEqual(self.timed('x+1', '(x+1)^3000/(x+1)^2999', mode='exact', vars='x'), 'not_exact')

    def test_several_variables(self):
        v = dict(vars='x y z w')
        self.assertEqual(self.timed('x+y+z+1', '(x+y+z+1)^60/(x+y+z+1)^59', form='lowest_terms', **v), 'not_form')
        self.assertEqual(self.timed('x+y+z+w+1', '(x+y+z+w+1)^30/(x+y+z+w+1)^29', mode='exact', **v), 'not_exact')
        self.assertEqual(self.timed('x+y+z+w+1', '(x+y+z+w+1)^30/(x+y+z+w+1)^29', form='lowest_terms', **v), 'not_form')

    def test_many_variables(self):
        names = ' '.join('x%d' % n for n in range(200))
        total = '+'.join('x%d' % n for n in range(200))
        self.assertEqual(self.timed('1', '(%s)/(%s)' % (total, total), form='lowest_terms', vars=names, limit=5.0), 'not_form')

    def test_a_large_power_in_a_reduced_fraction_is_correct_in_exact_mode(self):
        self.assertEqual(self.timed('(x+1)^20/(x+2)^20', '(x+1)^20/(x+2)^20', mode='exact', vars='x'), 'correct')

    def test_a_large_factor_does_not_require_expanding_the_fraction(self):
        for power in (7, 5000):
            reduced = f'((x+1)^{power}+1)/(x+3)'
            reducible = f'((x+1)^{power}+x+1)/(x+1)'
            for opts, lost in [(dict(form='lowest_terms'), 'not_form'), (dict(mode='exact'), 'not_exact')]:
                with self.subTest(power=power, opts=opts):
                    self.assertEqual(self.timed(reduced, reduced, vars='x', **opts), 'correct')
                    self.assertEqual(self.timed(reducible, reducible, vars='x', **opts), lost)

    def test_large_sparse_polynomials_and_integer_factors(self):
        for opts, lost in [(dict(form='lowest_terms'), 'not_form'), (dict(mode='exact'), 'not_exact')]:
            for key in ('(x^257+1)/2', '2/(x^257+1)', '(x^257+x)/2', '(3*x^257+2*x)/6', '(x^50000*y+7*y^257)/3'):
                with self.subTest(key=key, opts=opts):
                    self.assertEqual(self.timed(key, key, vars='x y', **opts), 'correct')
            for key in ('(2*x^257+2)/2', '(x^257+x*x^256)/2', '(-x^257+x*x^256+2)/4',
                        '(x^257*y+7*y*x^257)/4', '6/(4*x^257+2)'):
                with self.subTest(key=key, opts=opts):
                    self.assertEqual(self.timed(key, key, vars='x y', **opts), lost)
        self.assertEqual(self.timed('x^257+1', '(2*x^257+2)/2', vars='x', form='lowest_terms'), 'not_form')

    def test_an_unresolved_fraction_is_reported_without_expanding_it(self):
        key = '((x+1)^5000+1)/(x^2+3)'
        for opts in (dict(form='lowest_terms'), dict(mode='exact')):
            for answer in (key, '', '3', '('):
                result = verdict(key, answer, vars='x', **opts)
                self.assertEqual(result['status'], 'error')
                self.assertIn('This answer cannot be checked: the fraction', result['message'])

    def test_long_exact_keys_keep_the_written_structure(self):
        for operation, shortened in [('+', '500*x'), ('*', 'x^500')]:
            key = operation.join(['x'] * 500)
            self.assertEqual(self.timed(key, key, mode='exact', vars='x'), 'correct')
            self.assertEqual(self.timed(key, shortened, mode='exact', vars='x'), 'not_exact')
        key = '+'.join(['x'] * 499 + ['1e+20'])
        self.assertEqual(self.timed(key, '1e+20+' + '+'.join(['x'] * 499), mode='exact', vars='x'), 'correct')

    def test_exact_keys_beyond_learner_limits_are_reported_before_parsing(self):
        for count in (1100, 50000):
            key = '+'.join(['x'] * count)
            for answer in (key, '', '1'):
                result = verdict(key, answer, mode='exact', vars='x')
                self.assertEqual(result['status'], 'error')
                self.assertIn('This answer cannot be checked: the exact key', result['message'])


class SumFactorTests(unittest.TestCase):
    def test_a_whole_number_or_factor_shared_with_a_sum(self):
        v = dict(vars='x', form='lowest_terms')
        for answer in ('(2*x+2)/4', '(2x+2)/4', '(x+x)/4'):
            with self.subTest(answer=answer):
                self.assertEqual(status('(x+1)/2' if answer != '(x+x)/4' else 'x/2', answer, **v), 'not_form')
        self.assertEqual(status('(x+1)/3', '(2x+2)/6', **v), 'not_form')
        self.assertEqual(status('(x+1)/2', '(x+1)/2', **v), 'correct')
        self.assertEqual(status('(2*x+3)/4', '(2*x+3)/4', **v), 'correct')
        self.assertEqual(status('(3*x+1)/(x^2+x)', '(3*x+1)/(x^2+x)', **v), 'correct')
        self.assertEqual(status('1/(x+1)', '2/(2*x+2)', **v), 'not_form')


class MoreSingleFractionTests(unittest.TestCase):
    def test_reciprocal_roots_count_as_division_in_both_spellings(self):
        for form in ('single_fraction', 'lowest_terms'):
            opts = dict(form=form, vars='x')
            for key, root, reciprocal in [
                ('(sqrt(x)+1)/sqrt(x)', 'sqrt(x)', 'x^(-1/2)'),
                ('(root(x,3)+1)/root(x,3)', 'root(x,3)', 'x^(-1/3)'),
                ('(x^(3/2)+1)/x^(3/2)', 'x^(3/2)', 'x^(-3/2)'),
            ]:
                with self.subTest(form=form, reciprocal=reciprocal):
                    self.assertEqual(status(key, key, **opts), 'correct')
                    self.assertEqual(status(key, '1+1/' + root, **opts), 'not_form')
                    self.assertEqual(status(key, '1+' + reciprocal, **opts), 'not_form')
                    self.assertEqual(status('1/' + root, reciprocal, **opts), 'correct')
            self.assertEqual(status('sqrt(x)', '1/(x^(-1/2))', **opts), 'not_form')
            self.assertEqual(status('1/sqrt(x)+1', '1+x^(-0.5)', **opts), 'not_form')
            self.assertEqual(status('exp(-1/2)+1', 'E^(-1/2)+1', **opts), 'correct')
            self.assertEqual(status('exp(-2)+1', 'E^(-2)+1', **opts), 'correct')
            self.assertEqual(status('(E+1)/E', '1+1/E', **opts), 'not_form')

    def test_common_reciprocal_root_factors_and_chained_divisions_are_not_reduced(self):
        opts = dict(form='lowest_terms', vars='x y')
        self.assertEqual(status('1', 'sqrt(x)*x^(-1/2)', **opts), 'not_form')
        self.assertEqual(status('1/(y*sqrt(x))', 'x^(-1/2)/y', **opts), 'not_form')
        self.assertEqual(status('1/(y*sqrt(x))', '1/(y*sqrt(x))', **opts), 'correct')

    def test_correct_single_fractions_are_accepted(self):
        v = dict(vars='x', form='single_fraction')
        for fraction in ('(x+1)/2', '(x+2)/2', '(5*x+3)/6', '-(x+1)/2', '(1-x)/2', '(3*x+1)/(x^2+x)', '(x-1)/(3*x+6)'):
            with self.subTest(fraction=fraction):
                self.assertEqual(status(fraction, fraction, **v), 'correct')

    def test_a_division_in_a_function_or_an_exponent_is_not_a_sum_of_fractions(self):
        v = dict(vars='x', form='single_fraction')
        for fraction in ('(sin(x/2)+1)/x', '(exp(1/x)+1)/x', '(x^(1/2)+1)/x'):
            with self.subTest(fraction=fraction):
                self.assertEqual(status(fraction, fraction, **v), 'correct')

    def test_sums_of_fractions_are_still_refused(self):
        v = dict(vars='x', form='single_fraction')
        self.assertEqual(status('(5*x+3)/6', 'x/2+x/3+1/2', **v), 'not_form')
        self.assertEqual(status('(x+1)/x', '1+1/x', **v), 'not_form')
        self.assertEqual(status('(x+1)/x', '(1+1/x)', **v), 'not_form')


class RejectTrivialRewriteTests(unittest.TestCase):
    def test_rewrites_of_the_rejected_expression_are_still_refused(self):
        r = dict(vars='x', reject='(x+1)^2')
        for answer in ('(x+1)^2', '(1+x)*(1+x)', '(x+1)(x+1)', '(x+1)^2+0', '1*(x+1)^2', '(x+1)^2*1', '(x+1)*(x+1)'):
            with self.subTest(answer=answer):
                self.assertEqual(status('x^2+2*x+1', answer, **r), 'rejected')
        self.assertEqual(status('x^2+2*x+1', 'x^2+2*x+1', **r), 'correct')
        self.assertEqual(status('x^2+2*x+1', 'x^2+2x+1', **r), 'correct')

    def test_the_documented_example_with_rewrites(self):
        r = dict(vars='x', reject='(x^2-1)/(x-1)')
        for answer in ('(x^2-1)/(x-1)+0', '1*(x^2-1)/(x-1)', '(x^2-1)/(x-1)*1', '(x^2-1)*(x-1)^(-1)', '(x*x-1)/(x-1)'):
            with self.subTest(answer=answer):
                self.assertEqual(status('x+1', answer, **r), 'rejected')
        self.assertEqual(status('x+1', 'x+1', **r), 'correct')

    def test_the_key_is_never_refused_by_the_value_rule(self):
        r = dict(vars='x', reject='2*x+2*x')
        for answer in ('4*x', '4x', 'x*4'):
            self.assertEqual(status('4*x', answer, **r), 'correct')
        for answer in ('2*x+2*x', 'x*2+2*x'):
            self.assertEqual(status('4*x', answer, **r), 'rejected')


class DecisionTests(unittest.TestCase):
    """The teachers' decisions on exact notation, lowest terms, single fractions and reject."""

    def exact(self, key, answer):
        return status(key, answer, mode='exact', vars='x y')

    def test_these_pairs_are_the_same_notation_in_exact_mode(self):
        pairs = [('sqrt(x)', 'x^(1/2)'), ('x^(1/2)', 'sqrt(x)'), ('sqrt(x)', 'x**(1/2)'), ('1/x', 'x^(-1)'), ('x^(-1)', '1/x'),
                 ('1/2', '2^(-1)'), ('2/x', '2*x^(-1)'), ('1/x^2', 'x^(-2)'), ('x/2', '1/2*x'), ('-3/4', '3/(-4)'), ('3/(-4)', '-3/4'),
                 ('-3/4', '(-3)/4'), ('-3/4', '-(3/4)'), ('-x/2', 'x/(-2)'), ('-x/y', 'x/(-y)'), ('sqrt(x)/2', 'x^(1/2)/2')]
        for key, answer in pairs:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(self.exact(key, answer), 'correct')

    def test_these_stay_other_forms_in_exact_mode(self):
        pairs = [('sqrt(x)', 'x^0.5'), ('sqrt(x)', 'x^(2/4)'), ('2*x', 'x+x'), ('x^2', 'x*x'), ('0.5', '0.50'), ('2*x', 'x2'), ('1/x', 'x^(-2)'),
                 ('-3/4', '-6/8'), ('-3/4', '3/4'), ('5*x', '2*x+3*x'), ('sqrt(x)', 'sqrt(x)+0')]
        for key, answer in pairs:
            with self.subTest(key=key, answer=answer):
                self.assertNotEqual(self.exact(key, answer), 'correct')
        self.assertEqual(self.exact('sqrt(x)', 'x^(3/2)'), 'wrong')

    def test_lowest_terms_refuses_what_is_not_one_fraction(self):
        v = dict(vars='x y', form='lowest_terms')
        for key, answer in [('3/4', '(3/5)/(4/5)'), ('x/(2*y)', 'x/2/y'), ('x/(2*y)', '(x/2)/y'), ('5/4', '1+1/4'), ('5/4', '1/4+1'),
                            ('x/(2*y)', '1/2*x/y'), ('3/4', '3/(4/1)'), ('3/4', '1/(4/3)'), ('1/(1+1/x)', '1/(1+1/x)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **v), 'not_form')

    def test_lowest_terms_accepts_a_reduced_fraction_of_any_size_of_power(self):
        v = dict(vars='x y', form='lowest_terms')
        for fraction in ('(x+1)^2/(x+2)', '(x+1)^20/(x+2)', 'x/(x+2)^20', '(x^2+1)/(x+1)', '1/2*x', 'x/2', '(1/2)(x+1)', '5/4', '0.25',
                         '(x+1)^3/(y+2)^2', '-x/2', 'x/(-2)', '-(x+1)/2', 'sqrt(2)/2', '1/sqrt(2)'):
            with self.subTest(fraction=fraction):
                self.assertEqual(status(fraction, fraction, **v), 'correct')

    def test_lowest_terms_still_refuses_a_common_factor(self):
        v = dict(vars='x y', form='lowest_terms')
        for key, answer in [('(x+1)^2/(x+2)', '(x+1)^2*(x+3)/((x+2)*(x+3))'), ('x+1', '(x^2-1)/(x-1)'), ('(x+1)/(x+2)', '(x+1)^2/((x+1)*(x+2))'),
                            ('1/4', '2/8'), ('x/2', '2*x/4')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(status(key, answer, **v), 'not_form')

    def test_a_division_in_a_function_is_not_a_written_division(self):
        v = dict(vars='x', form='single_fraction')
        for fraction in ('(exp(-x)+1)/x', '(E^(-x)+1)/x', 'exp(-x)/x', '(exp(-x)+exp(-2*x))/(1+x)'):
            with self.subTest(fraction=fraction):
                self.assertEqual(status(fraction, fraction, **v), 'correct')
        self.assertEqual(status('(exp(-x)+1)/x', 'exp(-x)/x+1/x', **v), 'not_form')
        self.assertEqual(status('(exp(-x)+1)/x', '(exp(-x)+1)/x', form='single_fraction', vars='x'), 'correct')

    def test_reject_refuses_trivial_rewrites_but_never_the_key(self):
        r = dict(vars='x', reject='2*x+2*x')
        for answer in ('2*x+2*x+0', '0+2*x+2*x', '1*(2*x+2*x)', '(2*x+2*x)*1', '2*x+2*x'):
            with self.subTest(answer=answer):
                self.assertEqual(status('4*x', answer, **r), 'rejected')
        for answer in ('4*x', '4x', 'x*4', 'x+3*x', '4*x+0', '1*4*x', '5*x-x'):
            with self.subTest(answer=answer):
                self.assertEqual(status('4*x', answer, **r), 'correct' if answer != '5*x-x' else 'correct')
        self.assertEqual(status('4*x', '3*x', **r), 'wrong')


class LastDecisionTests(unittest.TestCase):
    def exact(self, key, answer):
        return status(key, answer, mode='exact', vars='x y')

    def test_root_and_combined_pairs_are_the_same_notation(self):
        for key, answer in [('root(x,3)', 'x^(1/3)'), ('x^(1/3)', 'root(x,3)'), ('root(x,2)', 'sqrt(x)'), ('sqrt(x)', 'root(x,2)'),
                            ('root(x,2)', 'x^(1/2)'), ('1/sqrt(x)', 'x^(-1/2)'), ('x^(-1/2)', '1/sqrt(x)'), ('1/exp(x)', 'exp(-x)'),
                            ('exp(-x)', 'E^(-x)'), ('1/exp(x)', 'E^(-x)'), ('1/E^x', 'exp(-x)'), ('1/E', 'exp(-1)'), ('x^(-2)', '1/x^2'),
                            ('1/root(x,3)', 'x^(-1/3)')]:
            with self.subTest(key=key, answer=answer):
                self.assertEqual(self.exact(key, answer), 'correct')

    def test_other_roots_and_double_minus_stay_other_forms(self):
        for key, answer in [('root(x,3)', 'x^(1/2)'), ('root(x,3)', 'sqrt(x)'), ('3/4', '(-3)/(-4)'), ('3/4', '-3/-4'),
                            ('1/sqrt(x)', 'x^(1/2)'), ('exp(x)', 'exp(-x)'), ('1/sqrt(x)', 'x^(-1)')]:
            with self.subTest(key=key, answer=answer):
                self.assertNotEqual(self.exact(key, answer), 'correct')
        self.assertEqual(self.exact('root(x,3)', 'x^(1/2)'), 'wrong')

    def test_a_decimal_inside_a_sum_in_a_fraction_is_refused_in_lowest_terms(self):
        v = dict(vars='x', form='lowest_terms')
        self.assertEqual(status('(x+1)/(x+2)', '(x+1.0)/(x+2)', **v), 'not_form')
        self.assertEqual(status('(2*x+1)/4', '(x+0.5)/2', **v), 'not_form')
        self.assertEqual(status('(x+1)/(x+2)', '(x+1)/(x+2.0)', **v), 'not_form')
        self.assertEqual(status('(x+1)/(x+2)', '(x+1)/(x+2)', **v), 'correct')
        self.assertEqual(status('x+0.5', 'x+0.5', **v), 'correct')
        self.assertEqual(status('(x+0.5)/2', '(x+0.5)/2', mode='exact', vars='x'), 'correct')

    def test_a_text_too_long_to_read_falls_back_to_the_value_rule_for_reject(self):
        n = 1000
        long = '+'.join(['x'] * n)
        r = dict(vars='x', reject=long)
        self.assertEqual(status(str(n) + '*x', long, **r), 'rejected')
        self.assertEqual(status(str(n) + '*x', str(n) + '*x', **r), 'correct')
        self.assertEqual(status(str(n) + '*x', long + '+0', **r), 'rejected')

    def test_the_author_check_reads_form_too(self):
        page = """```{.math-exercise}
#| label: sum
#| form: lowest_terms
Write one fraction: _[%s]
```
"""
        run = AuthorCheckTests.run_page
        code, errors, _ = run(self, page % 'x+1/2')
        self.assertEqual(code, 1)
        self.assertIn('form: lowest_terms does not accept the answer you gave (x+1/2)', errors)
        code, errors, _ = run(self, page % '(2*x+1)/2')
        self.assertEqual((code, errors), (0, ''))


class DecimalKeyTests(unittest.TestCase):
    def test_lowest_terms_reads_decimals_only_in_sums_products_and_bases(self):
        v = dict(vars='x', form='lowest_terms')
        for key in ('exp(0.1*x)/2', 'x^0.5/2', 'sin(0.5*x)/x', 'x/2^0.5'):
            with self.subTest(key=key):
                self.assertEqual(status(key, key, **v), 'correct')
        for key, answer in [('(x+1)/(x+2)', '(x+1.0)/(x+2)'), ('(2*x+1)/4', '(x+0.5)/2'), ('x/2', '0.5*x/1'), ('1/4', '2.5/10')]:
            with self.subTest(answer=answer):
                self.assertEqual(status(key, answer, **v), 'not_form')
        self.assertEqual(status('exp(0.1*x)/2', 'exp(0.2*x)/2', **v), 'wrong')

    def test_exact_mode_counts_only_whole_number_fractions_as_unreduced(self):
        self.assertEqual(status('2/4', '2/4', mode='exact'), 'not_exact')
        for key in ('1.5/x', 'x/2.5', '0.5*x/2', '2.5/10', '(x+0.5)/2'):
            with self.subTest(key=key):
                self.assertEqual(status(key, key, mode='exact', vars='x'), 'correct')
        for key, answer in [('1.5/x', '3.0/(2*x)'), ('x/2.5', 'x/2.50'), ('0.5*x/2', 'x/4')]:
            with self.subTest(answer=answer):
                self.assertEqual(status(key, answer, mode='exact', vars='x'), 'not_exact')
        self.assertEqual(status('x/2', '2*x/4', mode='exact', vars='x'), 'not_exact')
        self.assertEqual(status('1/4', '2/8', mode='exact'), 'not_exact')


class AuthorCheckTests(unittest.TestCase):
    """A reject that matches the author's own answer is reported when the questions are tested."""

    def run_page(self, body):
        import contextlib
        import io
        import tempfile
        from ctm_checkers.math_exercise.authored import main
        with tempfile.TemporaryDirectory() as folder:
            page = pathlib.Path(folder) / 'page.qmd'
            page.write_text(body)
            errors, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(out):
                code = main([str(page)])
            return code, errors.getvalue(), out.getvalue()

    EXERCISE = """```{.math-exercise}
#| label: simplify
#| vars: x
#| reject: %s
#| tests: |
#|   - name: the key
#|     answers: ["%s"]
#|     expect: correct
Simplify $2x+2x$: _[%s]
```
"""

    def test_a_reject_that_is_also_the_key_is_reported(self):
        code, errors, _ = self.run_page(self.EXERCISE % ('2*x+2*x', '2*x+2*x', '2*x+2*x'))
        self.assertEqual(code, 1)
        self.assertIn('would refuse your own answer', errors)
        self.assertIn('simplify', errors)

    def test_the_same_expression_in_other_spacing_and_order_is_reported(self):
        code, errors, _ = self.run_page(self.EXERCISE % ('2*x+2*x', '2 * x + 2 * x', '2*x + x*2'))
        self.assertEqual(code, 1)
        self.assertIn('would refuse your own answer', errors)

    def test_a_reject_that_only_has_the_value_of_the_key_is_fine(self):
        code, errors, out = self.run_page(self.EXERCISE % ('2*x+2*x', '4*x', '4*x'))
        self.assertEqual((code, errors), (0, ''))
        self.assertIn('1 authored question tests passed', out)

    def test_a_question_without_tests_is_checked_too(self):
        body = self.EXERCISE.replace('#| tests: |\n#|   - name: the key\n#|     answers: ["%s"]\n#|     expect: correct\n', '')
        code, errors, _ = self.run_page(body % ('2*x+2*x', '2*x+2*x'))
        self.assertEqual(code, 1)
        self.assertIn('would refuse your own answer', errors)

    def test_reject_is_not_read_in_modes_that_ignore_it(self):
        body = """```{.math-exercise}
#| label: measured
#| mode: numeric
#| reject: 0.5
Enter the value: _[0.5]
```
"""
        self.assertEqual(check({**BASE, 'mode': 'numeric', 'reject': '0.5', 'correct': '0.5', 'student': '0.5'})['status'], 'correct')
        code, errors, _ = self.run_page(body)
        self.assertEqual((code, errors), (0, ''))

    def test_an_exact_key_that_exact_mode_refuses_is_reported(self):
        page = """```{.math-exercise}
#| label: fraction
#| mode: exact
Write three quarters: _[%s]
```
"""
        code, errors, _ = self.run_page(page % '6/8')
        self.assertEqual(code, 1)
        self.assertIn('mode: exact does not accept the answer you gave (6/8)', errors)
        for key in ('1/4+2/4', '2*x/4'):
            code, errors, _ = self.run_page(page % key)
            self.assertEqual(code, 1, key)
        for key in ('3/4', '0.75', '3.14', 'x/2'):
            code, errors, _ = self.run_page(page % key)
            self.assertEqual((code, errors), (0, ''), key)


if __name__ == '__main__':
    unittest.main()
