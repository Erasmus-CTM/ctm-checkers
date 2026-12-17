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


def exact_value(expression):
    """The expression with every finite decimal that SymPy holds (from N(), sp.Float() and the like, which no literal
    reading reaches) replaced by the exact rational it holds, or None when one is beyond a size it can be built at."""
    import sympy as sp
    floats = [f for f in expression.atoms(sp.Float) if f.is_finite]
    for f in floats:
        if abs(f._mpf_[2]) > 10 ** 5:
            return None
    return expression.xreplace({f: sp.Rational(f) for f in floats}) if floats else expression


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
    tribonacci(1e5)), changed to stay unevaluated when they would; too_big_power then reads them at a fixed number of digits."""
    import sympy as sp
    names = dict(local)

    def held(call, *args, **more):
        try:
            unevaluated = call(*args, evaluate=False, **more)
        except TypeError:
            return call(*args, **more)
        return unevaluated if too_big_power(unevaluated, bits) else call(*args, **more)

    for name in _GROWING + _SLOW + ('rf', 'ff', 'exp', 'Pow', 'pow', 'root'):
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
                total += size(logs[0].args[0]) * float(abs(rest.evalf(5)))
            else:
                size(term)
        return total

    def size(e):
        if e.free_symbols:
            node = 0
            if isinstance(e, sp.Pow) and e.args[1].is_number:
                try:
                    node = float('inf') if abs(e.args[1].evalf(5)) > 10 ** 4 else 0     # (x**1e9999: not even sampled)
                except (TypeError, ValueError, OverflowError):
                    node = float('inf')
            for a in e.args:
                size(a)
            worst[0] = max(worst[0], node)
            return 0
        try:
            if e.is_Rational:
                return abs(e.p).bit_length() + e.q.bit_length()
            if isinstance(e, sp.Pow) and e.args[0] == sp.E:
                node = log_size(e.args[1])
            elif isinstance(e, sp.Pow):
                base, exponent = e.args
                width, count = size(base), abs(exponent.evalf(5))
                size(exponent)
                node = float('inf') if not count.is_finite else max(width, 64 if not base.is_Rational else 0) * float(count) \
                    if base not in (0, 1, -1) else 0
            elif isinstance(e, sp.exp):
                node = log_size(e.args[0])
            elif type(e).__name__ == 'binomial' and all(a.is_number for a in e.args):
                # (it costs about min(k, n-k) multiplications of numbers of log2(n) bits)
                n, k = [float(a.evalf(8)) for a in e.args]
                m = min(abs(k), abs(n - k))
                node = float('inf') if m > 10 ** 4 else m * (math.log2(abs(n) + 2) + 1)
                node = float('inf') if node > CHEAP_CALL_BITS else node
                for a in e.args:
                    size(a)
            elif type(e).__name__ in ('RisingFactorial', 'FallingFactorial') and len(e.args) == 2 and all(a.is_number for a in e.args):
                x, k = [float(a.evalf(8)) for a in e.args]            # (k multiplications)
                node = float('inf') if abs(k) > 10 ** 4 else abs(k) * (math.log2(abs(x) + abs(k) + 2) + 1)
                node = float('inf') if node > CHEAP_CALL_BITS else node
                for a in e.args:
                    size(a)
            elif type(e).__name__ in _GROWING and type(e).__name__ not in _FAST:
                # (harmonic, bell, subfactorial, catalan, polygamma, uppergamma take far longer than their size)
                limit = 10 ** 3 if type(e).__name__ in ('bell', 'uppergamma', 'lowergamma') else 10 ** 4
                node = float('inf') if any(a.is_number and abs(a.evalf(5)) > limit for a in e.args) else 0
                for a in e.args:
                    size(a)
            elif type(e).__name__ in _GROWING:
                n = max([abs(a.evalf(5)) for a in e.args if a.is_number] + [0])
                node = float('inf') if not n.is_finite else float(n) * (math.log2(float(n) + 2) + 1)
                for a in e.args:
                    size(a)
            elif type(e).__name__ in _SLOW:
                node = float('inf') if any(a.is_number and abs(a.evalf(5)) > 10 ** 4 for a in e.args) else 0
                for a in e.args:
                    size(a)
            else:
                node = sum(size(a) for a in e.args)
        except (TypeError, ValueError, OverflowError, AttributeError):
            node = float('inf')
        worst[0] = max(worst[0], node)
        return node

    size(expression)
    return worst[0] > bits


def exact_within_tolerance(student, correct, spec, local, max_exponent=64):
    """True or False, or None when the exact comparison does not apply."""
    import sympy as sp
    from .parsing import parse_expr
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
        # The same bound on the literals of the answer and the key: as
        # rationals, 1e999999999 would be a billion-digit integer.
        import re
        for literal in re.findall(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", student + " " + correct):
            mantissa, _, exponent = literal.lower().partition("e")
            if len(mantissa) > 64 or (exponent and abs(int(exponent)) > max_exponent):
                return None
        from .parsing import EXACT_TRANSFORMATIONS
        s, c = (exact_value(parse_expr(text, local_dict=held_back(local), transformations=EXACT_TRANSFORMATIONS, evaluate=False))
                for text in (student, correct))
        if s is None or c is None or too_big_power(s) or too_big_power(c):
            return None            # the floating-point comparison decides
        s, c = evaluated_if_unbounded(built(s)), evaluated_if_unbounded(built(c))
        if s.has(sp.Integral, sp.Sum, sp.Limit) or c.has(sp.Integral, sp.Sum, sp.Limit):
            return None            # not solved in closed form: the floating-point comparison decides (a 60-digit read may run for minutes)
        if percent:
            tolerance = sp.Abs(c) * tolerance / 100
        if tolerance.is_negative or not (s.is_number and c.is_number):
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
    except (Exception, DecimalException):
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
