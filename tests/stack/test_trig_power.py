"""The power of a trigonometric function in a student's answer (sin^2(x)) is refused in every insertstars mode, in Python and in JavaScript.

An answer such as sin^2(x) reads as a product of s, i, n and a power in the modes that split names into letters, and it reads as a power of a
function name in the others. In no mode is it the square of sin(x). The admission refuses it with the message below, at the position where the
star insertion has been decided, after the missing-star message and before the message about spaces after a trigonometric function.
"""
import json
from importlib import resources
import shutil
import subprocess

import pytest

from ctm_checkers.stack import engine, expressions

MESSAGE = ('You cannot take a power of a trig function by writing {0}^. The square of the value of \\(\\{0}(x)\\) is typed in as {0}(x)^2.  '
           'The inverse of \\(\\{0}(x)\\) is written a{0}(x) and not \\(\\{0}^{{-1}}(x)\\) .')
MODES = range(8)

# Texts that are refused for the power of a trigonometric function, with the names that the message gives (in order).
REFUSED = {
    'sin^2(x)': ['sin'],
    'sin^-2(x)': ['sin'],
    '2sin^2(x)': ['sin'],
    'sin^y(x)': ['sin'],
    'cos^2(x)+tan^2(x)': ['cos', 'tan'],
    'cos^2(x)+cos^2(y)': ['cos'],
    'sec^2(x) = 1': ['sec'],
    'sin^2(x)+1': ['sin'],
    'x^sin^y(x)': ['sin'],
    'sin^zsin(x)': ['sin'],
    'sin^y(x) (z)': ['sin'],
    'sin^2(x)+cos x+tan^2(x)': ['sin', 'tan'],
    'tan^2(x)*sin^2(x)': ['sin'],
    'x*(sin^2(x)-1)': ['sin'],
    '3 sin^2(x)': ['sin'],
    'sinh^2(x)': ['sinh'],
    'tan^2(x)+sin^y(x)': ['tan', 'sin'],
    # a power inside the exponent of another: the names come in the order of the text (the outer power is written first)
    'sin^(cos^y(x))^2(z)': ['sin', 'cos'],
}
# Texts that are not a power of a trigonometric function: the message must not be given.
NOT_REFUSED = ['2(x)', '2(x)+3', 'sin^y*(x)', 'sin^y+(x)', 'sin^y+1', 'sin^y', 'a^sin^2(x)', 'a^b^sin^2(x)', '(a+sin)^2(x)', 'sin^2(x)^2', 'sin^2(x)/2', 'sin^2(x)*y', 'sin(x)^2', 'sin(x)^-1', 'sin^2(x)/y', 'sin^(2)(x)', 'sin^2 (x)', 'sin^2*(x)', 'sin^2*x', 'x^2(y)', 'x^2*sin(x)',
               'sin(x^2)', 'sin x^2', 'sin[1]^2(x)', 'sin [1]^2(x)', 'sin[x]^2(x)', 'arcsin^2(x)', 'asin(x)^2', '(sin)^2(x)']
# The extended grammar (the native engine) reads all of these; the Python reader reads every one of them but the factorial, so they go through both
# (the Python reader answers a learner of a `cas: sympy` card).
EXTENDED_NOT_REFUSED = ['sin**2(x)', 'sin**y(x)', 'not sin^2(x)', 'not sin^y(x)', 'sin^y(x)(z)', 'sin^y(x)[1]', 'sin^y(x)^2', 'sin^y(x)!', 'sin^y(x)**2', 'sin^y(x) and z']
JS_ONLY = ['sin^y(x)!']
# Admitted by the modes that split a name into letters: the quotient or the power that follows the group binds it, so it is not a bare group
ADMITTED = {('sin^2(x)/y', 2), ('sin^2(x)/y', 5), ('sin^2(x)/y', 7), ('sin^2(x)^2', 2), ('sin^2(x)^2', 5), ('sin^2(x)^2', 7),
            # an index of the name is not a bare name: the power that follows it is a power of the indexed value
            *[(text, mode) for text in ('sin[1]^2(x)', 'sin [1]^2(x)', 'sin[x]^2(x)') for mode in (2, 5, 7)]}

JS = r"""
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 20000});
const api = context.module.exports(p.data);
process.stdout.write(JSON.stringify(p.cases.map(([text, mode]) => {
  const r = api.admitExpression(text, {insertstars: mode, extended: true});
  return [r.status, r.feedback || ''];
})));
"""


def python(text, mode):
    try:
        engine._parse_answer({'insertstars': mode, 'allowwords': []}, text, {}, {'prts': []})
        return 'admitted', ''
    except (expressions.InvalidAnswer, expressions.Unsupported) as error:
        return 'invalid', str(error)


@pytest.fixture(scope='module')
def results():
    assert shutil.which('node'), 'Node is required'
    package = resources.files('ctm_checkers.stack')
    cases = [(text, mode) for text in list(REFUSED) + NOT_REFUSED + EXTENDED_NOT_REFUSED + ['3 [1]', 'b/3 [1]', 'a^ -2b', ' 2b', 'sin^2(x)+cos x', 'cos x+sin^2(x)'] for mode in MODES]
    run = subprocess.run(['node', '-e', JS], capture_output=True, text=True, timeout=120, check=True,
                         input=json.dumps(dict(source=package.joinpath('admission.js').read_text(encoding='utf-8'),
                                               data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')), cases=cases)))
    javascript = dict(zip(cases, json.loads(run.stdout)))
    return {case: dict(js=javascript[case], py=python(*case)) for case in cases}


def sentence(names):
    return ' '.join(MESSAGE.format(name) for name in names)


@pytest.mark.parametrize('text', sorted(REFUSED))
@pytest.mark.parametrize('mode', MODES)
def test_a_power_of_a_trigonometric_function_is_refused_in_every_mode(results, text, mode):
    for language in ('js', 'py'):
        status, feedback = results[(text, mode)][language]
        assert status == 'invalid', (language, text, mode, feedback)
        assert sentence(REFUSED[text]) in feedback, (language, text, mode, feedback)


def test_the_message_comes_after_the_missing_stars_and_before_other_messages(results):
    for language in ('js', 'py'):
        feedback = results[('sin^2(x)', 0)][language][1]
        assert feedback.startswith('You seem to be missing * characters. Perhaps you meant to type sin^2*(x). You cannot take a power'), feedback
        assert results[('sin^2(x)', 1)][language][1].strip() == MESSAGE.format('sin'), (language, results[('sin^2(x)', 1)][language])


@pytest.mark.parametrize('text', NOT_REFUSED + EXTENDED_NOT_REFUSED)
@pytest.mark.parametrize('mode', MODES)
def test_other_texts_do_not_get_the_message(results, text, mode):
    for language in ('js',) if text in JS_ONLY else ('js', 'py'):
        status, feedback = results[(text, mode)][language]
        assert 'power of a trig function' not in feedback, (language, text, mode, feedback)
        if (text, mode) in ADMITTED:
            assert status == 'admitted', (language, text, mode, feedback)


@pytest.mark.parametrize('mode', MODES)
def test_python_and_javascript_agree_on_every_text(results, mode):
    for (text, m), both in results.items():
        if m == mode and text not in EXTENDED_NOT_REFUSED:
            assert both['js'][0] == both['py'][0], (text, mode, both)
            assert ' '.join(both['js'][1].split()) == ' '.join(both['py'][1].split()), (text, mode, both)


@pytest.mark.parametrize('mode', [1, 2, 4, 5, 6, 7])
def test_whitespace_before_a_sign_after_a_power_and_at_the_start_is_not_a_space_between_terms(results, mode):
    for language in ('js', 'py'):
        for text in ('a^ -2b', ' 2b'):
            status, feedback = results[(text, mode)][language]
            assert status == 'admitted', (language, text, mode, feedback)


@pytest.mark.parametrize('mode', MODES)
def test_the_message_is_before_the_message_about_a_space_after_a_trigonometric_function(results, mode):
    for language in ('js', 'py'):
        for text in ('sin^2(x)+cos x', 'cos x+sin^2(x)'):
            status, feedback = results[(text, mode)][language]
            assert status == 'invalid', (language, text, mode, feedback)
            assert 0 <= feedback.index('You cannot take a power of a trig function by writing sin^') < feedback.index('To apply a trig function to its arguments'), (language, text, mode, feedback)


@pytest.mark.parametrize('text, expression', [('3 [1]', '3_[1]'), ('b/3 [1]', 'b/3_[1]')])
@pytest.mark.parametrize('mode', MODES)
def test_whitespace_between_a_number_and_a_list_is_a_fixed_space(results, text, expression, mode):
    status, feedback = results[(text, mode)]['js']
    if mode in (0, 1, 2):
        assert status == 'invalid' and 'Illegal spaces found in expression ' + expression + '.' in feedback, (text, mode, status, feedback)
    elif mode in (3, 4, 5, 6, 7):
        assert status == 'admitted', (text, mode, status, feedback)
