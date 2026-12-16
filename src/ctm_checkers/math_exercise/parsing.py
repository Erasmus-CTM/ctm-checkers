"""Parsing answers as math-exercise does (moved verbatim from math-exercise
0.10.0: _math_tf, _build_locals, _split_top, _numeric_not_reduced)."""
from math import gcd
import re

from sympy import oo, symbols
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations,
    implicit_multiplication_application, convert_xor
)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application, convert_xor,
)

_FRAC_RE = re.compile(r"(-?\d+)\s*/\s*(-?\d+)")


# The decimal numbers of an answer read as the exact rationals they are written as (0.1 is 1/10), for the comparisons that must not
# round: a token transformation that runs before auto_number, so that only literals change (Float(7, 3) stays a Float).
# A decimal literal of more than 64 digits or with an exponent above 10000, or with a digit separator (1_0.5), is refused.
EXACT_MAX_DIGITS = 64
EXACT_MAX_EXPONENT = 10000


def exact_decimals(tokens, local_dict, global_dict):
    import tokenize
    result = []
    for kind, value in tokens:
        lowered = value.lower()
        if kind == tokenize.NUMBER and not lowered.startswith(('0x', '0o', '0b')) and not lowered.endswith('j') \
                and ('.' in lowered or 'e' in lowered):
            if '_' in value:
                raise ValueError('a number with a digit separator is not read exactly')
            mantissa, _, exponent = lowered.partition('e')
            if len(mantissa.replace('.', '')) > EXACT_MAX_DIGITS or (exponent and abs(int(exponent)) > EXACT_MAX_EXPONENT):
                raise ValueError('a decimal number too large to be read exactly')
            result += [(tokenize.NAME, 'Rational'), (tokenize.OP, '('), (tokenize.STRING, repr(value)), (tokenize.OP, ')')]
        else:
            result.append((kind, value))
    return result


EXACT_TRANSFORMATIONS = (exact_decimals,) + TRANSFORMATIONS


def numeric_not_reduced(raw):
    # True if raw contains any literal int/int fraction that is not fully
    # reduced (e.g. the "2/4" inside "1/4 + 2/4"). SymPy auto-reduces
    # Rationals as soon as they are parsed/combined, so this has to scan
    # the original text, not the parsed expression.
    for _m in _FRAC_RE.finditer(raw):
        num, den = int(_m.group(1)), int(_m.group(2))
        if den != 0 and gcd(abs(num), abs(den)) != 1:
            return True
    return False


def split_top(s, sep=","):
    parts = []
    depth = 0
    cur = ""
    for ch in s:
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip() != ""]


# The names an answer may use: the exercise's variables (`vars`, separated by
# spaces or commas) as symbols, and `inf` for oo unless it is a variable.
def build_locals(vars):
    _local = {}
    if vars.strip():
        for _v in vars.replace(",", " ").split():
            _v = _v.strip()
            if _v: _local[_v] = symbols(_v)
    _local.setdefault("inf", oo)
    return _local
