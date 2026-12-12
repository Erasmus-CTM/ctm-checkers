"""STACK PHP parity, batch 8: the units input in the learner's grammar (`admitExpression` with `units: true`), the importer's units input and the
units answer tests.

The expected rows of the golden file come from STACK's own PHP classes at the pinned commit (stack_units_input with a units security, filters 210,
402, 403, 410 and 998, no CAS), produced with tests/native/oracle/inputs.php of ctm-stack. Rows on which the shared parser is known to say more than
STACK (the security messages that STACK's filter 998 leaves out of a product that a fixed space marked invalid, when the mode does not accept
spaces) and the answers that STACK accepts and the grammar of the engine refuses (a lexer difference) are listed apart, under `skipped`, with
what the native admission said: a row there is never one that the native admission accepts and STACK refuses. The file is produced by
`python tests/native/test_php_parity_units.py FILE` of ctm-stack."""
import gzip
import json
import shutil
import subprocess
from importlib import resources

import pytest

from ctm_checkers.stack import stack_units_data
from ctm_checkers.stack.importer import EXTRA_OPTIONS, NATIVE_INPUT_TYPES, NATIVE_OPTIONS, NATIVE_TESTS, TESTS, UnsupportedQuestion, import_xml
from tests.conftest import ROOT

DATA = ROOT / 'tests/stack/data/php-units-admission.json.gz'
NODE = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
const bundled = {};
vm.runInNewContext(p.bundle, bundled, {timeout: 2000});
const run = a => p.cases.map(c => { const r = a.admitExpression(c[0], {insertstars: c[1], units: true, xMultiplication: true, extended: c[2] !== false}); return [r.status === 'admitted', r.status === 'admitted' ? (r.notice || '') : r.feedback]; });
process.stdout.write(JSON.stringify([run(api), run(bundled.CTMCheckersStack.admission)]));
'''


def normal(text):
    return ' '.join(text.split())


def run(cases):
    package = resources.files('ctm_checkers.stack')
    payload = dict(source=package.joinpath('admission.js').read_text(encoding='utf-8'),
                   data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')),
                   bundle=(ROOT / '_extensions/ctm-checkers/ctm-checkers-stack.js').read_text(encoding='utf-8'), cases=cases)
    out = subprocess.run(['node', '-e', NODE], input=json.dumps(payload), capture_output=True, text=True, timeout=120, check=True)
    return json.loads(out.stdout)


@pytest.fixture(scope='module')
def golden():
    with gzip.open(DATA, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def test_the_units_of_a_units_input_are_those_of_stack():
    # stack/utils.class.php and stack/cas/casstring.units.class.php, read by tools/stack_native/stack_input_data.py (checked there with --check)
    assert len(stack_units_data.PREFIXES) == 20 and len(stack_units_data.UNITS) == 43 and len(stack_units_data.NON_PREFIX_UNITS) == 28
    assert {'m', 's', 'N', 'Pa', 'mol', 'Hz'} <= set(stack_units_data.UNITS) | set(stack_units_data.NON_PREFIX_UNITS)
    assert stack_units_data.SYNONYMS['Hz'] and 'mol' in stack_units_data.SYNONYMS


def test_the_admission_of_a_units_answer_is_what_stack_says(golden):
    assert shutil.which('node'), 'Node 22 or 24 is required'
    assert golden['stack_commit'] == '33383047af39c204bf4442802a058f8b918b2b1b' and len(golden['rows']) > 3000
    # the message of a valid answer is compared too (the filter 210 and the name x10: the answer is valid and carries the message as `notice`)
    assert any(row[2] and row[3] for row in golden['rows'])
    for outcome in run([row[:2] for row in golden['rows']]):
        for row, (valid, feedback) in zip(golden['rows'], outcome):
            assert (valid, normal(feedback)) == (row[2], row[3]), row


def test_a_name_that_ends_in_digits_before_a_decimal_point_is_refused_in_every_mode_and_every_input():
    # A rule of every input (the cases run with units here; the plain parser has the same code): the name x2 followed by the number .5 is no decimal number.
    # The modes that do not insert stars (0 and 3) say what STACK says: the missing star, with the suggestion. The modes that insert stars (1, 2, 4 and 5)
    # refuse it with the trailing text, where STACK accepts it: a verdict difference that the documents list.
    texts = ['x2.5', 'a1.5b', 'f1.5(x)', 'x2.5*y']
    suggestion = {'x2.5': 'x2*.5', 'a1.5b': 'a1*.5*b', 'f1.5(x)': 'f1*.5*(x)', 'x2.5*y': 'x2*.5*y'}
    modes = (0, 1, 2, 3, 4, 5)
    for outcome in run([[text, mode] for text in texts for mode in modes])[:1]:
        for (valid, feedback), (text, mode) in zip(outcome, [(text, mode) for text in texts for mode in modes]):
            assert not valid, (text, mode)
            if mode in (0, 3):
                assert normal(feedback).startswith('You seem to be missing * characters. Perhaps you meant to type ' + suggestion[text] + '.'), (text, mode, feedback)
            else:
                assert normal(feedback) == 'Unexpected trailing text', (text, mode, feedback)
    # the rows of the golden file agree: the messages of the modes 0 and 3 are compared with STACK's own
    assert any(row[1] == 0 and not row[2] and 'kPa2*.50*0' in row[3] for row in golden_rows())


def golden_rows():
    with gzip.open(DATA, 'rt', encoding='utf-8') as stream:
        return json.load(stream)['rows']


def test_the_rows_that_the_golden_file_skips_are_only_those_that_stack_accepts_or_that_both_refuse(golden):
    # [answer, mode, STACK valid, STACK messages, native message]: the native admission refuses every one of them and never accepts what STACK refuses
    assert len(golden['skipped']) > 50
    for outcome in run([row[:2] + [False] for row in golden['skipped']]):
        for row, (valid, feedback) in zip(golden['skipped'], outcome):
            assert not valid and normal(feedback) == row[4], row


def test_units_are_readable_only_in_a_units_context():
    assert shutil.which('node')
    package = resources.files('ctm_checkers.stack')
    program = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
const answer = (text, options) => api.admitExpression(text, {insertstars: 0, extended: true, ...options}).status;
process.stdout.write(JSON.stringify({plain: answer('9.81*mol/s', {}), units: answer('9.81*mol/s', {units: true}),
  unknown: answer('9.81*mol/foo', {units: true}), x: api.admitExpression('3 x 10^2 m', {insertstars: 5, units: true, xMultiplication: true}).feedback}));
'''
    out = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=60, check=True, input=json.dumps(dict(
        source=package.joinpath('admission.js').read_text(encoding='utf-8'), data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')))))
    seen = json.loads(out.stdout)
    assert seen['plain'] != 'admitted' and seen['units'] == 'admitted' and seen['unknown'] != 'admitted'
    assert 'multiplication sign' in seen['x']


BASE = (ROOT / 'examples/stack/probes/crash.xml').read_text()


def question(kind='units', options='', test='SameType'):
    text = BASE.replace('<type>algebraic</type><tans>ta</tans>', f'<type>{kind}</type><tans>ta</tans>' + (f'<options>{options}</options>' if options else ''), 1)
    return text.replace('<answertest>SameType</answertest>', f'<answertest>{test}</answertest>')


def test_the_native_importer_reads_the_units_input_and_the_sympy_importer_does_not():
    assert 'units' in NATIVE_INPUT_TYPES
    assert import_xml(question(), native=True)[0]['inputs'][0]['type'] == 'units'
    with pytest.raises(UnsupportedQuestion):
        import_xml(question())


def test_the_units_input_reads_its_own_options_and_names_the_others():
    # stack_units_input::$extraoptions (units.class.php)
    assert set(EXTRA_OPTIONS['units']) == {'hideanswer', 'allowempty', 'simp', 'negpow', 'mindp', 'maxdp', 'minsf', 'maxsf', 'align',
                                           'consolidatesubscripts', 'validator', 'feedback', 'monospace', 'manualgraded'}
    for option in ('negpow', 'mindp:2', 'maxdp:3', 'minsf:3', 'maxsf:4', 'align:right', 'monospace', 'hideanswer'):
        name = option.split(':')[0]
        assert name in NATIVE_OPTIONS['units']
        kept = import_xml(question(options=option), native=True)[0]['inputs'][0].get('inputoptions', {})
        assert name in kept, (option, kept)
    assert import_xml(question(options='negpow'), native=True)[0]['inputs'][0]['inputoptions']['negpow'] is True
    for option in ('simp', 'validator:foo', 'feedback:foo', 'consolidatesubscripts', 'manualgraded:true'):
        with pytest.raises(UnsupportedQuestion, match=option.split(':')[0]):
            import_xml(question(options=option), native=True)
    with pytest.raises(UnsupportedQuestion, match='does not support the option'):
        import_xml(question(options='nounits'), native=True)


@pytest.mark.parametrize('test', ['Units', 'UnitsStrict', 'UnitsAbsolute', 'UnitsStrictAbsolute', 'UnitsRelative', 'UnitsStrictRelative'])
def test_the_units_answer_tests_are_native_tests(test):
    assert test in NATIVE_TESTS and test not in TESTS
    # a response tree node that names the test is accepted by the native importer and refused by the SymPy one
    xml = question('algebraic', test=test)
    assert import_xml(xml, native=True)[0]['prts']
    with pytest.raises(UnsupportedQuestion):
        import_xml(xml)


def test_a_free_text_that_is_graded_by_hand_tells_the_author_how_to_have_it_graded_automatically():
    for options, implicit in (('', True), ('manualgraded:true', False)):
        with pytest.raises(UnsupportedQuestion) as caught:
            import_xml(question('freetext', options), native=True)
        message = str(caught.value)
        assert "input option 'manualgraded' is unsupported for freetext inputs" in message
        assert 'manualgraded:false' in message and ('the default of this input type' in message) == implicit
    with pytest.raises(UnsupportedQuestion) as caught:
        import_xml(question('algebraic', 'manualgraded:true'), native=True)
    assert 'manualgraded:false' in str(caught.value)


def test_forbidden_and_allowed_words_question_names_and_a_unit_in_the_answer():
    # The verdicts of the admission for a unit in the answer of a units input (compared with the reference classes by ctm-stack's test_php_parity_units.py):
    # a word that the input forbids is refused, a word that it allows is read, the names that the question defines are given and the unit is read, and with
    # `units: false` (the option `nounits`) a unit is a name like another.
    assert shutil.which('node')
    package = resources.files('ctm_checkers.stack')
    program = r'''
const fs = require('node:fs'), vm = require('node:vm');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {module: {exports: {}}};
vm.runInNewContext(p.source, context, {timeout: 2000});
const api = context.module.exports(p.data);
process.stdout.write(JSON.stringify(p.cases.map(([text, options]) => { const r = api.admitExpression(text, {insertstars: 0, ...options}); return [r.status === 'admitted', r.feedback]; })));
'''
    forbid = {'units': True, 'forbiddenWords': ['m', 'kg', 'Hz']}
    cases = [(text, forbid) for text in ('m', '3*m', 'km', '3*km', 'kg', 's', 'mol', 'Hz')]
    cases += [(text, {'units': True, 'allowedWords': ['m']}) for text in ('m', '3*m', 'km')]
    cases += [(text, {'units': True, 'questionVariables': ['m', 'km', 's'], 'authorNames': ['m', 'km', 's']}) for text in ('m', '3*km', 's', 'kg')]
    cases += [(text, {'units': False}) for text in ('mol', 'm', 'Hz', 'kg')]
    out = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=60, check=True, input=json.dumps(dict(
        source=package.joinpath('admission.js').read_text(encoding='utf-8'), data=json.loads(package.joinpath('admission-data.json').read_text(encoding='utf-8')),
        cases=cases)))
    seen = [(valid, normal(feedback)) for valid, feedback in json.loads(out.stdout)]
    refused = lambda word: (False, 'Forbidden variable or constant: %s.' % word)
    assert seen == [refused('m'), refused('m'), (True, ''), (True, ''), refused('kg'), (True, ''), (True, ''), refused('Hz'),
                    (True, ''), (True, ''), (True, ''),
                    (True, ''), (True, ''), (True, ''), (True, ''),
                    refused('mol'), (True, ''), (True, ''), (True, '')], seen
