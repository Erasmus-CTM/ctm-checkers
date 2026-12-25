"""Parsing answers as math-exercise does (moved verbatim from math-exercise
0.10.0: _math_tf, _build_locals, _split_top, _numeric_not_reduced)."""
from math import gcd
import re

from sympy import E, I, oo, symbols
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations,
    implicit_multiplication_application, convert_xor
)

from .notation import IMAGINARY, notation

TRANSFORMATIONS = (notation,) + standard_transformations + (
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


# What a teacher may say about a variable in `vars`: `vars: x real, n integer`. Each word is a SymPy assumption; "positive" and "integer"
# also imply "real". A variable with no word may be any complex number, as always.
KINDS = {
    "real": {"real": True},
    "positive": {"positive": True},
    "nonnegative": {"nonnegative": True},
    "integer": {"integer": True},
}


def parse_vars(text):
    """The variables of a `vars` text and what is said about each: (names, {name: kind word}).

    Entries are separated by commas or spaces, and a kind word stands directly after its variable (`x real, y positive`, `x y`).
    Only the four kind words, written in lowercase, are kinds. Every other word is a variable, as it always was (`x_real`, `rel`,
    `Real`, `theta`): a misspelt kind is caught when the page is built, not here, so no valid variable name is refused. A kind
    word with no variable before it, or a second kind for one variable, raises ValueError, with the message that the teacher reads."""
    names, kinds, last = [], {}, None
    tokens = text.replace(",", " ").split() if isinstance(text, str) else []
    for token in tokens:
        if token in KINDS:
            if last is None:
                raise ValueError("vars: the word '%s' must stand after a variable, for example 'x %s'" % (token, token))
            if last in kinds:
                raise ValueError("vars: '%s' has two kinds ('%s' and '%s'); write one for each variable" % (last, kinds[last], token))
            kinds[last] = token
            continue
        if token not in names:
            names.append(token)
        last = token
    return names, kinds


def normalized_kinds(kinds):
    """The kinds of a variable as one text, `x real, n integer` (what the request field var_kinds holds)."""
    return ", ".join("%s %s" % (name, kind) for name, kind in kinds.items())


def parse_kinds(text, names):
    """The kinds of the request field var_kinds (`x real, n integer`) as {name: kind word}; a name that is not a variable of `vars` raises ValueError."""
    kinds = {}
    for entry in (text or "").split(","):
        words = entry.split()
        if not words:
            continue
        if len(words) != 2 or words[1].lower() not in KINDS:
            raise ValueError("var_kinds: write each entry as a variable and a kind, 'x positive, n integer'")
        if words[0] not in names:
            raise ValueError("'%s' has a kind but is not in vars" % words[0])
        kinds[words[0]] = words[1].lower()
    return kinds


# The names an answer may use: the exercise's variables (`vars`) as symbols, and `inf` for oo unless it is a variable. A kind word in
# `vars`, or the request's var_kinds, gives the symbol its assumption; the key and the answer are read with the same symbols.
def build_locals(vars, kinds="", plain=False):
    _local = {}
    names, given = parse_vars(vars)
    given.update(parse_kinds(kinds, names))
    if plain:       # the same names with no kind: for judging how an answer is written (see checks.check)
        given = {}
    for _v in names:
        _local[_v] = symbols(_v, **KINDS[given[_v]]) if _v in given else symbols(_v)
    # Local names take precedence, including e for a variable and E for energy.
    # The parser tokenizes scientific numbers before splitting implicit products.
    _local.setdefault("e", E)
    for name in IMAGINARY:
        _local.setdefault(name, I)
    _local.setdefault("inf", oo)
    return _local
