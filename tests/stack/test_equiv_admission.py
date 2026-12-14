"""The lines of an equivalence reasoning input (`admitEquiv` of the shared admission) and the importer's `equiv` input.

The golden file holds the verdicts of STACK's own PHP class (stack_equiv_input: the rule Equivline, the input's filters, no CAS), produced by
`python tests/native/test_php_parity_equiv.py FILE` of ctm-stack. The shared admission is replayed from its source and from the browser bundle."""
import gzip
import json
import re
import shutil
import subprocess
from importlib import resources

import pytest

from ctm_checkers.stack.importer import EXTRA_OPTIONS, NATIVE_INPUT_TYPES, NATIVE_OPTIONS, UnsupportedQuestion, import_xml
from tests.conftest import ROOT

DATA = ROOT / 'tests/stack/data/php-equiv-admission.json.gz'
NODE = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
const bundled = {};
vm.runInNewContext(p.bundle, bundled, {timeout: 2000});
const run = a => p.cases.map(c => { const r = a.admitEquiv(c[0], {insertstars: c[1], comments: c[2], ...(c[3] || {})});
  return {status: r.status, feedback: r.feedback, lines: r.lines.map(l => ({index: l.index, kind: l.kind, status: l.status, canonical: l.canonical, feedback: l.feedback, raw: l.raw, tree: l.tree}))}; });
process.stdout.write(JSON.stringify([run(api), run(bundled.CTMCheckersStack.admission)]));
'''
MESSAGES = re.compile(r'(You seem to be missing|Illegal spaces|Forbidden)')


def normal(text):
    return ' '.join(text.split())


def run(cases):
    """[source results, bundle results] for [text, insertstars, comments] cases."""
    package = resources.files('ctm_checkers.stack')
    payload = dict(source=package.joinpath('admission.js').read_text(encoding='utf-8'),
                   data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')),
                   bundle=(ROOT / '_extensions/ctm-checkers/ctm-checkers-stack.js').read_text(encoding='utf-8'), cases=cases)
    out = subprocess.run(['node', '-e', NODE], input=json.dumps(payload), capture_output=True, text=True, timeout=120, check=True)
    source, bundle = json.loads(out.stdout)
    assert source == bundle, 'the browser bundle and the source of the admission differ'
    return source


@pytest.fixture(scope='module')
def golden():
    with gzip.open(DATA, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def lines(text, mode=5, comments=False, **options):
    return run([[text, mode, comments, options]])[0]


def test_node_is_there():
    assert shutil.which('node'), 'Node 22 or 24 is required'


def test_every_line_is_admitted_as_stack_admits_it(golden):
    assert golden['stack_commit'] == '33383047af39c204bf4442802a058f8b918b2b1b' and len(golden['rows']) > 3000
    results = run([[row[0], row[1], row[2]] for row in golden['rows']])
    different = []
    messages = 0
    for row, got in zip(golden['rows'], results):
        # each row is a single line: STACK's verdict is the native verdict
        assert len(got['lines']) == 1, row
        admitted = got['lines'][0]['status'] == 'admitted'
        if admitted != row[3]:
            different.append(row)
        elif not admitted and MESSAGES.match(row[4]) and not row[0].startswith('=') and got['lines'][0]['kind'] == 'expression' \
                and re.sub(r'\s', '', row[4]) != re.sub(r'\s', '', got['lines'][0]['feedback']):
            messages += 1
    assert not different, different[:5]
    assert messages <= len(golden['rows']) * .10


def test_the_lines_that_differ_on_purpose_are_refused_with_the_recorded_message(golden):
    assert len(golden['skipped']) > 100
    results = run([[row[0], row[1], row[2]] for row in golden['skipped']])
    for row, got in zip(golden['skipped'], results):
        line = got['lines'][0]
        # [line, mode, comments, STACK valid, STACK messages, native admitted, native message]
        assert (line['status'] == 'admitted') == row[5] and normal(line['feedback'] or '') == row[6], row
        # the native admission admits a line that STACK refuses only with insertstars, for an operator word left without its right-hand side
        # (`x and` is read as x*and); the power of a trigonometric function is refused here as it is by STACK
        assert row[3] or not row[5] or re.search(r'received "(and|or|nand|nor|xor|xnor|implies)"', row[4]), row


def test_a_blank_response_and_blank_lines():
    assert lines('')['status'] == 'blank' and lines('  \n\t\n ')['status'] == 'blank'
    got = lines('\n\n x=1 \n\n\n x=2\n')
    assert [l['raw'] for l in got['lines']] == ['x=1', 'x=2'] and [l['index'] for l in got['lines']] == [1, 2] and got['status'] == 'admitted'
    # spaces, tabs and carriage returns are trimmed (PHP's trim set); any control character, NUL and vertical tab included, refuses the response
    assert lines('\t\rx=1\r\n x=2 \t')['lines'][0]['raw'] == 'x=1'
    for control in ('\x00', '\x0b', '\x01', '\x7f'):
        assert lines('x=1' + control)['status'] == 'invalid', repr(control)


def test_comments_need_the_option_and_are_plain_text():
    refused = lines('x=1\n"by squaring"\nx=2')
    assert refused['status'] == 'invalid' and refused['lines'][1]['status'] == 'invalid'
    assert refused['lines'][1]['feedback'] == 'You are not permitted to use comments in this input type.  Please just work line by line.'
    allowed = lines('x=1\n"by squaring"\nx=2', comments=True)
    assert allowed['status'] == 'admitted' and allowed['lines'][1]['kind'] == 'comment' and allowed['lines'][1]['tree']['kind'] == 'string'
    # letters of other languages are fine; the characters that a TeX command needs, and a quote inside, are not
    assert lines('"Quadrat ergänzen: å æ ø"', comments=True)['status'] == 'admitted'
    for hostile in ['"a\\b"', '"x{y}"', '"$x$"', '"50%"', '"a_b"', '"a#b"', '"a^b"', '"a~b"', '"<b>"', '"a&b"', '"a"b"', '"' + 'a' * 201 + '"']:
        assert lines(hostile, comments=True)['status'] == 'invalid', hostile


def test_the_lines_of_a_hostile_response_are_refused():
    for hostile in [':lisp (x)', '?a', 'x=?', 'a:3', 'x=1;', 'x=y\\z', 'x`y', 'x@y', 'f(x)=?(x)', 'x=1\n:lisp (quit())', '"a" + :lisp(1)',
                    'x=' + '('*400 + 'x' + ')'*400, 'x' * 40000, 'x=1\n' * 300]:
        got = lines(hostile, comments=True)
        assert got['status'] == 'invalid', hostile
        assert all(l['tree'] is None for l in got['lines'] if l['status'] != 'admitted')


def test_a_tab_inside_a_line_refuses_that_line_and_a_tab_at_its_ends_is_trimmed():
    got = lines('x\t+1\nx+2')
    assert got['status'] == 'invalid'
    assert [l['status'] for l in got['lines']] == ['invalid', 'admitted']
    assert got['lines'][0]['feedback'] == 'CAS commands may not contain the following characters: \\t.'
    assert got['lines'][0]['tree'] is None
    trimmed = lines('\tx+1\t\n\ty+2')
    assert trimmed['status'] == 'admitted' and [l['raw'] for l in trimmed['lines']] == ['x+1', 'y+2']


def test_a_tab_in_a_comment_and_a_c1_control_or_no_break_space_refuse_only_their_line():
    got = lines('"a\tb"\nx+1', comments=True)
    assert [l['status'] for l in got['lines']] == ['invalid', 'admitted']
    assert got['lines'][0]['kind'] == 'comment' and got['lines'][0]['feedback'].startswith('A comment may hold letters')
    for char in ('\u0085', '\u0080', '\u009f', '\u00a0'):
        got = lines('x' + char + '+1\ny')
        assert got['status'] == 'invalid' and [l['status'] for l in got['lines']] == ['invalid', 'admitted'], char
        assert got['lines'][0]['feedback'].startswith('CAS commands may not contain the following characters'), char
        got = lines('"a' + char + 'b"\nx+1', comments=True)
        assert [l['status'] for l in got['lines']] == ['invalid', 'admitted'] and got['lines'][0]['kind'] == 'comment', char
    trailing = lines('x+1\u0085')
    assert trailing['lines'][0]['status'] == 'invalid', 'a C1 control at the end of a line is not trimmed'


def test_a_line_reads_let_a_leading_equals_and_plus_minus():
    got = lines('let a=2\n= x+3\nx=+-2\nx=1+-2\n+-x', mode=5)
    assert [l['kind'] for l in got['lines']] == ['let', 'prefixEquals', 'expression', 'expression', 'expression'] and got['status'] == 'admitted'
    assert got['lines'][2]['tree']['children'][1]['kind'] == 'unary' or '+-' in json.dumps(got['lines'][2]['tree'])
    for bad in ['let x', 'let 2=3', 'let x<2', 'let x=']:
        assert lines(bad)['status'] == 'invalid', bad
    # a `+-` is no operator outside an equivalence reasoning line (the plain admission has its own rules)
    assert run([['x', 5, False]])[0]['status'] == 'admitted'


def test_the_whitespace_after_a_leading_equals_is_kept_and_the_whitespace_before_a_line_is_not():
    # STACK trims the answer, so the whitespace at the start of a line is no whitespace that a star has seen; the space that follows the `=` of a line is
    # (STACK refuses `= 10h` and `= 3x` where it admits `10h` and `3x`, with insertstars 1 and 2: "Illegal spaces found")
    for mode in (1, 2):
        for text in ('= 10h', '= 3x', '=  2y'):
            got = lines(text, mode=mode)
            assert got['status'] == 'invalid' and 'Illegal spaces found' in got['feedback'], (text, mode, got['feedback'])
        for text in ('10h', '  3x', '=10h', '=3x', 'x=10h', 'x=3x'):
            assert lines(text, mode=mode)['status'] == 'admitted', (text, mode)
    assert lines('= 10h', mode=5)['status'] == 'admitted'


def test_the_plus_minus_operator_is_only_read_by_the_equivalence_admission():
    package = resources.files('ctm_checkers.stack')
    program = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
process.stdout.write(JSON.stringify(['x=+-2', 'x+-2', 'x-+2'].map(t => api.admitExpression(t, {insertstars: 5, extended: true}).status)));
'''
    out = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=60, check=True, input=json.dumps(dict(
        source=package.joinpath('admission.js').read_text(encoding='utf-8'), data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')))))
    # outside the equivalence admission `+-` is refused as before (the plain admission asks for explicit alternatives), and `-+` is two signs
    assert json.loads(out.stdout) == ['unsupported', 'unsupported', 'admitted']


def test_the_names_of_the_question_are_passed_to_every_line():
    # a variable of the question's own code and a forbidden word act on every line as they do for an algebraic input
    assert lines('x=k+1', authorNames=['k'])['status'] == 'invalid'
    assert lines('x=k+1')['status'] == 'admitted'
    got = lines('x=1\ny=a+1', forbiddenWords=['a'])
    assert [l['status'] for l in got['lines']] == ['admitted', 'invalid'] and 'Forbidden variable or constant: a' in got['lines'][1]['feedback']
    assert lines('y=a+1')['status'] == 'admitted'


def test_the_equivalence_reading_of_plus_minus_does_not_stay_on_for_the_next_answer():
    # one admission object serves every answer of a page: after an equivalence line the plain admission refuses `+-` again
    package = resources.files('ctm_checkers.stack')
    program = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
const before = api.admitExpression('x=+-2', {insertstars: 5, extended: true}).status;
const during = api.admitEquiv('x=+-2', {insertstars: 5}).status;
const after = api.admitExpression('x=+-2', {insertstars: 5, extended: true}).status;
let thrown = 'none';
try { api.admitEquiv('x=1', {insertstars: 99}); } catch (error) { thrown = error.name; }
const afterError = api.admitExpression('x=+-2', {insertstars: 5, extended: true}).status;
process.stdout.write(JSON.stringify([before, during, after, thrown, afterError]));
'''
    out = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=60, check=True, input=json.dumps(dict(
        source=package.joinpath('admission.js').read_text(encoding='utf-8'), data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')))))
    assert json.loads(out.stdout) == ['unsupported', 'admitted', 'unsupported', 'TypeError', 'unsupported']


def test_a_line_that_is_too_long_or_a_response_with_too_many_lines_is_refused():
    assert lines('x=' + '1' * 40000)['feedback'] == 'Your input is longer than permitted by STACK.'
    assert lines('\n'.join(['x=1'] * 201))['status'] == 'invalid' and lines('\n'.join(['x=1'] * 200))['status'] == 'admitted'


BASE = (ROOT / 'examples/stack/probes/crash.xml').read_text()


def question(options='', kind='equiv'):
    return BASE.replace('<type>algebraic</type><tans>ta</tans>', f'<type>{kind}</type><tans>ta</tans>' + (f'<options>{options}</options>' if options else ''), 1)


def test_the_native_importer_reads_the_equiv_input_and_the_sympy_importer_does_not():
    assert 'equiv' in NATIVE_INPUT_TYPES
    assert import_xml(question(), native=True)[0]['inputs'][0]['type'] == 'equiv'
    with pytest.raises(UnsupportedQuestion):
        import_xml(question())


def test_the_equiv_input_reads_its_own_options_and_names_the_others():
    # stack_equiv_input::$extraoptions (equiv.class.php)
    assert set(EXTRA_OPTIONS['equiv']) == {'hideanswer', 'allowempty', 'nounits', 'hideequiv', 'hidedomain', 'firstline', 'comments', 'assume_pos',
                                           'assume_real', 'calculus', 'consolidatesubscripts', 'checkvars', 'align', 'monospace', 'manualgraded'}
    for option in ('hideanswer', 'allowempty', 'hideequiv', 'hidedomain', 'firstline', 'comments', 'assume_pos', 'assume_real', 'calculus',
                   'checkvars:1', 'align:right', 'monospace', 'nounits'):
        name = option.split(':')[0]
        assert name in NATIVE_OPTIONS['equiv'], name
        kept = import_xml(question(options=option), native=True)[0]['inputs'][0].get('inputoptions', {})
        assert name in kept, (option, kept)
    assert import_xml(question(options='firstline,comments'), native=True)[0]['inputs'][0]['inputoptions'] == {'firstline': True, 'comments': True}
    for option in ('simp', 'validator:foo', 'consolidatesubscripts', 'manualgraded:true'):
        with pytest.raises(UnsupportedQuestion, match=option.split(':')[0]):
            import_xml(question(options=option), native=True)
    with pytest.raises(UnsupportedQuestion, match='does not support the option'):
        import_xml(question(options='negpow'), native=True)


QUOTED_MESSAGE = 'A text in quotes is a comment, and a comment is a line of its own: it cannot be part of an expression.'


@pytest.mark.parametrize('mode', [0, 5])
@pytest.mark.parametrize('comments', [False, True])
def test_a_text_in_quotes_is_only_a_comment_on_a_line_of_its_own(mode, comments):
    # inside an expression, a `let`, a `=` line or after a comment's quote: no mathematics, and the CAS cannot grade it
    for bad in ['x+"ab"=0', '"a"+1', 'x="a"', 'let x="a"', '= "a"+x', '"a"=1', 'f("a")', '(x+"q")^2=1', 'x="a" or x=1', '= x+"b"']:
        got = lines(bad, mode=mode, comments=comments)
        assert got['status'] == 'invalid', bad
        assert got['lines'][0]['tree'] is None and got['lines'][0]['canonical'] is None
        if bad[0] != '"' or comments:
            assert got['lines'][0]['feedback'] == QUOTED_MESSAGE, (bad, got['lines'][0]['feedback'])
    # a comment on a line of its own is as before
    assert lines('x=1\n"so"\nx=2', mode=mode, comments=True)['status'] == 'admitted'


@pytest.mark.parametrize('mode', [0, 5])
def test_a_number_in_scientific_notation_is_refused_where_stack_refuses_it(mode):
    for bad in ['1e10', '1E10', 'x=1e10', '1.5e3', '2.5E-2', 'x*1e3=2', '1e-3', 'let x=1e10', '= 2e5', '(x+1e2)^2=0', '1.5E-3+x']:
        got = lines(bad, mode=mode)
        assert got['status'] == 'invalid', bad
        assert got['lines'][0]['feedback'].startswith('Forbidden function: displaysci.'), (bad, got['lines'][0]['feedback'])
    # names that look like it, and ordinary decimals, are not numbers in scientific notation
    for good in ['e10', 'x+e2', '0.5', '1.25', 'x=10', 'e^x', '2*e']:
        assert lines(good, mode=mode)['status'] == 'admitted', good


@pytest.mark.parametrize('mode', [0, 5])
def test_a_let_line_cannot_follow_a_leading_equals(mode):
    for bad in ['= let x=1', '=let y = 2', '=  let x=1', '= LET x=1', '=\tlet x=1']:
        got = lines(bad, mode=mode)
        assert got['status'] == 'invalid', bad
        assert 'starts with =' in got['lines'][0]['feedback'], (bad, got['lines'][0]['feedback'])
    # a name that only begins with let is a name; a `let` of its own is as before
    assert lines('= let1+1', mode=mode)['status'] == 'admitted'
    assert lines('let x=1\n= x+1', mode=mode)['status'] == 'admitted'


STRING_CALL = 'The function %s makes a text, and a text is a comment: it cannot be part of an expression.'
# The functions of Maxima's string library that a student may call in STACK's security map (function 's'), and the others that give a text back.
STUDENT_STRING_FUNCTIONS = ['ascii', 'charat', 'charlist', 'sinvertcase', 'smake', 'sinsert', 'substring', 'supcase']


def test_the_string_functions_that_a_student_may_call_are_the_ones_the_admission_refuses():
    # the list is of the functions of the library (the security map has no return types): every one of them that the map lets a student call is refused
    # with its own message, whichever of the three lines the call is in, and the others are refused as functions that a student may not call
    data = json.loads(resources.files('ctm_checkers.stack').joinpath('admission-data.json').read_text(encoding='utf-8'))
    callable_names = set(data['CALLABLE'])
    assert set(STUDENT_STRING_FUNCTIONS) <= callable_names, 'the map no longer lets a student call one of them: update the list of this test'
    for name in STUDENT_STRING_FUNCTIONS:
        for line in ['x+%s(65)=0', '%s(65)', 'x=%s(92)', '= %s(65)+x', 'let x=%s(65)', 'sin(%s(65))=0']:
            got = lines(line.replace('%s', name))
            assert got['status'] == 'invalid', (name, line)
            assert got['lines'][0]['feedback'] == STRING_CALL % name, (name, line, got['lines'][0]['feedback'])
            assert got['lines'][0]['tree'] is None and got['lines'][0]['canonical'] is None
    for name in ['sconcat', 'sdowncase', 'simplode', 'ssubst', 'string', 'concat', 'tex1', 'printf']:
        assert lines('x+%s(y)=0' % name)['status'] == 'invalid', name


def test_the_calls_of_the_review_are_refused_in_every_mode_and_with_comments_off_or_on():
    for mode in [0, 5]:
        for comments in [False, True]:
            for line in ['x+ascii(65)=0', 'ascii(65)', 'x=ascii(92)', 'ascii(123)=ascii(125)']:
                got = lines('x^2-5*x+6=0\n' + line, mode=mode, comments=comments)
                assert got['status'] == 'invalid' and got['lines'][1]['status'] == 'invalid', (line, mode, comments)
                assert got['lines'][1]['feedback'] == STRING_CALL % 'ascii'
    # names and calls that make no text are as before
    for good in ['x+cint(y)=0', 'slength(y)', 'x=sposition(a,b)', 'f(x)=sin(x)']:
        assert lines(good)['status'] == 'admitted', good
