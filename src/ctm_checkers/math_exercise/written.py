"""The written form of an answer, read from what the student typed.

SymPy simplifies as it parses: `3/12` becomes 1/4, `1/x+1/x` becomes 2/x, `3.1+0.04` becomes 3.14. The value of an answer
is therefore compared on the usual parse (checks.py), and the written form is read here, from a second parse that
changes nothing: every number stays the text that was typed (`3.1400` is not `3.14`), and no sum, product or fraction is
combined. The form rules (exact mode, lowest_terms, single_fraction and reject) use only this reading, so that a
value that is right cannot hide a form that is not, and a rule about one expression cannot refuse another with the
same value.

Every function returns None when the written text cannot be read this way; the caller then keeps its older value-based rule."""
from math import comb, gcd
from io import StringIO
import tokenize

from sympy import Add, Basic, Dummy, Function, Integer, Mul, Pow, Rational, S, Symbol, expand, factor, signsimp, gcd as poly_gcd
from sympy.parsing.sympy_parser import (
    auto_symbol, convert_xor, factorial_notation, implicit_multiplication_application, lambda_notation, parse_expr,
    repeated_decimals,
)
from .numeric import CannotCheck
from .notation import notation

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
    notation, lambda_notation, auto_symbol, repeated_decimals, _literal_numbers, factorial_notation,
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


def _group_chain(text):
    """Group long sums and products before SymPy walks their left-deep syntax tree.

    Only group at top-level binary separators. The written shape flattens
    these groups again. A sign in a number such as 1e+20 is not a separator.
    """
    if len(text) < 512 or "\n" in text:
        return text
    depth, previous = 0, None
    sums, products = [], []
    for token in tokenize.generate_tokens(StringIO(text).readline):
        op = token.string
        if op in ("(", "[", "{"):
            depth += 1
        elif op in (")", "]", "}"):
            depth -= 1
        elif not depth and op in ("+", "-", "*") and previous is not None and (
                previous.type in (tokenize.NUMBER, tokenize.NAME) or previous.string in (")", "]", "}")):
            (products if op == "*" else sums).append(token.start[1])
        previous = token
    cuts = sums if sums else products
    if len(cuts) < 128:
        return text
    # A leading minus belongs to the first term of its group.
    start, parts = 0, []
    for end in cuts[31::32]:
        parts.append("(" + text[start:end] + ")")
        if text[end] == "-":
            parts.append("+")
            start = end
        else:
            parts.append(text[end])
            start = end + 1
    return "".join(parts) + "(" + text[start:] + ")"


def written(text, local):
    """The expression as typed, with nothing combined or computed and each number as a symbol of its own text; None if it cannot be read."""
    try:
        names = dict(_functions())
        names.update(local)
        names["_lit"] = lambda number: Symbol(_MARK + _normal_number(number))
        tree = parse_expr(_group_chain(str(text)), local_dict=names, transformations=_TRANSFORMATIONS, evaluate=False)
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


_HALF = "Pow(" + _MARK + "2,Integer:-1)"        # the exponent 1/2 as shape() writes it


def _mul_factors(node):
    """The factors of a product, with the sums or products inside it taken in, and a minus sign in a denominator taken out
    (3/(-4) is -1 * 3 * 1/4, so -3/4 and 3/(-4) are written alike)."""
    factors = []
    for factor in _args(node, Mul):
        base = factor.base if isinstance(factor, Pow) else None
        if _negative_power(factor) == 1 and isinstance(base, Mul) and S.NegativeOne in base.args:
            rest = [arg for arg in base.args if arg != S.NegativeOne]
            if rest:
                factors += [S.NegativeOne, Pow(rest[0] if len(rest) == 1 else Mul(*rest, evaluate=False), S.NegativeOne, evaluate=False)]
                continue
        factors.append(factor)
    return factors


def _without_minus(exponent):
    """For an exponent with a minus sign as a factor (-1, -x, -1/2): what is left of it (None for -1 itself); else False."""
    if exponent == S.NegativeOne:
        return None
    if isinstance(exponent, Mul):
        factors = _mul_factors(exponent)
        if S.NegativeOne in factors:
            rest = [factor for factor in factors if factor != S.NegativeOne]
            if rest:
                return rest[0] if len(rest) == 1 else Mul(*rest, evaluate=False)
    return False


def _reciprocal_power(node, plain):
    """b**(-e) is written as 1/b**e: x**(-1) is 1/x, x**(-1/2) is 1/sqrt(x), x**(-2) is 1/x**2. None for another power."""
    rest = _without_minus(node.exp)
    if rest is False:
        return None
    inner = shape(node.base, plain)
    if rest is not None and shape(rest, plain) != _MARK + "1":
        inner = shape(Pow(node.base, rest, evaluate=False), plain)
    return "Pow(" + inner + ",Integer:-1)"


def _exp_shape(argument, plain):
    """exp(a) and E**a are written alike, and exp(-a) is 1/exp(a)."""
    rest = _without_minus(argument)
    if rest is False:
        return "exp(" + shape(argument, plain) + ")"
    return "Pow(exp(" + (_MARK + "1" if rest is None else shape(rest, plain)) + "),Integer:-1)"


def shape(node, plain=False):
    """A text that is the same for two expressions written alike: the same numbers as typed, the same operations, in any order of
    the terms of a sum and the factors of a product, however spaced or bracketed (2x and 2*x are the same). Also the same: exp(a) and
    E**a, E and exp(1); sqrt(a) and a**(1/2); 1/a and a**(-1); -3/4 and 3/(-4); and a 1 that is typed as a numerator in a product
    (1/2*x is x/2) or as a factor of -1 (-1*x is -x). With plain, a term 0 and a factor 1 are left out as well (x+0, 1*x)."""
    text = _number_text(node)
    if text is not None:
        return _MARK + text
    if node is S.Exp1:
        return "exp(" + _MARK + "1)"
    if isinstance(node, Pow):
        if node.base is S.Exp1:
            return _exp_shape(node.exp, plain)
        reciprocal = _reciprocal_power(node, plain)
        if reciprocal is not None:
            return reciprocal
    if type(node).__name__ == "exp" and len(node.args) == 1:
        return _exp_shape(node.args[0], plain)
    if type(node).__name__ == "sqrt" and len(node.args) == 1:
        return "Pow(" + shape(node.args[0], plain) + "," + _HALF + ")"
    if type(node).__name__ == "root" and len(node.args) == 2:
        return "Pow(" + shape(node.args[0], plain) + ",Pow(" + shape(node.args[1], plain) + ",Integer:-1))"
    if isinstance(node, Add):
        terms = [shape(arg, plain) for arg in _args(node, Add)]
        if plain:
            terms = [term for term in terms if term != _MARK + "0"] or terms
            if len(terms) == 1:
                return terms[0]
        return "Add(" + ",".join(sorted(terms)) + ")"
    if isinstance(node, Mul):
        factors = _mul_factors(node)
        if len(factors) > 1 and (plain or any(factor == S.NegativeOne or _negative_power(factor) is not None for factor in factors)):
            factors = [factor for factor in factors if _number_text(factor) != "1"] or factors
        parts = sorted(shape(factor, plain) for factor in factors)
        if len(factors) == 1 and (plain or _negative_power(factors[0]) is not None):
            return parts[0]
        return "Mul(" + ",".join(parts) + ")"
    if not node.args:
        return type(node).__name__ + ":" + str(node)
    return type(node).__name__ + "(" + ",".join(shape(arg, plain) for arg in node.args) + ")"


def same_trivially(a, b, local):
    """True or False: a and b are written alike once a term 0 and a factor 1 are left out (x+0 and 1*x are x). None if one cannot be read."""
    first, second = written(a, local), written(b, local)
    if first is None or second is None:
        return None
    try:
        return shape(first, True) == shape(second, True)
    except Exception:
        return None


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


def _denominator_power(node):
    """The positive exponent below the fraction bar, including 1/2 in x^(-1/2).

    A negative argument of exp, also written as a power of E, stays inside the function.
    """
    if not isinstance(node, Pow):
        return None
    # A slash introduces the actual integer -1. A typed exponent keeps
    # its literal tokens, so 1/E still has a written division.
    if node.base is S.Exp1 and node.exp is not S.NegativeOne:
        return None
    whole = _negative_power(node)
    if whole is not None:
        return Integer(whole)
    rest = _without_minus(node.exp)
    return None if rest is False else rest


def _has_division(node):
    """A division among the terms and factors, or in a base: not inside a function's argument or an exponent."""
    if _denominator_power(node) is not None:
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
        if _denominator_power(node) is not None and _has_division(node.base):
            return True
    return False


def _restore(node):
    """The numbers as typed back as numbers."""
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
        power = _denominator_power(factor)
        if power is None:
            above.append(factor)
        elif not isinstance(power, Integer):
            # Keep a root of a product intact. Splitting it can change its value.
            below.append(Pow(factor.base, power, evaluate=False))
        else:
            for part in (_args(factor.base, Mul) if isinstance(factor.base, Mul) else [factor.base]):
                below.append(part if power == 1 else Pow(part, power))
    return (above, below) if below else None


def _is_decimal(node):
    text = _number_text(node)
    return text is not None and not _is_integer_text(text)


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
            # A binomial to power n has n+1 terms, not 2**n. For a
            # multinomial count all combinations with repetition.
            count = comb(count + power - 1, power) if power < _MOST_TERMS else _MOST_TERMS + 1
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


def _large_factor(factor):
    # A sparse polynomial like x**1000000+1 is small as written but a
    # dense polynomial gcd can still allocate a million coefficients.
    return _terms(factor) > _MOST_TERMS or any(
        _is_integer_text(_number_text(power.exp)) and int(_number_text(power.exp)) > 256
        for power in factor.atoms(Pow))


def _integer_factor(large, small):
    """Check a sum of monomials against an integer without expanding powers.

    Combine equal monomials modulo the divisor first. For example x**257+x
    has content 1 even though every integer substitution is even, whereas
    x**257+x*x**256 has content 2.
    """
    divisor = int(small)
    coefficients = {}
    for term in (_args(large, Add) if isinstance(large, Add) else (large,)):
        coefficient, powers = 1, {}
        for factor in (_args(term, Mul) if isinstance(term, Mul) else (term,)):
            base, exponent = factor.as_base_exp()
            text = _number_text(exponent)
            if _is_integer_text(text):
                exponent = int(text)
            elif isinstance(exponent, Integer) and exponent >= 0:
                exponent = int(exponent)
            else:
                return None
            text = _number_text(base)
            if _is_integer_text(text) or isinstance(base, Integer):
                coefficient = coefficient * pow(int(text or base), exponent, divisor) % divisor
            elif isinstance(base, Symbol) and text is None:
                if exponent:
                    powers[base] = powers.get(base, 0) + exponent
            else:
                return None
        monomial = frozenset(powers.items())
        coefficients[monomial] = (coefficients.get(monomial, 0) + coefficient) % divisor
    return gcd(divisor, *coefficients.values()) > 1


def _linear_factor(large, small):
    """Test a primitive linear divisor at its root without expanding the other factor."""
    if _large_factor(small):
        return None
    divisor = _restore(small)
    if len(divisor.free_symbols) != 1:
        return None
    symbol, = divisor.free_symbols
    polynomial = divisor.as_poly(symbol)
    if polynomial is None or polynomial.degree() != 1 or polynomial.domain.is_ZZ is not True or polynomial.content() != 1:
        return None
    root = -polynomial.nth(0) / polynomial.nth(1)
    # Evaluate the written tree from the leaves, bounding powers *before*
    # substitution can turn a short expression into an enormous integer.
    def at_root(node):
        if node == symbol:
            return root
        text = _number_text(node)
        if _is_integer_text(text):
            return Integer(text)
        if isinstance(node, Integer):
            return node
        if not isinstance(node, (Add, Mul, Pow)):
            return None
        values = [at_root(a) for a in node.args]
        if None in values:
            return None
        sizes = [abs(v.p).bit_length() + v.q.bit_length() for v in values]
        if isinstance(node, Pow):
            base, exponent = values
            if not exponent.is_Integer or exponent < 0 or (base not in (0, 1, -1) and sizes[0] * exponent > 100000):
                return None
        elif sum(sizes) > 100000:
            return None
        return node.func(*values)

    value = at_root(large)
    return None if value is None else value == 0


def not_in_lowest_terms(tree, strict=False):
    """True if a fraction in the expression, as written, can be reduced: its numerator and denominator have a whole number in
    common (3/12, 2*x/(4*y), 6*x/9), or the same factor (x*(x+1)/(x*y), (x+1)**3000/(x+1)**2999), or a whole number or factor in common
    with a sum ((2*x+2)/4), or have a decimal number in them (2.5/10). A decimal number on its own (0.25) is not a fraction.
    The same written base above and below the line is found without writing anything out. A common factor is looked for
    (sympy.gcd) only when numerator and denominator are small once written out. For larger factors check sparse
    coefficients against an integer or try the factor theorem with a linear divisor.
    If that is inconclusive, report the limit without expanding the fraction. With strict, a quotient that is not one fraction is a fault as well: a fraction
    of fractions ((3/5)/(4/5)) and a chain of divisions (x/2/y)."""
    undecided = False
    for node in _nodes(tree):
        if not isinstance(node, Mul):
            continue
        parts = _quotient_parts(node)
        if parts is None:
            continue
        above, below = parts
        if strict and (sum(1 for factor in _args(node, Mul) if _denominator_power(factor) is not None) > 1
                       or any(_has_division(factor) for factor in above + below)):
            return True
        if strict and any(_is_decimal(inner) for factor in above + below for inner in _structure(factor)):
            return True         # a decimal number in the sums, products and bases of the numerator or denominator ((x+0.5)/2), not in a function or an exponent
        top, top_decimal, top_rest = _whole_part(above)
        bottom, bottom_decimal, bottom_rest = _whole_part(below)
        if (strict and (top_decimal or bottom_decimal)) or (bottom > 0 and gcd(top, bottom) > 1):
            return True
        if top == 0 and bottom_rest:
            # Zero divided by a nonconstant expression reduces to zero.
            return True
        if not (top_rest or bottom_rest):
            continue
        if {shape(_base_of(f)) for f in top_rest} & {shape(_base_of(f)) for f in bottom_rest}:
            return True
        # a factor in common between numerator and denominator is a factor of one of the factors above and one of those below
        # (the whole numbers as one factor each), so each pair is compared without writing out the powers
        tops = [_base_of(f) for f in top_rest] + ([Integer(top)] if top > 1 else [])
        bottoms = [_base_of(f) for f in bottom_rest] + ([Integer(bottom)] if bottom > 1 else [])
        for upper in tops:
            for lower in bottoms:
                if upper.is_Integer and lower.is_Integer:
                    continue
                if _large_factor(upper) or _large_factor(lower):
                    large, small = (upper, lower) if _large_factor(upper) else (lower, upper)
                    shared = _integer_factor(large, small) if small.is_Integer else _linear_factor(large, small)
                    if shared is None:
                        raise CannotCheck("the fraction is too large to check for common factors")
                    if shared:
                        return True
                    continue
                try:
                    common = poly_gcd(_restore(upper), _restore(lower))
                except Exception:
                    undecided = True
                    continue
                if common.free_symbols or (common.is_number and abs(common) != 1):
                    return True
    return None if undecided else False


def exact_same(student, key, local):
    """For exact mode: True if the answer is written like the key and has no fraction that can be reduced; False if not, also when the
    key can be read and the answer cannot; None if the key cannot be read (the earlier comparison then decides)."""
    wanted = written(key, local)
    if wanted is None:
        return None
    typed = wanted if student == key else written(student, local)
    if typed is None:
        return False
    try:
        if typed is not wanted and shape(typed) != shape(wanted):
            return False
        return not_in_lowest_terms(typed) is not True
    except CannotCheck:
        raise
    except Exception:
        return None


def _product_is_factored(tree):
    """Reading 2*(x+1)*(x+2) can distribute the 2 over just the first sum.
    Check the sums in the written product separately so that the order and
    signs of its factors do not matter. A sum such as 2*x+2 or x^2-4 still
    needs factoring even when the rest of the product is fully factored.
    """
    if not isinstance(tree, Mul) or not any(isinstance(part, Add) for part in _args(tree, Mul)):
        return False
    for part in _structure(tree):
        if isinstance(part, Add):
            value, = polynomial_parts(_restore(part))
            if not value.is_Add or signsimp(value) != signsimp(factor(value)):
                return False
    return True


def polynomial_parts(*expressions):
    """Treat each function call as one quantity when comparing polynomial terms.

    For example, expanding a polynomial in sin((x+1)^2) should leave the
    argument of the sine alone. Equal calls have the same symbol throughout.
    """
    calls = {fn: Dummy() for expr in expressions for fn in expr.atoms(Function) if fn.free_symbols}
    return tuple(expr.xreplace(calls) for expr in expressions)


def constant_term(expr):
    """Read a polynomial's constant even when it is hidden in a product.
    For example (x+1)^2 has constant 1, but (x+1)^2-1 has constant 0.
    Do not substitute zero into a denominator or build a huge power.
    """
    if not expr.free_symbols:
        return expr
    value, = polynomial_parts(expr)
    if value.is_polynomial() and _terms(value) <= _MOST_TERMS:
        return value.xreplace(dict.fromkeys(value.free_symbols, S.Zero))
    return expr.as_independent(*expr.free_symbols, as_Add=True)[0]


def same_coefficient_terms(answer, key, difference, allowance):
    """Only a small change to an existing coefficient counts as decimal noise.
    In particular x+1e-12*x^2 has an extra term compared with x.
    """
    def close(a, b, d):
        left, right = a.as_coefficients_dict(), b.as_coefficients_dict()
        return all(term in left and term in right and abs(amount) <= allowance(abs(right[term]))
                   for term, amount in d.as_coefficients_dict().items())

    # A factored and an expanded version of the same polynomial can have
    # different terms until multiplied out. Terms can also cancel.
    # Bound that extra work and otherwise compare matching terms directly.
    parts = polynomial_parts(answer, key, difference)
    if any(not expr.is_polynomial() or _terms(expr) > _MOST_TERMS for expr in parts):
        return close(answer, key, difference)
    return close(*(expand(expr) for expr in parts))


def form_problem(text, form, local, value=None):
    """True if the answer as written is not in the required form. False if it is. None when the written form
    does not decide (another form, an answer that cannot be read, a fraction too large to search for a common factor): the value-based
    rule decides then. A sum with a fraction in it (1+1/4, 1/x+1/x) is neither one fraction nor in lowest terms; a division inside a
    function or an exponent (exp(-x)) is not a written division."""
    if form not in ("lowest_terms", "single_fraction", "expanded", "factored"):
        return None
    tree = written(text, local)
    if tree is None:
        return None
    try:
        if form in ("expanded", "factored"):
            # A command to compute the form isn't the written result.
            if any(type(node).__name__ in ("expand", "factor", "simplify") for node in _structure(tree)):
                return True
            if value is None:
                return None
            value, = polynomial_parts(value)
            if form == "expanded":
                if any(isinstance(node, Mul) and any(isinstance(arg, Add) for arg in node.args)
                       for node in _structure(tree)):
                    return True
                return value != expand(value)
            factored = factor(value)
            if value == factored or signsimp(value) == signsimp(factored):
                return False
            return not _product_is_factored(tree)
        if form == "single_fraction":
            return sum_of_fractions(tree)
        if sum_of_fractions(tree):
            return True
        return not_in_lowest_terms(tree, strict=True)
    except CannotCheck:
        raise
    except Exception:
        return None
