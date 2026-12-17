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
        cases = [('3/4', '0.75'), ('3/4', '6/8'), ('2*x', 'x+x'), ('x/2', '(1/2)*x'), ('1000', '1e3'), ('5*x', '2*x+3*x'),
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


class LowestTermsTests(unittest.TestCase):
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
        self.assertEqual(status('x/(2*y)', 'x/y/2', **v), 'correct')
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


if __name__ == '__main__':
    unittest.main()
