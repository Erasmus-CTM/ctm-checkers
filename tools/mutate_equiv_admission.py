#!/usr/bin/env python3
"""Mutation check of the equivalence reasoning admission (`admitEquiv` in src/ctm_checkers/stack/admission.js).

Each mutant changes one rule in a scratch copy of the repository (the source is rebuilt into the browser bundle there, so that the test that
compares the two still passes), runs tests/stack/test_equiv_admission.py and reports whether the suite fails (the mutant is killed) or passes
(it survives). Run it from the root of the repository:  python tools/mutate_equiv_admission.py"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = 'src/ctm_checkers/stack/admission.js'
MUTANTS = {
    'comments-always-allowed': ("if (!options.comments) return {kind: 'comment'", "if (false) return {kind: 'comment'"),
    'comment-charset-open': ("const EQUIV_COMMENT_CHARS = /^[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@]*$/u;", "const EQUIV_COMMENT_CHARS = /^[^]*$/u;"),
    'comment-backslash-allowed': ("[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@]*$/u;", "[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@\\\\]*$/u;"),
    'comment-brace-allowed': ("[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@]*$/u;", "[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@{}]*$/u;"),
    'comment-dollar-allowed': ("[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@]*$/u;", "[\\p{L}\\p{N} .,;:!?'()\\[\\]+\\-=*\\/@$%#^_~]*$/u;"),
    'comment-length-unbounded': ("text.length > EQUIV_COMMENT_MAX ||", "false ||"),
    'comment-inner-quote': ("if (!/^\"[^\"]*\"$/.test(line) || line.length < 2) {", "if (line.length < 2) {"),
    'too-long-unchecked': ("raw.length > EQUIV_MAX_CHARS ||", "false ||"),
    'control-characters-allowed': ("|| /[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]/.test(raw)) return", "|| false) return"),
    'nul-allowed': ("/[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]/.test(raw)", "/[\\x01-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]/.test(raw)"),
    'line-count-unbounded': ("if (texts.length > EQUIV_MAX_LINES)", "if (false)"),
    'line-count-off-by-one': ("texts.length > EQUIV_MAX_LINES", "texts.length >= EQUIV_MAX_LINES"),
    'blank-lines-kept': (".filter(line => line !== '')", ""),
    'no-trim': ("line.replace(EQUIV_TRIM, '')", "line"),
    'blank-is-admitted': ("if (!texts.length) return {...answer, status: 'blank'", "if (!texts.length) return {...answer, status: 'admitted'"),
    'bad-line-ignored': ("status: bad.length ? 'invalid' : 'admitted'", "status: 'admitted'"),
    'let-any-statement': ("if (tree.kind !== 'equation' || tree.children[0].kind !== 'name')", "if (false)"),
    'let-name-unchecked': ("|| tree.children[0].kind !== 'name')", ")"),
    'let-not-parsed-as-line': ("const let_ = /^let[ \\t]+(.*)$/s.exec(line);", "const let_ = null;"),
    'prefix-equals-dropped': ("if (line[0] === '=') {", "if (false) {"),
    'plus-minus-everywhere': ("if (value === '+-' && !plusMinusMode) unsupported", "if (false) unsupported"),
    # equivalent: admitExpression sets the flag again on entry, so a stale value is never read
    'plus-minus-flag-kept': ("xMode = false; plusMinusMode = false;\n", "xMode = false;\n"),
    'extended-off': ("forbiddenWords: options.forbiddenWords, allowedWords: options.allowedWords, extended: true, plusMinus: true}", "forbiddenWords: options.forbiddenWords, allowedWords: options.allowedWords, extended: false, plusMinus: true}"),
    'insertstars-ignored': ("const base = {insertstars: options.insertstars,", "const base = {insertstars: 5,"),
    'author-names-dropped': ("authorNames: options.authorNames,\n        forbiddenWords", "authorNames: [],\n        forbiddenWords"),
    'forbidden-words-dropped': ("forbiddenWords: options.forbiddenWords, allowedWords", "forbiddenWords: [], allowedWords"),
    'string-in-expression-allowed': ("if (node.kind === 'string') return EQUIV_STRING_MESSAGE;", "if (false) return EQUIV_STRING_MESSAGE;"),
    'string-in-expression-checked-only-in-expression': ("const fault = equivTreeFault(tree);\n        if (fault) return {kind: 'let', ...equivMessage(fault)};", ""),
    'string-in-prefix-equals-allowed': ("const fault = equivTreeFault(result.tree);\n        if (fault) return {kind: 'prefixEquals', ...equivMessage(fault)};", ""),
    'string-after-comment-start-allowed': ("const fault = equivTreeFault(result.tree);\n          return {kind: 'expression', ...(fault ? equivMessage(fault) : result)};", "return {kind: 'expression', ...result};"),
    'string-in-plain-expression-allowed': ("const fault = result.status === 'admitted' ? equivTreeFault(result.tree) : null;\n      if (fault) return {kind: 'expression', ...equivMessage(fault)};", ""),
    'tree-walk-skips-children': ("if (Array.isArray(node.children)) for (const child of node.children) stack.push(child);", ""),
    'scientific-notation-allowed': ("if (node.kind === 'number' && /[eE]/.test(String(node.value))) return EQUIV_SCI_MESSAGE;", ""),
    'scientific-notation-lower-case-only': ("/[eE]/.test(String(node.value))", "/e/.test(String(node.value))"),
    'let-after-equals-allowed': ("if (/^[ \\t]*let(?![A-Za-z0-9_])/i.test(line.slice(1))) return {kind: 'prefixEquals', ...equivMessage(EQUIV_LET_AFTER_EQUALS)};", ""),
    'let-after-equals-case-sensitive': ("/^[ \\t]*let(?![A-Za-z0-9_])/i.test(line.slice(1))", "/^[ \\t]*let(?![A-Za-z0-9_])/.test(line.slice(1))"),
    'let-after-equals-needs-no-space': ("/^[ \\t]*let(?![A-Za-z0-9_])/i", "/^ let(?![A-Za-z0-9_])/i"),
    'string-call-allowed': ("if (node.kind === 'call' && EQUIV_STRING_FUNCTIONS.has(String(node.value).toLowerCase())) return EQUIV_STRING_CALL_MESSAGE.replace('%s', String(node.value));", ""),
    'string-call-only-for-ascii': ("EQUIV_STRING_FUNCTIONS.has(String(node.value).toLowerCase())", "String(node.value).toLowerCase() === 'ascii'"),
    'string-call-list-without-charlist': ("'charat', 'charlist', 'concat',", "'charat', 'concat',"),
    'string-call-list-without-substring': ("'substring', 'supcase', 'tex',", "'supcase', 'tex',"),
    'string-call-list-without-sinvertcase': ("'sinvertcase', 'smake',", "'smake',"),
    'string-call-message-without-name': ("EQUIV_STRING_CALL_MESSAGE.replace('%s', String(node.value))", "EQUIV_STRING_CALL_MESSAGE"),
    'string-call-not-in-tree-walk': ("if (Array.isArray(node.children)) for (const child of node.children) stack.push(child);", "if (Array.isArray(node.children) && node.kind !== 'call') for (const child of node.children) stack.push(child);"),
    'comment-tree-expression': ("tree: {kind: 'string', value: line, children: []}", "tree: null"),
    # equivalent: a refused result carries no tree whatever the line says
    'refused-keeps-tree': ("const refused = result => ({status: result.status, canonical: null, tree: null, feedback: result.feedback});", "const refused = result => ({status: result.status, canonical: null, tree: result.tree, feedback: result.feedback});"),
    'no-comments-message-changed': ("You are not permitted to use comments in this input type.  Please just work line by line.", "No comments."),
    'too-long-message-changed': ("const EQUIV_TOO_LONG = 'Your input is longer than permitted by STACK.';", "const EQUIV_TOO_LONG = 'Too long.';"),
}


# Mutants that change no behaviour: a refused result has no tree whatever the line says, and the flag of `+-` is set on entry of every call.
EQUIVALENT = {'refused-keeps-tree', 'plus-minus-flag-kept'}


def main():
    build = ROOT / 'tools/build.py'
    results = {}
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / 'repo'
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', '__pycache__', 'node_modules', 'work', 'reports'))
        original = (copy / FILE).read_text(encoding='utf-8')
        for name, (old, new) in MUTANTS.items():
            if original.count(old) != 1:
                results[name] = 'NOT APPLICABLE (%d matches)' % original.count(old)
                continue
            (copy / FILE).write_text(original.replace(old, new), encoding='utf-8')
            subprocess.run([sys.executable, str(copy / 'tools/build.py')], cwd=copy, check=True, capture_output=True)
            run = subprocess.run([sys.executable, '-m', 'pytest', 'tests/stack/test_equiv_admission.py', '-x', '-q', '-p', 'no:cacheprovider'], cwd=copy,
                                 capture_output=True, text=True, env={**__import__('os').environ, 'PYTHONPATH': str(copy / 'src')})
            results[name] = 'killed' if run.returncode != 0 else 'SURVIVED'
            print(name, results[name], flush=True)
        (copy / FILE).write_text(original, encoding='utf-8')
    killed = [name for name, value in results.items() if value == 'killed']
    equivalent = [name for name, value in results.items() if value == 'SURVIVED' and name in EQUIVALENT]
    survivors = [name for name, value in results.items() if value != 'killed' and name not in EQUIVALENT]
    print('%d mutants: %d killed, %d equivalent (they survive, and cannot change a verdict), %d survivors or not applicable: %s'
          % (len(MUTANTS), len(killed), len(equivalent), len(survivors), survivors))
    return 1 if survivors else 0


if __name__ == '__main__':
    sys.exit(main())
