"""The optional domain check (`check-domain: true`).

Ordinary equivalence treats (x**2 - 1)/(x - 1) and x + 1 as the same, because their difference simplifies to 0. That suits a
simplification task. When the domain is part of the task, this check also asks that the key and the answer are defined at the same
real points.

SymPy cannot decide in general where an expression is defined, so the check looks at real points where a difference is most likely:
the real zeros of every denominator, of every root and logarithm argument, and of the cosine or sine under a tangent or cotangent
(each with the points half a unit to either side and the points between neighbouring zeros), and a few ordinary points. An
expression is defined at a point when every step of it is a finite real number there (so sqrt(x)**2 is not defined for negative x).

Where the zeros are found: a rational function (a fraction of polynomials) exactly, up to degree 24, on the whole real line; any
other base or polynomial of higher degree (sin(x) - 1/3, exp(x/10) - 50) by a scan for sign changes, closely between -30 and 30, then more coarsely out to 300, and
for a base with exp or log out to 3000. The check can only reject answers that differ at a point it tried: a zero outside the scan,
a zero where the base only touches 0 without changing sign and no crossing form is known, two zeros closer than the scan step, and a base of more than
150 operations are not seen. Of the bases it takes first those found in only one of the two expressions, at most 12. The work is
bounded (a few seconds at most), so no answer holds the page. Of the differences found, the one nearest to 0 is named."""
import math
import time
from itertools import product

from sympy import Add, Expr, Float, Function, Integer, Mul, Pow, Rational, S, Symbol, cos, cot, csc, log, nan, oo, sec, sin, tan, zoo

_ORDINARY = (Integer(-3), Rational(-1, 2), Rational(1, 2), Integer(2), Rational(7, 3))
_WHOLE = (Integer(-3), Integer(-1), Integer(0), Integer(1), Integer(2), Integer(5))
_MAX_POINTS = 300
_MAX_ROOTS = 24


def _allowed(symbol, value):
    """True if the value agrees with the assumptions of the symbol (positive, nonnegative, integer)."""
    if symbol.is_positive and not value > 0:
        return False
    if symbol.is_nonnegative and not value >= 0:
        return False
    if symbol.is_integer and not value.is_integer:
        return False
    return True


def _undefined(value):
    return value is None or value.has(zoo, nan, oo, -oo)


def _real_or_none(value):
    """The value when it is a finite real number (or an expression not yet a number), else None."""
    if not isinstance(value, Expr) or _undefined(value):
        return None
    if value.is_number:
        if value.is_real is False:
            return None
        if value.is_real is None:
            try:
                number = complex(value.evalf(30))
            except (TypeError, ValueError, OverflowError):
                return None
            if abs(number.imag) > 1e-20 * max(1.0, abs(number)):
                return None
    return value


def _is_zero(value):
    """Respect exact nonzero values. Allow a small residual at numerical roots and for unresolved identities."""
    if not value.is_number:
        return False
    zero = value.is_zero
    if zero is not None and not value.has(Float):
        return zero
    try:
        return abs(complex(value.evalf(40))) < 1e-30
    except (TypeError, ValueError, OverflowError):
        return False


def _value(expr, point):
    """expr at the point, step by step, or None when a step is not a finite real number there."""
    if isinstance(expr, Symbol):
        return point.get(expr, expr)
    if expr.is_Atom:
        return _real_or_none(expr)
    if isinstance(expr, (Add, Mul, Pow)) or isinstance(expr, Function):
        arguments = []
        for argument in expr.args:
            value = _value(argument, point)
            if value is None:
                return None
            arguments.append(value)
        # A zero that SymPy does not reduce by itself (sin(1/2)**2 + cos(1/2)**2 - 1) is a zero here too.
        if isinstance(expr, Pow) and expr.exp.is_negative or expr.func is log:
            if _is_zero(arguments[0]):
                return None
        if expr.func in (tan, sec) and _is_zero(cos(arguments[0])) or expr.func in (cot, csc) and _is_zero(sin(arguments[0])):
            return None
        try:
            return _real_or_none(expr.func(*arguments))
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            return None
    try:
        return _real_or_none(expr.xreplace(point))
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def defined_at(expr, point):
    """True if expr is a finite real number at the point (every symbol of expr has a value in it)."""
    try:
        value = _value(expr, point)
    except RecursionError:
        return True
    return value is not None


def _special_bases(expr):
    """The expressions whose zeros are likely edges of the domain: the base of a negative or fractional power, the argument of a
    logarithm, the cosine or sine under a tangent, secant, cotangent or cosecant."""
    from sympy import preorder_traversal
    found = []
    for node in preorder_traversal(expr):
        # The unevaluated exponent in x^(1/2) is a product, even though
        # it represents the same fraction as the exponent in sqrt(x).
        if isinstance(node, Pow) and (node.exp.free_symbols or node.exp.is_negative or node.exp.is_integer is not True):
            found.append(node.base)
        elif node.func is log:
            found.append(node.args[0])
        elif node.func in (tan, sec):
            found.append(cos(node.args[0]))
        elif node.func in (cot, csc):
            found.append(sin(node.args[0]))
    unique = []
    for base in found:
        if base.free_symbols and base not in unique:
            unique.append(base)
    return unique


def _samples(symbol):
    pool = _WHOLE if symbol.is_integer else _ORDINARY
    values = [value for value in pool if _allowed(symbol, value)]
    return values or [Integer(1)]


_MAX_DEGREE = 24           # a polynomial of higher degree is not solved: the points tried stand for it
_MAX_OPERATIONS = 150      # nor is a base of more operations than this
_MAX_BASES = 12
_BUDGET_SECONDS = 3.0      # the whole check: it stops looking when the time is used up (what it saw so far stands)
# where the zeros of a base that is not a rational function (or of a polynomial of high degree) are looked for, by sign changes:
# (from, to, steps); the last range only for a base with exp or log, which can have a zero far out
_SCAN = ((-30, 30, 1200), (30, 300, 540), (-300, -30, 540))
_FAR_SCAN = ((300, 3000, 600), (-3000, -300, 600))


def _rational_roots(base, symbol):
    """The real zeros of a rational function of the symbol, exactly (an interval is isolated for each, so a polynomial of degree
    20 is quick), or None when the base is not one or is too large."""
    from sympy import Poly, count_ops, fraction, real_roots, together
    if count_ops(base) > _MAX_OPERATIONS:
        return None
    try:
        numerator = fraction(together(base.doit()))[0]
        if not numerator.is_polynomial(symbol):
            return None
        polynomial = Poly(numerator, symbol)
        if polynomial.degree() > _MAX_DEGREE:
            return None          # (then the scan below looks for the zeros)
        return list(set(real_roots(polynomial)))
    except Exception:
        return None


def _crossing_form(base):
    """Find the same zeros with a sign change for powers and sine/cosine extrema.

    This only selects test points. Both original expressions are still evaluated
    step by step there, including the domain of the argument itself.
    """
    from sympy import pi
    if isinstance(base, Pow) and base.exp.is_Integer and base.exp.is_positive:
        base = base.base
    offset, term = base.as_coeff_Add()
    scale, wave = term.as_coeff_Mul()
    if wave.func in (sin, cos) and abs(offset) == abs(scale) and scale:
        # cos(t) = 1 at 2*k*pi and -1 at (2*k+1)*pi.
        # sin(t) = cos(t - pi/2). Use a half angle for the correct period.
        phase = wave.args[0] - (pi/2 if wave.func is sin else 0)
        return sin(phase/2) if offset == -scale else cos(phase/2)
    return base


def _numeric_roots(base, symbol):
    """The real zeros of any other base (sin(x) - 1/3, exp(x) - x - 2), found as sign changes on a grid (see _SCAN) and refined to
    40 digits, so that the base is zero (below 1e-30) at the point. A zero where the sign does not change is not found."""
    import mpmath
    from sympy import count_ops, exp, lambdify
    if count_ops(base) > _MAX_OPERATIONS:
        return []
    found = []
    try:
        base = _crossing_form(base.doit())      # (the text is parsed unevaluated: 1/7 must be a rational number here, not a float division)
        ranges = _SCAN + (_FAR_SCAN if base.has(exp, log) or any(isinstance(n, Pow) and n.base == S.Exp1 for n in base.atoms(Pow)) else ())
        with mpmath.workdps(50):
            function = lambdify(symbol, base, "mpmath")

            def value(x):
                try:
                    y = function(x)
                    y = mpmath.mpmathify(y)
                    if isinstance(y, mpmath.mpc):
                        if abs(y.imag) > mpmath.mpf(10) ** -30:
                            return None
                        y = y.real
                    return y if mpmath.isfinite(y) else None
                except Exception:
                    return None
            for low, high, steps in ranges:
                previous = None
                for i in range(steps + 1):
                    x = mpmath.mpf(low) + mpmath.mpf(high - low) * i / steps
                    y = value(x)
                    if y is not None and previous is not None and previous[1] * y <= 0:
                        try:
                            root = mpmath.findroot(lambda t: function(t), (previous[0], x), solver="anderson", tol=1e-40, maxsteps=100) \
                                if y != 0 and previous[1] != 0 else (x if y == 0 else previous[0])
                            root = mpmath.mpmathify(root)
                            if isinstance(root, mpmath.mpc):
                                root = root.real
                            residual = value(root)
                            if residual is not None and abs(residual) < mpmath.mpf(10) ** -30 and previous[0] <= root <= x:
                                found.append(Float(mpmath.nstr(root, 45), 45))
                        except Exception:
                            pass
                    previous = (x, y) if y is not None else None
                    if len(found) >= 12 * _MAX_ROOTS:
                        break
    except Exception:
        return found
    return found


def _real_roots(base, symbol):
    """The real zeros of the base in the symbol that can be found: exactly for a rational function, by a scan (see _SCAN) for
    the rest. SymPy's solver is not used: on a base of high degree, or an unusual one, it can take minutes."""
    roots = _rational_roots(base, symbol)
    if roots is None:
        roots = _numeric_roots(base, symbol)
    roots = [root for root in roots if isinstance(root, Expr) and root.is_real]
    roots.sort(key=lambda root: abs(float(root)))      # (the zeros nearest to 0 are the ones kept)
    roots = roots[:_MAX_ROOTS]
    roots.sort(key=lambda root: float(root))
    return roots


def _points(expressions):
    symbols_ = sorted(set().union(*[e.free_symbols for e in expressions]), key=str)
    if not symbols_:
        return [{}]
    started = time.monotonic()
    samples = [_samples(symbol) for symbol in symbols_]
    points = []
    seen = set()

    def add(point):
        marker = tuple(sorted((str(k), v) for k, v in point.items()))
        if marker not in seen and len(points) < _MAX_POINTS:
            seen.add(marker)
            points.append(point)

    if len(symbols_) <= 2:
        for combination in product(*samples):
            add(dict(zip(symbols_, combination)))
    else:
        for shift in range(5):
            add({symbol: samples[i][(shift + i) % len(samples[i])] for i, symbol in enumerate(symbols_)})
    per_expression = [_special_bases(expr) for expr in expressions]
    # first the bases found in only one expression (that is where the domains can differ), then the shared ones
    bases = [base for bases_ in per_expression for base in bases_ if sum(base in other for other in per_expression) == 1]
    bases += [base for bases_ in per_expression for base in bases_ if sum(base in other for other in per_expression) > 1 and base not in bases]
    bases = bases[:_MAX_BASES]
    for base in bases:
        for symbol in base.free_symbols:
            if time.monotonic() - started > _BUDGET_SECONDS:
                continue
            others = [s for s in symbols_ if s != symbol]
            rests = [dict(zip(others, combination)) for combination in product(*[samples[symbols_.index(s)][:2] for s in others])][:4]
            for rest in rests:
                if time.monotonic() - started > _BUDGET_SECONDS:
                    break
                roots = _real_roots(base.xreplace(rest), symbol)
                found = []
                for root in roots:
                    for shift in (S.Zero, Rational(-1, 2), Rational(1, 2)):
                        found.append(root + shift)
                # a point between neighbouring zeros, where a root argument is negative for a stretch shorter than 1
                found += [(low + high) / 2 for low, high in zip(roots, roots[1:])]
                # A numerical root such as 37.000... is a Float, whose
                # is_integer is unknown. Test neighbouring integers exactly.
                if symbol.is_integer:
                    from sympy import ceiling, floor
                    found = [n for v in found for n in (floor(v), ceiling(v))]
                for value in found:
                    if _allowed(symbol, value):
                        add({**rest, symbol: value})
    return points


def _decimal(number):
    """A number of 4 significant digits, written out (10000000, 0.0001234), never as 1e+07."""
    if number == 0:
        return "0"
    if abs(number) >= 10 ** 4:
        return "%.0f" % number
    digits = max(0, 3 - int(math.floor(math.log10(abs(number)))))
    return ("%.*f" % (digits, number)).rstrip("0").rstrip(".") if digits else "%.0f" % number


def _exact_text(rational):
    """A rational as a student writes it: 1/2, -7/13, but a short decimal that was written as one (3.14, 0.05) as that decimal."""
    q = rational.q
    if q > 10:
        rest = q
        for factor in (2, 5):
            while rest % factor == 0:
                rest //= factor
        if rest == 1:
            places = 0
            while (rational * 10 ** places).q != 1:
                places += 1
            if places <= 4:
                return ("%.*f" % (places, float(rational)))
    return str(rational)


def show_value(value):
    """A point for a student to read. Exact when it is simple: a whole number or a fraction of small size (1, -2, 1/2, -7/13), a
    multiple of pi (π/2, -π, 3π/2). Anything else is a decimal, written with a leading "≈" (the page then writes `x ≈ 1.414`)."""
    from fractions import Fraction
    if isinstance(value, Integer):
        return str(value)
    if isinstance(value, Rational) and value.q <= 1000 and abs(value.p) <= 10 ** 9:
        return _exact_text(value)
    try:
        number = float(value)
        high = Rational(value.evalf(40)) if isinstance(value, Expr) else None
    except (TypeError, ValueError):
        return str(value)
    if high is not None and math.isfinite(number) and abs(number) < 1e15:
        from sympy import pi
        small = Fraction(int(high.p), int(high.q)).limit_denominator(1000)
        if abs(high - Rational(small.numerator, small.denominator)) < 1e-25 * max(1, abs(number)):
            return _exact_text(Rational(small.numerator, small.denominator))
        ratio = high / Rational(pi.evalf(40))
        multiple = Fraction(int(ratio.p), int(ratio.q)).limit_denominator(12)
        if multiple != 0 and abs(multiple) <= 24 and abs(ratio - Rational(multiple.numerator, multiple.denominator)) < 1e-25:
            top = "\u03c0" if abs(multiple.numerator) == 1 else "%d\u03c0" % abs(multiple.numerator)
            text = top if multiple.denominator == 1 else top + "/%d" % multiple.denominator
            return ("-" if multiple < 0 else "") + text
    return "\u2248 " + _decimal(number)


def _differs(a, b, point):
    return defined_at(a, point) != defined_at(b, point)


def _size(point):
    """How far from 0 a point is (the largest of its coordinates): the nearest difference is the one to name."""
    try:
        return max([abs(float(v)) for v in point.values()] or [0.0])
    except (TypeError, ValueError):
        return 0.0


def domain_difference(a, b):
    """None if the two expressions are defined at the same real points among those tried (see the module text). Otherwise the
    difference nearest to 0: {"point": [[name, text], ...], "answer_defined": bool}, where a is the answer and b the key; the point
    names only the variables the difference depends on. Anything that is not a plain expression (a matrix, a set) has no domain here
    and has no difference."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        return None
    started = time.monotonic()
    points = sorted(_points([a, b]), key=lambda point: (_size(point), any(v < 0 for v in point.values() if v.is_real)))      # (on a tie the positive point)
    for point in points:
        if time.monotonic() - started > 2 * _BUDGET_SECONDS:
            break           # what was seen stands: the check never holds the page for long
        if _differs(a, b, point):
            answer = defined_at(a, point)
            involved = []
            for symbol in point:
                others = [v for v in _samples(symbol) if v != point[symbol]][:4]
                if any(not _differs(a, b, {**point, symbol: other}) for other in others):
                    involved.append(symbol)
            named = involved or list(point)
            shown = [[str(symbol), show_value(point[symbol])] for symbol in sorted(named, key=str)]
            return {"point": shown, "answer_defined": answer}
    return None


def same_domain(a, b):
    return domain_difference(a, b) is None
