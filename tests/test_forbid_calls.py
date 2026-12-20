"""`forbid-calls` (the request field forbid_calls): an answer that calls a listed function is refused before it is compared
with the key, so that SymPy does not do the student's work (diff(x^2, x) is the key 2*x). Inputs authored here:
AGPL-3.0-or-later. SymPy 1.13.3."""
import json

import pytest

from ctm_checkers.browser import call
from ctm_checkers.math_exercise.authored import refused_keys, run_question
from ctm_checkers.math_exercise.calls import forbidden_call, forbidden_calls
from ctm_checkers.math_exercise.checks import check

BASE = dict(reject='', tolerance='', decplaces='', sigfigs='', form='', partial_credit=False, form_credit=0.5,
            vars='x', mode='equivalent')


def verdict(key, student, **options):
    return check({**BASE, **options, 'correct': key, 'student': student})


def refused(name):
    return {'status': 'rejected', 'score': 0.0, 'reason': 'forbidden-call', 'call': name}


@pytest.mark.parametrize('key,answer,forbid', [
    ('2*x', 'diff(x^2, x)', 'diff'),
    ('2*x', 'diff(x**2,x)', 'diff, integrate'),
    ('x^3/3', 'integrate(x^2, x)', 'diff, integrate'),
    ('1', 'limit(sin(x)/x, x, 0)', 'limit'),
    ('pi^2/6', 'summation(1/n^2, (n, 1, oo))', 'sum'),
    ('6', 'product(n, (n, 1, 3))', 'product'),
])
def test_a_call_to_a_listed_function_is_refused_and_correct_without_the_option(key, answer, forbid):
    assert verdict(key, answer)['status'] == 'correct'
    name = answer.split('(')[0]
    expected = {'summation': 'sum'}.get(name, name)
    assert verdict(key, answer, forbid_calls=forbid) == refused(expected)


def test_the_unevaluated_classes_are_the_same_operation():
    assert verdict('2*x', 'Derivative(x^2, x)')['status'] == 'correct'
    assert verdict('2*x', 'Derivative(x^2, x)', forbid_calls='diff') == refused('diff')
    assert verdict('1/3', 'Integral(x^2, (x, 0, 1))', forbid_calls='integrate') == refused('integrate')
    assert verdict('1', 'Limit(sin(x)/x, x, 0)', forbid_calls='limit') == refused('limit')
    assert verdict('6', 'Product(n, (n, 1, 3))', forbid_calls='product') == refused('product')
    assert verdict('pi^2/6', 'Sum(1/n^2, (n, 1, oo))', forbid_calls='sum') == refused('sum')
    # The name is reported as the teacher listed it, whichever spelling the student used.
    assert verdict('2*x', 'diff(x^2, x)', forbid_calls='Derivative') == refused('Derivative')


@pytest.mark.parametrize('key,answer,forbid', [
    ('2*x', 'idiff(y - x^2, y, x)', 'diff'),
    ('2*x', 'differentiate_finite(x^2, x)', 'diff'),
    ('0', 'limit_seq(1/n, n)', 'limit'),
    ('0', 'line_integrate(x, Curve([E**t + 1, E**t - 1], (t, 0, log(2))), [x, y])', 'integrate'),
])
def test_other_functions_that_do_the_same_operation_are_refused(key, answer, forbid):
    assert verdict(key, answer, forbid_calls=forbid) == refused(forbid)
    if not answer.startswith('line_integrate'):
        assert verdict(key, answer)['status'] == 'correct'


def test_a_call_without_brackets_or_inside_an_answer_is_refused():
    # Implicit application: `diff x^2` is read as diff(x^2), which is 2*x.
    assert verdict('2*x', 'diff x^2', forbid_calls='diff') == refused('diff')
    assert verdict('4*x+1', '2diff(x^2, x) + 1', forbid_calls='diff') == refused('diff')
    # The first forbidden call in the text is the one reported.
    assert verdict('x^3/3+2*x', 'integrate(x^2, x) + diff(x^2, x)', forbid_calls='diff, integrate') == refused('integrate')


def test_other_answers_are_graded_as_before():
    for answer, status in (('2*x', 'correct'), ('x*2', 'correct'), ('3*x', 'wrong'), ('', 'empty')):
        result = verdict('2*x', answer, forbid_calls='diff, integrate')
        assert result == verdict('2*x', answer) and result['status'] == status
    # Another function is no forbidden call.
    assert verdict('2*cos(x)', '2*cos(x)', forbid_calls='diff')['status'] == 'correct'


def test_the_key_is_never_checked_against_the_option():
    assert verdict('integrate(x^2, (x, 0, 1))', '1/3', forbid_calls='integrate')['status'] == 'correct'
    assert verdict('diff(x^3, x)', '3*x^2', forbid_calls='diff')['status'] == 'correct'


def test_every_mode_that_reads_mathematics():
    assert verdict('1/3', 'integrate(x^2, (x, 0, 1))', mode='numeric', vars='', forbid_calls='integrate') == refused('integrate')
    assert verdict('2*x, 1', 'diff(x^2, x), 1', mode='set', forbid_calls='diff') == refused('diff')
    assert verdict('2*x', 'diff(x^2, x)', mode='exact', forbid_calls='diff') == refused('diff')
    # The string modes never read the answer as mathematics.
    assert verdict('diff(x^2, x)', 'diff(x^2, x)', mode='string', forbid_calls='diff')['status'] == 'correct'


def test_unknown_names_and_variables_never_match():
    # A listed name that is not a function of the parser's namespace: the student's foo(x) is an unknown function, not a call to refuse.
    assert verdict('foo(x)', 'foo(x)', forbid_calls='foo')['status'] == 'correct'
    assert verdict('2*x', 'diff(x^2, x)', forbid_calls='Diff, differentiate') == verdict('2*x', 'diff(x^2, x)')
    # A variable of the exercise that has a function's name is no call.
    assert verdict('2*limit', '2*limit', vars='limit', forbid_calls='limit')['status'] == 'correct'


def test_the_option_is_a_text_or_a_list_of_names():
    assert forbidden_calls(None) == forbidden_calls('') == forbidden_calls(' , ') == ()
    assert forbidden_calls('diff, integrate,diff') == ('diff', 'integrate')
    assert forbidden_calls(['integrate', ' diff ']) == ('integrate', 'diff')
    assert verdict('2*x', 'diff(x^2, x)', forbid_calls=['integrate', 'diff']) == refused('diff')
    for value in ('d/dx', 'diff()', ['diff', 1], 3, {'diff': True}):
        with pytest.raises(ValueError, match='forbid-calls'):
            forbidden_calls(value)
    result = verdict('2*x', '2*x', forbid_calls='d/dx')
    assert result['status'] == 'error' and 'forbid-calls' in result['message']
    assert forbidden_call('diff(x^2, x)', ()) is None
    assert forbidden_call('Integral(x, x) + 1', ('integrate',), ['x']) == 'integrate'


def test_a_faulty_key_is_still_reported():
    # As for a blank or unreadable answer, a key that cannot be read or evaluated is the author's error. (In the equivalent, exact
    # and set modes the key's sums are not worked out for a refused answer, as for a blank one: the build refuses a key such as
    # Sum((-1)**n, (n, 0, oo)). Numeric mode reads the key's value for every answer.)
    for key, more in (('1e999999999', {}), ('2*x +', {}), ('Sum((-1)**n, (n, 0, oo))', {'mode': 'numeric'})):
        result = verdict(key, 'diff(x^2, x)', forbid_calls='diff', **more)
        assert result['status'] == 'error', (key, result)


def test_the_page_call_carries_the_option():
    request = dict(BASE, correct='2*x', student='diff(x^2, x)', forbid_calls='diff')
    assert json.loads(call('math_exercise.check', {'_ctm_request': json.dumps(request)})) == refused('diff')


def question(**options):
    return dict({'mode': 'equivalent', 'question': 'Answer _[2*x].', 'vars': 'x', 'field-labels': 'answer', 'tests': []}, **options)


def test_question_tests_grade_with_the_option_and_the_key_check_ignores_it():
    tests = [{'name': 'computed by hand', 'answers': ['raw("2*x")'], 'expect': 'correct'},
             {'name': 'left to SymPy', 'answers': ['raw("diff(x^2, x)")'], 'expect': ['rejected']},
             {'name': 'left to SymPy, as a mark', 'answers': ['raw("diff(x^2, x)")'], 'expect': 'wrong'}]
    run_question(question(**{'forbid-calls': 'diff', 'tests': tests}), '.')
    run_question(question(**{'forbid-calls': ['integrate', 'diff'], 'tests': tests}), '.')
    # The author's own answer may call the forbidden function.
    options = question(**{'forbid-calls': 'integrate', 'question': 'Answer _[integrate(x^2, (x, 0, 1))].'})
    assert refused_keys(options, ['integrate(x^2, (x, 0, 1))']) == []
    with pytest.raises(ValueError, match='forbid-calls'):
        run_question(question(**{'forbid-calls': 'd/dx', 'tests': tests}), '.')


@pytest.mark.parametrize('constant', ['pi', 'E', 'I', 'GoldenRatio'])
def test_constants_are_not_calls(constant):
    assert verdict(constant, constant, forbid_calls=constant)['status'] == 'correct'
