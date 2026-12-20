"""Hints for a wrong answer that SymPy read in another way than the student meant: a lone `e` (Euler's number is `E`) and a
variable joined to a function without `*` (`xsin(x)`). The grade never changes. Inputs authored here: AGPL-3.0-or-later.
SymPy 1.13.3."""
import json

import pytest

from ctm_checkers.browser import call
from ctm_checkers.math_exercise.checks import check
from ctm_checkers.math_exercise.hints import hint

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='', partial_credit=False, form_credit=0.5,
            vars='x', mode='equivalent')


def verdict(key, student, **options):
    return check({**BASE, **options, 'correct': key, 'student': student})


EULER = {'status': 'wrong', 'score': 0.0, 'hint': 'euler-e'}


def times(name):
    return {'status': 'wrong', 'score': 0.0, 'hint': 'missing-times', 'name': name}


@pytest.mark.parametrize('key,answer,variables', [
    ('exp(x)', 'e^x', 'x'),
    ('3*exp(3*x)', '3e^(3x)', 'x'),             # a golden row (requests-math-exercise b70f4c942d0afc74)
    ('x*exp(x)', 'x*e**x', 'x'),
    ('x*exp(x)', 'xe^x', 'x'),                  # SymPy reads xe as x*e
    ('E', 'e', ''),
])
def test_a_lone_e_gives_the_euler_hint(key, answer, variables):
    assert verdict(key, answer, vars=variables) == EULER
    # Written with E, the same answer is right.
    assert verdict(key, answer.replace('e', 'E').replace('Ex', 'E*x'), vars=variables)['status'] == 'correct'


@pytest.mark.parametrize('key,answer,variables,name', [
    ('x*sin(x)', 'xsin(x)', 'x', 'xsin'),
    ('2*x*sin(x)+x^2*cos(x)', '2xsin(x)+x^2cos(x)', 'x', 'xsin'),     # a golden row (requests-math-exercise 7abe4239e4ebb2a8)
    ('t*cos(t)', 'tcos(t)', 't', 'tcos'),
    ('x*exp(x)', 'xexp(x)', 'x', 'xexp'),       # (SymPy reads an e from it, but the * is what is missing)
    ('x*ln(x)', 'xln(x)', 'x', 'xln'),
    ('x*sqrt(x)', 'xsqrt(x)', 'x', 'xsqrt'),
    # Two variables that SymPy does not read as their product: it splits a name only into single characters.
    ('x_1*x_2', 'x_1x_2', 'x_1 x_2', 'x_1x_2'),
    ('x1*x2', 'x1x2', 'x1 x2', 'x1x2'),
    ('r*theta', 'rtheta', 'r theta', 'rtheta'),
])
def test_a_variable_joined_to_a_function_or_variable_gives_the_missing_times_hint(key, answer, variables, name):
    assert verdict(key, answer, vars=variables) == times(name)


def test_names_that_sympy_reads_as_meant_give_no_hint():
    # xy is x*y for the variables x and y: a wrong answer with it has another mistake.
    assert verdict('x*y', 'xy', vars='x y')['status'] == 'correct'
    assert verdict('x*y', 'xy+1', vars='x y') == {'status': 'wrong', 'score': 0.0}
    # A function joined to its argument is not a missing * (and sinx is not this hint).
    assert verdict('x*sin(x)', 'xsinx') == {'status': 'wrong', 'score': 0.0}
    assert verdict('exp(x)', 'E^x+1') == {'status': 'wrong', 'score': 0.0}
    assert verdict('exp(x)', 'exp(2*x)') == {'status': 'wrong', 'score': 0.0}


def test_the_euler_hint_comes_first():
    assert verdict('exp(x)+x*sin(x)', 'e^x+xsin(x)') == EULER


def test_no_hint_where_the_teacher_meant_the_name():
    assert verdict('exp(x)', 'e^x', vars='x e') == {'status': 'wrong', 'score': 0.0}          # e is a variable of the exercise
    assert verdict('E/m', 'e/m', vars='m E') == {'status': 'wrong', 'score': 0.0}             # E is a variable (an energy), not Euler's number
    assert verdict('e^x+1', 'e^x') == {'status': 'wrong', 'score': 0.0}                       # the key reads e the same way
    assert verdict('xsin(x)', 'xsin(x)+1') == {'status': 'wrong', 'score': 0.0}               # the key has the name


def test_only_a_wrong_answer_has_a_hint():
    assert verdict('e*x', 'e*x', vars='x') == {'status': 'correct', 'score': 1.0}
    assert verdict('x*sin(x), 1, 2', 'xsin(x), 1, 2', mode='set', partial_credit=True)['status'] == 'partial'
    assert 'hint' not in verdict('x*sin(x), 1, 2', 'xsin(x), 1, 2', mode='set', partial_credit=True)
    assert verdict('exp(2)', 'e^2', mode='numeric', vars='') == {'status': 'error', 'message': 'the answer could not be evaluated'}
    assert verdict('exp(x)', '') == {'status': 'empty', 'score': 0.0}
    assert verdict('exp(x)', 'e^x', mode='string') == {'status': 'wrong', 'score': 0.0}
    assert verdict('exp(x)', 'diff(e^x, x)', forbid_calls='diff') == {
        'status': 'rejected', 'score': 0.0, 'reason': 'forbidden-call', 'call': 'diff'}
    assert verdict('exp(x)', 'e^x+', vars='x')['status'] == 'error'
    # A wrong answer in the set and exact modes.
    assert verdict('E, 1', 'e, 1', mode='set') == EULER
    assert verdict('x*sin(x)', 'xsin(x)', mode='exact') == times('xsin')


def test_the_hint_reaches_the_page():
    request = dict(BASE, correct='x*sin(x)', student='xsin(x)')
    assert json.loads(call('math_exercise.check', {'_ctm_request': json.dumps(request)})) == times('xsin')


def test_hint_reads_text_only():
    assert hint('e^x', 'exp(x)', 'x') == {'hint': 'euler-e'}
    assert hint('xsin(x)', 'x*sin(x)', 'x') == {'hint': 'missing-times', 'name': 'xsin'}
    assert hint('x+1', 'x', 'x') == {}
    assert hint('(e^x', 'exp(x)', 'x') == {}           # (text that does not tokenize: no hint)


@pytest.mark.parametrize('answer', ['Sum(e,(e,1,3))', 'Integral(e,(e,0,1))'])
def test_bound_e_is_not_eulers_number(answer):
    assert verdict('5', answer) == {'status': 'wrong', 'score': 0.0}
    assert verdict('5,7', answer + ',8', mode='set') == {'status': 'wrong', 'score': 0.0}
