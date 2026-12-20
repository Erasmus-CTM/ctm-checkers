"""math-exercise's rounding rule and tolerances.

Moved verbatim from math-exercise 0.10.0 (_round_places, _sigfigs_round,
_parse_tol); its variants.py rounds with the same rule (round_half_up,
sigfig).

Exact authoring helpers import SymPy lazily; legacy grading remains usable
with the standard library alone. AGPL-3.0-or-later.
"""
from math import floor, log10


# Rounds the decimal value (15 significant digits, so binary noise in a
# computed key such as 1.05*1.9 does not count) half away from zero:
# round(5.395, 2) is 5.39 for the binary float, but 5.40 here.
def round_places(x, d):
    from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
    try:
        return float(Decimal(format(float(x), '.15g')).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, OverflowError):
        return round(x, d)


def sigfigs_round(x, n):
    if x == 0: return 0.0
    d = n - int(floor(log10(abs(x)))) - 1
    return round_places(x, d)


def parse_tolerance(spec, ref):
    spec = spec.strip()
    if spec.endswith("%"):
        return abs(ref) * float(spec[:-1]) / 100.0
    return float(spec)


# |student - key| <= tolerance is decided exactly. The answer and the key
# are parsed again with decimal literals as rationals (1.1 is 11/10, as
# written), and the tolerance as written (an absolute value or a percentage
# of the key). A rational difference is compared exactly, any other (pi,
# sqrt(2)) at 60 significant digits. In binary floating point 1.1 - 1 is
# 0.10000000000000009, so 1.1 was wrong and 0.9 correct for key 1 and
# tolerance 0.1. Reading the values at 15 digits instead would loosen keys
# of more than 15 digits. When the exact comparison cannot be made (an
# infinite or complex value, a tolerance that is not a number) the
# floating-point comparison of the values decides. max_exponent bounds the
# exponent of every literal and of the tolerance: 64 by default, so that a
# literal such as 1e999999999 is never built as an integer; the comparison
# of numbers beyond the range of a float passes a larger bound.

def evaluated(e):
    """The expression with its Sum, Integral and Limit evaluated, so that a divergent key such as
    Limit(x**2, x, oo) is the infinity it stands for; unchanged when SymPy cannot evaluate it."""
    try:
        return e.doit()
    except Exception:
        return e


def _decays_fast(e):
    """True when e is a single definite integral to infinity whose integrand is already far below 1/x
    at three large points: such an integral converges, and the numerical evaluation reads it, so the
    (possibly very slow) symbolic integration is not started."""
    import sympy as sp
    if not isinstance(e, sp.Integral) or len(e.limits) != 1 or len(e.limits[0]) != 3:
        return False
    x, a, b = e.limits[0]
    if b == sp.oo and a.is_finite:
        sign = 1
    elif a == -sp.oo and b.is_finite:
        sign = -1
    else:
        return False
    try:
        # points that are neither integers nor rational multiples of pi, where sin(pi*x) or cos(2*x) is not zero
        for point in (1000.37, 10 ** 6 + 0.618, 10 ** 9 + 0.271):
            value = abs(complex(sp.N(e.function.subs(x, sp.Float(sign * point, 30)), 20)))
            if not value * point ** 1.5 < 1e-3:
                return False
    except Exception:
        return False
    return True


def evaluated_if_unbounded(e):
    """evaluated(e) for a Sum, Integral or Limit that reaches infinity (its numerical value would be
    an error or an arbitrary number when it diverges), else e itself: a definite integral is left to
    the numerical evaluation, which does not integrate symbolically. A convergent integral that
    SymPy cannot solve in closed form stays as written, for the numerical evaluation to read; so
    does one whose integrand falls off so fast that it converges."""
    import sympy as sp
    if not (isinstance(e, sp.Basic) and e.has(sp.Sum, sp.Integral, sp.Limit)):
        return e
    if not (e.has(sp.Limit) or e.has(sp.oo) or e.has(-sp.oo)):
        return e
    if _decays_fast(e):
        return e
    result = evaluated(e)
    if isinstance(result, sp.Basic) and result.has(sp.Sum, sp.Integral, sp.Limit):
        return e
    return result


def exact_value(expression, as_written=False):
    """The expression with every finite decimal that SymPy holds (from N(), sp.Float() and the like, which no literal
    reading reaches) replaced by the exact rational it holds, or None when one is beyond a size it can be built at.
    With as_written, each is the rational of the decimal digits it prints (N(2.675) is 107/40, a decimal to round half up),
    not of its binary value (2.67499999999999982236431605997495353221893310546875).
    Nothing else is evaluated: the callers give an unevaluated parse and build it once its size is known (too_big_power,
    built), so that Float(10)**999999999 does not become the integer 10**999999999 here."""
    import sympy as sp
    floats = [f for f in expression.atoms(sp.Float) if f.is_finite]
    for f in floats:
        if abs(f._mpf_[2]) > 10 ** 5:
            return None
    if not floats:
        return expression
    exact = {f: sp.Rational(str(f)) if as_written else sp.Rational(f) for f in floats}
    with sp.evaluate(False):
        return expression.xreplace(exact)


def built(expression):
    """The expression evaluated as written (an unevaluated 1/10 + 2/10 becomes 3/10), except for what is left to the
    numerical evaluation: a Sum, Integral, Limit or Derivative is kept as it is."""
    import sympy as sp
    if not expression.args or isinstance(expression, (sp.Integral, sp.Sum, sp.Limit, sp.Derivative)):
        return expression
    return expression.func(*[built(a) for a in expression.args])


# calls whose value is an integer that grows with the argument (n! has about n*log2(n) bits)
_FAST = ('factorial', 'factorial2', 'gamma', 'fibonacci', 'lucas')       # those that SymPy builds in about the time of their size
_GROWING = ('factorial', 'factorial2', 'binomial', 'fibonacci', 'lucas', 'catalan', 'bell', 'harmonic', 'primorial',
            'subfactorial', 'RisingFactorial', 'FallingFactorial', 'gamma', 'polygamma', 'uppergamma', 'lowergamma')
# calls that take long for a large argument, however small their value
_SLOW = ('zeta', 'bernoulli', 'euler', 'tribonacci', 'partition', 'npartitions', 'prime', 'primepi', 'totient', 'divisor_count',
         'divisor_sigma', 'mobius', 'genocchi', 'andre', 'stirling', 'legendre', 'chebyshevt', 'chebyshevu', 'hermite', 'laguerre')
DECIMAL_FREE_BITS = 10 ** 7        # an integer or fraction as big as this is built in about a second
DECIMAL_BITS = 10 ** 5
CHEAP_CALL_BITS = 4 * 10 ** 5       # binomial, rf and ff take longer than their size: 1.6 s at 6.7e5 bits, 20 s at 2e6


def held_back(local, bits=DECIMAL_BITS):
    """The names of the parse with the calls that would build a number of very many digits (binomial(1e6, 5e5), pow(1.000001,
    1000000), rf(1.5, 1e6), gamma(1e7), exp(1e6*log(1.000001)), root(1.000001, 1e-6)), or would take very long (zeta(1e6),
    tribonacci(1e5), Max(9**9**9**9, 1), which compares its arguments), changed to stay unevaluated when they would;
    too_big_power then reads them at a fixed number of digits."""
    import sympy as sp
    names = dict(local)

    def held(call, *args, **more):
        try:
            unevaluated = call(*args, evaluate=False, **more)
        except TypeError:
            return call(*args, **more)
        return unevaluated if too_big_power(unevaluated, bits) else call(*args, **more)

    for name in _GROWING + _SLOW + ('rf', 'ff', 'exp', 'Pow', 'pow', 'root', 'Max', 'Min'):
        if name in names:
            continue
        call = {'rf': sp.RisingFactorial, 'ff': sp.FallingFactorial, 'pow': sp.Pow}.get(name) or getattr(sp, name, None)
        if call is None:
            continue
        names[name] = (lambda *args, _call=call, **more: held(_call, *args, **more))
    return names


def too_big_power(expression, bits=DECIMAL_BITS):
    """True if the expression has a power, or a call, that would be a number of more than about `bits` bits when built exactly
    (1.000001**1000000 as a fraction, 2**(10**9), exp(1e6*log(1.000001)) or E**(k*log(r) + 1), a power of a power: the sizes
    multiply; factorial(10**6)), or a call that takes long for its argument (zeta(1e6)): such an expression is read at a fixed
    number of digits instead. A power with a symbol in it is never built as a number."""
    import math
    import sympy as sp
    worst = [0]

    def log_size(arg):
        """The bits that exp(arg) would build: those of r**k for each k*log(r) in the sum arg."""
        total = 0
        try:
            arg = sp.expand_mul(arg)        # (1e6*(log(r) + 1) is 1e6*log(r) + 1e6)
        except (TypeError, ValueError, OverflowError):
            pass
        for term in sp.Add.make_args(arg):
            factors = sp.Mul.make_args(term)
            logs = [f for f in factors if isinstance(f, sp.log)]
            if logs:
                rest = sp.Mul(*[f for f in factors if f not in logs])
                total += float('inf') if size(rest) == float('inf') else size(logs[0].args[0]) * float(abs(rest.evalf(5)))
            else:
                size(term)
        return total

    def size(e):
        if e.free_symbols:
            node = 0
            grown = [size(a) for a in e.args]
            if isinstance(e, sp.Pow) and e.args[1].is_number:
                try:
                    node = float('inf') if grown[1] == float('inf') or abs(e.args[1].evalf(5)) > 10 ** 4 else 0     # (x**1e9999: not even sampled)
                except (TypeError, ValueError, OverflowError):
                    node = float('inf')
            worst[0] = max(worst[0], node)
            return 0
        try:
            if e.is_Rational:
                return abs(e.p).bit_length() + e.q.bit_length()
            if isinstance(e, sp.Pow) and e.args[0] == sp.E:
                node = log_size(e.args[1])
            elif isinstance(e, sp.Pow):
                base, exponent = e.args
                width, grown = size(base), size(exponent)
                # (an exponent that is itself a power beyond any size, 9**9**9**9 in 2**(9**9**9**9), is not read: that takes hours)
                count = sp.oo if grown == float('inf') else abs(exponent.evalf(5))
                node = float('inf') if not count.is_finite else max(width, 64 if not base.is_Rational else 0) * float(count) \
                    if base not in (0, 1, -1) else 0
            elif isinstance(e, sp.exp):
                node = log_size(e.args[0])
            else:
                # The size of each argument comes first: an argument beyond any size (9**9**9**9 in factorial(9**9**9**9)) is not
                # read by the tests below, which would take hours.
                grown = [size(a) for a in e.args]
                name = type(e).__name__
                if float('inf') in grown:
                    node = float('inf')
                elif name == 'binomial' and all(a.is_number for a in e.args):
                    # (it costs about min(k, n-k) multiplications of numbers of log2(n) bits)
                    n, k = [float(a.evalf(8)) for a in e.args]
                    m = min(abs(k), abs(n - k))
                    node = float('inf') if m > 10 ** 4 else m * (math.log2(abs(n) + 2) + 1)
                    node = float('inf') if node > CHEAP_CALL_BITS else node
                elif name in ('RisingFactorial', 'FallingFactorial') and len(e.args) == 2 and all(a.is_number for a in e.args):
                    x, k = [float(a.evalf(8)) for a in e.args]            # (k multiplications)
                    node = float('inf') if abs(k) > 10 ** 4 else abs(k) * (math.log2(abs(x) + abs(k) + 2) + 1)
                    node = float('inf') if node > CHEAP_CALL_BITS else node
                elif name in _GROWING and name not in _FAST:
                    # (harmonic, bell, subfactorial, catalan, polygamma, uppergamma take far longer than their size)
                    limit = 10 ** 3 if name in ('bell', 'uppergamma', 'lowergamma') else 10 ** 4
                    node = float('inf') if any(a.is_number and abs(a.evalf(5)) > limit for a in e.args) else 0
                elif name in _GROWING:
                    n = max([abs(a.evalf(5)) for a in e.args if a.is_number] + [0])
                    node = float('inf') if not n.is_finite else float(n) * (math.log2(float(n) + 2) + 1)
                elif name in _SLOW:
                    node = float('inf') if any(a.is_number and abs(a.evalf(5)) > 10 ** 4 for a in e.args) else 0
                else:
                    node = sum(grown)
        except (TypeError, ValueError, OverflowError, AttributeError):
            node = float('inf')
        worst[0] = max(worst[0], node)
        return node

    size(expression)
    return worst[0] > bits


FLOAT_RANGE = 10 ** 308     # about the largest number a float holds


def beyond_range(expression, at=None):
    """True if the expression has an exponent, or the argument of a function other than log, that is a number beyond the range
    of a float (above 10**308 in size): 9**9**9**9, exp(10**400), sin(10**(10**6)). SymPy's evalf multiplies such an exponent
    out, or reduces such an argument modulo pi to all its digits, and runs for hours. Each exponent and argument is read at 15
    digits, and only after its own parts passed this test, so that the test itself never builds a number of very many digits.
    A part with a symbol, a Sum, an Integral, a Limit or a Derivative in it is left to the usual rules; with `at`, values for
    the symbols, the test is made at that point instead (cos(x**1000*(x + 1)**1000) at x = 17/10)."""
    import sympy as sp

    def huge(value):
        if not isinstance(value, sp.Basic) or value.has(sp.Integral, sp.Sum, sp.Limit, sp.Derivative) \
                or (value.free_symbols and not at):
            return False
        try:
            size = abs(value.evalf(15, subs=at))
            return bool(size.is_Number and size.is_finite and size > FLOAT_RANGE)
        except Exception:
            return False

    def beyond(e):
        if not isinstance(e, sp.Basic) or not e.args:
            return False
        if any(beyond(a) for a in e.args):
            return True
        if isinstance(e, sp.Pow):
            return huge(e.exp)
        if isinstance(e, sp.Function) and not isinstance(e, sp.log):
            return any(huge(a) for a in e.args)        # (exp(x) is a Function too)
        return False

    return beyond(expression)


_READ_LIMIT = 10000         # decimal digits of a typed number or a decimal-place reading


def long_literals(tokens, local_dict, global_dict):
    """Keep long numeric literals exact without changing Python's integer text limit.

    Decimal.as_integer_ratio and hexadecimal integer tokens avoid the configurable
    decimal-to-integer limit (as low as 640 digits). Refuse larger literals before
    a floating-point fallback could decide a grade from just their first digits.
    """
    from decimal import Decimal
    import tokenize
    result = []
    for kind, value in tokens:
        if kind == tokenize.NUMBER and len(value) > 640 and not value.lower().startswith(('0x', '0b', '0o')):
            mantissa, _, exponent = value.lower().rstrip('j').partition('e')
            if len(mantissa.replace('.', '')) > _READ_LIMIT or len(exponent) > 640 or abs(int(exponent or 0)) > _READ_LIMIT:
                raise CannotCheck("a number has more than 10000 digits or an exponent outside the supported range")
            if not value.lower().endswith('j'):
                numerator, denominator = Decimal(value).as_integer_ratio()
                result += [(tokenize.NAME, 'Rational'), (tokenize.OP, '('), (tokenize.NUMBER, hex(numerator)),
                           (tokenize.OP, ','), (tokenize.NUMBER, hex(denominator)), (tokenize.OP, ')')]
                continue
        result.append((kind, value))
    return result


def _decimals_as_rationals(max_digits, max_exponent):
    """parsing.exact_decimals with the bounds of the caller: a typed number may be as long as the places that a rounding rule
    asks for (pi to 100 places), where only an exponent is dangerous."""
    def transform(tokens, local_dict, global_dict):
        import tokenize
        result = []
        for kind, value in tokens:
            lowered = value.lower()
            if kind == tokenize.NUMBER and not lowered.startswith(('0x', '0o', '0b')) and not lowered.endswith('j') \
                    and ('.' in lowered or 'e' in lowered):
                if '_' in value:
                    raise ValueError('a number with a digit separator is not read exactly')
                mantissa, _, exponent = lowered.partition('e')
                if len(mantissa.replace('.', '')) > max_digits or (exponent and abs(int(exponent)) > max_exponent):
                    raise ValueError('a decimal number too large to be read exactly')
                result += [(tokenize.NAME, 'Rational'), (tokenize.OP, '('), (tokenize.STRING, repr(value)), (tokenize.OP, ')')]
            else:
                result.append((kind, value))
        return result
    return transform


def exact_numbers(student, correct, local, max_exponent=64, as_written=False, max_digits=10000):
    """The answer and the key as SymPy numbers with no decimal in them (0.1 is 1/10, a decimal that N() made is the rational
    it holds), built as written; None when that cannot be done within bounds: a literal of more than max_digits digits or with an
    exponent above max_exponent, a power of very many digits, a Sum, Integral or Limit that SymPy cannot evaluate, or a text
    that is not a number."""
    import re
    import sympy as sp
    from .parsing import parse_expr, TRANSFORMATIONS
    try:
        exact_transformations = (long_literals, _decimals_as_rationals(max_digits, 10000)) + TRANSFORMATIONS
        # The bound on the literals of the answer and the key: as rationals, 1e999999999 would be a billion-digit integer.
        for literal in re.findall(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", student + " " + correct):
            mantissa, _, exponent = literal.lower().partition("e")
            if len(mantissa.replace('.', '')) > max_digits or (exponent and abs(int(exponent)) > max_exponent):
                return None
        s, c = (exact_value(parse_expr(text, local_dict=held_back(local), transformations=exact_transformations, evaluate=False), as_written)
                for text in (student, correct))
        if s is None or c is None or too_big_power(s) or too_big_power(c):
            return None
        s, c = evaluated_if_unbounded(built(s)), evaluated_if_unbounded(built(c))
        if s.has(sp.Integral, sp.Sum, sp.Limit) or c.has(sp.Integral, sp.Sum, sp.Limit):
            return None            # not solved in closed form: the floating-point comparison decides (a 60-digit read may run for minutes)
        if not (s.is_number and c.is_number):
            return None
        return s, c
    except Exception:
        return None


def within_exact(s, c, tolerance, percent=False):
    """True or False: |s - c| <= tolerance (inclusive), exactly for rationals and at 60 digits otherwise; for a percentage the
    tolerance is that share of |c|. None when it cannot be decided (an infinite or undefined value)."""
    import sympy as sp
    if percent:
        tolerance = sp.Abs(c) * tolerance / 100
    if tolerance.is_negative:
        return None
    margin = sp.Abs(s - c) - tolerance
    if margin.is_Rational:
        return bool(margin <= 0)
    # An infinite margin, or a Sum, Integral or Limit that SymPy could not evaluate, is not
    # evaluated to 60 digits: that can take unboundedly long. The values decide in floating point.
    if margin.has(sp.oo, -sp.oo, sp.zoo, sp.nan, sp.Sum, sp.Integral, sp.Limit):
        return None
    value = margin.evalf(60)
    if not (value.is_real and value.is_finite):
        return None
    return bool(value <= 0)


def exact_within_tolerance(student, correct, spec, local, max_exponent=64):
    """True or False, or None when the exact comparison does not apply."""
    import sympy as sp
    from decimal import Decimal, DecimalException
    try:
        text = spec.strip()
        percent = text.endswith("%")
        number = text[:-1].strip() if percent else text
        # A tolerance is author data, but bound it: Rational("1e999999999")
        # would build a billion-digit integer.
        written = Decimal(number)
        if not written.is_finite() or abs(written.as_tuple().exponent) > max_exponent or len(written.as_tuple().digits) > 64:
            return None
        tolerance = sp.Rational(number)
        pair = exact_numbers(student, correct, local, max_exponent)
        if pair is None:
            return None            # the floating-point comparison decides
        return within_exact(pair[0], pair[1], tolerance, percent)
    except (Exception, DecimalException):
        return None


# The default rule of numeric mode: the answer may differ from the key by 1e-8 of the key's size, boundary included.
DEFAULT_RELATIVE = 10 ** -8


def default_within(pair):
    """within_exact for the default rule of numeric mode, from the pair of exact_numbers."""
    import sympy as sp
    s, c = pair
    return within_exact(s, c, sp.Abs(c) * sp.Rational(1, 10 ** 8))


class CannotCheck(Exception):
    """A number that cannot be read to the places that a rounding rule asks for."""


def round_rational(value, kind, n):
    """A rational rounded half away from zero to n decimal places (kind "places"), as an exact rational; or to n significant
    figures (kind "figures"), as the pair (digits, exponent) of its rounded value digits * 10**exponent, with digits an integer
    of n figures (the pair (0, 0) for zero), so that numbers of any size compare."""
    import sympy as sp
    value = sp.Rational(value)
    if kind == "places":
        return round_exact(value, n)
    if n <= 0:
        raise ValueError("significant figures must be positive")
    if value == 0:
        return (0, 0)
    magnitude = abs(value)
    e = int((magnitude.p.bit_length() - magnitude.q.bit_length()) * 0.30102999566)      # (no decimal text of a long integer)
    while sp.Integer(10) ** e > magnitude:
        e -= 1
    while sp.Integer(10) ** (e + 1) <= magnitude:
        e += 1
    return _figures(value, e, n)


def _figures(value, e, n):
    """(digits, exponent) of the value rounded to n figures, e being the exponent of its first figure (a rational)."""
    import sympy as sp
    digits = int(round_exact(value / sp.Integer(10) ** (e - n + 1), 0))
    if abs(digits) == 10 ** n:          # 9.996 to 3 figures is 10.0
        digits, e = digits // 10, e + 1
    return (digits, e - n + 1)


def _round_reading(e, magnitude, negative, places, extra):
    """Round a nonnegative reading of |e| * 10**places to an integer.

    Two successive readings can both lose a tiny term at a half unit.
    Near that boundary subtract its exact value from the original expression
    first, so that the term deciding the rounding keeps its own precision.
    """
    import sympy as sp
    lower = int(magnitude)
    midpoint = sp.Rational(2 * lower + 1, 2)
    if abs(magnitude - midpoint) > sp.Rational(1, 10 ** (extra // 2)):
        return lower + 1 if magnitude > midpoint else lower
    if abs(places) <= 2 * _READ_LIMIT:
        real = e if e.is_real else sp.re(e)
        difference = (-real if negative else real) - midpoint / sp.Integer(10) ** places
        if difference.is_nonnegative:
            return lower + 1
        if difference.is_negative:
            return lower
        try:
            sign = difference.evalf(30, strict=True, maxn=512)
        except sp.PrecisionExhausted:
            sign = sp.simplify(difference)
        if sign.is_nonnegative:
            return lower + 1
        if sign.is_negative:
            return lower
    raise CannotCheck("the number lies too close to a rounding boundary to be read")


def _read_figures(e, n, extra):
    """(digits, exponent) of the number e rounded to n figures, from a reading at n + extra digits; no integer as large as e is built."""
    import sympy as sp
    import mpmath
    value = e.evalf(n + extra)
    value = value if value.is_real else sp.re(value)
    if value == 0:
        return (0, 0)
    bits = int((n + extra) * 3.33) + 64
    with mpmath.workprec(bits):
        x = mpmath.mpf(value._mpf_)
        exponent = int(mpmath.floor(mpmath.log10(abs(x))))
    with mpmath.workprec(bits + exponent.bit_length() + 64):
        x = mpmath.mpf(value._mpf_)
        for _ in range(3):
            scaled = abs(x) * mpmath.mpf(10) ** (n - 1 - exponent)     # in [10**(n-1), 10**n)
            if scaled >= mpmath.mpf(10) ** n:
                exponent += 1
            elif scaled < mpmath.mpf(10) ** (n - 1):
                exponent -= 1
            else:
                break
        scaled = abs(x) * mpmath.mpf(10) ** (n - 1 - exponent)
        magnitude = sp.Rational(sp.Float(scaled, precision=bits))
    digits = _round_reading(e, magnitude, value < 0, n - 1 - exponent, extra)
    if digits == 10 ** n:
        digits, exponent = digits // 10, exponent + 1
    return ((digits if value > 0 else -digits), exponent - n + 1)


def rounded_number(e, kind, n):
    """The exact number e (real up to evaluation noise) rounded as round_rational does, exactly for a rational and from a
    high-precision reading for any other number. The reading is taken at two precisions and must give the same rounding;
    if not, the number is simplified once; if that does not settle it, CannotCheck. Never a rounding of a 15-digit reading.
    A number below half a unit of the place rounds to 0 however small it is; significant figures are read from the number's
    mantissa and exponent, however large or small it is. Only decimal places of a number with more than _READ_LIMIT
    integer digits (or more than that many places) raise CannotCheck for their size."""
    import sympy as sp
    if e.is_Rational:
        return round_rational(e, kind, n)
    if kind == "places":
        rough = e.evalf(15)
        part = rough if rough.is_real else sp.re(rough)
        exponent = int(sp.floor(sp.log(abs(part), 10))) if part != 0 else None
        if exponent is None or exponent < -n - 2:
            return sp.Integer(0)            # below half a unit of the last place
        if exponent > _READ_LIMIT or abs(n) > _READ_LIMIT:
            raise CannotCheck("the number has too many digits to be read to the decimal places asked for")
        needed = max(exponent, 0) + n + 1
    else:
        needed = n
    results = []
    for extra in (40, 90):
        if kind == "figures":
            results.append(_read_figures(e, n, extra))
            continue
        value = e.evalf(max(needed, 1) + extra)
        real = value if value.is_real else value.as_real_imag()[0]
        scale = sp.Integer(10) ** n
        magnitude = abs(sp.Rational(real)) * scale
        digits = _round_reading(e, magnitude, real < 0, n, extra)
        results.append((-digits if real < 0 else digits) / scale)
    if results[0] == results[1]:
        return results[0]
    simple = sp.simplify(e)
    if simple.is_Rational:
        return round_rational(simple, kind, n)
    raise CannotCheck("the number lies too close to a rounding boundary to be read")


def imaginary_noise(text):
    """The size below which an imaginary part of a number is evaluation noise, not a part that was written: tiny when the
    value is exact, 1e-14 when the text builds a decimal by N(...), Float(...) or evalf (15 digits)."""
    import re
    return 1e-14 if re.search(r"\b(N|Float|evalf)\b", text) else 1e-30


def has_imaginary(e, key_text):
    """True if the exact number e has an imaginary part that is not evaluation noise; False if it is real; None if it cannot be
    read. SymPy says which part was written: when it knows the number is not real (4 + 1e-31*I, 10**40 + I) the part was
    written, however small it is next to the real part. Only a number that SymPy cannot place (exp(I*pi/7)**14 reached through
    complex steps) is read at 50 digits and counts as real below the noise; the noise is larger when the key itself is built with
    N(...), Float(...) or evalf (15 digits). The text is the key's: a student's N(...) never loosens the check."""
    import re
    if e.is_real is True:
        return False
    decimals = bool(re.search(r"\b(N|Float|evalf)\b", key_text))
    if e.is_real is False and not decimals:
        return True
    try:
        value = e.evalf(50)
        real, imag = value.as_real_imag()
        if not (real.is_finite and imag.is_finite):
            return None
        return bool(abs(imag) > imaginary_noise(key_text) * max(1, abs(real)))
    except (TypeError, ValueError, OverflowError):
        return None


def within_tolerance(sv, cv, spec):
    """The floating-point comparison of the values (abs(sv - cv) <= tolerance)."""
    return abs(sv - cv) <= parse_tolerance(spec, cv)


def _exact_real(value):
    import sympy as sp
    if type(value) is int:
        value = sp.Integer(value)
    if (not isinstance(value, sp.Expr) or value.has(sp.Float)
            or value.is_number is not True or value.is_real is not True
            or value.is_finite is not True):
        raise ValueError("rounding needs a finite exact real number")
    return value


def _exact_integer(value):
    import sympy as sp
    if type(value) is not int and not isinstance(value, sp.Integer):
        raise ValueError("rounding precision must be an integer")
    return int(value)


def round_exact(value, places=0):
    """Round an exact finite real to decimal places, half away from zero.

    Returns a SymPy Integer or Rational, never a float. Negative places round
    to tens, hundreds, etc. Strings, floats and unresolved symbols are rejected.
    If SymPy cannot determine the exact rounding boundary, fail explicitly.
    """
    import sympy as sp
    value, places = _exact_real(value), _exact_integer(places)
    scale = sp.Integer(10)**places
    magnitude = sp.floor(sp.Abs(value)*scale + sp.Rational(1, 2))
    result = sp.sign(value)*magnitude
    if not isinstance(result, sp.Integer):
        raise ValueError("cannot determine exact rounding boundary")
    return result/scale


def sigfig_exact(value, figures):
    """Round an exact finite real to positive significant figures.

    Uses the same half-away rule as round_exact, including exact transcendental
    expressions such as sin(pi/7). Zero returns exact zero.
    """
    import sympy as sp
    value, figures = _exact_real(value), _exact_integer(figures)
    if figures <= 0:
        raise ValueError("significant figures must be positive")
    if value.is_zero is True:
        return sp.Integer(0)
    exponent = sp.floor(sp.log(sp.Abs(value), 10))
    if not isinstance(exponent, sp.Integer):
        raise ValueError("cannot determine exact decimal magnitude")
    return round_exact(value, figures - exponent - 1)


def unreadable_power(expression, bits=2000):
    """True if a power in the expression has a base of more than `bits` bits (the 1 + 1e-9999 of (1 + 1e-9999)**1e9999):
    even its approximate value takes unboundedly long."""
    import sympy as sp
    return any(abs(r.p).bit_length() > bits or r.q.bit_length() > bits
               for p in expression.atoms(sp.Pow) for r in p.base.atoms(sp.Rational))
