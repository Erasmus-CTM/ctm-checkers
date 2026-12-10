#!/usr/bin/env python3
"""Golden verdict tables of ctm-checkers: verify, update (docs/goldens.md).

    python tools/golden.py verify --adapter wheel|src|installed [--wheel FILE ...] [--variants DIR] [--suite NAME ...] [--max-diffs N] [--fail-fast]
    python tools/golden.py update --change NAME --stack-sympy DIR [--suite NAME ...]
    python tools/golden.py diff [--base REF] [--rows]
    python tools/golden.py check-changelog [--base REF]

Authored rows are run through the umbrella's parity-harness recorder
(integration/pyodide-parity/authored_record.py at the commit in
tools/pins.json; --umbrella DIR or CTM_UMBRELLA, by default _ci/ctm-assessment).

The tables are tests/golden/<module>/<suite>.jsonl, one row per line,
{"suite", "id", "call", "input", "output" | "by_python", "tags"}, in
canonical JSON (sorted keys, compact separators, non-ASCII as is) and sorted
by id. "output" is the result on every platform; "by_python" holds one result
per Python minor version, for results that carry a Python message or differ
between versions. Checker and test sources are stored once per corpus in
sources-<corpus>.jsonl and referenced as {"$source": "<sha256>"}; files that
authored tests name are under files/. A number that JSON cannot hold is
{"$float": "NaN" | "Infinity" | "-Infinity"}.

The tables were recorded with math-exercise 0.10.0's and stack-sympy's own
code before the consolidation (tests/golden/PROVENANCE.md); tools/golden_stack.py
holds the calls, inputs and engine of the STACK tables.

Adapters (what runs the rows):
  wheel      ctm-checkers from its wheels by zipimport, as builds use them
             (--wheel FILE, repeatable: ctm-checkers' wheel and the STACK
             engine's; default: those in _extensions/ctm-checkers/).
  src        ctm-checkers from src/.
  installed  the ctm_checkers that is importable (in Pyodide: installed by
             the payload's own install code, tools/pyodide/verify.cjs).
  The STACK tables run ctm_checkers.stack (they are skipped where it is missing).
  A request goes through browser.call as the page sends it: one JSON request
  whose fields are the _math_* values' names without the prefix
  (_math_response_json as the object "response"). variants.py stays in
  math-exercise: its rows run the variants.py of --variants DIR.

Grading changes (docs/goldens.md): `update` runs every row with
ctm_checkers from src/ and writes the results that a change of the code
changed; such a row keeps its earlier result as "legacy" and names the change
in "changes". `diff` writes the golden diff against a Git commit (rows per
table, transitions, the changes named, the rows removed), and
`check-changelog` holds a pull request to the rules: STACK's and
math-exercise's tables never change together (H2), every changed result
names its change, a row removed or changed in another field than its result
is named (its id) in the CHANGELOG, the version is a new MINOR one (0.x) and
the CHANGELOG lists the change under "Grading changes".

This file runs in native Python (3.9 or later) and inside Pyodide
(tools/pyodide/verify.cjs): standard library only; subprocesses only for Git
(diff, check-changelog).
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys
import traceback
import types
import warnings

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / 'tests' / 'golden'
# tools/golden_stack.py, also when this file runs with runpy (Pyodide).
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import golden_stack  # noqa: E402
import golden_storage  # noqa: E402
MINOR = '%d.%d' % sys.version_info[:2]
FORMAT = 1


# ---------------------------------------------------------------------------
# Canonical JSON (the same text as the umbrella's capture.cjs writes)
# ---------------------------------------------------------------------------

class Raw(str):
    """A JSON number exactly as it was written."""


def loads(text):
    """Strict JSON (NaN and Infinity are not JSON); numbers are kept as written."""
    def constant(name):
        raise ValueError('not JSON: ' + name)
    return json.loads(text, parse_int=Raw, parse_float=Raw, parse_constant=constant)


def _utf16(key):
    # JavaScript sorts object keys by UTF-16 code units.
    return key.encode('utf-16-be', 'surrogatepass')


def canonical(value):
    """Sorted keys, compact separators, non-ASCII as is; numbers as written
    (Raw) or as Python writes them; non-finite numbers as {"$float": ...}."""
    if isinstance(value, Raw):
        return str(value)
    if value is None or isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isfinite(value):
            return repr(value)
        return canonical({'$float': 'NaN' if value != value else ('Infinity' if value > 0 else '-Infinity')})
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(canonical(item) for item in value) + ']'
    if isinstance(value, dict):
        return '{' + ','.join(json.dumps(key, ensure_ascii=False) + ':' + canonical(value[key])
                              for key in sorted(value, key=_utf16)) + '}'
    raise TypeError('not JSON: ' + type(value).__name__)


def row_id(call, input_value):
    return hashlib.sha256(canonical({'call': call, 'input': input_value}).encode('utf-8')).hexdigest()[:16]


def output_of(text):
    """A call's JSON text as the capture stores it: parsed with numbers as
    Python wrote them, or {"$unparsed": text} if it is not strict JSON."""
    try:
        return loads(text)
    except ValueError:
        return {'$unparsed': text}


def raised(error):
    """An exception as the page sees it: the last line of the traceback."""
    text = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
    lines = [line for line in text.strip().split('\n') if line.strip()]
    return lines[-1] if lines else str(error)


def has_message(value):
    """True for a result that holds a Python message (kept per Python version)."""
    if isinstance(value, list):
        return any(has_message(item) for item in value)
    if not isinstance(value, dict):
        return False
    if value.get('status') in ('error', 'raised') or 'message' in value or 'raised' in value:
        return True
    if isinstance(value.get('outcome'), str) and value['outcome'] != 'pass':
        return True
    return any(has_message(item) for item in value.values())


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def table_name(path):
    return golden_storage.logical(path).relative_to(GOLDEN).as_posix()


def table_files(root=None):
    return golden_storage.files(GOLDEN if root is None else root)


def read_rows(path):
    rows = []
    for number, line in enumerate(golden_storage.read(GOLDEN, path).decode('utf-8').splitlines(), 1):
        row = loads(line)
        if canonical(row) != line:
            raise SystemExit(f'{path}:{number}: not canonical JSON')
        rows.append(row)
    if [r['id'] for r in rows] != sorted(r['id'] for r in rows) or len({r['id'] for r in rows}) != len(rows):
        raise SystemExit(f'{path}: rows must be sorted by id, each id once')
    return rows


def write_rows(path, rows):
    rows = sorted(rows, key=lambda r: r['id'])
    golden_storage.write(GOLDEN, path, ''.join(canonical(r) + '\n' for r in rows).encode('utf-8'))


def read_sources(root=GOLDEN):
    sources = {}
    for path in sorted(root.rglob('sources-*.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            entry = json.loads(line)
            text = entry['text']
            if hashlib.sha256(text.encode('utf-8')).hexdigest() != entry['sha256']:
                raise SystemExit(f'{path}: source {entry["sha256"][:12]} does not match its text')
            sources[entry['sha256']] = text
    return sources


def expected_output(row, minor=MINOR):
    """(found, value): the row's result for this Python minor version.
    A row that a grading change changed also holds its earlier result
    ("legacy"); the current result is "output"."""
    if 'output' in row:
        return True, row['output']
    if minor in row['by_python']:
        return True, row['by_python'][minor]
    return False, None


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

FLOATS = {'NaN': float('nan'), 'Infinity': float('inf'), '-Infinity': float('-inf')}


def resolve(value, sources):
    """Sources by hash and non-finite numbers; other values unchanged."""
    if isinstance(value, dict) and set(value) == {'$source'}:
        return sources[value['$source']]
    if isinstance(value, dict) and set(value) == {'$float'}:
        return FLOATS[value['$float']]
    return value


def page_value(value, sources):
    """A request value as Pyodide received it from the page (py.globals.set):
    a JavaScript number is an int when it is a safe integer, else a float."""
    value = resolve(value, sources)
    if isinstance(value, Raw):
        number = float(value)
        return int(number) if number.is_integer() and abs(number) <= 2 ** 53 - 1 else number
    return value


def python_value(value, sources=None):
    """A value of a recorded row as Python wrote it (int or float literal)."""
    value = resolve(value, sources or {})
    if isinstance(value, Raw):
        return int(value) if re.fullmatch(r'-?[0-9]+', value) else float(value)
    if isinstance(value, list):
        return [python_value(item, sources) for item in value]
    return value


# ---------------------------------------------------------------------------
# Authored question tests: recorded by the umbrella's parity harness's own
# recorder, integration/pyodide-parity/authored_record.py (the one copy; the
# harness defines the capture), loaded from the ctm-assessment checkout at the
# commit in tools/pins.json, as tools/pyodide/verify.cjs loads runtime.cjs and
# wheels.cjs: --umbrella DIR or CTM_UMBRELLA, by default _ci/ctm-assessment.
# ---------------------------------------------------------------------------

RECORDER = 'integration/pyodide-parity/authored_record.py'
_recorder = None


def umbrella_folder():
    return Path(os.environ.get('CTM_UMBRELLA') or ROOT / '_ci' / 'ctm-assessment').resolve()


def use_umbrella(folder=None):
    """--umbrella DIR, else CTM_UMBRELLA, made absolute before anything changes
    the current folder (authored rows run in their question's folder), for
    record's subprocesses too."""
    folder = folder or os.environ.get('CTM_UMBRELLA')
    if folder:
        os.environ['CTM_UMBRELLA'] = str(Path(folder).resolve())


def recorder():
    """The umbrella's authored_record module (checked against the pin's sha256)."""
    global _recorder
    if _recorder is None:
        path = umbrella_folder() / RECORDER
        pin = json.loads((ROOT / 'tools' / 'pins.json').read_text(encoding='utf-8'))['ctm-assessment']
        if not path.is_file():
            raise SystemExit(f'{path}: not found. Authored rows are recorded with the umbrella\'s {RECORDER}: check out '
                             f'Erasmus-CTM/ctm-assessment at {pin["commit"][:12]} (tools/pins.json) into _ci/ctm-assessment, '
                             f'or give its folder with --umbrella or CTM_UMBRELLA')
        source = path.read_bytes()
        if hashlib.sha256(source).hexdigest() != pin['authored_record_sha256']:
            raise SystemExit(f'{path} is not the recorder of ctm-assessment {pin["commit"][:12]} (tools/pins.json): '
                             f'check out that commit')
        module = types.ModuleType('ctm_umbrella_authored_record')
        module.__file__ = str(path)
        exec(compile(source, str(path), 'exec'), module.__dict__)
        _recorder = module
    return _recorder


def authored_output(run_question, options, base):
    """An authored row's result: the umbrella's record() of the question, run
    in its source folder (as the harness runs it) and in canonical form."""
    record = recorder().record   # loaded before the folder changes: a relative CTM_UMBRELLA is relative to where golden.py runs
    here = os.getcwd()
    if Path(base).is_dir():
        os.chdir(base)
    try:
        result = record(run_question, options, base)
    finally:
        os.chdir(here)
    return loads(json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(',', ':')))


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------


def math_exercise_folder(path):
    # Absolute: authored tests run in their own folder (os.chdir).
    path = Path(path).resolve()
    for folder in (path, path / '_extensions' / 'math-exercise'):
        if (folder / 'math-exercise.js').is_file():
            return folder
    raise SystemExit(f'{path}: no math-exercise.js (give a math-exercise checkout or its _extensions/math-exercise folder)')


# The request fields of browser.call for the values math-exercise.js set.
REQUEST_FIELDS = {'_math_student': 'student', '_math_correct': 'correct', '_math_vars': 'vars', '_math_mode': 'mode',
                  '_math_reject': 'reject', '_math_tolerance': 'tolerance', '_math_decplaces': 'decplaces',
                  '_math_sigfigs': 'sigfigs', '_math_form': 'form', '_math_partial_credit': 'partial_credit',
                  '_math_form_credit': 'form_credit', '_math_response_json': 'response', '_math_checker': 'checker',
                  'question_context': 'question_context'}


def default_wheels():
    """The committed wheels: ctm-checkers' and the STACK engine's (checkers.json parts)."""
    folder = ROOT / '_extensions' / 'ctm-checkers'
    manifest = json.loads((folder / 'checkers.json').read_text(encoding='utf-8'))
    return [folder / manifest['wheel']] + [folder / part['wheel'] for part in manifest.get('parts', {}).values()]


class CtmCheckers:
    """ctm-checkers (see the module docstring)."""

    def __init__(self, mode, wheels=None, variants=None):
        import importlib
        self.name = mode
        locations = []
        if mode == 'src':
            locations = [ROOT / 'src']
        elif mode == 'wheel':
            # --wheel: a wheel (repeatable: ctm-checkers' first, then the STACK engine's) or a folder holding ctm_checkers.
            locations = [Path(wheel).resolve() for wheel in wheels] if wheels else default_wheels()
        elif mode != 'installed':
            raise SystemExit('Unknown adapter: ' + mode)
        if locations:
            for location in locations:
                if not location.exists():
                    raise SystemExit(f'{location}: not found')
            for name in [n for n in sys.modules if n == 'ctm_checkers' or n.startswith('ctm_checkers.')]:
                del sys.modules[name]
            for location in reversed(locations):
                sys.path.insert(0, str(location))
        location = locations[0] if locations else None
        package = importlib.import_module('ctm_checkers')
        if location is not None and not os.path.abspath(package.__file__).startswith(os.path.abspath(str(location)) + os.sep):
            raise SystemExit(f'ctm_checkers was imported from {package.__file__}, not from {location}')
        self.package = package
        self.browser = importlib.import_module('ctm_checkers.browser')
        self.authored = importlib.import_module('ctm_checkers.math_exercise.authored')
        self.rounding = importlib.import_module('ctm_checkers.math_exercise.numeric')
        self.variants_folder = math_exercise_folder(variants) if variants else None
        self._variants = None

    def describe(self):
        return {'adapter': self.name, 'version': self.package.__version__, 'file': self.package.__file__,
                'variants': str(self.variants_folder) if self.variants_folder else None}

    def runs(self, rows):
        # variants.py stays in math-exercise: its rows need --variants.
        return bool(self.variants_folder) or not any(row['call'].startswith('variants.') for row in rows)

    def call(self, name, values):
        request = {REQUEST_FIELDS[key]: (json.loads(value) if key == '_math_response_json' else value)
                   for key, value in values.items()}
        caller = {'_ctm_request': json.dumps(request, allow_nan=False)}
        try:
            return self.browser.call('math_exercise.' + name, caller)
        finally:
            if '_ctm_request' in caller:
                raise AssertionError('browser.call left the request in the namespace')

    def run_question(self, options, base):
        self.authored.run_question(options, Path(base))

    def numeric(self, name, args):
        if name == 'round_places':
            return self.rounding.round_places(*args)
        if name == 'sigfigs_round':
            return self.rounding.sigfigs_round(*args)
        if self._variants is None:
            self._variants = runpy.run_path(str(self.variants_folder / 'variants.py'), run_name='_ctm_variants')
        return self._variants[name.split('.', 1)[1]](*args)


class Adapters:
    """What runs the rows: an adapter for math-exercise's tables and an
    engine for the STACK tables (either may be missing: its tables are skipped)."""

    def __init__(self, math, stack):
        self.math, self.stack = math, stack
        self.name = (math or stack).name

    def describe(self):
        out = dict(self.math.describe()) if self.math else {'adapter': self.name}
        if self.stack:
            out['stack'] = self.stack.describe()
        return out

    def skipped(self, rows):
        """Why these rows cannot run here (None: they can)."""
        if rows and rows[0]['call'] in golden_stack.CALLS:
            return None if self.stack else 'this ctm_checkers has no stack module'
        if not self.math.runs(rows):
            return 'they run math-exercise\'s variants.py (--variants DIR)'
        return None

    def __getattr__(self, name):   # call, run_question, numeric: math-exercise's adapter
        return getattr(self.math, name)


def make_adapter(options):
    math = CtmCheckers(options.adapter, options.wheel, options.variants)
    return Adapters(math, golden_stack.ctm())


# ---------------------------------------------------------------------------
# Running rows
# ---------------------------------------------------------------------------

def native_authored_output(adapter, value, sources, base):
    """Replay a concrete native variant through the unchanged authored runner."""
    if not hasattr(adapter, 'authored'):
        raise ValueError('native authored rows require the ctm-checkers adapter')
    from ctm_checkers.variants import decode_context
    from ctm_checkers.testing import Raw, _expect
    if set(value) != {'options', 'context', 'teacherInputs'}:
        raise ValueError('native authored input requires options, context and teacherInputs')
    fields, variables, teacher, identity = decode_context(value['context'])
    inputs = value['teacherInputs']
    if (not isinstance(inputs, dict) or set(inputs) != set(fields)
            or any(not isinstance(text, str) for text in inputs.values())):
        raise ValueError('native teacher inputs must map every field to a literal string')
    options = {key: resolve(item, sources) for key, item in value['options'].items()}
    tests = options.get('tests', [])
    if not isinstance(tests, list):
        raise ValueError('native authored rows require declarative tests')
    automatic = {'name': 'teacher answers', 'answers': {field: Raw(inputs[field]) for field in fields}, 'expect': 'correct'}

    def run(resolved, folder):
        reports = adapter.authored.run_question(resolved, Path(folder),
            variables=variables, teacher=teacher, variant=identity)
        for field, actual in reports[0]['actual'].get('fields', {}).items():
            _expect(actual, 'correct', 'native teacher answers/' + str(field))
        return reports

    return authored_output(run, dict(options, tests=[automatic] + tests), base)


# Rounding calls and their arguments, in order.
NUMERIC = {'round_places': ('x', 'd'), 'sigfigs_round': ('x', 'n'),
           'variants.round_half_up': ('x', 'digits'), 'variants.sigfig': ('x', 'n')}


def run_row(adapter, row, sources):
    """The row's result with this adapter, in the form the table stores."""
    call, value = row['call'], row['input']
    if call in ('check', 'check_custom'):
        values = {key: page_value(item, sources) for key, item in value.items()}
        random.seed(0)   # as the harness seeds it before each grading call
        try:
            return output_of(adapter.call(call, values))
        except Exception as error:
            return {'raised': raised(error)}
    if call == 'authored':
        options = {key: resolve(item, sources) for key, item in value['options'].items()}
        return authored_output(adapter.run_question, options, GOLDEN / 'math_exercise' / 'files')
    if call == 'authored_native':
        return native_authored_output(adapter, value, sources, GOLDEN / 'math_exercise' / 'files')
    if call in NUMERIC:
        args = [python_value(value[key]) for key in NUMERIC[call]]
        try:
            result = adapter.numeric(call, args)
        except Exception as error:
            return {'raised': raised(error)}
        return loads(canonical({'value': result}))
    if call in golden_stack.CALLS:
        random.seed(0)   # as before every grading call
        try:
            return loads(canonical(golden_stack.run(adapter.stack, call, plain(value), golden_stack.raised)))
        except Exception as error:
            return {'raised': golden_stack.raised(error)}
    raise SystemExit('Unknown call: ' + call)


def plain(value):
    """An input as plain Python values (numbers as Python writes them)."""
    if isinstance(value, Raw):
        return python_value(value)
    if isinstance(value, list):
        return [plain(item) for item in value]
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    return value


def annotate(path, message):
    # In GitHub Actions, a difference is an error annotation on the table (readable without the log).
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        text = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        print(f'::error file={path.relative_to(ROOT).as_posix()},title=Golden row differs::{text}', flush=True)


def selected(files, patterns):
    if not patterns:
        return files
    return [f for f in files if any(re.search(p, table_name(f)) for p in patterns)]


def verify(adapter, patterns=(), max_diffs=20, out=print, fail_fast=False):
    """Runs every row; returns the number of rows that do not reproduce.
    `fail_fast`: stops at the first row that does not (the mutation tests)."""
    sources = read_sources()
    failures = total = 0
    # Deprecation warnings of SymPy (set up when it is imported) are not results.
    warnings.simplefilter('ignore')
    out(f'Golden tables with {adapter.name} on Python {sys.version.split()[0]} ({sys.platform}): '
        + json.dumps(adapter.describe(), sort_keys=True))
    pythons = read_manifest().get('python', {})
    known = sorted(set(pythons.get('captured', [])) | set(pythons.get('recorded', [])), key=version_key)
    unknown = MINOR not in known
    if unknown:
        out(f'Python {MINOR} has no results of its own in the tables (recorded: {", ".join(known)}): the rows that keep '
            f'results per version count as missing. Verify with one of those versions, or record this one (tools/golden.py record).')
    skipped = []
    for path in selected(table_files(), patterns):
        rows = read_rows(path)
        reason = adapter.skipped(rows)
        if reason:
            skipped.append(table_name(path))
            out(f'{skipped[-1]}: {len(rows)} rows; skipped: {reason}')
            continue
        counts = {'reproduced': 0, 'different': 0, 'missing': 0}
        for row in rows:
            if fail_fast and failures:
                break
            found, expected = expected_output(row)
            if not found:
                counts['missing'] += 1
                failures += 1
                if failures <= max_diffs and not unknown:
                    out(f'  missing {row["suite"]} {row["id"]}: no result for Python {MINOR}')
                continue
            actual = run_row(adapter, row, sources)
            if canonical(actual) == canonical(expected):
                counts['reproduced'] += 1
                continue
            counts['different'] += 1
            failures += 1
            if failures <= max_diffs:
                out(f'  DIFFERENT {row["suite"]} {row["id"]} ({row["call"]})\n    expected {canonical(expected)[:600]}\n    actual   {canonical(actual)[:600]}')
                annotate(path, f'{row["suite"]} {row["id"]} ({row["call"]}) on Python {MINOR}: expected {canonical(expected)[:900]} '
                               f'| actual {canonical(actual)[:900]} | input {canonical(row["input"])[:600]}')
        total += len(rows)
        out(f'{table_name(path)}: {len(rows)} rows; ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
        if fail_fast and failures:
            out('Stopped at the first row that is not reproduced (--fail-fast).')
            break
    out(f'{total} rows, {total - failures} reproduced, {failures} not.' + (f' Skipped: {", ".join(skipped)}.' if skipped else ''))
    return failures


# ---------------------------------------------------------------------------
# Tables of the STACK rows
# ---------------------------------------------------------------------------

def suite_path(suite):
    return golden_storage.physical(GOLDEN, GOLDEN / (suite + '.jsonl'))


# A STACK row that runs longer than this (seconds, native Python) is listed in
# tests/golden/stack/excluded.json instead of recorded (design §6.2: S-12's
# long runs; they become rows when S-12 bounds them).
STACK_LIMIT = 20
EXCLUDED = GOLDEN / 'stack' / 'excluded.json'


def stack_inputs(engine, folder, probes, wanted, out=print):
    """The inputs of the STACK tables for which wanted(suite) is true, as
    {suite: [(call, value, tags, extra)]} (golden_stack.py): the fixtures, the
    supplement, the audit's probes (`probes`, its folder) and the questions,
    generated with `engine` and the site pages of the stack-sympy checkout
    `folder`."""
    inputs = {}
    for suite, fixture in (('stack/compliance', 'native_compliance/fixtures.json'),
                           ('stack/regressions', 'port_regressions/fixtures.json')):
        if wanted(suite):
            inputs[suite] = golden_stack.case_inputs(ROOT / 'tests' / 'stack' / fixture)
    if wanted('stack/reference'):
        cases = json.loads((ROOT / 'tests' / 'stack' / 'reference_cases.json').read_text(encoding='utf-8'))
        inputs['stack/reference'] = [('stack.answer_test', {key: case[key] for key in ('test', 'student', 'teacher', 'options')},
                                      [case['test']], {}) for case in cases]
    if wanted('stack/supplement'):
        inputs['stack/supplement'] = golden_stack.supplement_inputs()
    if wanted('stack/probes'):
        if not probes:
            raise SystemExit('Recording stack/probes needs --stack-probes DIR (ctm-assessment docs/consolidation/stack-sympy-audit-2026-10/probes)')
        inputs['stack/probes'] = golden_stack.probe_inputs(Path(probes))
    question_tables = [suite for suite in golden_stack.TABLES if suite.startswith(('stack/questions-', 'stack/probe-questions', 'stack/supplement'))]
    if any(wanted(suite) for suite in question_tables):
        for suite, items in golden_stack.question_inputs(engine, Path(folder), out).items():
            if wanted(suite):
                inputs.setdefault(suite, []).extend((call, value, tags, {}) for call, value, tags in items)
    return inputs


def version_key(version):
    return tuple(int(part) for part in version.split('.'))


def read_manifest():
    path = GOLDEN / 'manifest.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'format': FORMAT}


def write_manifest(manifest):
    (GOLDEN / 'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')


# ---------------------------------------------------------------------------
# Grading changes: update, diff, check-changelog (docs/goldens.md)
# ---------------------------------------------------------------------------

# A grading change's name: a finding (S-01) or a decision (B3, ...).
CHANGE_NAME = re.compile(r'[A-Z][A-Za-z0-9.-]*')


def package_version(text=None):
    """ctm-checkers' version (src/ctm_checkers/__init__.py, or its `text`)."""
    if text is None:
        text = (ROOT / 'src' / 'ctm_checkers' / '__init__.py').read_text(encoding='utf-8')
    return re.search(r'^__version__ = "([^"]+)"', text, re.M)[1]


def release_of(version):
    """X.Y.Z of a version (0.3.0.dev1: 0.3.0)."""
    return re.match(r'\d+\.\d+\.\d+', version)[0]


def update(change, stack_sympy=None, probes=None, patterns=(), out=print, drop_stale=False):
    """After a grading change named `change`: runs every row with
    ctm_checkers from src/ and writes the new results. A row whose result
    changes keeps its earlier result as "legacy" and names the change in
    "changes"; a row that gives its earlier result again loses both. Rows
    that the inputs written today (golden_stack.py, for the STACK tables:
    generated with today's code) add are recorded with this code.
    Nothing is written when a row kept per Python version changes, or when a
    STACK table holds a row that today's inputs no longer give, unless
    `drop_stale`: then such rows are removed and listed (a change of the code
    that writes the inputs, such as how a value is written as text; the
    CHANGELOG names each removed row, check-changelog)."""
    if not CHANGE_NAME.fullmatch(change):
        raise SystemExit(f'{change!r}: name the grading change as the CHANGELOG does (a finding such as S-01, or a decision)')
    adapter = Adapters(CtmCheckers('src'), golden_stack.ctm())
    sources = read_sources()
    manifest = read_manifest()
    warnings.simplefilter('ignore')
    tables = {path: read_rows(path) for path in selected(table_files(), patterns)}
    suites = {rows[0]['suite'] for rows in tables.values() if rows}
    generated = {}
    if any(suite.startswith('stack/') for suite in suites):
        if not stack_sympy:
            raise SystemExit('update needs --stack-sympy DIR (stack-sympy at the commit in tools/pins.json): its site pages give '
                             'the questions\' seeds')
        generated = stack_inputs(adapter.stack, Path(stack_sympy).resolve(), probes,
                                 lambda suite: suite in suites and (suite != 'stack/probes' or bool(probes)), out)
    excluded = {(entry['suite'], entry['id']) for entry in json.loads(EXCLUDED.read_text(encoding='utf-8'))} if EXCLUDED.exists() else set()
    problems, counts = [], {}
    for path, rows in tables.items():
        if not rows:
            continue
        suite = rows[0]['suite']
        reason = adapter.skipped(rows)
        if reason:
            out(f'{suite}: skipped: {reason}')
            continue
        count = counts.setdefault(suite, {'changed': 0, 'reverted': 0, 'added': 0})
        for row in rows:
            found, expected = expected_output(row)
            result = run_row(adapter, row, sources)
            if found and canonical(result) == canonical(expected):
                continue
            if 'output' not in row:
                problems.append(f'{suite} {row["id"]}: its results are kept per Python version; update writes rows with one result')
                continue
            if 'legacy' in row and canonical(result) == canonical(row['legacy']):
                row['output'] = result
                del row['legacy'], row['changes']
                count['reverted'] += 1
                continue
            row.setdefault('legacy', row['output'])
            row['output'] = result
            row['changes'] = row.get('changes', []) + ([] if change in row.get('changes', []) else [change])
            count['changed'] += 1
        if suite not in generated:
            continue
        known = {row['id'] for row in rows}
        seen, new = set(), {}
        for call, value, tags, extra in generated[suite]:
            value = loads(canonical(value))
            identifier = row_id(call, value)
            seen.add(identifier)
            if identifier in known or (suite, identifier) in excluded:
                continue
            if identifier in new:
                new[identifier]['tags'] = sorted(set(new[identifier]['tags']) | set(tags), key=(tags + new[identifier]['tags']).index)
                continue
            row = {'suite': suite, 'id': identifier, 'call': call, 'input': value, 'tags': list(tags)}
            if 'native' in extra:
                row['native'] = loads(canonical(extra['native']))
            row['output'] = run_row(adapter, row, sources)
            new[identifier] = row
        stale = sorted(known - seen)
        if stale and drop_stale:
            rows[:] = [row for row in rows if row['id'] not in stale]
            count['removed'] = len(stale)
            out(f'{suite}: removed {len(stale)} rows that today\'s inputs no longer give: ' + ', '.join(stale))
        elif stale:
            problems.append(f'{suite}: {len(stale)} rows that today\'s inputs no longer give (first: {stale[0]}); the inputs are '
                            'generated with the code, so this change changes them: record the table again, or remove them '
                            '(--drop-stale) and name them in the CHANGELOG')
        rows.extend(new.values())
        count['added'] = len(new)
    for problem in problems:
        out('PROBLEM ' + problem)
    if problems:
        out('Nothing written.')
        return 1
    for path, rows in tables.items():
        if rows and rows[0]['suite'] in counts:
            write_rows(path, rows)
            if rows[0]['suite'] in manifest.get('recorded', {}):
                manifest['recorded'][rows[0]['suite']]['rows'] = len(rows)
    record_change(manifest, change, release_of(package_version()))
    write_manifest(manifest)
    if manifest.get('capture'):
        write_provenance()
    for suite, count in sorted(counts.items()):
        if any(count.values()):
            out(f'{suite}: {count["changed"]} rows changed, {count["added"]} added, {count.get("removed", 0)} removed, '
                f'{count["reverted"]} back to their earlier result')
    out(f'Updated with ctm_checkers {package_version()} from src/ on Python {sys.version.split()[0]} ({change}).')
    return 0


def record_change(manifest, change, version):
    """manifest.json "changes": a grading change with the version that made
    it ("version", the first) and every later version that wrote rows naming
    it ("versions"), with the Python it ran on."""
    entry = manifest.setdefault('changes', {}).setdefault(change, {})
    entry.setdefault('version', version)
    entry['python'] = MINOR
    versions = entry.get('versions', [entry['version']])
    entry['versions'] = versions + ([version] if version not in versions else [])
    return entry


def change_versions(entry):
    """The versions of a grading change (manifest.json "changes"), first to last."""
    return entry.get('versions', [entry['version']])


def git_tables(base):
    """The tables at the Git commit `base`: {path under tests/golden: rows}."""
    def git(*args):
        return subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, check=True).stdout
    tables = {}
    names = git('ls-tree', '-r', '--name-only', base, '--', 'tests/golden').decode('utf-8').split()
    storage = 'tests/golden/' + golden_storage.REGISTRY
    entries = golden_storage.validate_registry(json.loads(git('show', f'{base}:{storage}').decode('utf-8')))['tables'] if storage in names else {}
    for name in names:
        relative = Path(name).relative_to('tests/golden')
        logical = golden_storage.logical(relative)
        if logical.suffix != '.jsonl' or relative.name.startswith('sources-') or 'files' in relative.parts:
            continue
        if logical.as_posix() in tables:
            raise ValueError('Duplicate golden table in Git revision: ' + logical.as_posix())
        data = golden_storage.decode(relative, git('show', f'{base}:{name}'), entries)
        tables[logical.as_posix()] = [loads(line) for line in data.decode('utf-8').splitlines() if line]
    for name in entries:
        if 'tests/golden/' + name + '.gz' not in names:
            raise ValueError('Registered compressed golden table is missing in Git revision: ' + name)
    return tables


def golden_diff(base):
    """{table: (added, removed, changed)} between the Git commit `base` and
    the working tree; `changed` holds (before, after) pairs."""
    previous = git_tables(base)
    current = {table_name(path): read_rows(path) for path in table_files()}
    report = {}
    for name in sorted(set(previous) | set(current)):
        before = {row['id']: row for row in previous.get(name, [])}
        after = {row['id']: row for row in current.get(name, [])}
        added = [after[i] for i in after if i not in before]
        removed = [before[i] for i in before if i not in after]
        changed = [(before[i], after[i]) for i in after if i in before and canonical(before[i]) != canonical(after[i])]
        if added or removed or changed:
            report[name] = (added, removed, changed)
    return report


def result_of(row):
    return row['output'] if 'output' in row else row.get('by_python')


# The fields of a row that hold its result (and its earlier result and
# the changes that made it). A change of any other field (tags, native) is
# not a grading change; the pull request names the row in the CHANGELOG.
RESULT_FIELDS = ('output', 'by_python', 'legacy', 'changes')


def other_fields_changed(before, after):
    strip = lambda row: canonical({key: value for key, value in row.items() if key not in RESULT_FIELDS})
    return strip(before) != strip(after)


def verdict(row, result=None):
    """A result in a few words, for the diff's transitions."""
    call = row['call']
    value = result_of(row) if result is None else result
    if not isinstance(value, dict):
        return 'value'
    if 'raised' in value:
        return 'raised'
    if call == 'stack.answer':
        grade = value.get('grade', {})
        return 'raised' if 'raised' in grade else f'{grade.get("status")} {grade.get("score")}'
    if call == 'stack.tests':
        return 'passed' if value.get('passed') else 'failed'
    if 'status' in value:
        return f'{value["status"]} {value.get("score", "")}'.strip()
    if 'correct' in value:
        return 'invalid' if value.get('valid') is False else ('true' if value['correct'] else 'false')
    if 'outcome' in value:
        return 'pass' if value['outcome'] == 'pass' else 'fail'
    return 'other'


def agrees_with_native(row):
    """True or False for a row with a native verdict STACK gave for the same answer test; None otherwise."""
    native, value = row.get('native'), row.get('output')
    if isinstance(native, dict) and isinstance(value, dict) and 'correct' in native and 'correct' in value:
        return native['correct'] == value['correct']
    return None


def diff_summary(report, rows=False):
    """The golden diff in Markdown: rows per table, transitions, the grading
    changes named, agreement with native STACK; with `rows`, each changed or
    added STACK answer row."""
    if not report:
        return 'No golden row changed.\n'
    lines = ['| Table | Changed | Added | Removed |', '|---|---|---|---|']
    transitions, names, native = {}, {}, {'agree': 0, 'disagree': 0}
    for name, (added, removed, changed) in report.items():
        lines.append(f'| `{name}` | {len(changed)} | {len(added)} | {len(removed)} |')
        for before, after in changed:
            key = (name, verdict(before), verdict(after))
            transitions[key] = transitions.get(key, 0) + 1
            for change in set(after.get('changes', [])) - set(before.get('changes', [])):
                names[change] = names.get(change, 0) + 1
            if agrees_with_native(before) != agrees_with_native(after) and agrees_with_native(after) is not None:
                native['agree' if agrees_with_native(after) else 'disagree'] += 1
        for row in added:
            key = (name, '(new)' if 'legacy' not in row else verdict(row, row['legacy']) + ' (legacy code)', verdict(row))
            transitions[key] = transitions.get(key, 0) + 1
            for change in row.get('changes', []):
                names[change] = names.get(change, 0) + 1
    lines += ['', '| Table | Before | After | Rows |', '|---|---|---|---|']
    lines += [f'| `{name}` | {before} | {after} | {count} |' for (name, before, after), count in sorted(transitions.items())]
    lines += ['', 'Grading changes named by the rows: ' + (', '.join(f'{name} ({count} rows)' for name, count in sorted(names.items())) or 'none') + '.',
              f'Rows with a native STACK verdict that now agree with it: {native["agree"]}; that now disagree: {native["disagree"]}.']
    removed = [(name, row) for name, (added, gone, changed) in report.items() for row in gone]
    edited = [(name, after) for name, (added, gone, changed) in report.items() for before, after in changed if other_fields_changed(before, after)]
    for title, entries in (('Rows removed', removed), ('Rows changed in another field than the result', edited)):
        if entries:
            lines += ['', f'{title} (the CHANGELOG names each id): ' + '; '.join(
                f'`{name}` ' + ', '.join(f'`{row["id"]}`' for table, row in entries if table == name)
                for name in dict.fromkeys(table for table, _ in entries)) + '.']
    if rows:
        lines += ['', '| Table | File | Question | Seed | Answers | Before | After | Validation now |', '|---|---|---|---|---|---|---|---|']
        for name, (added, removed, changed) in report.items():
            pairs = [(before, after) for before, after in changed] + [(None, row) for row in added]
            for before, after in sorted(pairs, key=lambda pair: (pair[1]['input'].get('file', ''), pair[1]['input'].get('question', ''),
                                                                  pair[1]['input'].get('seed', 0), canonical(pair[1]['input']))):
                if after['call'] != 'stack.answer':
                    continue
                value = after['input']
                was = verdict(before) if before else ('(new) ' + verdict(after, after['legacy']) + ' with the legacy code' if 'legacy' in after else '(new)')
                checks = after['output'].get('validate', {}).get('inputs', {}) if isinstance(after['output'], dict) else {}
                messages = '; '.join(f'{key}: {item["feedback"]}' for key, item in checks.items() if not item.get('valid') and item.get('feedback'))
                answers = ', '.join(f'{key}=`{text}`' for key, text in value['answers'].items())
                lines.append(f'| `{name.rsplit("/", 1)[1][:-6]}` | `{value["file"][len("examples/stack/"):]}` | {value["question"]} | {value["seed"]} '
                             f'| {answers} | {was} | {verdict(after)} | {messages} |')
    return '\n'.join(lines) + '\n'


def changelog_section(version, text=None):
    """The CHANGELOG's section of release X.Y.Z of `version` ('' if it has none)."""
    if text is None:
        text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    match = re.search(r'^## ' + re.escape(release_of(version)) + r'\b.*?(?=^## |\Z)', text, re.M | re.S)
    return match[0] if match else ''


def changelog_problems(report, version, base_version, changelog):
    """What a golden diff (`report`, golden_diff) breaks of the rules for a
    pull request: only STACK's or only math-exercise's tables (H2, design
    §6.6); every changed result names a new grading change ("changes"); the
    version (`version`, against the base's `base_version`) is a new MINOR one
    or above (0.x); and the CHANGELOG's (`changelog`, its text) section of
    that version has "Grading changes" naming each change."""
    if not report:
        return []
    problems = []
    families = sorted({name.split('/')[0] for name in report})
    if len(families) > 1:
        problems.append('H2: one pull request changes ' + ' and '.join(families) + ' rows; STACK and math-exercise grading changes '
                        'come in pull requests of their own (design §6.6)')
    names, unnamed = set(), []
    for name, (added, removed, changed) in report.items():
        for before, after in changed:
            new = set(after.get('changes', [])) - set(before.get('changes', []))
            if canonical(result_of(before)) != canonical(result_of(after)) and not new:
                problems.append(f'{name} {after["id"]}: its result changed, but the row names no new grading change '
                                '("changes"; tools/golden.py update --change NAME writes it)')
            if other_fields_changed(before, after):
                unnamed.append((name, after['id'], 'changed in another field than its result (tags, native)'))
            names |= new
        for row in added:
            names |= set(row.get('changes', []))
        unnamed += [(name, row['id'], 'removed') for row in removed]
    key = lambda v: tuple(int(part) for part in release_of(v).split('.'))
    if key(version)[:2] <= key(base_version)[:2]:
        problems.append(f'version {version}: golden rows changed, so the release after {base_version} is a new MINOR '
                        f'version or above (CHANGELOG: while 0.x, a release that changes a verdict is MINOR)')
    section = changelog_section(version, changelog)
    if not section:
        problems.append(f'CHANGELOG.md has no section "## {release_of(version)}"')
    elif 'Grading changes' not in section:
        problems.append(f'CHANGELOG.md {release_of(version)}: no "Grading changes" for the changed golden rows')
    else:
        problems += [f'CHANGELOG.md {release_of(version)}: "Grading changes" does not name {name}' for name in sorted(names) if name not in section]
    # A removed row, or one whose other fields changed, names no change itself:
    # the CHANGELOG section names it by its id (golden.py diff lists them).
    problems += [f'{name} {identifier}: {what}, but CHANGELOG.md {release_of(version)} does not name the row (its id)'
                 for name, identifier, what in unnamed if identifier not in section]
    return problems


def check_changelog(base, out=print):
    """changelog_problems for the working tree against the Git commit `base`."""
    report = golden_diff(base)
    if not report:
        out('No golden row changed.')
        return 0
    show = subprocess.run(['git', '-C', str(ROOT), 'show', f'{base}:src/ctm_checkers/__init__.py'], capture_output=True, text=True)
    base_version = package_version(show.stdout) if show.returncode == 0 else '0.0.0'
    problems = changelog_problems(report, package_version(), base_version, (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'))
    out(diff_summary(report))
    for problem in problems:
        out('PROBLEM ' + problem)
    return 1 if problems else 0



def write_provenance():
    manifest = read_manifest()
    capture = manifest['capture']
    corpus = capture['corpus']
    lines = ['# Provenance of the golden tables', '',
             'Written by `tools/golden.py`; do not edit.', '',
             'Captured rows come from math-exercise\'s own examples (licence: ' + str(corpus.get('licence')) + '),',
             f'rendered at math-exercise `{corpus.get("commit")}` with CTM Assessment and graded by the umbrella\'s',
             f'parity harness (`{capture.get("harness")}`, ctm-assessment `{capture.get("umbrella")}`) at the runtime',
             'boundary of math-exercise.js under ' + ', '.join(run.get('runtime') or run.get('name') for run in capture.get('runs') or []) + '.',
             'No math_exercise table holds rows derived from courses or the umbrella\'s example site (step-2 design §13 item 7);',
             'the one table of course material is STACK\'s `stack/questions-course.jsonl` (below).',
             'Inputs: each captured request is what a rendered page of math-exercise\'s example site sent to the checker library;',
             'the answers typed into the pages come from math-exercise itself (answer keys, authored tests, variant fixtures) or',
             'were written for the harness in the umbrella under AGPL-3.0-or-later (probe sets and boundary probes, the audit\'s',
             'challenge answers, teacher answers). The inputs of the recorded suites are written here (`tools/golden.py`).',
             'Recorded suites and the per-version results of Python versions without a Pyodide build were recorded with',
             f'math-exercise\'s own code at `{manifest["legacy"]["math-exercise"]}`.', '',
             '| File | Rows | Source | Licence |', '|---|---|---|---|']
    if golden_storage.registry(GOLDEN)['tables']:
        lines[4:4] = ['Some large expected tables are stored as `.jsonl.gz`; their logical `.jsonl` names below are unchanged.',
                      '`table-storage.json` binds each compressed table to its reviewed raw SHA-256, byte count and row count.',
                      'These are static expected test cases, not uploaded test logs. Shared readers verify the raw identity before grading.', '']
    for name, info in sorted(capture['files'].items()):
        lines.append(f'| `{name}` | {info.get("rows")} | captured from math-exercise `{corpus.get("commit", "")[:12]}` | {info.get("licence")} |')
    for suite, info in sorted(manifest.get('recorded', {}).items()):
        if suite in golden_stack.TABLES:
            continue  # the STACK section below
        lines.append(f'| `{suite}.jsonl` | {info["rows"]} | recorded with math-exercise `{manifest["legacy"]["math-exercise"][:12]}` (Python {", ".join(info["python"])}) | AGPL-3.0-or-later |')
    for name in manifest.get('files', []):
        lines.append(f'| `math_exercise/files/{name}` | — | math-exercise `{corpus.get("commit", "")[:12]}`, named by an authored test | {corpus.get("licence")} |')
    stack = manifest.get('legacy', {}).get('stack-sympy')
    if stack:
        lines += ['', '## STACK', '',
                  f'The STACK tables were recorded with stack-sympy\'s own code at `{stack}`',
                  'before its engine moved into `ctm_checkers.stack`; their inputs are written in',
                  '`tools/golden_stack.py` from the files named below. Each table holds rows derived from one kind of',
                  'source, under that source\'s licence; rows derived from course material are in `stack/questions-course.jsonl`',
                  'only (below). The tables are test data: neither wheel nor any page script holds them, and the licence',
                  'of a table is not the licence of ctm-checkers\' code, which is AGPL-3.0-or-later.',
                  'Rows that ran longer than ' + str(STACK_LIMIT) + ' s are listed in `stack/excluded.json`, not recorded.', '',
                  '| File | Rows | Source | Licence |', '|---|---|---|---|']
        written = {}
        for path in table_files():
            for row in read_rows(path):
                for change in row.get('changes', []):
                    written.setdefault(row['suite'], {}).setdefault(change, 0)
                    written[row['suite']][change] += 1
        for suite, (source, licence) in golden_stack.TABLES.items():
            info = manifest.get('recorded', {}).get(suite)
            if info:
                later = ''.join(f'; {count} rows hold the result of ctm-checkers after {change} '
                                f'({", ".join(change_versions(manifest["changes"][change]))}; their stack-sympy result in `legacy`; '
                                'below, "Grading changes")' for change, count in sorted(written.get(suite, {}).items()))
                lines.append(f'| `{suite}.jsonl` | {info["rows"]} | {source}; recorded with stack-sympy `{stack[:12]}` '
                             f'(Python {", ".join(info["python"])}){later} | {licence} |')
        helm = manifest.get('recorded', {}).get('stack/questions-helm')
        if helm:
            sources = {entry['file']: entry for entry in
                       json.loads((ROOT / 'examples' / 'stack' / 'upstream' / 'sources.json').read_text(encoding='utf-8'))}
            files = [sources[path.rsplit('/', 1)[1]] for path in golden_stack.HELM]
            lines += ['', '### HELM samples, CC BY-NC 4.0: `stack/questions-helm.jsonl`', '',
                      f'**This table is NonCommercial test data.** Its {helm["rows"]} rows are derived from two HELM questions of',
                      f'STACK\'s sample library (`{files[0]["repository"]}` at `{files[0]["commit"][:12]}`, '
                      + ', '.join(f'`{entry["path"]}`' for entry in files) + '),',
                      'copied unchanged as ' + ', '.join(f'`{path}`' for path in golden_stack.HELM) + ' (`examples/stack/upstream/sources.json`).',
                      '**Licence: CC-BY-NC-4.0** (Creative Commons Attribution-NonCommercial 4.0,',
                      '`examples/stack/upstream/HELM-COPYING.txt`), for the two questions and for the rows derived from them.',
                      'They are test data only: no wheel, page script or package of ctm-checkers contains them, and the',
                      'NonCommercial condition does not apply to ctm-checkers\' code, which is AGPL-3.0-or-later. Whoever reuses',
                      'the two questions or these rows must respect CC BY-NC 4.0 (no commercial use; credit HELM and STACK).',
                      'AC decided on 20 October 2026 to keep them, clearly labelled.']
        course = manifest.get('recorded', {}).get('stack/questions-course')
        if course:
            record = json.loads((ROOT / 'examples' / 'stack' / 'course-examples-provenance.json').read_text(encoding='utf-8'))
            rows = [json.loads(line) for line in (GOLDEN / 'stack' / 'questions-course.jsonl').read_text(encoding='utf-8').splitlines() if line]
            checkers = sorted({row['input']['python_checkers'] for row in rows if 'python_checkers' in row['input']})
            lines += ['', '### Course material: `stack/questions-course.jsonl`', '',
                      f'**This table is course material.** Its {course["rows"]} rows are derived from three STACK questions that CTM',
                      f'wrote from the course `{record["repository"]}` by {record["author"]} ({record["source"]};',
                      '`examples/stack/course-sources/uke3-excerpts.md` holds the excerpts):',
                      ', '.join(f'`{path}`' for path in golden_stack.COURSE_DERIVED) + '.',
                      '`examples/stack/course-examples-provenance.json` records the source, its SHA-256 and every change.',
                      f'**Licence: {record["license"]}** (Creative Commons Attribution-ShareAlike 4.0), for the questions and for',
                      f'what the rows derive from them; credit {record["author"]} and the course when you reuse them. As in the',
                      'project table, the checker files (' + ', '.join(f'`{path}`' for path in checkers) + '), which rows name and whose',
                      'source the imports of the questions that use them hold, and the generated answers (`tools/golden_stack.py`) are',
                      'AGPL-3.0-or-later. CC BY-SA 4.0 is not the licence of ctm-checkers\' code (AGPL-3.0-or-later).',
                      'AC decided on 20 October 2026 that these committed',
                      'files have a table of their own (`course-b-rank-pivots.xml` is S-01\'s test case). No other table holds rows',
                      'of course material, and rows generated from the course repositories themselves (ctm-demo, ingmat3a) stay',
                      'in the umbrella\'s parity harness (step-2 design §13 item 7).']
    changes = manifest.get('changes', {})
    if changes:
        counted = {}
        for path in table_files():
            for row in read_rows(path):
                for change in row.get('changes', []):
                    counted.setdefault(change, {}).setdefault(row['suite'], 0)
                    counted[change][row['suite']] += 1
        lines += ['', '## Grading changes', '',
                  'A grading change after the recording (CHANGELOG, "Grading changes") wrote the rows it changed with',
                  'ctm-checkers\' own code (`tools/golden.py update`), and the rows it added; a row whose result changed',
                  'keeps its earlier result as `legacy` and names the change in `changes`. Inputs and licences are',
                  'those of the table.', '']
        for change, info in sorted(changes.items()):
            lines.append(f'- {change}: ctm-checkers {", ".join(change_versions(info))} (Python {info["python"]}); rows naming it: '
                         + ', '.join(f'`{suite}.jsonl` {count}' for suite, count in sorted(counted.get(change, {}).items())) + '.')
    (GOLDEN / 'PROVENANCE.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('verify', help='run every row and compare')
    check.add_argument('--adapter', default='wheel', choices=('wheel', 'src', 'installed'))
    check.add_argument('--wheel', action='append', help='a wheel or a folder with ctm_checkers (adapter wheel; repeatable: '
                       'ctm-checkers\' wheel, then the STACK engine\'s; default: those in _extensions/ctm-checkers/)')
    check.add_argument('--variants', help="math-exercise checkout whose variants.py runs the rounding rows of variants.py")
    check.add_argument('--umbrella', help='ctm-assessment checkout at the commit in tools/pins.json (default: _ci/ctm-assessment)')
    check.add_argument('--suite', action='append', default=[], help='regular expression on the table path (repeatable)')
    check.add_argument('--max-diffs', type=int, default=20)
    check.add_argument('--fail-fast', action='store_true', help='stop at the first row that is not reproduced')
    upd = commands.add_parser('update', help='after a grading change: run every row with ctm_checkers from src/ and write the results')
    upd.add_argument('--change', required=True, help='the grading change, as the CHANGELOG names it (e.g. S-01)')
    upd.add_argument('--stack-sympy', help='stack-sympy checkout (the commit in tools/pins.json): the questions\' seeds, from its site pages')
    upd.add_argument('--stack-probes', help="the stack-sympy audit's probes (to regenerate stack/probes too)")
    upd.add_argument('--suite', action='append', default=[], help='regular expression on the table path (repeatable)')
    upd.add_argument('--drop-stale', action='store_true',
                     help="remove the STACK rows that today's inputs no longer give (the CHANGELOG names them; check-changelog)")
    upd.add_argument('--umbrella', help='ctm-assessment checkout at the commit in tools/pins.json (default: _ci/ctm-assessment)')
    dif = commands.add_parser('diff', help='the golden diff against a Git commit, in Markdown')
    dif.add_argument('--base', default='origin/main', help='Git commit to compare with (default: origin/main)')
    dif.add_argument('--rows', action='store_true', help='also list each changed or added STACK answer row')
    chk = commands.add_parser('check-changelog', help='rules for a pull request that changes golden rows (H2, names, version, CHANGELOG)')
    chk.add_argument('--base', default='origin/main', help='Git commit to compare with (the pull request\'s base)')
    options = parser.parse_args(argv)
    use_umbrella(getattr(options, 'umbrella', None))
    if options.command == 'verify':
        return 1 if verify(make_adapter(options), options.suite, options.max_diffs, fail_fast=options.fail_fast) else 0
    if options.command == 'update':
        return update(options.change, options.stack_sympy, options.stack_probes, options.suite, drop_stale=options.drop_stale)
    if options.command == 'diff':
        print(diff_summary(golden_diff(options.base), rows=options.rows), end='')
        return 0
    return check_changelog(options.base)


if __name__ == '__main__':
    sys.exit(main())
