"""The accuracy options of a numerical input (mindp, maxdp, minsf, maxsf, intnum, floatnum, rationalnum, realnum), as the Python port
computes them, against what the unmodified classes of STACK printed for the same answers (data/php-numerical-options.json.gz,
recorded by tests/native/test_php_parity_inputs.py of ctm-stack's oracle: stack_ast_container::get_decimal_digits, is_int and
inputbase::validation_display)."""
import gzip
import json
from pathlib import Path

from ctm_checkers.stack.expressions import parse
from ctm_checkers.stack.student_input import decimal_digits, fix_stars, is_integer_answer, numerical_messages, student_text

DATA = json.loads(gzip.decompress((Path(__file__).parent / 'data/php-numerical-options.json.gz').read_bytes()))


def tree_of(text):
    typed = student_text(text)
    return parse(fix_stars(typed, 1).text, insertstars=1, _written=True), typed


def test_digits_and_integers_are_stacks():
    checked = 0
    for row in DATA['digits']:
        if not row['valid']:
            continue
        tree, typed = tree_of(row['text'])
        assert decimal_digits(tree) == row['digits'], row['text']
        assert is_integer_answer(typed) == row['isint'], row['text']
        checked += 1
    assert checked > 35


def test_the_messages_of_the_options_are_stacks():
    for row in DATA['messages']:
        tree, typed = tree_of(row['text'])
        flags = {'float': row['flags'].get('floatnum'), 'rational': row['flags'].get('rationalnum'), 'real': row['flags'].get('realnum')}
        ours = numerical_messages(row['extra'], decimal_digits(tree), is_integer_answer(typed), flags)
        assert [' '.join(m.split()) for m in ours] == row['errors'], row
    assert len(DATA['messages']) > 2000
