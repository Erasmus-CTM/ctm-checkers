"""The three options for exercises where ordinary equivalence is not what the task asks:

* `assume` says what is known about the variables (real, positive, nonnegative, integer), for the key and the answer alike;
* `same_domain` also asks that the answer is defined at the same real points as the key;
* `exact_value` takes no decimal allowance (0.33333333333 is not 1/3).

Without them the grading is as before: the first tests of each group show that. AGPL-3.0-or-later.
"""
import pytest

from ctm_checkers.math_exercise.checks import check
from ctm_checkers.math_exercise.parsing import build_locals, parse_assume

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='', partial_credit=False, form_credit=0.5, vars='x', mode='equivalent')


def grade(key, answer, **extra):
    result = check({**BASE, **extra, 'student': answer, 'correct': key})
    return result['status']


# ---- assume -------------------------------------------------------------------------------------------------------------------------

def test_without_assume_a_variable_may_be_any_complex_number():
    assert grade('sqrt(x^2)', 'Abs(x)') == 'wrong'
    assert build_locals('x')['x'].is_real is None


@pytest.mark.parametrize('key,answer,assume,expected', [
    ('sqrt(x^2)', 'Abs(x)', 'real', 'correct'),
    ('sqrt(x^2)', 'Abs(x)', 'x real', 'correct'),
    ('sqrt(x^2)', 'Abs(x)', 'Real', 'correct'),
    ('sqrt(x^2)', 'x', 'positive', 'correct'),
    ('sqrt(x^2)', 'x', 'nonnegative', 'correct'),
    ('sqrt(x^2)', 'x', 'real', 'wrong'),         # for a real x, sqrt(x^2) is Abs(x), not x
    ('sqrt(x^2)', '-x', 'positive', 'wrong'),
    ('sqrt(x^2)', 'Abs(x)+1', 'real', 'wrong'),
    ('log(x^2)', '2*log(x)', 'positive', 'correct'),
    ('log(x^2)', '2*log(x)+1', 'positive', 'wrong'),
    ('log(x^2)', '2*log(x)', '', 'wrong'),
    ('sqrt(x^2)', 'Abs(x)', 'integer', 'correct'),
])
def test_assume_is_used_for_the_key_and_the_answer(key, answer, assume, expected):
    assert grade(key, answer, assume=assume) == expected


def test_assume_names_the_variables_it_applies_to():
    kw = dict(vars='x, y', assume='x positive, y real')
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+Abs(y)', **kw) == 'correct'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+y', **kw) == 'wrong'
    # a variable that is not named stays unassumed
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+Abs(y)', vars='x, y', assume='x positive') == 'wrong'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'Abs(x)+Abs(y)', vars='x, y', assume='x y real') == 'correct'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+y', vars='x y', assume='positive') == 'correct'


def test_assume_in_set_and_exact_mode():
    assert grade('sqrt(x^2), 1', '1, Abs(x)', mode='set', assume='real') == 'correct'
    assert grade('sqrt(x^2), 1', '1, Abs(x)', mode='set') == 'wrong'
    assert grade('sqrt(x^2)', 'x', mode='exact', assume='positive') == 'correct'      # for a positive x, SymPy already reads sqrt(x^2) as x
    assert grade('sqrt(x^2)', 'Abs(x)', mode='exact', assume='real') == 'correct'
    assert grade('x^2+2*x+1', '(x+1)^2', mode='exact', assume='positive') == 'not_exact'


def test_assume_does_not_change_an_answer_without_a_difference():
    for assume in ('', 'real', 'positive', 'integer'):
        assert grade('x^2+2*x+1', '(x+1)^2', assume=assume) == 'correct'
        assert grade('x^2+2*x+1', '(x+2)^2', assume=assume) == 'wrong'


@pytest.mark.parametrize('assume,message', [
    ('bogus', "unknown assumption 'bogus'"),
    ('y real', "'y' is in assume but not in vars"),
    ('x positve', "unknown assumption 'positve'"),
])
def test_a_wrong_assume_is_an_error_not_a_silent_default(assume, message):
    result = check({**BASE, 'student': 'x', 'correct': 'x', 'assume': assume})
    assert result['status'] == 'error' and message in result['message']


def test_parse_assume():
    assert parse_assume('', ['x']) == {}
    assert parse_assume('real', ['x', 'y']) == {'x': {'real': True}, 'y': {'real': True}}
    assert parse_assume('x positive, x integer', ['x']) == {'x': {'positive': True, 'integer': True}}


# ---- same_domain --------------------------------------------------------------------------------------------------------------------

def test_ordinary_equivalence_ignores_the_domain():
    assert grade('x+1', '(x^2-1)/(x-1)') == 'correct'
    assert grade('x+1', '(x-1)*(x+1)/(x-1)') == 'correct'
    assert grade('(x^2-1)/(x-1)', 'x+1') == 'correct'


@pytest.mark.parametrize('key,answer', [
    ('x+1', '(x^2-1)/(x-1)'),
    ('x+1', '(x-1)*(x+1)/(x-1)'),
    ('x+1', '(x+1)*x/x'),
    ('(x^2-1)/(x-1)', 'x+1'),                  # the other way: the key is the one with a gap
    ('1/x', '1/x + (x-1)/(x-1) - 1'),
    ('x', 'sqrt(x)^2'),
    ('1/(x-2)', '(x+2)/((x+2)*(x-2))'),
])
def test_same_domain_rejects_an_answer_with_another_domain(key, answer):
    assert grade(key, answer) == 'correct'
    assert grade(key, answer, same_domain=True) == 'wrong'


@pytest.mark.parametrize('key,answer', [
    ('x+1', 'x+1'),
    ('x+1', '1+x'),
    ('(x^2-1)/(x-1)', '(x-1)*(x+1)/(x-1)'),
    ('(x^2-1)/(x-1)', '(x+1)*(x-1)/(x-1)'),
    ('1/x', 'x/x^2'),
    ('1/(x^2-1)', '1/((x-1)*(x+1))'),
    ('1/(x^2-4)', '(x+2)/((x+2)*(x^2-4))'),         # the same two gaps
    ('tan(x)', 'sin(x)/cos(x)'),
    ('sqrt(x)', 'x^(1/2)'),
    ('log(x)', 'log(x)'),
    ('x^2', 'x*x'),
])
def test_same_domain_accepts_an_answer_with_the_same_domain(key, answer):
    assert grade(key, answer, same_domain=True) == 'correct'


def test_same_domain_still_requires_the_same_value():
    assert grade('x+1', 'x+2', same_domain=True) == 'wrong'
    assert grade('(x^2-1)/(x-1)', '(x^2-1)/(x-1)+1', same_domain=True) == 'wrong'


def test_same_domain_with_roots_and_logarithms_and_assumptions():
    assert grade('log(x^2)', '2*log(x)', same_domain=True) == 'wrong'          # the answer is not defined for negative x
    assert grade('log(x^2)', '2*log(x)', same_domain=True, assume='positive') == 'correct'
    assert grade('x', 'sqrt(x)^2', same_domain=True, assume='positive') == 'correct'
    assert grade('x', 'sqrt(x)^2', same_domain=True, assume='real') == 'wrong'
    assert grade('sqrt(x-2)', 'sqrt(x-2)', same_domain=True) == 'correct'
    assert grade('sqrt(x-2)*sqrt(x-2)', 'x-2', same_domain=True) == 'wrong'
    assert grade('1/sqrt(x)', 'sqrt(x)/x', same_domain=True) == 'correct'


def test_same_domain_with_two_variables():
    kw = dict(vars='x, y', same_domain=True)
    assert grade('x+y', '(x^2-y^2)/(x-y)', **kw) == 'wrong'
    assert grade('x+y', '(x^2-y^2)/(x-y)', vars='x, y') == 'correct'
    assert grade('1/(x-y)', '1/(x-y)', **kw) == 'correct'
    assert grade('1/(x-y)', '1/(y-x)*(-1)', **kw) == 'correct'
    assert grade('1', '(x-y)/(x-y)', **kw) == 'wrong'


def test_same_domain_in_set_mode():
    assert grade('x+1, 2', '2, (x^2-1)/(x-1)', mode='set') == 'correct'
    assert grade('x+1, 2', '2, (x^2-1)/(x-1)', mode='set', same_domain=True) == 'wrong'
    assert grade('x+1, 2', '2, x+1', mode='set', same_domain=True) == 'correct'


def test_same_domain_for_numbers_and_in_numeric_mode_changes_nothing():
    assert grade('1/2', '0.5', same_domain=True) == 'correct'
    assert grade('2', '4/2', same_domain=True) == 'correct'
    assert grade('2', '2.001', mode='numeric', tolerance='0.01', same_domain=True) == 'correct'


# ---- exact_value --------------------------------------------------------------------------------------------------------------------

def test_by_default_a_decimal_that_agrees_closely_is_accepted():
    assert grade('1/3', '0.33333333333') == 'correct'
    assert grade('sqrt(2)', '1.4142135623') == 'correct'
    assert grade('0.3*x', '0.30000000000000004*x') == 'correct'


@pytest.mark.parametrize('key,answer', [
    ('1/3', '0.33333333333'),
    ('1/3', '0.3333333333333333'),
    ('sqrt(2)', '1.4142135623'),
    ('pi', '3.14159265358979'),
    ('0.3*x', '0.30000000000000004*x'),
    ('1/7', '0.1428571429'),
    ('1', '1.0000000001'),
    ('0', '1e-12'),
])
def test_exact_value_rejects_a_decimal_that_is_not_the_value(key, answer):
    assert grade(key, answer, exact_value=True) == 'wrong'


@pytest.mark.parametrize('key,answer', [
    ('1/2', '0.5'),
    ('1/4', '0.25'),
    ('1/3', '1/3'),
    ('2/6', '1/3'),
    ('sqrt(2)', '2^(1/2)'),
    ('sqrt(8)', '2*sqrt(2)'),
    ('0.3*x', '0.3*x'),
    ('x/2', '0.5*x'),
    ('x^2+2*x+1', '(x+1)^2'),
    ('0.1+0.2', '0.3'),
    ('3', '3.0'),
    ('1/1000', '0.001'),
    ('6.022e23', '6.022*10^23'),
])
def test_exact_value_accepts_the_same_value(key, answer):
    assert grade(key, answer, exact_value=True) == 'correct'


def test_exact_value_in_set_and_exact_mode_and_with_a_form():
    assert grade('1/3, 2', '2, 0.3333333333333', mode='set') == 'correct'
    assert grade('1/3, 2', '2, 0.3333333333333', mode='set', exact_value=True) == 'wrong'
    assert grade('1/2, 2', '2, 0.5', mode='set', exact_value=True) == 'correct'
    assert grade('1/3', '0.33333333333', mode='exact', exact_value=True) == 'wrong'
    assert grade('x^2+2*x+1', '(x+1)^2', mode='exact', exact_value=True) == 'not_exact'
    assert grade('x^2-1', '(x-1)*(x+1)', form='expanded', exact_value=True) == 'not_form'


def test_exact_value_does_not_change_numeric_mode():
    assert grade('1/3', '0.3333', mode='numeric', tolerance='0.001', exact_value=True) == 'correct'


# ---- the options together, and the other writing of a square root ------------------------------------------------------------------

def test_the_options_work_together():
    kw = dict(assume='positive', same_domain=True, exact_value=True)
    assert grade('sqrt(x^2)/2', 'x/2', **kw) == 'correct'
    assert grade('sqrt(x^2)/2', 'x*0.5', **kw) == 'correct'
    assert grade('sqrt(x^2)/3', 'x*0.3333333', **kw) == 'wrong'


def test_a_decimal_power_and_the_square_root():
    # Equivalent mode: x^0.5 is the same function as sqrt(x). Exact mode is a form check: the text must come out as written by SymPy.
    assert grade('sqrt(x)', 'x^0.5') == 'correct'
    assert grade('sqrt(x)', 'x^0.5', exact_value=True) == 'correct'      # 0.5 is exactly 1/2
    assert grade('sqrt(x)', 'x^0.5', same_domain=True) == 'correct'
    assert grade('sqrt(x)', 'x^0.5', mode='exact') == 'not_exact'
    assert grade('sqrt(x)', 'x^(1/2)', mode='exact') == 'correct'
    assert grade('sqrt(x)', 'x^0.49') == 'wrong'


def test_a_zero_that_sympy_does_not_reduce_is_still_a_gap():
    assert grade('1/(sin(x)^2+cos(x)^2-1+y)', '1/y', vars='x, y', same_domain=True) == 'correct'
    assert grade('1/(x*(sin(x)^2+cos(x)^2))', '1/x', same_domain=True) == 'correct'
