"""The three options for exercises where ordinary equivalence is not what the task asks:

* a kind word in `vars` (`vars: x real, n integer`) says what is known about a variable, for the key and the answer alike;
* `check_domain` also asks that the answer is defined at the same real points as the key;
* `decimals` (`close`, the default, or `exact`): `exact` takes no decimal allowance (0.33333333333 is not 1/3).

Without them the grading is as before: the first tests of each group show that. AGPL-3.0-or-later.
"""
import pytest

from ctm_checkers.math_exercise.checks import check
from ctm_checkers.math_exercise.parsing import KINDS, build_locals, normalized_kinds, parse_vars

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='', partial_credit=False, form_credit=0.5, vars='x', mode='equivalent')


def grade(key, answer, assume='', **extra):
    """The status of an answer. `assume` is a shortcut for the kinds in `vars`: one word for every variable, or `x positive, y integer`."""
    variables = extra.pop('vars', BASE['vars'])
    if assume:
        names = variables.replace(',', ' ').split()
        entries = [e.split() for e in assume.split(',')]
        kinds = {n: assume.strip().lower() for n in names} if assume.strip().lower() in KINDS else {e[0]: e[1] for e in entries}
        variables = ', '.join(n + (' ' + kinds[n] if n in kinds else '') for n in names)
    result = check({**BASE, **extra, 'vars': variables, 'student': answer, 'correct': key})
    return result['status']


# ---- kinds in vars -------------------------------------------------------------------------------------------------------------------------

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


@pytest.mark.parametrize('key,answer', [
    ('sqrt(x^2-2*x+1)', 'Abs(x-1)'),
    ('sqrt(4*x^2+4*x+1)', 'Abs(2*x+1)'),
    ('log(x^2)', '2*log(Abs(x))'),
    ('log(x^2-2*x+1)', '2*log(Abs(x-1))'),
    ('sqrt(1-x^2)', 'sqrt(1-x)*sqrt(1+x)'),
])
def test_real_square_identities(key, answer):
    assert grade(key, answer, assume='real') == 'correct'
    assert grade(answer, key, assume='real', check_domain=True) == 'correct'
    assert grade(key, answer + ',3', assume='real', mode='set') == 'wrong'
    assert grade(key + ',3', '3,' + answer, assume='real', mode='set') == 'correct'


@pytest.mark.parametrize('key,answer,variables', [
    ('sqrt(x^2-2*x+1)', 'Abs(x-1)', 'x'),
    ('sqrt(x^2-2*x+1)', 'x-1', 'x real'),
    ('sqrt(x^2-2*x+1)', '-Abs(x-1)', 'x real'),
    ('sqrt(x^2-2*x+2)', 'Abs(x-1)', 'x real'),
    ('log(x^2)', '2*log(Abs(x))', 'x'),
    ('log(x^2)', '2*log(x)', 'x real'),
    ('log(x^2)', '2*log(Abs(x-1))', 'x real'),
    ('sqrt(x^2-1)', 'sqrt(x-1)*sqrt(x+1)', 'x real'),
    ('sqrt(x*y)', 'sqrt(x)*sqrt(y)', 'x real, y real'),
])
def test_a_square_identity_must_hold_with_the_declared_variables(key, answer, variables):
    assert grade(key, answer, vars=variables) == 'wrong'


@pytest.mark.parametrize('decimals', ['close', 'exact'])
def test_real_square_identities_with_decimal_coefficients(decimals):
    assert grade('sqrt(x^2-x+0.25)', 'Abs(x-0.5)', assume='real', decimals=decimals) == 'correct'
    assert grade('log(x^2-x+0.25)', '2*log(Abs(x-0.5))', assume='real', decimals=decimals) == 'correct'


def test_assume_names_the_variables_it_applies_to():
    kw = dict(vars='x, y', assume='x positive, y real')
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+Abs(y)', **kw) == 'correct'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+y', **kw) == 'wrong'
    # a variable that is not named stays unassumed
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+Abs(y)', vars='x, y', assume='x positive') == 'wrong'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'Abs(x)+Abs(y)', vars='x, y', assume='x real, y real') == 'correct'
    assert grade('sqrt(x^2)+sqrt(y^2)', 'x+y', vars='x y', assume='positive') == 'correct'


def test_assume_in_set_and_exact_mode():
    assert grade('sqrt(x^2), 1', '1, Abs(x)', mode='set', assume='real') == 'correct'
    assert grade('sqrt(x^2), 1', '1, Abs(x)', mode='set') == 'wrong'
    assert grade('sqrt(x^2)', 'x', mode='exact', assume='positive') == 'not_exact'    # the same value; the form is judged as written
    assert grade('Abs(x)', 'Abs(x)', mode='exact', assume='real') == 'correct'
    assert grade('Abs(x)', 'sqrt(x^2)', mode='exact', assume='real') == 'not_exact'      # the written form is judged without the assumption
    assert grade('x^2+2*x+1', '(x+1)^2', mode='exact', assume='positive') == 'not_exact'


def test_assume_does_not_change_an_answer_without_a_difference():
    for assume in ('', 'real', 'positive', 'integer'):
        assert grade('x^2+2*x+1', '(x+1)^2', assume=assume) == 'correct'
        assert grade('x^2+2*x+1', '(x+2)^2', assume=assume) == 'wrong'


@pytest.mark.parametrize('variables,message', [
    ('real x', "must stand after a variable"),
    ('x real positive', "two kinds"),
    ('x positive y integer', None),
])
def test_a_wrong_kind_in_vars_is_an_error_not_a_silent_default(variables, message):
    if message is None:      # (a missing comma is fine: a kind word stands directly after its variable)
        assert parse_vars(variables) == (['x', 'y'], {'x': 'positive', 'y': 'integer'})
        return
    result = check({**BASE, 'vars': variables, 'student': 'x', 'correct': 'x'})
    assert result['status'] == 'error' and message in result['message'], result


def test_parse_vars_reads_the_old_spellings_as_before():
    assert parse_vars('') == ([], {})
    assert parse_vars('x, y') == (['x', 'y'], {})
    assert parse_vars('x y   z') == (['x', 'y', 'z'], {})
    assert parse_vars('alpha, theta_1, r2, Delta') == (['alpha', 'theta_1', 'r2', 'Delta'], {})
    assert parse_vars('x real, y positive,z') == (['x', 'y', 'z'], {'x': 'real', 'y': 'positive'})
    assert normalized_kinds({'x': 'real', 'n': 'integer'}) == 'x real, n integer'
    assert sorted(build_locals('x real, y')) == ['e', 'i', 'inf', 'j', 'x', 'y']
    assert build_locals('x real, y')['x'].is_real and build_locals('x real, y')['y'].is_real is None


@pytest.mark.parametrize('variables,names', [
    ('x, x_real', ['x', 'x_real']), ('r, rel', ['r', 'rel']), ('inter', ['inter']), ('Real', ['Real']), ('rea', ['rea']),
    ('realx', ['realx']), ('theta', ['theta']), ('x reals', ['x', 'reals']), ('n INTEGER', ['n', 'INTEGER']), ('x postive', ['x', 'postive']),
])
def test_only_the_exact_kind_words_are_kinds_so_every_other_name_reads_as_before(variables, names):
    # (a misspelt kind is caught when the page is built; here no valid variable name is ever refused)
    assert parse_vars(variables) == (names, {})
    key = '+'.join(names)
    assert check({**BASE, 'vars': variables, 'student': key + '+' + names[0], 'correct': key + '+' + names[0]})['status'] == 'correct'


def test_the_request_field_var_kinds_gives_the_same_kinds():
    base = {**BASE, 'student': 'Abs(x)', 'correct': 'sqrt(x^2)'}
    assert check(base)['status'] == 'wrong'
    assert check({**base, 'var_kinds': 'x real'})['status'] == 'correct'
    assert check({**base, 'vars': 'x real'})['status'] == 'correct'
    assert check({**base, 'var_kinds': 'y real'})['status'] == 'error'


# ---- check_domain --------------------------------------------------------------------------------------------------------------------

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
def test_check_domain_rejects_an_answer_with_another_domain(key, answer):
    assert grade(key, answer) == 'correct'
    assert grade(key, answer, check_domain=True) == 'wrong'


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
def test_check_domain_accepts_an_answer_with_the_check_domain(key, answer):
    assert grade(key, answer, check_domain=True) == 'correct'


def test_check_domain_still_requires_the_same_value():
    assert grade('x+1', 'x+2', check_domain=True) == 'wrong'
    assert grade('(x^2-1)/(x-1)', '(x^2-1)/(x-1)+1', check_domain=True) == 'wrong'


def test_check_domain_with_roots_and_logarithms_and_assumptions():
    assert grade('log(x^2)', '2*log(x)', check_domain=True) == 'wrong'          # the answer is not defined for negative x
    assert grade('log(x^2)', '2*log(x)', check_domain=True, assume='positive') == 'correct'
    assert grade('x', 'sqrt(x)^2', check_domain=True, assume='positive') == 'correct'
    assert grade('x', 'sqrt(x)^2', check_domain=True, assume='real') == 'wrong'
    assert grade('sqrt(x-2)', 'sqrt(x-2)', check_domain=True) == 'correct'
    assert grade('sqrt(x-2)*sqrt(x-2)', 'x-2', check_domain=True) == 'wrong'
    assert grade('1/sqrt(x)', 'sqrt(x)/x', check_domain=True) == 'correct'


@pytest.mark.parametrize('answer', [
    'sqrt(x^2-3*x+2)^2',
    '((x^2-3*x+2)^(1/2))^2',
    '((x^2-3*x+2)^(1/3))^3',
    '((x^2-3*x+2)^0.5)^2',
])
def test_written_root_powers_find_the_interval_between_two_zeros(answer):
    key = 'x^2-3*x+2'
    assert grade(key, answer) == 'correct'
    assert grade(key, answer, check_domain=True, assume='integer') == 'correct'
    for variables in ('x', 'x real', 'x positive'):
        request = dict(BASE, vars=variables, correct=key, student=answer, check_domain=True)
        assert check(request)['domain'] == {'point': [['x', '3/2']], 'answer_defined': False}
        assert check(dict(request, correct=answer, student=key))['domain']['answer_defined'] is True
    assert grade(key + ',3', '3,' + answer, mode='set', check_domain=True) == 'wrong'


def test_written_root_powers_check_integer_points_inside_a_gap():
    assert grade('x^2-8*x+15', '((x^2-8*x+15)^(1/2))^2', check_domain=True, assume='integer') == 'wrong'
    assert grade('x^2-3*x+2', '(x^2-3*x+2)^(2/2)', check_domain=True) == 'correct'


def test_check_domain_with_two_variables():
    kw = dict(vars='x, y', check_domain=True)
    assert grade('x+y', '(x^2-y^2)/(x-y)', **kw) == 'wrong'
    assert grade('x+y', '(x^2-y^2)/(x-y)', vars='x, y') == 'correct'
    assert grade('1/(x-y)', '1/(x-y)', **kw) == 'correct'
    assert grade('1/(x-y)', '1/(y-x)*(-1)', **kw) == 'correct'
    assert grade('1', '(x-y)/(x-y)', **kw) == 'wrong'


def test_check_domain_in_set_mode():
    assert grade('x+1, 2', '2, (x^2-1)/(x-1)', mode='set') == 'correct'
    assert grade('x+1, 2', '2, (x^2-1)/(x-1)', mode='set', check_domain=True) == 'wrong'
    assert grade('x+1, 2', '2, x+1', mode='set', check_domain=True) == 'correct'


def test_check_domain_for_numbers_and_in_numeric_mode_changes_nothing():
    assert grade('1/2', '0.5', check_domain=True) == 'correct'
    assert grade('2', '4/2', check_domain=True) == 'correct'
    assert grade('2', '2.001', mode='numeric', tolerance='0.01', check_domain=True) == 'correct'


# ---- decimals_exact --------------------------------------------------------------------------------------------------------------------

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
def test_decimals_exact_rejects_a_decimal_that_is_not_the_value(key, answer):
    assert grade(key, answer, decimals='exact') == 'wrong'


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
def test_decimals_exact_accepts_the_same_value(key, answer):
    assert grade(key, answer, decimals='exact') == 'correct'


def test_decimals_exact_in_set_and_exact_mode_and_with_a_form():
    assert grade('1/3, 2', '2, 0.3333333333333', mode='set') == 'correct'
    assert grade('1/3, 2', '2, 0.3333333333333', mode='set', decimals='exact') == 'wrong'
    assert grade('1/2, 2', '2, 0.5', mode='set', decimals='exact') == 'correct'
    assert grade('1/3', '0.33333333333', mode='exact', decimals='exact') == 'wrong'
    assert grade('x^2+2*x+1', '(x+1)^2', mode='exact', decimals='exact') == 'not_exact'
    assert grade('x^2-1', '(x-1)*(x+1)', form='expanded', decimals='exact') == 'not_form'


def test_decimals_exact_does_not_change_numeric_mode():
    assert grade('1/3', '0.3333', mode='numeric', tolerance='0.001', decimals='exact') == 'correct'


def test_kinds_do_not_change_numeric_mode():
    # In equivalent mode a positive x makes this identity true; in numeric mode it is not a numerical answer.
    assert grade('1', 'sqrt(x^2)/x', vars='x positive') == 'correct'
    request = {**BASE, 'mode': 'numeric', 'student': 'sqrt(x^2)/x', 'correct': '1'}
    expected = check(request)
    assert expected['status'] != 'correct'
    assert check({**request, 'vars': 'x positive'}) == expected
    assert check({**request, 'var_kinds': 'x positive'}) == expected
    # Numerical expressions and their existing rounding/tolerance rules stay unchanged.
    assert grade('1/3', '0.3333', mode='numeric', tolerance='0.001', vars='x positive') == 'correct'


def test_declarative_numeric_tests_do_not_assume_kinds(tmp_path):
    from ctm_checkers.math_exercise.authored import run_question
    options = {
        'vars': 'x positive',
        'mode': 'numeric',
        'teacher': ['1'],
        'tests': [
            {'name': 'number', 'answers': ['1'], 'expect': 'correct'},
            {'name': 'still depends on a symbol', 'answers': ['sqrt(x^2)/x'], 'expect': 'invalid'},
        ],
    }
    assert all(result['passed'] for result in run_question(options, tmp_path))


# ---- the options together, and the other writing of a square root ------------------------------------------------------------------

def test_the_options_work_together():
    kw = dict(assume='positive', check_domain=True, decimals='exact')
    assert grade('sqrt(x^2)/2', 'x/2', **kw) == 'correct'
    assert grade('sqrt(x^2)/2', 'x*0.5', **kw) == 'correct'
    assert grade('sqrt(x^2)/3', 'x*0.3333333', **kw) == 'wrong'


def test_a_decimal_power_and_the_square_root():
    # Equivalent mode: x^0.5 is the same function as sqrt(x). Exact mode is a form check: the text must come out as written by SymPy.
    assert grade('sqrt(x)', 'x^0.5') == 'correct'
    assert grade('sqrt(x)', 'x^0.5', decimals='exact') == 'correct'      # 0.5 is exactly 1/2
    assert grade('sqrt(x)', 'x^0.5', check_domain=True) == 'correct'
    assert grade('sqrt(x)', 'x^0.5', mode='exact') == 'not_exact'
    assert grade('sqrt(x)', 'x^(1/2)', mode='exact') == 'correct'
    assert grade('sqrt(x)', 'x^0.49') == 'wrong'


def test_a_zero_that_sympy_does_not_reduce_is_still_a_gap():
    assert grade('1/(sin(x)^2+cos(x)^2-1+y)', '1/y', vars='x, y', check_domain=True) == 'correct'
    assert grade('1/(x*(sin(x)^2+cos(x)^2))', '1/x', check_domain=True) == 'correct'


# ---- the written form is judged without the assumption ------------------------------------------------------------------------------

@pytest.mark.parametrize('key,answer,assume,reject,vars_', [
    ('Abs(x)', 'Abs(x)', 'real', 'sqrt(x^2)', 'x'),
    ('x', 'x', 'positive', 'sqrt(x^2)', 'x'),
    ('1', '1', 'integer', '(-1)^(2*n)', 'n'),
])
def test_reject_compares_the_text_as_written_not_as_the_assumption_rewrites_it(key, answer, assume, reject, vars_):
    assert grade(key, answer, assume=assume, reject=reject, vars=vars_) == 'correct'


@pytest.mark.parametrize('key,copy,assume,reject,vars_', [
    ('Abs(x)', 'sqrt(x^2)', 'real', 'sqrt(x^2)', 'x'),
    ('1', '(-1)^(2*n)', 'integer', '(-1)^(2*n)', 'n'),
])
def test_reject_still_refuses_the_copy_of_the_task(key, copy, assume, reject, vars_):
    assert grade(key, copy, assume=assume, reject=reject, vars=vars_) == 'rejected'


def test_the_form_rules_use_the_text_too():
    assert grade('x^2-1', '(x-1)*(x+1)', assume='real', form='expanded') == 'not_form'
    assert grade('x^2-1', 'x^2-1', assume='real', form='expanded') == 'correct'
    assert grade('Abs(x)', 'sqrt(x^2)', assume='positive', mode='exact') == 'not_exact'


# ---- a gap anywhere on the real line ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('gap', ['10.5', '20', '21/2', '1000000', '-30', '12345/7'])
def test_check_domain_sees_a_gap_far_from_zero(gap):
    key, answer = f'x+({gap})', f'(x^2-({gap})^2)/(x-({gap}))'
    assert grade(key, answer) == 'correct'
    assert grade(key, answer, check_domain=True) == 'wrong'
    assert grade(key, key, check_domain=True) == 'correct'


def test_check_domain_sees_a_gap_between_two_close_zeros():
    assert grade('x', 'x+0*sqrt((x-1)*(x-6/5))', check_domain=True) == 'wrong'


def test_check_domain_finds_the_zeros_of_a_base_that_is_not_a_polynomial():
    assert grade('x+1', '(x+1)*(exp(x)-x-2)/(exp(x)-x-2)', check_domain=True) == 'wrong'
    assert grade('x+1', '(x+1)*(sin(x)-1/3)/(sin(x)-1/3)', check_domain=True) == 'wrong'
    assert grade('x+1', '(x+1)*(x^5-x-1)/(x^5-x-1)', check_domain=True) == 'wrong'
    assert grade('1/(exp(x)-x-2)', '1/(exp(x)-x-2)', check_domain=True) == 'correct'


def test_check_domain_finds_a_shifted_cosine_extremum():
    # At x = 1/3 the denominator is zero even though it never changes sign.
    assert grade('x+1', '(x+1)*(cos(x-1/3)-1)/(cos(x-1/3)-1)', check_domain=True) == "wrong"


# ---- the work is bounded ----------------------------------------------------------------------------------------------------------------

def test_check_domain_does_not_hold_the_page_for_a_high_degree_polynomial():
    import time
    for degree in (21, 41, 101):
        started = time.monotonic()
        result = grade('x+1', f'(x+1)*(x^{degree}-x-1)/(x^{degree}-x-1)', check_domain=True)
        assert result in ('correct', 'wrong')
        assert time.monotonic() - started < 15, degree


# ---- decimals: exact where SymPy cannot decide ----------------------------------------------------------------------------------------

def test_decimals_exact_reads_an_identity_that_sympy_does_not_know():
    key = 'cos(2*pi/7)+cos(4*pi/7)+cos(6*pi/7)'
    assert grade(key, '-0.5', decimals='exact') == 'correct'
    assert grade(key, '-1/2', decimals='exact') == 'correct'
    assert grade(key, '-0.4999999999', decimals='exact') == 'wrong'
    assert grade(key, '-0.5000001', decimals='exact') == 'wrong'


def test_decimals_exact_with_a_power_of_many_digits():
    assert grade('(1000001/1000000)^1000000', '1.000001^1000000', decimals='exact') == 'correct'
    assert grade('(1000001/1000000)^1000000', '1.000001^999999', decimals='exact') == 'wrong'


def test_decimals_close_is_the_default_and_a_wrong_value_is_an_error():
    assert grade('1/3', '0.33333333333', decimals='close') == 'correct'
    result = check({**BASE, 'student': '1/3', 'correct': '1/3', 'decimals': 'exakt'})
    assert result['status'] == 'error' and 'close or exact' in result['message']




# ---- the point that check-domain names ---------------------------------------------------------------------------------------------

def domain(key, answer, **extra):
    return check({**BASE, **extra, 'student': answer, 'correct': key, 'check_domain': True}).get('domain')


def test_the_refusal_names_the_point_where_the_answer_has_a_gap():
    assert domain('x+1', '(x^2-1)/(x-1)') == {'point': [['x', '1']], 'answer_defined': False}
    assert domain('x+2', '(x^2-4)/(x-2)') == {'point': [['x', '2']], 'answer_defined': False}
    assert domain('x+1/2', '(x^2-1/4)/(x-1/2)') == {'point': [['x', '1/2']], 'answer_defined': False}
    assert domain('x', 'x*(x+2)/(x+2)') == {'point': [['x', '-2']], 'answer_defined': False}


def test_the_refusal_names_the_point_where_only_the_key_has_a_gap():
    assert domain('(x^2-1)/(x-1)', 'x+1') == {'point': [['x', '1']], 'answer_defined': True}


def test_a_point_that_is_not_simple_is_shown_as_a_decimal():
    difference = domain('x+1', '(x+1)*(x^3-x-1)/(x^3-x-1)')
    assert difference['answer_defined'] is False and difference['point'][0][0] == 'x'
    assert difference['point'][0][1] == '\u2248 1.325'


def test_several_variables_are_all_named():
    difference = domain('x+y', '(x^2-y^2)/(x-y)', vars='x, y')
    assert [name for name, _ in difference['point']] == ['x', 'y']
    values = dict(difference['point'])
    assert values['x'] == values['y']


def test_no_domain_note_when_the_domains_agree_or_the_option_is_off():
    assert domain('x+1', 'x+1') is None
    assert check({**BASE, 'student': '(x^2-1)/(x-1)', 'correct': 'x+1'}) == {'status': 'correct', 'score': 1.0}


def test_gaps_of_bases_that_are_not_polynomials_are_found():
    for base in ('atan(x)-x/3-1/7', 'sqrt(x^2+1)-x-1/7', 'tan(x)-x', 'x^x-3'):
        assert grade('x+1', f'(x+1)*({base})/({base})', check_domain=True) == 'wrong', base


# ---- the point that is named, and where the check looks ---------------------------------------------------------------------------

def test_the_difference_nearest_to_zero_is_named_and_a_multiple_of_pi_is_written_with_pi():
    assert domain('sin(x)', 'tan(x)*cos(x)') == {'point': [['x', '\u03c0/2']], 'answer_defined': False}
    assert domain('x+1', '(x+1)*(x-2)/(x-2)')['point'] == [['x', '2']]
    assert domain('x+1', '(x+1)*(x+7)/(x+7)*(x-20)/(x-20)')['point'] == [['x', '-7']]


@pytest.mark.parametrize('base,text', [
    ('13*x+7', '-7/13'), ('x', '0'), ('(x-1)*2', '1'), ('x^2-2', '\u2248 1.414'), ('x-10^7', '10000000'), ('sin(x)', '0'),
    ('cos(x)', '\u03c0/2'), ('cos(x)^2*x-x', '0'),
])
def test_how_a_point_is_written(base, text):
    key = '(x+1)*(%s)/(%s)' % (base, base)
    assert domain('x+1', key)['point'][0][1] in (text, text.replace('1.414', '-1.414'))


def test_only_the_variables_of_the_difference_are_named():
    difference = domain('x+y', '(x+y)*(x-1)/(x-1)', vars='x, y')
    assert difference['point'] == [['x', '1']]


def test_a_gap_of_a_polynomial_of_degree_above_24_is_found_by_the_scan():
    gap = '(x^25-1)'
    assert domain('x+1', '(x+1)*%s/%s' % (gap, gap)) == {'point': [['x', '1']], 'answer_defined': False}


@pytest.mark.parametrize('base,where', [
    ('exp(x/10)-50', '\u2248 39.12'), ('exp(x/100)-5', '\u2248 160.9'), ('log(x^2+1)-10', '\u2248 148.4'), ('exp(x/1000)-9', '\u2248 2197'),
])
def test_a_gap_far_from_zero_is_found_for_exp_and_log_and_for_sums(base, where):
    difference = domain('x', 'x*(%s)/(%s)' % (base, base))
    assert difference is not None and difference['point'][0][1] == where


def test_the_bases_that_only_one_side_has_come_first():
    shared = '+'.join('(x-%d)/(x-%d)' % (k, k) for k in range(2, 14))
    assert domain('x+' + shared, 'x+' + shared + '+(x-30)/(x-30)-1')['point'] == [['x', '30']]


@pytest.mark.parametrize('base,text', [('x-157/50', '3.14'), ('x-1/2', '1/2'), ('x-1/4', '1/4'), ('20*x-1', '0.05'), ('x-7/13', '7/13'), ('x+3/80', '-0.0375'), ('x-1/32', '1/32')])
def test_a_short_decimal_is_shown_as_a_decimal_and_a_simple_fraction_as_a_fraction(base, text):
    key = '(x+1)*(%s)/(%s)' % (base, base)
    assert domain('x+1', key)['point'][0][1] == text


# ---- the options together with the numeric and written-form grading -----------------------------------------------------------------

def test_set_matching_stays_order_independent_with_kinds_and_domain_checks():
    from itertools import permutations
    key = '1,1.000000015,x+1'
    opts = {**BASE, 'vars': 'x real', 'mode': 'set', 'check_domain': True, 'correct': key}
    # The first number can match either of the first two key values; the second only the first.
    # A complete matching exists regardless of the order, even with domain checking on.
    for order in permutations(('1.000000007', '1', 'x+1')):
        assert check({**opts, 'student': ','.join(order)}) == {'status': 'correct', 'score': 1.0}
        assert check({**opts, 'student': ','.join(order), 'decimals': 'exact'})['status'] == 'wrong'
    # The expression has the same value but is undefined at x = 1, so only two of three items can match.
    for order in permutations(('1.000000007', '1', '(x^2-1)/(x-1)')):
        result = check({**opts, 'student': ','.join(order), 'partial_credit': True})
        assert result == {'status': 'partial', 'score': pytest.approx(1/3)}


def test_the_request_kinds_do_not_change_written_form_or_reject():
    opts = dict(var_kinds='x positive', partial_credit=True)
    result = check({**BASE, **opts, 'student': 'sqrt(x^2)', 'correct': 'x', 'mode': 'exact'})
    assert result == {'status': 'not_exact', 'score': 0.5}
    result = check({**BASE, **opts, 'student': '1/x+1/x', 'correct': '2/x', 'form': 'single_fraction'})
    assert result == {'status': 'not_form', 'score': 0.5}
    opts.update(reject='sqrt(x^2)')
    assert grade('x', 'x', **opts) == 'correct'
    assert grade('x', 'sqrt(x^2)+0', **opts) == 'rejected'


def test_declarative_tests_pass_the_three_options_to_the_builtin_checker(tmp_path):
    from ctm_checkers.math_exercise.authored import run_question
    options = {
        'vars': 'x positive',
        'mode': 'equivalent',
        'decimals': 'exact',
        'check-domain': True,
        'teacher': ['x/2'],
        'tests': [
            {'name': 'real-positive root', 'answers': ["raw('sqrt(x^2)/2')"], 'expect': 'correct'},
            {'name': 'close decimal is not exact', 'answers': ["raw('x*0.50000000001')"], 'expect': 'wrong'},
            {'name': 'missing point in the domain', 'answers': ["raw('x*(x-1)/(2*(x-1))')"], 'expect': 'wrong'},
        ],
    }
    assert all(result['passed'] for result in run_question(options, tmp_path))


@pytest.mark.parametrize('factor', [
    '1-sin(x)', '1+sin(x)', 'cos(x)-1', '1+cos(x)', '2-2*sin(3*x+1)', '(exp(x)-2)^2', '(1+cos(x))^4',
])
def test_domain_contact_without_sign_change(factor):
    with_gap = f'x*({factor})/({factor})'
    assert grade('x', with_gap, 'real') == 'correct'
    for key, answer in [('x', with_gap), (with_gap, 'x')]:
        assert grade(key, answer, 'real', check_domain=True) == 'wrong'
    assert grade(with_gap, with_gap, 'real', check_domain=True) == 'correct'


@pytest.mark.parametrize('factor', ['1001-1000*sin(x)', '2+cos(x)', '(exp(x)+2)^2'])
def test_domain_contact_near_misses(factor):
    assert grade('x', f'x*({factor})/({factor})', 'real', check_domain=True) == 'correct'


def test_domain_contact_on_integer_lattice():
    assert grade('x', 'x*(1-cos(x-37))/(1-cos(x-37))', 'integer', check_domain=True) == 'wrong'
    assert grade('x', 'x*(1+cos(x))/(1+cos(x))', 'integer', check_domain=True) == 'correct'


@pytest.mark.parametrize('decimals', ['close', 'exact'])
@pytest.mark.parametrize('mode', ['equivalent', 'set'])
def test_decimal_domain_uses_the_written_coefficients(decimals, mode):
    opts = dict(vars='x real', check_domain=True, decimals=decimals, mode=mode)
    gap = '(0.1*x-0.3)/(0.1*x-0.3)'
    assert grade('1', gap, **opts) == grade(gap, '1', **opts) == 'wrong'
    assert grade('(x-3)/(x-3)', gap, **opts) == 'correct'
    assert grade('1/(0.1*x-0.3)', '10/(x-3)', **opts) == 'correct'
    assert grade('1', '(x^2+0.3*x+0.02)/(x^2+0.3*x+0.02)', **opts) == 'wrong'
    assert domain('1', gap, decimals=decimals) == {'point': [['x', '3']], 'answer_defined': False}


def test_small_exact_denominators_are_nonzero():
    assert domain('10^34', '1/(10^-34)') is None
    assert grade('1/(6626*x)*10^37', '1/(6.626e-34*x)', check_domain=True) == 'correct'


@pytest.mark.parametrize('offset', ['10^-40', 'sqrt(2)*1e-40', 'pi*10^-40', 'exp(-100)'])
def test_small_positive_offset_keeps_zero_in_the_domain(offset):
    # x² + offset is positive even at x = 0, where x/x is undefined.
    base = f'(x^2+{offset})'
    all_real = f'{base}/{base}'
    assert domain('x/x', all_real, vars='x real') == {'point': [['x', '0']], 'answer_defined': True}
    assert domain(all_real, 'x/x', vars='x real') == {'point': [['x', '0']], 'answer_defined': False}
    assert grade('1', all_real, 'real', check_domain=True) == 'correct'
