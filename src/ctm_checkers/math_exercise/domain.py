"""The optional same-domain check (`same-domain: true`).

Ordinary equivalence treats (x**2 - 1)/(x - 1) and x + 1 as the same, because their difference simplifies to 0. That suits a
simplification task. When the domain is part of the task, this check also asks that the key and the answer are defined at the same
real points.

SymPy cannot decide in general where an expression is defined, so the check looks at real points where a difference is most likely: the
real zeros that SymPy finds of every denominator, of every root and logarithm argument, and of the cosine or sine under a tangent or cotangent
(with a point on each side), and a few ordinary points. An expression is defined at a point when every step of it is a finite real
number there (so sqrt(x)**2 is not defined for negative x). The check can only reject answers that differ at a point it
tried: a difference at a zero that SymPy cannot find (exp(x) - x - 2), or that it is not asked to find because the denominator is a
polynomial of degree above 10 or a very large expression, is not seen. The work is bounded (a few seconds at most), so no answer holds the page."""
import time
from itertools import product

from sympy import Add, Expr, Function, Integer, Mul, Pow, Rational, S, Symbol, cos, cot, csc, log, nan, oo, sec, sin, tan, zoo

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
    """True if the number is 0, also when SymPy does not reduce it to 0 itself (read at 40 digits, below 1e-30)."""
    if not value.is_number:
        return False
    if value.is_zero:
        return True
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
        if isinstance(node, Pow) and (node.exp.is_negative or (node.exp.is_Rational and not node.exp.is_integer) or node.exp.free_symbols):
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
_SCAN = (-30, 30)          # where the zeros of a base that is not a rational function are looked for (by sign changes)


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
            return []
        return list(set(real_roots(polynomial)))
    except Exception:
        return None


def _numeric_roots(base, symbol):
    """The real zeros between -30 and 30 of any other base (sin(x) - 1/3, exp(x) - x - 2), found as sign changes on a grid and
    refined to 40 digits, so that the base is zero (below 1e-30) at the point. A zero where the sign does not change is not found."""
    import mpmath
    from sympy import Float, count_ops, lambdify
    if count_ops(base) > _MAX_OPERATIONS:
        return []
    found = []
    try:
        base = base.doit()      # (the text is parsed unevaluated: 1/7 must be a rational number here, not a float division)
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
            low, high = _SCAN
            steps = 1200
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
                        if residual is not None and abs(residual) < mpmath.mpf(10) ** -30 and previous[0] - 1 <= root <= x + 1:
                            found.append(Float(mpmath.nstr(root, 45), 45))
                    except Exception:
                        pass
                previous = (x, y) if y is not None else None
                if len(found) >= _MAX_ROOTS:
                    break
    except Exception:
        return found
    return found


def _real_roots(base, symbol):
    """The real zeros of the base in the symbol that can be found: exactly for a rational function, by a scan between -30 and 30 for
    the rest. SymPy's solver is not used: on a base of high degree, or an unusual one, it can take minutes."""
    roots = _rational_roots(base, symbol)
    if roots is None:
        roots = _numeric_roots(base, symbol)
    roots = [root for root in roots if isinstance(root, Expr) and root.is_real]
    roots.sort(key=lambda root: float(root))
    return roots[:_MAX_ROOTS]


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
    bases = [base for expr in expressions for base in _special_bases(expr)][:_MAX_BASES]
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
                for value in found:
                    if _allowed(symbol, value):
                        add({**rest, symbol: value})
    return points


def show_value(value):
    """A point for a student to read: an exact value when it is simple (1, -2, 1/2), else a decimal of 4 digits."""
    if isinstance(value, Rational) and value.q <= 12 and abs(value.p) <= 10 ** 6:
        return str(value)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return "%.4g" % number


def domain_difference(a, b):
    """None if the two expressions are defined at the same real points among those tried (see the module text). Otherwise the first
    difference: {"point": [[name, text], ...], "answer_defined": bool}, where a is the answer and b the key. Anything that is not a plain
    expression (a matrix, a set) has no domain here and has no difference."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        return None
    started = time.monotonic()
    for point in _points([a, b]):
        if time.monotonic() - started > 2 * _BUDGET_SECONDS:
            break           # what was seen stands: the check never holds the page for long
        answer, key = defined_at(a, point), defined_at(b, point)
        if answer != key:
            shown = [[str(symbol), show_value(point[symbol])] for symbol in sorted(point, key=str)]
            return {"point": shown, "answer_defined": answer}
    return None


def same_domain(a, b):
    return domain_difference(a, b) is None
