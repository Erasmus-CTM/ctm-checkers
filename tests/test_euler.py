"""The meaning of e at the typed mathematics boundary."""
import json

import pytest
import sympy as sp

from ctm_checkers.browser import call
from ctm_checkers.math_exercise import check, check_custom, compute_key
from ctm_checkers.math_exercise.generated import parse_math
from ctm_checkers.math_exercise.parsing import build_locals

BASE = dict(mode='equivalent', vars='x', reject='', form='', partial_credit=False,
            form_credit=0.5, tolerance='', decplaces='', sigfigs='')


def grade(student, correct, **options):
    return check({**BASE, 'student': student, 'correct': correct, **options})


CASES = [
    ('e^x', 'exp(x)'), ('e**x', 'exp(x)'), ('2e^x', '2*exp(x)'),
    ('x*e^x', 'x*exp(x)'), ('xe^x', 'x*exp(x)'), ('xE^x', 'x*exp(x)'),
    ('e', 'E'), ('E', 'exp(1)'), ('exp(x)', 'exp(x)'), ('exp(1)', 'e'),
    ('3e^(3x)', '3*exp(3*x)'), ('x^e', 'x^E'), ('sin(e^cos(x))', 'sin(exp(cos(x)))'),
    ('2e3', '2000'), ('2e-3', '0.002'), ('2e+3', '2000'), ('1.25E-3', '0.00125'),
]


@pytest.mark.parametrize('student,key', CASES)
@pytest.mark.parametrize('mode', ['equivalent', 'set'])
def test_expressions_and_sets(student, key, mode):
    if mode == 'set':
        student, key = student + ', 1', '1, ' + key
    assert grade(student, key, mode=mode) == {'status': 'correct', 'score': 1.0}


@pytest.mark.parametrize('student,key', [('e', 'E'), ('exp(1)', 'e'), ('e^2', 'exp(2)'),
                                         ('2e^2', '2*exp(2)'), ('2e3', '2000'), ('2e-3', '0.002')])
def test_numeric(student, key):
    assert grade(student, key, mode='numeric')['status'] == 'correct'


def test_written_forms_and_author_keys():
    for a, b in [('e', 'E'), ('e**x', 'E^x'), ('2e^x', '2E^x'), ('xe^x', 'xE^x')]:
        assert grade(a, b, mode='exact')['status'] == 'correct'
        assert grade(b, a, mode='exact')['status'] == 'correct'
    assert grade('E + E', '2*E', reject='e + e')['status'] == 'rejected'
    assert grade('exp(x)', 'e^x')['status'] == 'correct'
    assert grade('e^x', 'E^x+1') == {'status': 'wrong', 'score': 0.0}
    assert grade('e', 'E', mode='string')['status'] == 'wrong'


@pytest.mark.parametrize('vars,student,key,status', [
    ('e x', 'e*x', 'e*x', 'correct'), ('e x', 'e^x', 'exp(x)', 'wrong'),
    ('e positive, x', 'e', 'exp(1)', 'wrong'), ('e', 'E', 'exp(1)', 'correct'),
    ('E', 'e', 'exp(1)', 'correct'), ('E', 'e', 'E', 'wrong'),
    ('E x', 'xe^x', 'x*exp(x)', 'correct'), ('E e', 'E', 'e', 'wrong'),
    ('e E', '2e-3', '0.002', 'correct'), ('xe x', 'xe^x', 'x*exp(x)', 'wrong'),
    ('theta beta x_e x', 'theta + beta + sec(x) + x_e + e', 'theta + beta + sec(x) + x_e + E', 'correct'),
])
def test_names(vars, student, key, status):
    result = grade(student, key, vars=vars)
    assert result['status'] == status and 'hint' not in result


def test_custom_lists_points_matrices_and_several_parts():
    request = dict(vars='x', response={'kind':'expressions', 'raw':['[e, 1]', '(e, x)', 'xe^x', 'e**x'],
        'inputs':{'A':{'type':'matrix', 'rows':2, 'cols':2, 'raw':['e', 'E', '2e3', '2e-3']}}},
        checker="""
def check(response, symbols):
    x = symbols['x']
    assert 'e' not in symbols
    assert response['expressions'] == [[E, 1], (E, x), x*exp(x), exp(x)]
    return response['inputs']['A']['matrix'] == Matrix([[E, E], [2000., .002]])
""")
    assert check_custom(request)['status'] == 'correct'
    request.update(vars='e x', checker="""
def check(response, symbols):
    return response['expressions'][0][0] == symbols['e'] and response['inputs']['A']['matrix'][0, 0] == symbols['e']
""")
    assert check_custom(request)['status'] == 'correct'


def test_generated_and_declared_symbols():
    x = sp.Symbol('x')
    assert parse_math('e^x', 'x') == sp.exp(x)
    assert parse_math('e*x', 'e x') == sp.Symbol('e') * x
    assert parse_math('e + E', 'E') == sp.E + sp.Symbol('E')
    for a in ['xe^x', 'xE^x', 'x*e**x']:
        assert grade(a, 'x*exp(x)', generated=True, learner=True)['status'] == 'correct'
    assert compute_key(dict(recipe={'op':'diff', 'expr':'e^x', 'var':'x'}, answer='exp(x)',
                            vars='x', mode='equivalent'))['key'] == 'exp(x)'


def test_page_boundary_and_limits():
    def on_page(text):
        row = dict(BASE, correct='exp(x)', student=text)
        return json.loads(call('math_exercise.check', {'_ctm_request': json.dumps(row)}))
    assert on_page('e^x') == {'score': 1.0, 'status': 'correct'}
    with pytest.raises(ValueError, match='unsupported input'):
        on_page('e' * 50000)
    assert build_locals('e positive')['e'].is_positive


@pytest.mark.parametrize('answer,key', [
    ('i', 'I'), ('j', 'I'), ('%i', 'I'), ('2i', '2*I'), ('2j', '2*I'), ('x*i', 'x*I'),
    ('i^2', '-1'), ('%e^x', 'exp(x)'), ('%pi', 'pi'), ('sin(%pi/2)', '1'),
    ('lg(x)', 'log(x,10)'), ('lg(x,2)', 'log(x,2)'), ('lg(100)', '2'),
    ('lg(root(x^2), 10)', 'log(sqrt(x^2), 10)'), ('cosec(x)', 'csc(x)'),
    ('root(x)', 'sqrt(x)'), ('root(x,3)', 'x^(1/3)'), ('root(9)', '3'),
    ('2e3 + 2e-3 + i^2', '1999.002'), ('5%2', '1'),
])
def test_other_answer_forms(answer, key):
    for student, correct in [(answer, key), (key, answer)]:
        assert grade(student, correct)['status'] == 'correct'
    assert grade(answer + ', 7', '7, ' + key, mode='set')['status'] == 'correct'


@pytest.mark.parametrize('variables,answer,key,status', [
    # xi is a Greek name that SymPy never splits into a product.
    ('x xi', 'xi', 'x*I', 'wrong'), ('y', 'yi', 'y*I', 'correct'),
    ('i j', 'i^2', '-1', 'wrong'), ('i j', 'j^2', '-1', 'wrong'),
    ('i j', '2j', '2*j', 'correct'), ('i j', 'ij', 'i*j', 'correct'),
    ('I', 'i^2', '-1', 'correct'), ('I', 'i', 'I', 'wrong'),
    ('I i j', 'i', 'j', 'wrong'), ('x lg', 'lg(x)', 'lg*x', 'correct'),
    ('x root', 'root(x)', 'root*x', 'correct'), ('x cosec', 'cosec(x)', 'cosec*x', 'correct'),
    ('x a', 'lg(x,a)', 'log(x,a)', 'correct'), ('', 'lg(0,5)', 'log(0.5,10)', 'wrong'),
    ('x', 'sin^2(x)', 'sin(x)^2', 'wrong'), ('x', 'arcsin(x)', 'asin(x)', 'wrong'),
])
def test_declared_names_and_unsupported_forms(variables, answer, key, status):
    actual = grade(answer, key, vars=variables)['status']
    assert actual == status or (status == 'wrong' and actual == 'error')


@pytest.mark.parametrize('answer', ['1,2,3', '{1, 2, 3}', ' set(3, 1, 2) '])
def test_set_wrappers_only_in_set_mode(answer):
    assert grade(answer, '1,2,3', mode='set')['status'] == 'correct'
    assert grade('1,2,3', answer, mode='set')['status'] == 'correct'
    assert grade('{1, 2, root(9)}', 'set(3, 2, 1)', mode='set', generated=True, learner=True)['status'] == 'correct'
    assert grade('{1, 1, 2}', '1,2', mode='set')['status'] == 'wrong'


def test_list_matrix_custom_and_generated():
    request = dict(vars='x', response={'kind':'expressions',
        'raw':['[1,2,2]', 'matrix([1,2],[3,4])', '(i, %pi)', 'lg(100)', 'root(x)', 'cosec(x)']},
        checker="""
def check(response, symbols):
    x = symbols['x']
    return response['expressions'] == [[1, 2, 2], Matrix([[1, 2], [3, 4]]), (I, pi), 2, sqrt(x), csc(x)]
""")
    assert check_custom(request)['status'] == 'correct'
    request.update(generated=True, learner=True)
    assert check_custom(request)['status'] == 'correct'
    for answer, key in [('i^2', '-1'), ('j', 'I'), ('%e', 'E'), ('%pi', 'pi'),
                        ('lg(100)', '2'), ('root(4)', '2'), ('cosec(x)', 'csc(x)')]:
        assert grade(answer, key, generated=True, learner=True)['status'] == 'correct'
        assert parse_math(answer, 'x') == parse_math(key, 'x')
    assert parse_math('matrix([1,2],[3,4])') == sp.Matrix([[1, 2], [3, 4]])


def test_subscript_log_and_call_restrictions():
    assert grade('log_10(x)', 'log(x,10)')['status'] == 'correct'
    assert grade('log_b(x)', 'log(x,b)', vars='x b')['status'] in ('wrong', 'error')
    assert grade('lg(100)', '2', forbid_calls='log')['status'] == 'rejected'
    assert grade('cosec(x)', 'csc(x)', forbid_calls='csc')['status'] == 'rejected'


def test_locally_bound_letters_do_not_replace_constants_outside():
    for name in ('e', 'i', 'j'):
        assert grade(f'Sum({name},({name},1,3)) + {name}', '6 + ' + ('E' if name == 'e' else 'I'))['status'] == 'correct'


def test_wrapped_sets_through_page():
    for answer in ['{1, 2}', 'set(1, 2)']:
        row = dict(BASE, mode='set', correct='2,1', student=answer)
        assert json.loads(call('math_exercise.check', {'_ctm_request': json.dumps(row)}))['status'] == 'correct'


@pytest.mark.parametrize('expr,answer,names', [
    ('e', 'exp(1)', 'E'), ('i', 'sqrt(-1)', 'I'), ('2e^x', '2*exp(x)', 'x'),
    ('xe^x', 'x*exp(x)', 'x'), ('xE^x', 'x*exp(x)', 'x'),
])
def test_generated_keys_round_trip_constants(expr, answer, names):
    result = compute_key(dict(recipe={'op': 'value', 'expr': expr}, answer=answer, vars=names, mode='equivalent'))
    assert grade(answer, result['key'], vars=names)['status'] == 'correct'


def test_aliases_do_not_reserve_names_in_generated_questions():
    from ctm_checkers.math_exercise.generated import parse_givens

    for name in ['e', 'i', 'j', 'root', 'lg', 'cosec', 'log_10', 'matrix']:
        assert parse_givens(f'{name} = 3') == {name: '3'}
        assert parse_math(f'{name}*x', f'{name} x') == sp.Symbol(name) * sp.Symbol('x')
        assert grade(name + '(x)', name + '*x', vars=name + ' x', generated=True, learner=True)['status'] == 'correct'
