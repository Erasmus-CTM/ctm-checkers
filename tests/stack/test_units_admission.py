"""STACK PHP parity, batch 8: the units input in the learner's grammar (`admitExpression` with `units: true`), the importer's units input and the
units answer tests.

The expected rows of the golden file come from STACK's own PHP classes at the pinned commit (stack_units_input with a units security, filters 210,
402, 403, 410 and 998, no CAS), produced with tests/native/oracle/inputs.php of ctm-stack. Rows on which the shared parser is known to say more than
STACK (the security messages that STACK's filter 998 leaves out of a product that a fixed space marked invalid, when the mode does not accept
spaces) are not in the file."""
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
const run = a => p.cases.map(c => { const r = a.admitExpression(c[0], {insertstars: c[1], units: true, xMultiplication: true, extended: true}); return [r.status === 'admitted', r.status === 'admitted' ? '' : r.feedback]; });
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
    assert golden['stack_commit'] == '33383047af39c204bf4442802a058f8b918b2b1b' and len(golden['rows']) > 1500
    for outcome in run([row[:2] for row in golden['rows']]):
        for row, (valid, feedback) in zip(golden['rows'], outcome):
            assert (valid, normal(feedback)) == (row[2], row[3]), row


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
