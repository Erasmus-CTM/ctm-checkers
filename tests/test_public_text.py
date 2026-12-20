"""Public text says what the code and its test data do, not which review led to a change.

Every text file that Git tracks is read: code, tests, documentation, examples, workflows and the generated
extension folder. A file fails when it names the formal review that a finding came from (WORD below) or a
finding label: a letter F, N or P with two digits in brackets, or MATH-, PY-, OI- or F- followed by digits.
The earlier grading changes of the STACK engine keep their names (CHANGELOG.md, docs/goldens.md and the golden
tables use them), so those are not matched.

Not read: the history (CHANGELOG.md), files that are not UTF-8 text (wheels, compressed tables, images), and
COPIES, data copied byte for byte from another project at a pinned commit and checked against it elsewhere.
The one folder name of another repository that the provenance of the probes needs is allowed as written.
"""
import re
import subprocess

from tests.conftest import ROOT

WORD = 'au' 'dit'   # spelled in two parts, so that this file passes its own check
FORBIDDEN = (
    re.compile(r'\b' + WORD + r'\b', re.IGNORECASE),
    re.compile(r'\((?:F|N|P)\d{2}\)'),
    re.compile(r'\b(?:MATH|PY|OI)-\d+\b|\bF-\d{2,}\b'),
)
HISTORY = {'CHANGELOG.md'}
# stack-sympy's port regression cases at its pin, byte for byte (tests/test_golden_tables.py compares them).
COPIES = {'tests/stack/port_regressions/fixtures.json'}
# Where the probes of examples/stack/probes and the golden table stack/probes come from: a folder of
# ctm-assessment at a pinned commit (examples/stack/probes/README.md, tests/golden/PROVENANCE.md).
ALLOWED = ('docs/consolidation/stack-sympy-' + WORD + '-2026-10',)


def findings(text):
    for allowed in ALLOWED:
        text = text.replace(allowed, '')
    matches = sorted((match for pattern in FORBIDDEN for match in pattern.finditer(text)), key=lambda match: match.start())
    return [(text.count('\n', 0, match.start()) + 1, match.group(0)) for match in matches]


def tracked_texts():
    names = subprocess.check_output(['git', '-C', str(ROOT), 'ls-files', '-z'], text=True).split('\0')
    for name in names:
        if not name or name in HISTORY or name in COPIES:
            continue
        data = (ROOT / name).read_bytes()
        if b'\0' in data:
            continue
        try:
            yield name, data.decode('utf-8')
        except UnicodeDecodeError:
            continue


def test_tracked_text_names_no_review_and_no_finding_label():
    found = [f'{name}:{line}: {word}' for name, text in tracked_texts() for line, word in findings(text)]
    assert found == []


def test_the_check_finds_the_word_and_the_labels_and_allows_the_pinned_folder():
    label, other = '(%s%02d)' % ('N', 0), '%s-%d' % ('MATH', 0)   # numbers that name no finding, built from parts as WORD
    assert findings(f'An {WORD.capitalize()} found it {label}.\nSee {other}.') == [
        (1, WORD.capitalize()), (1, label), (2, other)]
    assert findings('docs/consolidation/stack-sympy-' + WORD + '-2026-10/probes/q') == []
    assert findings(f'{WORD}s, {WORD}ory, port_{WORD}, F(05), P1, N-1, MATH-x') == []
    assert ROOT.joinpath(*next(iter(COPIES)).split('/')).is_file()
