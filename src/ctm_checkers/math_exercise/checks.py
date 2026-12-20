"""math-exercise's checks of typed answers: string, set, numeric,
equivalent and exact modes, forms and the reject rule (moved verbatim from
math-exercise 0.10.0's _math_check; the request's fields replace the
_math_* globals that the page set)."""
import cmath
import sys
from decimal import Decimal
from functools import lru_cache
from math import isfinite

from sympy import Abs, AccumBounds, Add, Mul, Pow, Derivative, Number, Integral, Limit, Sum, Basic, Expr, Float, Rational, S, evaluate, floor as sym_floor, log as sym_log, cancel, expand, factor, preorder_traversal, simplify, together

from .numeric import evaluated as _evaluated, exact_value, exact_numbers, default_within, rounded_number, has_imaginary, CannotCheck, held_back, too_big_power, DECIMAL_BITS, DECIMAL_FREE_BITS, unreadable_power, built, beyond_range, evaluated_if_unbounded, exact_within_tolerance, round_exact, round_places, sigfigs_round, within_tolerance, long_literals
from .calls import forbidden_call, forbidden_calls
from .hints import hint
from .parsing import TRANSFORMATIONS, build_locals, parse_vars, numeric_not_reduced, parse_expr, split_top
from .written import written, constant_term, exact_same, form_problem, same_coefficient_terms, same_trivially, same_written


def canon_form(expr, form):
    if form == "factored":        return factor(expr)
    if form == "expanded":        return expand(expr)
    if form == "single_fraction": return together(expr)
    if form == "lowest_terms":    return cancel(expr)
    return expr


_NON_FINITE = (S.Infinity, S.NegativeInfinity, S.ComplexInfinity, S.NaN)


def non_finite(*exprs):
    """True if an expression is or contains oo, -oo, zoo or nan. A Sum, Integral or Limit that only
    has oo as its limit counts too; the callers use this after the usual test failed."""
    return any(isinstance(e, Basic) and e.has(*_NON_FINITE) for e in exprs)


def same_non_finite(a, b):
    """oo, -oo and zoo equal only themselves. The difference of two infinities
    is not a number, so the difference tests below cannot decide these. A sum
    whose terms change sign and do not tend to 0 has no value and equals nothing
    (SymPy's own evaluation of Sum((-1)**n*n/(n + 1000), (n, 1, oo)) runs without
    end)."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        return False        # a matrix or a set is graded by the usual test only
    if _terms_stay_large(a) or _terms_stay_large(b):
        return False
    a, b = _evaluated(a), _evaluated(b)
    return bool(a == b) and not a.has(S.NaN)


_NOISE = 1e-10
_EXACT_DIGITS = 50
_EXACT_NOISE = 1e-30


_FLOAT_RESOLUTION = 1e-14


def written_scale(*texts, exact=False):
    """The size of the largest decimal number written in the texts, when they add or subtract numbers
    (0.1 + 0.2 - 0.3, 4.2 - 4.1 - 0.1), and 0.0 otherwise. Such a sum has rounding noise of the size of its
    terms, however small its value: that is the amount a value of 0 may carry. A product or a power
    (9.11*10**(-31)) has noise only in proportion to its value, so it counts for nothing here. Only the key's text is passed to it, never the answer's: an answer that adds and subtracts a huge decimal (3 + 1.0e300 - 1.0e300) must not widen the comparison. (An author's key such as 1.0e15+0.3-1.0e15 does, and accepts 1.)"""
    import re
    largest = Rational(0) if exact else 0.0
    for text in texts:
        body = re.sub(r"(?<=[\d.])[eE][+-]?\d+", "", text)
        body = re.sub(r"\*\*\s*\(?\s*[+-]?\s*\d+\)?", "", body)
        if not re.search(r"[\w).]\s*[+-]", body):
            continue
        for mantissa, exponent in re.findall(r"(?<![\w.])(\d+\.\d*|\.\d+)(?:[eE]([+-]?\d+))?", text):
            try:
                if exact:
                    if len(mantissa) <= 64 and abs(int(exponent or 0)) <= 10000:
                        largest = max(largest, Rational(mantissa + "e" + (exponent or "0")))
                else:
                    value = abs(float(mantissa + "e" + (exponent or "0")))
                    largest = max(largest, value) if isfinite(value) else largest
            except (OverflowError, ValueError):
                pass
    return largest


def allowance(noise, scale):
    """The difference that counts as rounding noise between decimal numbers of the given size: noise
    (1e-10) of the size when that is below 1, and never below the resolution of a float at that size, so a
    large value (6.022e23) is compared in proportion to itself."""
    return max(noise * min(1.0, scale), _FLOAT_RESOLUTION * scale)


def _real_square_identity(a, b):
    """Prove a few real identities that simplify can leave undecided.

    Only expand a product of two short linear expressions. Squaring both
    answers in general would lose signs and complex branch information.
    """
    def real_linear(expr):
        terms = Add.make_args(expr)
        if len(terms) > 8:
            return False
        for term in terms:
            coefficient, variable = term.as_coeff_Mul()
            if not coefficient.is_Rational or not (variable == 1 or variable.is_Symbol and variable.is_real):
                return False
        return True

    def root(expr):
        return expr.is_Pow and expr.exp == S.Half

    for left, right in ((a, b), (b, a)):
        if root(left) and right.func is Abs:
            # sqrt(t^2) = |t| for real t.
            t = right.args[0]
            return real_linear(t) and expand(t**2) == left.base
        if left.func is sym_log:
            coefficient, term = right.as_coeff_Mul()
            if coefficient == 2 and term.func is sym_log and term.args[0].func is Abs:
                # log(t^2) = 2 log(|t|), both undefined at t = 0.
                t = term.args[0].args[0]
                return real_linear(t) and expand(t**2) == left.args[0]
        if root(left) and right.is_Mul and len(right.args) == 2 and all(map(root, right.args)):
            u, v = (term.base for term in right.args)
            # sqrt(u*v) = sqrt(u)*sqrt(v) if u and v cannot both be negative.
            return (real_linear(u) and real_linear(v) and (u + v).is_nonnegative is True
                    and expand(u * v) == left.base)
    return False


def same_number(a, b, d, noise=_NOISE):
    """True if a and b, which have no decimal number in them, are the same number, d being simplify(a - b).

    The difference decides: a difference that SymPy proves nonzero, such as 2**-40 or exp(-30), means a different
    number however small. Only a difference that SymPy can neither reduce to zero nor prove nonzero (an identity it
    does not know) is read at 50 digits, and counts as zero below 1e-30 of the size of the two values (at least 1)."""
    if d == 0:
        return True
    if not d.is_number:
        return _real_square_identity(a, b)
    if non_finite(d):
        return abs(complex(d.evalf())) < noise        # nan and infinities are decided by same_non_finite
    if d.is_zero is False:
        return False
    try:
        scale = max(abs(complex(a.evalf(_EXACT_DIGITS))), abs(complex(b.evalf(_EXACT_DIGITS))))
        # (a sum of terms of size 1 that is 0, as cos(2*pi/7) + cos(4*pi/7) + cos(6*pi/7) + 1/2, has no size of its own)
        return abs(complex(d.evalf(_EXACT_DIGITS))) <= _EXACT_NOISE * max(scale, 1.0)
    except (OverflowError, TypeError, ValueError):
        return False


# The points where two formulas are compared before simplify: a variable that is an integer takes whole numbers, one that is
# positive (or nonnegative) positive numbers, any other these six. Each variable of a formula takes a different one.
_POINTS = (Rational(3, 7), Rational(11, 13), Rational(-5, 9), Rational(17, 10), Rational(2, 3), Rational(-7, 4))
_WHOLE_POINTS = (S(2), S(-3), S(5), S(-1), S(4), S(7))
_SCREEN_DIFFERENCE = Rational(1, 10 ** 20)
_SCREEN_PRECISION = 70          # bits of a value read at a point (of the 100 asked for) below which the point decides nothing


def _points_for(symbol):
    points = _WHOLE_POINTS if symbol.is_integer else _POINTS
    if symbol.is_positive or symbol.is_nonnegative:
        points = tuple(p for p in points if p > 0)
    return points


def _read_at(expression, at):
    """The value of the expression at the point, read at 30 digits, or None when it is not a finite number read to at least
    about 20 digits there (undefined, infinite, or a cancellation that the evaluation could not resolve).

    The point is put in exactly, so that a factor that is 0 there (3*x - 2 at x = 2/3) is exactly 0 and the expression
    undefined (zoo or nan). Read with the point as a decimal instead, such a factor is a tiny number that depends on the
    working precision, and 3/(3*x - 2) and -3/(2 - 3*x) read as +1.2e147 and -1.2e147. Only where the exact value would be a
    number of very many digits ((x**2 + 1)**10000 + 1)**10000) is the point put in as a decimal, and then the reading counts
    only when it does not change with the working precision, as it does at a pole."""
    if beyond_range(expression, at):
        return None
    try:
        with evaluate(False):
            exact = expression.xreplace(at)
        if too_big_power(exact):
            value = expression.evalf(30, subs=at)
            if not (isinstance(value, Expr) and value.is_number):
                return None
            again = expression.evalf(30, subs=at, maxn=200)
            if not (isinstance(again, Expr) and again.is_number) \
                    or abs(value - again) > _SCREEN_DIFFERENCE * max(S.One, abs(value), abs(again)):
                return None
        else:
            value = expression.xreplace(at).evalf(30)
    except Exception:
        return None
    if not (isinstance(value, Expr) and value.is_number) \
            or value.has(S.NaN, S.ComplexInfinity, S.Infinity, S.NegativeInfinity, AccumBounds):
        return None
    if any(f._prec < _SCREEN_PRECISION for f in value.atoms(Float) if f != 0):
        return None
    return value


def differ_at_points(a, b):
    """True if the formulas a and b clearly differ at one of six fixed points of their variables: then they are not the same
    expression, and simplify, which can take seconds or run out of memory (cos(10**8*t)/101 against cos(10**8*t)/100 makes it
    expand a power of a sum of 10**8 terms), is not needed. "Clearly" is by more than 1e-20 of the larger of 1 and the two
    values, each read at 30 digits. A point where either is undefined or cannot be read well is skipped; formulas with no
    variable, or with a Sum, Integral, Limit or Derivative, are left to simplify. False means only that no point told them apart."""
    symbols = sorted(a.free_symbols | b.free_symbols, key=str)
    if not symbols or any(e.has(Integral, Sum, Limit, Derivative) for e in (a, b)):
        return False
    choices = [_points_for(symbol) for symbol in symbols]
    if not all(choices):
        return False
    for k in range(len(_POINTS)):
        at = {symbol: points[(k + j) % len(points)] for j, (symbol, points) in enumerate(zip(symbols, choices))}
        va = _read_at(a, at)
        vb = _read_at(b, at) if va is not None else None
        if vb is None:
            continue
        try:
            if abs(va - vb) > _SCREEN_DIFFERENCE * max(S.One, abs(va), abs(vb)):
                return True
        except (TypeError, ValueError):
            continue
    return False


def _decimal_text(text):
    import re
    return bool(re.search(r"\b(N|Float|evalf)\b|\d\.|\.\d|\d[eE][+-]?\d", text))


def same_form(a, b):
    """True if a and b are written the same (their text is equal; for an integer too long for Python's text conversion, the
    expressions are equal as built)."""
    try:
        return str(a) == str(b)
    except ValueError:
        return bool(a == b)


_LARGEST_WRITTEN_EXPONENT = 10 ** 5


def huge_exponent(text):
    """True if the text writes a number with an exponent above 100000 (1e999999999, 2.5E-200000, 1e999_999_999). SymPy builds
    such a number exactly, with as many digits as its exponent says: 1e1000000 takes half a minute, 1e999999999 hours."""
    import re
    for exponent in re.findall(r"(?<![\w.])(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)[eE]([+-]?\d[\d_]*)", text):
        digits = exponent.lstrip("+-").replace("_", "").lstrip("0")
        if len(digits) > 6 or int(digits or "0") > _LARGEST_WRITTEN_EXPONENT:
            return True
    return False


def parse_checked(text, local, numeric=False):
    """The parse of an answer or key: as usual, except that a text with a power that would build a number of very many digits
    ((1 + 1/10**6)**(10**6), pow(1.000001, 10**6)) stays unevaluated, so that it is read at a fixed number of digits.
    A number written with an exponent above 100000 (1e999999999) raises CannotCheck: an answer with one is wrong."""
    from .parsing import EXACT_TRANSFORMATIONS
    if huge_exponent(text):
        raise CannotCheck("a number has an exponent outside the supported range")
    prefix = (long_literals,) if numeric and len(text) > 640 else ()
    try:
        # (an integer or a fraction is built up to about 10**7 bits, a number with a decimal in it up to 10**5)
        bits = DECIMAL_BITS if _decimal_text(text) else DECIMAL_FREE_BITS
        held = parse_expr(text, local_dict=held_back(local, bits), transformations=prefix + EXACT_TRANSFORMATIONS, evaluate=False)
        if too_big_power(held, bits):
            held = exact_value(held)
            if held is not None:
                return held
    except CannotCheck:
        raise
    except Exception:
        pass
    return parse_expr(text, local_dict=dict(local), transformations=prefix + TRANSFORMATIONS)


def _exact_pair(student, correct, local):
    """The answer and the key parsed again, unevaluated, with every decimal number as the rational it is written as (0.1
    is 1/10) and every decimal that SymPy holds as the rational it holds; None when they cannot be built exactly: a
    decimal literal of more than 64 digits or with an exponent above 10000, a digit separator, a text that does not parse.
    (Unevaluated, so that a power such as 1.000001**1000000 is not built as a number of millions of digits.)"""
    from .parsing import EXACT_TRANSFORMATIONS
    try:
        pair = [exact_value(parse_expr(text, local_dict=held_back(local), transformations=EXACT_TRANSFORMATIONS, evaluate=False))
                for text in (student, correct)]
    except Exception:
        return None
    return None if None in pair else tuple(pair)


def has_decimals(student, correct, a, b):
    """True if the answer or the key holds a decimal number: written (0.1, 1e-3) or made by N(...) or Float(...), whose
    15 digits cancel to a clean 0 in the usual parse (1e20*(N(sin(1))**2 + N(cos(1))**2 - 1) is 0 there)."""
    import re
    return bool(a.atoms(Float) or b.atoms(Float) or re.search(r"\b(N|Float|evalf)\b|\d\.|\.\d|\d[eE][+-]?\d", student + " " + correct))


def agree(student, correct, a, b, local, noise=_NOISE, exact_only=False):
    """True if the answer and the key are the same number, a and b being the two parsed as usual.

    With no decimal number in either, same_number decides. With one, the difference is taken on the exact values
    (0.1 + 0.2 is 3/10; SymPy's own 15-digit decimals would absorb the key into a huge decimal in the answer, so that
    a difference of 7 reads as 0 in 0 + 1.0e300*(sin(1)**2 + cos(1)**2 - 1)), and the binary noise of a decimal number is
    allowed: a difference up to noise (1e-10, in a set 1e-8) of the size of the KEY, when that is below 1, and never less
    than 1e-14 of its size (6.022e23 and 6.022*10**23 are the same number), so 1.602e-19 and -1.602e-19, or 0 and
    6.626e-34, differ, but 0.1 + 0.2 - 0.3 and 0 do not. The size is that of the key alone: for a number its value (or the
    decimals it adds and subtracts, see written_scale), for a formula each term's own coefficient, so
    that the constant of a formula (6.674e-11 in 6.674e-11*m/r**2) is never taken for noise. The sizes are SymPy numbers,
    never floats, so a key beyond the range of a float has no infinite allowance. When the exact values cannot be built
    (a decimal beyond the bounds), only the same expression is the same number: nothing is compared in floating point."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        a - b                       # a list, a tuple or a set: the TypeError that tells the author it is not a number
        return False                # a matrix: graded as before, wrong
    if beyond_range(a) or beyond_range(b):
        return bool(a == b)         # an exponent or a function's argument beyond the range of a float (9^9^9^9): only the same expression
    if _terms_stay_large(a) or _terms_stay_large(b):
        # a sum whose terms change sign and do not tend to 0 (Sum((-1)**n*n, (n, 1, oo))) has no value, and reading it can run
        # without end: the callers grade an answer like this wrong, and a key like this is an error (only_answer_fails)
        raise ValueError("a sum with no value")
    if not has_decimals(student, correct, a, b):
        if too_big_power(a, DECIMAL_FREE_BITS) or too_big_power(b, DECIMAL_FREE_BITS):
            return bool(a == b)         # a number of very many digits: only the same expression (no decimal gives it noise)
        if differ_at_points(a, b):
            return False                # (before simplify, which can take seconds)
        return same_number(a, b, simplify(a - b), noise)
    pair = _exact_pair(student, correct, local)
    if pair is None:
        return bool(a == b)
    ar, br = pair
    if exact_only:
        # `decimals: exact`: no allowance for the noise of a decimal number. Every decimal is the rational it is written as, and the
        # two values are the same only when their difference is exactly 0 (0.5 is 1/2, 0.33333333333 is not 1/3). Where SymPy cannot
        # decide whether a difference is 0 (cos(2*pi/7) + cos(4*pi/7) + cos(6*pi/7) against -0.5), the 50-digit reading that exact
        # answers without decimals get decides, and a power of millions of digits is read at 30 digits.
        if too_big_power(ar) or too_big_power(br):
            if unreadable_power(ar) or unreadable_power(br):
                return bool(a == b)
            try:
                value = Add(ar, Mul(S.NegativeOne, br, evaluate=False), evaluate=False).evalf(30)
                return bool(value.is_Number and abs(value) <= Rational(1, 10 ** 25) * max(S.One, _size(br)))
            except (OverflowError, TypeError, ValueError, ZeroDivisionError):
                return False
        ar, br = built(ar), built(br)
        if ar.has(Limit, Derivative) or br.has(Limit, Derivative):
            ar, br = _evaluated(ar), _evaluated(br)
        if differ_at_points(ar, br):
            return False
        try:
            difference = simplify(ar - br)
            return bool(difference == 0) or (isinstance(difference, Expr) and same_number(ar, br, difference))
        except (OverflowError, TypeError, ValueError):
            return False
    written = written_scale(correct, exact=True)
    if too_big_power(ar) or too_big_power(br):
        # a power of millions of digits is not built: the difference is read at 30 digits, and never in floating point
        if unreadable_power(ar) or unreadable_power(br):
            return bool(a == b)
        try:
            value = Add(ar, Mul(S.NegativeOne, br, evaluate=False), evaluate=False).evalf(30)
            return bool(value.is_Number and abs(value) <= _allowed(noise, max(_size(br), written)))
        except (OverflowError, TypeError, ValueError, ZeroDivisionError):
            return False
    ar, br = built(ar), built(br)
    if ar.has(Limit, Derivative) or br.has(Limit, Derivative):
        ar, br = _evaluated(ar), _evaluated(br)
    dr = ar - br
    try:
        if br.free_symbols:
            # A larger decimal in a different term cannot supply an absolute
            # allowance for a small coefficient such as 1e-12 in 1.0+1e-12*x.
            written = S.Zero
        if dr.free_symbols:
            # Only the early rejection uses the largest allowance. When a
            # coefficient changes, its own size decides the actual comparison.
            scale = max((abs(n) for n in br.atoms(Number) if n.is_finite), default=S.One)
            limit = _allowed(noise, scale)
            # A difference that is far from 0 at a point is not noise, and that is known without simplifying it (the
            # simplification of a trigonometric identity with a huge integer in it can take seconds).
            for point in (Rational(413, 1000), Rational(1729, 1000)):
                value = abs(dr.xreplace({symbol: point for symbol in dr.free_symbols}).evalf(30))
                if value.is_finite and value > max(S(1) / 1000, 1000 * limit):
                    return False
            dr = simplify(dr)
            if dr == 0:
                return True
            if not dr.is_number:
                if _real_square_identity(ar, br):
                    return True
                # Rounding a coefficient can change its digits, but cannot
                # introduce or remove an entire variable from a formula.
                if not dr.free_symbols <= ar.free_symbols & br.free_symbols:
                    return False
                # a decimal coefficient left over by a symbol that cancels (4e-17*x for 0.30000000000000004*x - 0.3*x)
                return same_coefficient_terms(ar, br, dr, lambda size: _allowed(noise, size))
        # a number: read at 30 digits (SymPy raises the precision to see through a cancellation, and simplify of a
        # difference with a huge integer in it can take seconds)
        value = dr if dr.is_Rational else dr.evalf(30)
        if not value.is_Number:
            value = simplify(dr).evalf(30)
        if non_finite(value):
            return abs(complex(value)) < noise
        # If the symbols cancelled, compare the constant terms. A small
        # coefficient of y cannot change the allowance for the constant.
        scale = _size(constant_term(br))
        if abs(value) <= _allowed(noise, max(scale, written)):
            return True
        # An exact 0 that SymPy does not reduce by itself (sin(1)**2 + cos(1)**2 - 1.0, log(2.5) + log(4) - log(10)) reads at 30
        # digits as no digit at all (a zero of no precision): then simplify and the 50-digit read decide. (Not for terms of more
        # than 1e50, where simplify takes seconds.)
        terms = max((abs(t.evalf(15)) for t in Add.make_args(dr)), default=S.Zero)
        if not (getattr(value, "_prec", 100) < 10 and terms <= 10 ** 50):      # (a value that the 30 digits resolved is the difference: no simplify)
            return False
        # (same_number: a difference that SymPy cannot prove zero or nonzero is read at 50 digits, as for exact answers)
        return same_number(ar, br, simplify(dr), noise)
    except (OverflowError, TypeError, ValueError):
        return False


def _size(value):
    """The absolute value as a SymPy number: exact for a rational, else read at 30 digits (rounded up by 1e-20 of itself, so
    that a difference that is exactly the allowance is not lost to the rounding of the 30 digits)."""
    if value.is_Rational:
        return abs(value)
    return abs(value.evalf(30)) * (1 + Rational(1, 10 ** 20))


def _allowed(noise, scale):
    """allowance() with SymPy numbers: no float, so no overflow to infinity."""
    return max(Rational(str(noise)) * min(S.One, scale), Rational(str(_FLOAT_RESOLUTION)) * scale)


_MAX_EXPONENT = 10000


def _tiny(e, z):
    """True when the nonzero number e became 0, or a subnormal float (which keeps fewer than 15 digits), as the float z: it is below the range of a float."""
    return e != 0 and abs(z) < sys.float_info.min


def big_num_equal(es, ec, request, local=None):
    """numeric mode for values SymPy keeps finite but a float cannot hold (1e400, 1e-400): the same rules as
    num_equal. A tolerance (absolute or in percent) is compared exactly, from the values as written (see
    exact_within_tolerance); for significant figures, and with no rule, both values are scaled by 10**-k (k the
    exponent of the larger value), which keeps the comparison exact. None when the rules cannot be applied
    (an exponent above 10000, a tolerance that is not a number)."""
    if not (es.is_real and ec.is_real and es.is_finite and ec.is_finite):
        return None
    try:
        # Bound the work: a power of ten of a billion digits (exp(10**9)) would hang the page.
        if any(abs(int(str(v).lower().partition("e")[2] or 0)) > _MAX_EXPONENT for v in (es, ec)):
            return None
        if not request["sigfigs"].strip() and not request["decplaces"].strip() and request["tolerance"].strip():
            spec = request["tolerance"].strip()
            decided = exact_within_tolerance(request["student"], request["correct"], spec, local or {}, max_exponent=_MAX_EXPONENT)
            if decided is not None:
                return decided
            number = spec[:-1].strip() if spec.endswith("%") else spec
            written = Decimal(number)
            if not written.is_finite() or abs(written.as_tuple().exponent) > _MAX_EXPONENT or len(written.as_tuple().digits) > 64:
                return None
            # the values as the decimals they print (15 digits), so 1.01e400 is 1% from 1e400 exactly
            rs, rc = Rational(str(es)), Rational(str(ec))
            tolerance = abs(rc) * Rational(number) / 100 if spec.endswith("%") else Rational(number)
            return bool(abs(rs - rc) <= tolerance)
        if request["decplaces"].strip() and max(abs(es), abs(ec)) < Rational(1, 10**300):
            # below the range of a float, both values are read as the decimals they print (15 digits) and rounded exactly
            n = int(request["decplaces"])
            return round_exact(Rational(str(es)), n) == round_exact(Rational(str(ec)), n)
        reference = ec if ec != 0 else es
        k = int(sym_floor(sym_log(abs(reference), 10))) if reference != 0 else 0
        sv, cv = float(es / S(10)**k), float(ec / S(10)**k)
        if not (isfinite(sv) and isfinite(cv)):
            return None
        if request["decplaces"].strip():
            # A place counted from the decimal point cannot be read from a 15-digit value of this size. Two numbers that
            # differ by more than a place, and by more than the 15 digits can blur, are not the same to that place.
            if abs(es - ec) > max(Rational(1, 10) ** int(request["decplaces"]), max(abs(es), abs(ec)) / 10 ** 12):
                return False
            raise CannotCheck("the number cannot be read to the decimal places asked for")
        return num_equal(sv, cv, request)
    except Exception:
        return None


def num_equal(sv, cv, request, exact=None):
    if request["decplaces"].strip():
        n = int(request["decplaces"])
        if max(abs(sv), abs(cv)) * 10.0 ** max(n, 0) >= 1e12:
            if abs(sv - cv) > max(10.0 ** -n, max(abs(sv), abs(cv)) * 1e-12):
                return False            # further apart than a place, and than the 15 digits can blur
            raise CannotCheck("the number cannot be read to the decimal places asked for")
        return round_places(sv, n) == round_places(cv, n)
    if request["sigfigs"].strip():
        n = int(request["sigfigs"])
        return sigfigs_round(sv, n) == sigfigs_round(cv, n)
    if request["tolerance"].strip():
        decided = exact() if exact else None
        return within_tolerance(sv, cv, request["tolerance"]) if decided is None else decided
    # (reached only for a number that has no exact reading, such as an integral that SymPy cannot solve)
    return abs(sv - cv) <= 1e-8 * abs(cv)


def exact_numeric(request, local):
    """numeric mode read exactly: (verdict, real) where real says that neither number has an imaginary part that was written,
    and the verdict is True or False when the exact reading decides, None when it does not (an explicit tolerance, which the
    code below decides). None altogether when the numbers cannot be read exactly (a Sum, Integral or Limit that SymPy cannot
    solve, a power of very many digits, a value that is not finite): the floating-point rules decide those.

    The default rule is 1e-8 of the key's size, boundary included; decplaces and sigfigs round the exact value (never a
    15-digit reading) and compare the rounded numbers, so a place counts from the decimal point however large the number is.
    Raises CannotCheck when the KEY cannot be read to the places asked for; an answer that cannot is wrong."""
    import re
    pair = exact_numbers(request["student"], request["correct"], local, _MAX_EXPONENT, as_written=True)
    if pair is None or not all(e.is_finite is True for e in pair):
        return None
    s, c = pair
    # (a key made with N(...) may carry the noise of its 15 digits; what the student wrote never does)
    for e, text in ((s, ""), (c, request["correct"])):
        imaginary = has_imaginary(e, text)
        if imaginary is None:
            return None
        if imaginary:
            return False, False
    for rule, kind in (("decplaces", "places"), ("sigfigs", "figures")):
        if request[rule].strip():
            n = int(request[rule])
            key = rounded_number(c, kind, n)          # a key that cannot be read is the author's problem: CannotCheck
            try:
                answer = rounded_number(s, kind, n)
            except CannotCheck:
                return False, True                  # an answer that cannot be read to the key's places is not the key
            if answer != key and re.search(r"\b(N|Float|evalf)\b", request["correct"]):
                return None                         # a key made with N(...) is read as before: its noise may cancel to 0
            return answer == key, True
    if request["tolerance"].strip():
        return None, True
    ok = default_within(pair)
    if ok is False and not (s.is_Rational and c.is_Rational):
        # An identity that SymPy does not reduce (sin(1)**2 + cos(1)**2 - 1 is 0) reads at 30 digits as no digit at all (a zero
        # of no precision): then simplify and the 50-digit read decide. (Not for terms of more than 1e50, where simplify takes
        # seconds, and not for a difference that the 30 digits resolved: that is the difference.)
        difference = s - c
        value = difference.evalf(30)
        terms = max((abs(t.evalf(15)) for t in Add.make_args(difference)), default=S.Zero)
        if getattr(value, "_prec", 100) < 10 and terms <= 10 ** 50:
            ok = same_number(s, c, simplify(difference))
    return ok, True


def maximum_matching(left, right, adjacent):
    """The size of a largest set of pairs (i, j), i below left and j below right, each i and each j in at most one pair, with
    adjacent(i, j) true for every pair (augmenting paths, found breadth first; adjacent is asked only where it is needed)."""
    partner_of_right = [None] * right
    matched = 0
    for start in range(left):
        # an item of the key that nobody has taken: the usual case, and the only comparisons that a plain order needs
        free = next((j for j in range(right) if partner_of_right[j] is None and adjacent(start, j)), None)
        if free is not None:
            partner_of_right[free] = start
            matched += 1
            continue
        reached_by = {}                 # item j of the right: the item of the left that came to it
        queue, seen = [start], {start}
        end = None
        while queue and end is None:
            i = queue.pop(0)
            for j in range(right):
                if j in reached_by or not adjacent(i, j):
                    continue
                reached_by[j] = i
                if partner_of_right[j] is None:
                    end = j
                    break
                if partner_of_right[j] not in seen:
                    seen.add(partner_of_right[j])
                    queue.append(partner_of_right[j])
        if end is not None:
            matched += 1
            j = end
            while j is not None:         # turn the path round: each item of the left takes the item it reached
                i = reached_by[j]
                previous = next((q for q in range(right) if partner_of_right[q] == i), None)
                partner_of_right[j] = i
                j = previous if i != start else None
    return matched


def _same_domain_texts(student, correct, local, a, b):
    """The `check-domain` test, on the two texts parsed without simplification (SymPy would cancel (x - 1)/(x - 1) while parsing, and
    the answer would lose the point where it is undefined). The values parsed as usual are the fallback. None when the domains agree
    where it looked, else the first difference (domain.domain_difference)."""
    from .domain import domain_difference
    from .parsing import EXACT_TRANSFORMATIONS

    def unevaluated(text, fallback):
        # Keep written decimals exact at the root too. In floating point 0.1*3 - 0.3 is nonzero.
        for transforms in (EXACT_TRANSFORMATIONS, TRANSFORMATIONS):
            try:
                return parse_expr(text, local_dict=dict(local), transformations=transforms, evaluate=False)
            except Exception:
                continue
        return fallback
    return domain_difference(unevaluated(student, a), unevaluated(correct, b))


def _check_key_precision(request, local):
    """When the answer prevents normal rounding, the key must still be checkable.

    Only rounding the key may raise CannotCheck in exact_numeric. A fixed zero
    lets the same rules run without reading any part of the learner's answer.
    """
    if request["decplaces"].strip() or request["sigfigs"].strip():
        exact_numeric(dict(request, student="0"), local)


def _check_written_limits(request, plain):
    """Check written key limits before even a blank or incorrect answer is scored."""
    if request["mode"] == "exact":
        from .inputs import admit_text
        try:
            admit_text(request["correct"], request["vars"])
        except ValueError:
            raise CannotCheck("the exact key exceeds the input limits or uses unsupported notation") from None
    if request["mode"] in ("exact", "equivalent") and (request["mode"] == "exact" or request["form"] == "lowest_terms"):
        key = request["correct"]
        if ("/" in key or "-" in key) and ("^" in key or "**" in key or len(key) > 128):
            from .written import not_in_lowest_terms
            tree = written(key, plain)
            if tree is not None:
                not_in_lowest_terms(tree, strict=request["form"] == "lowest_terms")


def _has_limits(e):
    return isinstance(e, Basic) and e.has(Sum, Integral, Limit)


def only_answer_fails(answer, key):
    """True if an error raised while the answer and the key were compared comes from the answer: the answer holds a Sum,
    Integral or Limit and the key holds none, or the answer has no value (has_no_value) and the key has one
    (Sum((-1)**n, (n, 0, oo)) for the key Integral(exp(-x), (x, 0, oo))). Called only after such an error, since it
    evaluates the sums, integrals and limits of both."""
    if not _has_limits(answer):
        return False
    return not _has_limits(key) or (has_no_value(answer) and not has_no_value(key))


_FEW_TERMS = 10 ** 4


def _built_at_once(term, n):
    """True if the term is built at once for any integer n, however large: it is made of n and numbers by sums, products,
    powers with an exponent free of n, and powers of -1, such as (-1)**n*n/(n - 20000). A term with a factorial, gamma,
    binomial, rf or ff, or with a power such as 2**n, is not: factorial(10**6) and 2**(10**9) take seconds to build, and
    factorial(10**100) or 2**(10**12) does not finish."""
    for part in preorder_traversal(term):
        if part == n or not part.has(n) or isinstance(part, (Add, Mul)):
            continue
        if isinstance(part, Pow) and (part.base is S.NegativeOne or not part.exp.has(n)):
            continue
        return False
    return True


def _ratio_slow_to_find(term, n):
    """True if SymPy takes long to find the ratio of two neighbouring terms (hypersimp): an argument of a factorial, gamma,
    binomial, rf, ff, factorial2, catalan or beta in the term adds a number above 250 in absolute value, or has n times a
    number above 25. Finding the ratio took 3 seconds for binomial(n, 1000) and half a minute or more for factorial(n + 3000)
    or binomial(n, 3000); deciding Sum(1/factorial(100*n), (n, 0, oo)) took 9 seconds. The bounds allow binomial(n, 250) and binomial(25*n, n)."""
    from sympy import FallingFactorial, RisingFactorial, beta, binomial, catalan, factorial, factorial2, gamma
    for function in term.atoms(factorial, factorial2, gamma, binomial, RisingFactorial, FallingFactorial, catalan, beta):
        for argument in function.args:
            for summand in Add.make_args(argument):
                number, rest = summand.as_coeff_Mul()
                if abs(number) > (25 if rest.has(n) else 250):
                    return True
    return False


def _read_at_once(expression):
    """False if the expression holds a sum that SymPy can only read numerically by adding up terms and estimating the rest
    (Euler-Maclaurin summation), which takes seconds or minutes (Sum(sin(n)/n, (n, 1, oo)), Sum((-1)**n/log(n), (n, 2, oo)),
    Sum((-1)**n/log(n), (n, 2, 10**6))) and never shows that a sum has no value. A sum of at most 10000 terms is read at
    once, and so is a sum to infinity whose terms have a ratio that is a rational function of n: has_no_value only reads one
    that _ratio_verdict did not decide, such as Sum(1/(n - 5)**2, (n, 0, oo)), which has an infinite term."""
    from sympy import hypersimp
    for part in expression.atoms(Sum):
        if len(part.limits) != 1 or len(part.limits[0]) != 3:
            return False
        n, a, b = part.limits[0]
        if a.is_Integer and b.is_Integer and b - a <= _FEW_TERMS:
            continue
        if b is not S.Infinity or not a.is_Integer or hypersimp(part.function, n) is None:
            return False
    return True


@lru_cache(maxsize=256)
def _ratio_verdict(part):
    """'no value', 'value', 'slow' (not decided, and slow to work out) or None (not decided) for one Sum, from the ratio of its
    terms alone: SymPy's own evaluation is not started, since for an ordinary key such as Sum((-1)**n/(n + 20), (n, 0, oo)) or
    Sum(1/(n + 20000)**2, (n, 1, oo)) it ran without end, and so did its numerical reading of Sum((-1)**n*n, (n, 1, oo)), whose
    convergence test takes the sign of s (below) wrongly when c = -1.

    Only a sum to infinity, with no free symbol, whose terms have a ratio that is a rational function of n is decided. That
    ratio is P(n)/Q(n) for polynomials P and Q. When Q has the higher degree, the terms fall like 1/factorial(n) and the sum
    converges; when P has, they grow like factorial(n). When the degrees are equal, the ratio tends to c = (leading coefficient
    of P)/(leading coefficient of Q) and is about c*(1 + s/n) with s = p1/p0 - q1/q0 (the first two coefficients of P and of
    Q), so the terms behave like c**n*n**s: they tend to 0 only when |c| < 1, or |c| = 1 and re(s) < 0. Terms that tend to 0
    give a number or, when they keep one sign (Sum(1/n, (n, 1, oo))), an infinity. Terms that do not tend to 0 give no value
    (Sum((-1)**n*n, (n, 1, oo)), Sum((-1)**n*n/(n + 1), (n, 1, oo)), Sum((-1)**n, (n, 0, oo)), Sum((-2)**n, (n, 0, oo))),
    unless they keep one sign from some n on (c is positive and P and Q are real): then the sum tends to an infinity
    (Sum(factorial(n), (n, 0, oo)), Sum(n, (n, 1, oo))).

    Beyond the last integer zero or pole of P/Q, the terms are either all 0 or none is. A sum whose terms are 0 there, or that
    has an infinite term, is not decided. A sum is 'slow' (not decided, and not to be evaluated: SymPy's own evaluation of it,
    too, can run without end) when finding P/Q takes long (_ratio_slow_to_find), or when a term it must look at lies beyond
    n = 10000 and either the terms are slow to build there (_built_at_once), as in
    Sum((-1)**n*factorial(n)/(n - 20000), (n, 20001, oo)), or the sum is not decided, as Sum(1/(n - 20000)**2, (n, 0, oo))."""
    from sympy import Poly, hypersimp, nsimplify, re, roots
    if part.free_symbols or len(part.limits) != 1 or len(part.limits[0]) != 3:
        return None
    n, a, b = part.limits[0]
    if b is not S.Infinity or not a.is_Integer:
        return None
    try:
        if _ratio_slow_to_find(part.function, n):
            return 'slow'
        ratio = hypersimp(part.function, n)
        if ratio is None:
            return None
        if ratio.has(Float):
            ratio = nsimplify(ratio, rational=True)       # (so that the integer roots below are found)
        numerator, denominator = (Poly(side, n) for side in ratio.as_numer_denom())
        ends = roots(numerator * denominator, filter='Z')
        start = max(ends) + 1 if ends else None
        # Every n from start on shows whether the terms there are 0 or infinite. The one nearest to 0 has the smallest term
        # to build (factorial(10**6) takes seconds). Before start, a term can only be infinite next to a zero or pole of P/Q:
        # a sum with such a term (Sum(1/(n - 5)**2, (n, 0, oo))) is left to SymPy, as before, unless one of these points lies
        # beyond n = 10000 (SymPy's evaluation of Sum(1/(n - 20000)**2, (n, 0, oo)) runs without end).
        at = 0 if start is None else max(start, 0)
        near = {k for end in ends for k in (end, end + 1) if a <= k < start}
        far = any(abs(k) > _FEW_TERMS for k in near | {at})
        if far and not _built_at_once(part.function, n):
            return 'slow'
        for k in near | {at}:
            term = part.function.subs(n, k)
            if term.is_finite is not True or (k == at and term == 0):
                return 'slow' if far else None
        p, q = numerator.all_coeffs(), denominator.all_coeffs()
        c = p[0] / q[0]
        one_sign = bool(c.is_positive) and all(coefficient.is_extended_real for coefficient in p + q)
        if numerator.degree() != denominator.degree():
            if numerator.degree() < denominator.degree():
                return 'value'
            return 'value' if one_sign else 'no value'
        above_one = Abs(c) - 1
        if above_one.is_negative:
            return 'value'
        if above_one.is_positive:
            return 'value' if one_sign else 'no value'
        if above_one.is_zero:
            s = (p[1] / p[0] if len(p) > 1 else 0) - (q[1] / q[0] if len(q) > 1 else 0)
            if re(s).is_nonnegative:
                return 'value' if one_sign else 'no value'
            if re(s).is_negative and (c != 1 or s.is_real or re(s) < -1):
                return 'value'      # (for c = 1 and a complex s, the sum may circle without end)
        return 'slow' if far else None
    except Exception:
        return None


def _terms_stay_large(expression):
    """True if the expression holds a sum whose terms do not tend to 0 and do not keep one sign, so that it has no value
    (_ratio_verdict): Sum((-1)**n*n, (n, 1, oo)). SymPy's numerical reading of such a sum can run without end."""
    return any(_ratio_verdict(part) == 'no value' for part in expression.atoms(Sum)) if isinstance(expression, Basic) else False


def has_no_value(expression):
    """True if a Sum, Integral or Limit in the expression, with no free symbol, has no value: its terms do not tend to 0 and do
    not keep one sign (Sum((-1)**n*n, (n, 1, oo)), see _ratio_verdict), SymPy finds that it diverges without tending to an
    infinity, it runs across a pole (Integral(1/x, (x, -1, 1))), or it is an interval (Limit(sin(x), x, oo)). One that SymPy
    only cannot evaluate is not counted, nor is a sum that it could only read by adding up many terms (see _read_at_once). A sum
    that _ratio_verdict decides, or finds slow, is never evaluated."""
    if not _has_limits(expression):
        return False
    for part in expression.atoms(Sum, Integral, Limit):
        if part.free_symbols or beyond_range(part):
            continue
        if isinstance(part, Sum):
            verdict = _ratio_verdict(part)
            if verdict == 'no value':
                return True
            if verdict in ('value', 'slow'):
                continue
        try:
            value = evaluated_if_unbounded(part)
            if not _read_at_once(value):
                continue
            value = value.evalf()
        except Exception:
            return True
        if isinstance(value, Basic) and value.has(AccumBounds, S.NaN):
            return True
    return False


def ungraded_field(request, result, key_value=False):
    """A blank or unreadable field still counts unless its key is itself unusable.

    Only inspect the authored text here. In particular the answer may have been refused
    before parsing. Generated practice has its own key validation and admission rules.
    With key_value, a key in the equivalent, exact or set mode whose Sum, Integral or Limit
    has no value (has_no_value) is unusable too. That evaluates them, so it is asked for
    when the page is built and after a comparison raised, not for every blank answer.
    """
    mode = request["mode"]
    if mode in ("string", "string_ci") or request.get("generated"):
        return result
    try:
        local = build_locals(request["vars"], request.get("var_kinds", ""), plain=mode == "numeric")
    except ValueError as problem:
        # An invalid variable declaration has its own author diagnostic.
        return {"status": "error", "message": str(problem)}
    try:
        _check_written_limits(request, build_locals(request["vars"], plain=True))
        texts = split_top(request["correct"]) if mode == "set" else [request["correct"]]
        values = [parse_checked(text, local, numeric=mode == "numeric") for text in texts]
        if not values or any(value is S.NaN for value in values):
            return {"status": "error", "message": "the key could not be evaluated"}
        if mode == "numeric" and not beyond_range(values[0]):
            if _terms_stay_large(values[0]):
                raise ValueError("a sum with no value")         # (whose numerical reading can run without end)
            complex(evaluated_if_unbounded(values[0]).evalf())
            _check_key_precision(request, local)
        if key_value and mode != "numeric" and any(has_no_value(value) for value in values):
            return {"status": "error", "message": "the key could not be evaluated"}
    except CannotCheck as problem:
        return {"status": "error", "message": "This answer cannot be checked: " + str(problem) + "."}
    except Exception:
        return {"status": "error", "message": "the key could not be evaluated"}
    return result


def check(request):
    """The grade of a typed answer. A wrong answer that SymPy read in another way than the student meant (a lone e, a missing *)
    also carries a hint (hints.py); the grade is the same."""
    parsed = []
    result = _graded(request, parsed)
    if result.get("status") == "wrong" and "domain" not in result and request.get("mode") not in ("string", "string_ci"):
        try:
            note = hint(request["student"], request["correct"], request["vars"])
            if note.get("hint") != "euler-e" or any(str(symbol) == "e" for item in parsed for symbol in item.free_symbols):
                result.update(note)
        except Exception:
            pass                # (a hint is never needed for the grade)
    return result


def _graded(request, parsed):
    if request.get("generated") is True:
        from .generated import admit_generated_check
        admit_generated_check(request)
    try:
        mode = request["mode"]
        if mode in ("string", "string_ci"):
            s, c = request["student"], request["correct"]
            if mode == "string_ci": s, c = s.lower(), c.lower()
            ok = s == c
            return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}

        if not request["student"].strip():
            return ungraded_field(request, {"status": "empty", "score": 0.0})
        _local = build_locals(request["vars"], request.get("var_kinds", ""))
        # The written form (reject, exact, form) is judged on the text as SymPy parses it with no assumption: with one, SymPy rewrites
        # sqrt(x**2) as Abs(x) (x for a positive x) while parsing, and a copy of the task would look like the simplified answer.
        _plain = build_locals(request["vars"], plain=True) if request.get("var_kinds", "").strip() or parse_vars(request["vars"])[1] else _local
        decimals = request.get("decimals", "close")
        if decimals not in ("close", "exact"):
            raise ValueError("unknown decimals '%s' (use close or exact)" % (decimals,))
        exact_only = decimals == "exact"
        check_domain = request.get("check_domain") is True
        # forbid-calls: an answer that calls a listed function (diff(x^2, x) for 2*x) is refused before any comparison. The key
        # is never checked against it.
        forbidden = forbidden_calls(request.get("forbid_calls"))
        if forbidden:
            called = forbidden_call(request["student"], forbidden, parse_vars(request["vars"])[0])
            if called is not None:
                return ungraded_field(request, {"status": "rejected", "score": 0.0, "reason": "forbidden-call", "call": called})

        if mode == "set":
            s_parts, c_parts = split_top(request["student"]), split_top(request["correct"])
            try:
                s_items = [parse_checked(p, _local) for p in s_parts]
                parsed.extend(s_items)
            except CannotCheck:
                return ungraded_field(request, {"status": "wrong", "score": 0.0})
            c_items = [parse_checked(p, _local) for p in c_parts]
            if not c_items or any(item is S.NaN for item in c_items):
                return {"status": "error", "message": "the key could not be evaluated"}
            known = {}

            def same_item(index, position):
                if (index, position) not in known:
                    si, ci = s_items[index], c_items[position]
                    try:
                        same = agree(s_parts[index], c_parts[position], si, ci, _local, noise=1e-8, exact_only=exact_only)
                    except (TypeError, ValueError):
                        if not only_answer_fails(si, ci):
                            raise
                        same = False
                    if not same and non_finite(si, ci):
                        same = same_non_finite(si, ci)
                    if same and check_domain and _same_domain_texts(s_parts[index], c_parts[position], _local, si, ci):
                        same = False
                    known[(index, position)] = bool(same)
                return known[(index, position)]

            # The largest set of answers that can be paired with different items of the key: it does not depend on the order
            # in which the answers were typed, and the full and the partial marks are both counted from it.
            matched = maximum_matching(len(s_items), len(c_items), same_item)
            exact = matched == len(c_items) == len(s_items)
            if exact:
                return {"status": "correct", "score": 1.0}
            extra = len(s_items) - matched
            score = (max(0.0, matched - extra) / len(c_items)) if (request["partial_credit"] and c_items) else 0.0
            return {"status": "partial" if score > 0 else "wrong", "score": score}

        # Numeric mode checks numerical values, not identities under assumptions about variables.
        if mode == "numeric":
            _local = _plain
        _check_written_limits(request, _plain)
        try:
            _ms = parse_checked(request["student"], _local, numeric=mode == "numeric")
            parsed.append(_ms)
        except CannotCheck:
            return ungraded_field(request, {"status": "wrong", "score": 0.0})
        _mc = _ms if request["student"] == request["correct"] else parse_checked(request["correct"], _local, numeric=mode == "numeric")
        if _mc is S.NaN:
            return {"status": "error", "message": "the key could not be evaluated"}

        if mode == "numeric":
            if beyond_range(_ms) or beyond_range(_mc):
                # An exponent or a function's argument beyond the range of a float (9^9^9^9): its value would take hours to
                # read, so only the same expression is the same number (as in the other modes).
                ok = bool(_ms == _mc)
                return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}
            # A Sum, Integral or Limit that reaches infinity is evaluated first, as in the other modes, so that
            # a key that diverges is the infinity it stands for. The key comes first: only a key that has no value is an error.
            # A sum whose terms change sign and do not tend to 0 (Sum((-1)**n*n, (n, 1, oo))) has no value; its numerical reading can
            # run without end.
            try:
                if _terms_stay_large(_mc):
                    raise ValueError("a sum with no value")
                _mc = evaluated_if_unbounded(_mc)
                ec = _mc.evalf()
                cv = complex(ec)
            except Exception:
                return {"status": "error", "message": "the key could not be evaluated"}      # an integral, sum or limit SymPy cannot decide
            try:
                if _terms_stay_large(_ms):
                    raise ValueError("a sum with no value")
                _ms = evaluated_if_unbounded(_ms)
                es = _ms.evalf()
            except Exception:
                # an answer with no value: a sum that diverges without tending to an infinity (Sum((-1)**n, (n, 0, oo))), an
                # integral across a pole (Integral(1/x, (x, -1, 1)))
                return ungraded_field(request, {"status": "wrong", "score": 0.0})
            try:
                sv = complex(es)
            except (TypeError, ValueError):
                if es.has(AccumBounds):
                    return ungraded_field(request, {"status": "wrong", "score": 0.0})       # a limit that oscillates: Limit(sin(x), x, oo)
                return ungraded_field(request, {"status": "error", "message": "the answer could not be evaluated"})
            try:
                decided = exact_numeric(request, _local)
                if decided is None or not decided[1]:
                    # A nonfinite or non-real answer can bypass the normal key rounding.
                    _check_key_precision(request, _local)
            except CannotCheck as problem:
                return {"status": "error", "message": "This answer cannot be checked: " + str(problem) + "."}
            ok = None
            if decided is not None:
                ok, real = decided
                if not real:
                    return {"status": "wrong", "score": 0.0}
                if ok:
                    return {"status": "correct", "score": 1.0}
                # (a False is checked below against the rules for a number that SymPy writes in another way, as before)
            if not (cmath.isfinite(sv) and cmath.isfinite(cv)) or _tiny(es, sv) or _tiny(ec, cv):
                if ok is None:
                    # oo, -oo, a number beyond the range of a float (1e400) or below it (1e-400): compare in SymPy,
                    # which keeps them apart (a float comparison of inf with 1 or 1e308, or of 0 with 1e-400, accepts them).
                    try:
                        ok = big_num_equal(es, ec, request, _local)
                    except CannotCheck as problem:
                        return {"status": "error", "message": "This answer cannot be checked: " + str(problem) + "."}
                    if ok is None:
                        ok = bool(es == ec) and not es.has(S.NaN)
                return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}
            if ok is None:
                if decided is None and (abs(sv.imag) > 1e-9 * min(1.0, abs(sv)) or abs(cv.imag) > 1e-9 * min(1.0, abs(cv))):
                    return {"status": "wrong", "score": 0.0}
                try:
                    ok = num_equal(sv.real, cv.real, request, exact=lambda: exact_within_tolerance(
                        request["student"], request["correct"], request["tolerance"], _local, max_exponent=_MAX_EXPONENT))
                except CannotCheck as problem:
                    return {"status": "error", "message": "This answer cannot be checked: " + str(problem) + "."}
            # An exact key and an exact answer that are the same number are right under any rule, though a float reads
            # their difference as noise: cos(2*pi/7) + cos(4*pi/7) + cos(6*pi/7) + 1/2 is 0, not 1e-17.
            if not ok and not (_ms.has(Integral, Sum, Limit) or _mc.has(Integral, Sum, Limit)) and es.is_finite and ec.is_finite:
                if too_big_power(_ms, DECIMAL_FREE_BITS) or too_big_power(_mc, DECIMAL_FREE_BITS):
                    ok = bool(_ms == _mc)
                elif not has_decimals(request["student"], request["correct"], _ms, _mc):
                    ok = same_number(_ms, _mc, simplify(_ms - _mc))
                elif not (request["tolerance"].strip() or request["decplaces"].strip() or request["sigfigs"].strip()):
                    # A decimal that the KEY makes with N(...), Float(...) or evalf has the noise of its 15 digits, so 0 is a key of
                    # N(sin(1))**2 + N(cos(1))**2 - 1 (a student's N(...) loosens nothing). A decimal that is written has none: 0.1 + 0.2 - 0.3 is exactly 0.
                    import re
                    if re.search(r"\b(N|Float|evalf)\b", request["correct"]):
                        ok = abs(sv.real - cv.real) <= 1e-8 * abs(cv.real) or agree(request["student"], request["correct"], _ms, _mc, _local)
            return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}

        try:
            _eq = agree(request["student"], request["correct"], _ms, _mc, _local, exact_only=exact_only)
        except (TypeError, ValueError):
            if not only_answer_fails(_ms, _mc):
                raise
            _eq = False         # an answer with no value (Sum((-1)**n, (n, 0, oo)) diverges): SymPy raises while comparing it
        if not _eq and non_finite(_ms, _mc):
            _eq = same_non_finite(_ms, _mc)
        if not _eq:
            return {"status": "wrong", "score": 0.0}
        if check_domain:
            difference = _same_domain_texts(request["student"], request["correct"], _local, _ms, _mc)
            if difference:
                # the point is named for the student: {"point": [["x", "1"]], "answer_defined": false}
                return {"status": "wrong", "score": 0.0, "domain": difference}
        # Written comparisons and their value-based fallbacks must not use kinds.
        if _plain is not _local and (mode == "exact" or request["form"].strip() or request["reject"].strip()):
            _ms, _mc = parse_checked(request["student"], _plain), parse_checked(request["correct"], _plain)
        # An explicitly rejected copy earns no form credit, even when it also fails the requested form.
        if request["reject"].strip():
            # The expression that is refused is matched as it is written, so 4*x is not refused for 2*x+2*x. Trivial rewrites of it
            # ((1+x)*(1+x) for (x+1)**2, +0, *1) are caught by the value rule, which never refuses the key's own parse.
            refused = same_written(request["student"], request["reject"], _plain)
            if refused is None:
                # (an answer or a rejected text that cannot be read: the plain comparison of the values as SymPy parses them)
                # (when only the rejected text cannot be read, the key's own value is still never refused)
                _mr = parse_expr(request["reject"], local_dict=_plain, transformations=TRANSFORMATIONS)
                refused = str(_ms) == str(_mr) and (written(request["student"], _plain) is None or str(_mr) != str(_mc))
            elif not refused and not same_written(request["student"], request["correct"], _plain):
                # not the key as written: also the rejected expression with a term 0 or a factor 1 added, or one that has its value
                # as SymPy parses it ((1+x)*(1+x) for (x+1)**2), unless that is the key's own value
                refused = same_trivially(request["student"], request["reject"], _plain)
                if not refused:
                    _mr = parse_expr(request["reject"], local_dict=_plain, transformations=TRANSFORMATIONS)
                    refused = str(_ms) == str(_mr) and str(_mr) != str(_mc)
            if refused:
                return {"status": "rejected", "score": 0.0}
        _lost = request["form_credit"] if request["partial_credit"] else 0.0
        if mode == "exact":
            # The value is right. Exact mode asks for the written form too, read from what the student typed, not from the parse
            # that has already combined 3.1+0.04 into 3.14 and 3/12 into 1/4 (written.py). When the key cannot be read that way, the
            # older comparison of the parsed expressions decides.
            alike = exact_same(request["student"], request["correct"], _plain)
            if alike is None:
                alike = same_form(_ms, _mc)
                # SymPy auto-reduces Rationals on parse, so an un-reduced numeric fraction (e.g. "2/4" inside "1/4 + 2/4") is
                # invisible to the comparison above; "exact" is meant to be the strictest mode, so catch it on the raw text too.
                if alike and not _ms.free_symbols and numeric_not_reduced(request["student"]):
                    alike = False
            if not alike:
                return {"status": "not_exact", "score": _lost}
        if request["form"].strip():
            # The written expression can distinguish 2*(x+1) from its expansion
            # even though the ordinary parse has already distributed the 2.
            problem = form_problem(request["student"], request["form"], _plain, _ms)
            if problem:
                return {"status": "not_form", "score": _lost}
            if problem is None:
                if request["form"] == "lowest_terms" and not _ms.free_symbols:
                    if numeric_not_reduced(request["student"]):
                        return {"status": "not_form", "score": _lost}
                elif _ms != canon_form(_ms, request["form"]):
                    return {"status": "not_form", "score": _lost}
        return {"status": "correct", "score": 1.0}
    except Exception as _me:
        error = {"status": "error", "message": str(_me)}
        # Keep the low-level parser diagnostic when the request supplied no key at all.
        return ungraded_field(request, error, key_value=True) if request.get("correct") else error
