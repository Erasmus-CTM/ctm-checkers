"""The written form of an answer, read from what the student typed.

SymPy simplifies as it parses: `3/12` becomes 1/4, `1/x+1/x` becomes 2/x, `3.1+0.04` becomes 3.14. The value of an answer
is therefore compared on the usual parse (checks.py), and the written form is read here, from a second parse that
changes nothing: every number stays the text that was typed (`3.1400` is not `3.14`), and no sum, product or fraction is
combined. The form rules (exact mode, lowest_terms, single_fraction and reject) use only this reading, so that a
value that is right cannot hide a form that is not, and a rule about one expression cannot refuse another with the
same value.

Every function returns None when the written text cannot be read this way; the caller then keeps its older value-based rule."""
from math import gcd
import tokenize

from sympy import Add, Basic, Function, Integer, Mul, Pow, S, Symbol, gcd as poly_gcd
from sympy.parsing.sympy_parser import (
    auto_symbol, convert_xor, factorial_notation, implicit_multiplication_application, lambda_notation, parse_expr,
    repeated_decimals,
)

_MARK = "#"            # no typed name can start with it: the symbols that stand for the numbers as typed


def _literal_numbers(tokens, local_dict, global_dict):
    """Replaces each number of the text by a call of _lit with the number as typed (a transformation that stands in for
    SymPy's auto_number, which would turn 3.1400 into the number 3.14)."""
    result = []
    for kind, value in tokens:
        lowered = value.lower()
        if kind == tokenize.NUMBER and not lowered.endswith("j") and not lowered.startswith(("0x", "0o", "0b")):
            result += [(tokenize.NAME, "_lit"), (tokenize.OP, "("), (tokenize.STRING, repr(value)), (tokenize.OP, ")")]
        else:
            result.append((kind, value))
    return result


_TRANSFORMATIONS = (
    lambda_notation, auto_symbol, repeated_decimals, _literal_numbers, factorial_notation,
    implicit_multiplication_application, convert_xor,
)


def _normal_number(text):
    """A number as typed, without the differences that change nothing: .5 is 0.5, 1E3 is 1e3, 1e+3 is 1e3. The digits are kept
    as typed: 3.1400 stays 3.1400 (it is not 3.14)."""
    text = text.lower()
    mantissa, _, exponent = text.partition("e")
    if mantissa.startswith("."):
        mantissa = "0" + mantissa
    return mantissa + ("e" + str(int(exponent)) if exponent else "")


_ALIASES = {"ln": "log", "abs": "Abs"}
_FUNCTIONS = None
_OPERATORS = ("Add", "Mul", "Pow", "Mod", "Or", "And", "Xor", "Not", "Eq", "Ne", "Gt", "Lt", "Ge", "Le")


def _functions():
    """Every function and class that an answer may call (SymPy's, and abs, min, max, pow, round, sum, divmod) as a function
    that computes nothing: sin(x) stays sin(x), integrate(...) is not integrated, Integer(0) is not 0. ln is log and abs is Abs."""
    global _FUNCTIONS
    if _FUNCTIONS is None:
        namespace = {}
        exec("from sympy import *", namespace)          # SymPy's own namespace; no learner text
        names = {name: value for name, value in namespace.items()
                 if not name.startswith("_") and callable(value) and not isinstance(value, Basic)}
        names.update({name: None for name in ("abs", "min", "max", "pow", "round", "sum", "divmod")})
        for name in _OPERATORS:         # parse_expr(evaluate=False) writes + * ** % == and the like as calls of these
            names.pop(name, None)
        _FUNCTIONS = {name: Function(_ALIASES.get(name, name)) for name in names}
    return _FUNCTIONS


def written(text, local):
    """The expression as typed, with nothing combined or computed and each number as a symbol of its own text; None if it cannot be read."""
    try:
        names = dict(_functions())
        names.update(local)
        names["_lit"] = lambda number: Symbol(_MARK + _normal_number(number))
        tree = parse_expr(str(text), local_dict=names, transformations=_TRANSFORMATIONS, evaluate=False)
    except Exception:
        return None
    return tree if isinstance(tree, Basic) else None        # (a list or a tuple of numbers is not read)


def _number_text(node):
    """The text of a number as typed, else None."""
    return node.name[1:] if isinstance(node, Symbol) and node.name.startswith(_MARK) else None


def _is_integer_text(text):
    return text is not None and text.isdigit()


def _args(node, kind):
    """The arguments of a sum or product, with the sums or products inside it taken in: (a+b)+c is a+b+c."""
    for arg in node.args:
        if isinstance(arg, kind):
            yield from _args(arg, kind)
        else:
            yield arg


def shape(node):
    """A text that is the same for two expressions written alike: the same numbers as typed, the same operations, in any order of
    the terms of a sum and the factors of a product, however spaced or bracketed (2x and 2*x are the same). Also the same: exp(a) and
    E**a, E and exp(1); and a 1 that is typed as a numerator in a product (1/2*x is x/2) or as a factor of -1 (-1*x is -x)."""
    text = _number_text(node)
    if text is not None:
        return _MARK + text
    if node is S.Exp1:
        return "exp(" + _MARK + "1)"
    if isinstance(node, Pow) and node.base is S.Exp1:
        return "exp(" + shape(node.exp) + ")"
    if isinstance(node, Add):
        return "Add(" + ",".join(sorted(shape(arg) for arg in _args(node, Add))) + ")"
    if isinstance(node, Mul):
        factors = list(_args(node, Mul))
        if len(factors) > 1 and any(factor == S.NegativeOne or _negative_power(factor) is not None for factor in factors):
            factors = [factor for factor in factors if _number_text(factor) != "1"] or factors
        return "Mul(" + ",".join(sorted(shape(factor) for factor in factors)) + ")"
    if not node.args:
        return type(node).__name__ + ":" + str(node)
    return type(node).__name__ + "(" + ",".join(shape(arg) for arg in node.args) + ")"


def same_written(a, b, local):
    """True or False: a and b are written alike (see shape). None if one cannot be read."""
    first, second = written(a, local), written(b, local)
    if first is None or second is None:
        return None
    try:
        return shape(first) == shape(second)
    except Exception:
        return None


# --- fractions ---------------------------------------------------------------------------------------------------------


def _negative_power(node):
    """For a power with a negative whole exponent (1/b is b**-1, and b**-2 too): the exponent as a positive number, else None."""
    if not isinstance(node, Pow):
        return None
    exponent = node.exp
    if exponent == S.NegativeOne:
        return 1
    if isinstance(exponent, Mul) and len(exponent.args) == 2 and exponent.args[0] == S.NegativeOne:
        text = _number_text(exponent.args[1])
        if _is_integer_text(text) and int(text) > 0:
            return int(text)
    return None


def _has_division(node):
    """A division among the terms and factors, or in a base: not inside a function's argument or an exponent."""
    if _negative_power(node) is not None:
        return True
    if isinstance(node, (Add, Mul)):
        return any(_has_division(arg) for arg in node.args)
    return isinstance(node, Pow) and _has_division(node.base)


def _nodes(node):
    yield node
    for arg in node.args:
        yield from _nodes(arg)


def _structure(node):
    """The sums, products and powers of the expression, not what is inside a function's argument or an exponent."""
    yield node
    if isinstance(node, (Add, Mul)):
        for arg in node.args:
            yield from _structure(arg)
    elif isinstance(node, Pow):
        yield from _structure(node.base)


def sum_of_fractions(tree):
    """True if a sum in the expression has a fraction among its terms (1/x + 1/x, 1/2 + x, (1/x + 1)/y), or a fraction has a fraction
    as its denominator: the expression is then not one fraction. A division inside a function (sin(x/2)) or an exponent does not count."""
    for node in _structure(tree):
        if isinstance(node, Add) and any(_has_division(arg) for arg in node.args):
            return True
        if _negative_power(node) is not None and _has_division(node.base):
            return True
    return False


def _restore(node):
    """The numbers as typed back as numbers."""
    from sympy import Rational
    marks = {}
    for symbol in node.atoms(Symbol):
        text = _number_text(symbol)
        if text is not None:
            try:
                marks[symbol] = Rational(text)
            except Exception:
                pass
    return node.xreplace(marks)


def _quotient_parts(node):
    """The factors above and below the line of a product with a division in it: (above, below), each a list; None if it has no division."""
    above, below = [], []
    for factor in _args(node, Mul):
        power = _negative_power(factor)
        if power is None:
            above.append(factor)
        else:
            for part in (_args(factor.base, Mul) if isinstance(factor.base, Mul) else [factor.base]):
                below.append(part if power == 1 else Pow(part, Integer(power)))
    return (above, below) if below else None


def _whole_part(factors):
    """The product of the whole numbers among the factors (as typed), whether a decimal number is among them, and the other factors."""
    product, decimal, rest = 1, False, []
    for factor in factors:
        text = _number_text(factor)
        if _is_integer_text(text):
            product *= int(text)
        elif text is not None:
            decimal = True
        elif factor == S.NegativeOne:
            continue
        else:
            rest.append(factor)
    return product, decimal, rest


_MOST_TERMS = 64


def _terms(node):
    """About how many terms the product of a numerator or denominator has once it is written out; more than _MOST_TERMS is not counted."""
    if isinstance(node, Add):
        count = sum(_terms(arg) for arg in node.args)
    elif isinstance(node, Mul):
        count = 1
        for arg in node.args:
            count *= _terms(arg)
            if count > _MOST_TERMS:
                break
    elif isinstance(node, Pow):
        count = _terms(node.base)
        exponent = node.exp
        power = int(_number_text(exponent)) if _is_integer_text(_number_text(exponent)) else (int(exponent) if isinstance(exponent, Integer) else 1)
        if count > 1 and power > 1:
            count = count ** power if power <= 6 else _MOST_TERMS + 1
    else:
        count = 1
    return min(count, _MOST_TERMS + 1)


def _base_of(factor):
    """A factor as its base: x**3 is x. (A power of a whole number of a sum is the sum.)"""
    if isinstance(factor, Pow):
        exponent = factor.exp
        if isinstance(exponent, Integer) or _is_integer_text(_number_text(exponent)):
            return factor.base
    return factor


def not_in_lowest_terms(tree):
    """True if a fraction in the expression, as written, can be reduced: its numerator and denominator have a whole number in
    common (3/12, 2*x/(4*y), 6*x/9), or the same factor (x*(x+1)/(x*y), (x+1)**3000/(x+1)**2999), or a whole number or factor in common
    with a sum ((2*x+2)/4), or have a decimal number in them (2.5/10). A decimal number on its own (0.25) is not a fraction.
    The same written base above and below the line is found without writing anything out. A common factor is looked for
    (sympy.gcd) only when numerator and denominator are small once written out; a larger one is left to the value-based rule."""
    for node in _nodes(tree):
        if not isinstance(node, Mul):
            continue
        parts = _quotient_parts(node)
        if parts is None:
            continue
        above, below = parts
        top, top_decimal, top_rest = _whole_part(above)
        bottom, bottom_decimal, bottom_rest = _whole_part(below)
        if top_decimal or bottom_decimal or (top > 0 and bottom > 0 and gcd(top, bottom) > 1):
            return True
        if not (top_rest or bottom_rest):
            continue
        if {shape(_base_of(f)) for f in top_rest} & {shape(_base_of(f)) for f in bottom_rest}:
            return True
        if _terms(Mul(*top_rest)) > _MOST_TERMS or _terms(Mul(*bottom_rest)) > _MOST_TERMS:
            continue
        try:
            common = poly_gcd(_restore(Mul(top, *top_rest)), _restore(Mul(bottom, *bottom_rest)))
        except Exception:
            continue
        if common.free_symbols or (common.is_number and abs(common) != 1):
            return True
    return False


def exact_same(student, key, local):
    """For exact mode: True if the answer is written like the key and has no fraction that can be reduced; False if not, also when the
    key can be read and the answer cannot; None if the key cannot be read (the earlier comparison then decides)."""
    wanted = written(key, local)
    if wanted is None:
        return None
    typed = written(student, local)
    if typed is None:
        return False
    try:
        if shape(typed) != shape(wanted):
            return False
        return not not_in_lowest_terms(typed)
    except Exception:
        return None


def has_unreduced_fraction(text, local):
    """True or False for exact mode: a fraction with a common whole number or factor, anywhere in the answer. None if unreadable."""
    tree = written(text, local)
    try:
        return None if tree is None else not_in_lowest_terms(tree)
    except Exception:
        return None


def form_problem(text, form, local):
    """True if the answer as written is not in the form (lowest_terms or single_fraction); False if it is; None for another form or
    an answer that cannot be read."""
    if form not in ("lowest_terms", "single_fraction"):
        return None
    tree = written(text, local)
    if tree is None:
        return None
    try:
        return not_in_lowest_terms(tree) if form == "lowest_terms" else sum_of_fractions(tree)
    except Exception:
        return None
