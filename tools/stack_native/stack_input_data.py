"""Writes src/ctm_checkers/stack/stack_data.py, the data of STACK's own input
rules that ctm_checkers.stack.student_input applies to students' answers
(since ctm-checkers 0.6.0), and its sibling modules, from a STACK checkout
(the commit of native-stack.yml).

    python tools/stack_native/stack_input_data.py --stack-source STACK          # write it
    python tools/stack_native/stack_input_data.py --stack-source STACK --check  # it is current (CI)

From STACK's stack/cas/security-map.json (cassecurity.class.php):
the identifiers a student may read (security "s" as a variable or a
constant), those nobody may read ("f", keywords and operators), those a
student may call, the function names of up to two letters (which a student
may not use as variables), the trigonometric functions, the globally
forbidden variables, and the spellings of each identifier by its lower case
(for STACK's "Input is case sensitive" messages: the identifiers of each kind); from
stack/maximaparser/unicode/symbols-stack.json and letters-stack.json: the
characters STACK replaces before it parses an answer, in its order.

This script is part of ctm-checkers, AGPL-3.0-or-later. The modules it writes
hold STACK's data (copyright and the pin in the header of each module and in
NOTICE) and are licensed AGPL-3.0-or-later AND GPL-3.0-or-later.
"""
import argparse
import json
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / 'src' / 'ctm_checkers' / 'stack' / 'stack_data.py'
PROTECTED_TARGET = ROOT / 'src' / 'ctm_checkers' / 'stack' / 'stack_protected_data.py'
FORBIDDEN_TARGET = ROOT / 'src' / 'ctm_checkers' / 'stack' / 'stack_forbidden_data.py'
UNITS_TARGET = ROOT / 'src' / 'ctm_checkers' / 'stack' / 'stack_units_data.py'


def commit_of(source):
    result = subprocess.run(['git', '-C', str(source), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else 'unknown'


def literal(value, indent='    '):
    """A Python literal with one entry per line (stable diffs)."""
    if isinstance(value, (list, tuple)):
        return '(\n' + ''.join(f'{indent}{item!r},\n' for item in value) + ')'
    if isinstance(value, dict):
        return '{\n' + ''.join(f'{indent}{key!r}: {item!r},\n' for key, item in value.items()) + '}'
    raise TypeError(value)


def php_array(text, name):
    """The rows of the static array `$name` of stack_cas_casstring_units (stack/cas/casstring.units.class.php): the strings of each row, or for
    a row `'key' => [...]` the pair (key, strings). The arrays hold single-quoted strings and nothing else."""
    found = re.search(r'private static \$' + name + r' = \[(.*?)\n    \];', text, re.S)
    if not found:
        raise ValueError('stack_cas_casstring_units has no array ' + name)
    body = re.sub(r'^\s*//.*$', '', found.group(1), flags=re.M)
    string = r"'((?:[^'\\]|\\.)*)'"
    rows = []
    for row in re.finditer(r"(?:" + string + r"\s*=>\s*)?\[([^\[\]]*)\]", body):
        items = [re.sub(r"\\(['\\])", r'\1', item) for item in re.findall(string, row.group(2))]
        rows.append((re.sub(r"\\(['\\])", r'\1', row.group(1)), items) if row.group(1) is not None else items)
    return rows


def units_data(source):
    """The units that STACK's input rules know (stack_cas_casstring_units: the prefixes, the units that take one, the units that do not, and the
    synonyms that students are likely to use), from the PHP source."""
    text = (source / 'stack' / 'cas' / 'casstring.units.class.php').read_text(encoding='utf-8')
    prefixes = [row[0] for row in php_array(text, 'supportedprefix')]
    units = [row[0] for row in php_array(text, 'supportedunits')]
    plain = [row[0] for row in php_array(text, 'nonprefixunits')]
    synonyms = {key: items for key, items in php_array(text, 'unitsynonyms')}
    return prefixes, units, plain, synonyms


def generate(source):
    security = json.loads((source / 'stack' / 'cas' / 'security-map.json').read_text(encoding='utf-8'))
    unicode = source / 'stack' / 'maximaparser' / 'unicode'
    symbols = json.loads((unicode / 'symbols-stack.json').read_text(encoding='utf-8'))
    letters = json.loads((unicode / 'letters-stack.json').read_text(encoding='utf-8'))

    def level(entry):   # cassecurity::is_allowed_to_read: a constant's security overrides a variable's
        found = '-'
        if 'variable' in entry:
            found = entry['variable']
        if 'constant' in entry:
            found = entry['constant']
        return found

    readable = sorted(k for k, v in security.items() if level(v) == 's')
    unreadable = sorted(k for k, v in security.items() if level(v) == 'f'
                        or (('keyword' in v or 'operator' in v) and 'specialallowvariable' not in v))
    callable_ = sorted(k for k, v in security.items() if v.get('function') == 's')
    forbidden_functions = sorted(k for k, v in security.items() if v.get('function') == 'f')
    short_functions = sorted(k for k, v in security.items() if 'function' in v and len(k) <= 2)
    trig = sorted(k for k, v in security.items() if v.get('trigfun'))
    globally_forbidden = sorted(k for k, v in security.items() if v.get('globalyforbiddenvariable'))
    # get_case_variants: the identifiers of a kind, in the map's order (their spellings by lower case).
    variables = [k for k, v in security.items() if 'variable' in v or 'constant' in v]
    functions = [k for k, v in security.items() if 'function' in v]
    # get_protected_identifiers: the identifiers with the feature at any level but "f" (the filters that split names).
    protected_variables = sorted(k for k, v in security.items()
                                 if v.get('variable', 'f') != 'f' or v.get('constant', 'f') != 'f')
    protected_functions = sorted(k for k, v in security.items() if v.get('function', 'f') != 'f')
    replacements = list(symbols.items()) + list(letters.items())
    commit = commit_of(source)
    parts = [
        '# SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later',
        '"""STACK\'s data for its input rules.',
        '',
        'This is data of STACK (https://github.com/maths/moodle-qtype_stack), commit ' + commit[:12] + ':',
        'stack/cas/security-map.json, stack/maximaparser/unicode/symbols-stack.json and',
        'letters-stack.json, changed into Python literals (sorted, one entry a line) by',
        'tools/stack_native/stack_input_data.py of ctm-checkers (first generated on 21 October',
        '2026); do not edit.',
        '',
        'Copyright of STACK: the University of Edinburgh (Chris Sangwin and others), Aalto',
        'University and the other contributors named in STACK\'s doc/en/About/Credits.md.',
        'STACK\'s Readme says: "The STACK source code is Licensed under the GNU General Public,',
        'License Version 3." (the JSON files carry no header of their own); the text is in the',
        'STACK wheel, ctm_checkers_stack-*.dist-info/licenses/GPL-3.0-STACK.txt, and in the',
        'repository, tests/stack/native_compliance/COPYING.txt.',
        '',
        'This module is part of ctm-checkers and holds data of STACK. It is licensed',
        'AGPL-3.0-or-later AND GPL-3.0-or-later: the terms of both licences apply (LICENSE and',
        'the GPL text named above). NOTICE lists the STACK files it comes from."""',
        '',
        f'STACK_COMMIT = {commit!r}',
        '',
        '# Identifiers a student may use as variables or constants (security "s").',
        f'READABLE = frozenset({literal(readable)})',
        '',
        '# Identifiers nobody may use as variables (security "f"; keywords and operators).',
        f'UNREADABLE = frozenset({literal(unreadable)})',
        '',
        '# Functions a student may call (security "s").',
        f'CALLABLE = frozenset({literal(callable_)})',
        '',
        '# Function names of one or two letters: not variables a student may use.',
        f'SHORT_FUNCTIONS = frozenset({literal(short_functions)})',
        '',
        '# Trigonometric functions (STACK\'s feature "trigfun").',
        f'TRIG_FUNCTIONS = frozenset({literal(trig)})',
        '',
        '# Variables nobody may use ("globalyforbiddenvariable").',
        f'GLOBALLY_FORBIDDEN = frozenset({literal(globally_forbidden)})',
        '',
        '# The variables and constants, and the functions, in the map\'s order (get_case_variants).',
        f'VARIABLES = {literal(variables)}',
        f'FUNCTIONS = {literal(functions)}',
        '',
        '# Characters STACK replaces in an answer before it parses it, in its order (symbols, then letters).',
        f'REPLACEMENTS = {literal(replacements)}',
        '',
    ]
    text = '\n'.join(parts)
    # The check of the 4.14 migration (check_reference_migration.py) compares the data of stack_data.py with its earlier data:
    # the identifiers that the star filters do not split are in a module of their own.
    header = '\n'.join(parts[:parts.index('STACK_COMMIT = ' + repr(commit))]).replace("STACK's data for its input rules.", "STACK's data for its filters that insert stars.", 1)
    protected = '\n'.join([header, f'STACK_COMMIT = {commit!r}', '',
        '# The variables, constants and functions the filters that insert stars do not split (get_protected_identifiers).',
        f'PROTECTED_VARIABLES = frozenset({literal(protected_variables)})',
        f'PROTECTED_FUNCTIONS = frozenset({literal(protected_functions)})', ''])
    forbidden = '\n'.join([header.replace("STACK's data for its filters that insert stars.", "STACK's data for the functions nobody may call.", 1),
        f'STACK_COMMIT = {commit!r}', '',
        '# Functions nobody may call (security "f"): not even one that an input allows.',
        f'FORBIDDEN_FUNCTIONS = frozenset({literal(forbidden_functions)})', ''])
    prefixes, units, plain, synonyms = units_data(source)
    units_text = '\n'.join([header.replace("STACK's data for its filters that insert stars.", "STACK's data for scientific units.", 1)
        .replace('stack/cas/security-map.json, stack/maximaparser/unicode/symbols-stack.json and\nletters-stack.json, changed into Python literals (sorted, one entry a line)',
                 'stack/cas/casstring.units.class.php (the prefixes, the units, the units without\na prefix and the synonyms), changed into Python literals (one entry a line)')
        .replace('STACK\'s Readme says: "The STACK source code is Licensed under the GNU General Public,\nLicense Version 3." (the JSON files carry no header of their own); the text is in the\nSTACK wheel, ctm_checkers_stack-*.dist-info/licenses/GPL-3.0-STACK.txt, and in the\nrepository, tests/stack/native_compliance/COPYING.txt.',
                 'The header of that PHP file says: GNU General Public License, either version 3 or (at\nyour option) any later version; the text is in the STACK wheel,\nctm_checkers_stack-*.dist-info/licenses/GPL-3.0-STACK.txt, and in the repository,\ntests/stack/native_compliance/COPYING.txt.'),
        f'STACK_COMMIT = {commit!r}', '',
        '# The prefixes (supportedprefix), the units that take a prefix (supportedunits) and the units that do not (nonprefixunits), by their code,',
        '# in the order of the PHP arrays; stack_cas_casstring_units::get_permitted_units is every prefix and unit together, then the others.',
        f'PREFIXES = {literal(prefixes)}',
        f'UNITS = {literal(units)}',
        f'NON_PREFIX_UNITS = {literal(plain)}',
        '',
        '# The words that students are likely to use for a unit (unitsynonyms): the unit and the words (find_units_synonyms).',
        f'SYNONYMS = {literal({key: tuple(items) for key, items in synonyms.items()})}', ''])
    return text, protected, forbidden, units_text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--stack-source', type=Path, required=True, help='STACK checkout (native-stack.yml: .stack-upstream-reference)')
    parser.add_argument('--check', action='store_true', help='fail when the committed module differs')
    options = parser.parse_args()
    text, protected, forbidden, units = generate(options.stack_source.resolve())
    if options.check:
        current = TARGET.read_text(encoding='utf-8')
        if (current != text or PROTECTED_TARGET.read_text(encoding='utf-8') != protected
                or FORBIDDEN_TARGET.read_text(encoding='utf-8') != forbidden
                or UNITS_TARGET.read_text(encoding='utf-8') != units):
            print(f'{TARGET.relative_to(ROOT)} is not what STACK at {commit_of(options.stack_source)} gives: '
                  'run python tools/stack_native/stack_input_data.py --stack-source …', file=sys.stderr)
            return 1
        print(f'{TARGET.relative_to(ROOT)} is current.')
        return 0
    TARGET.write_text(text, encoding='utf-8')
    PROTECTED_TARGET.write_text(protected, encoding='utf-8')
    FORBIDDEN_TARGET.write_text(forbidden, encoding='utf-8')
    UNITS_TARGET.write_text(units, encoding='utf-8')
    print(f'Wrote {TARGET.relative_to(ROOT)} ({len(text.encode("utf-8"))} bytes).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
