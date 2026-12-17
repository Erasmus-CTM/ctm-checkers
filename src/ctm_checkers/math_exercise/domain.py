"""The optional same-domain check (`same-domain: true`).

Ordinary equivalence treats (x**2 - 1)/(x - 1) and x + 1 as the same, because their difference simplifies to 0. That suits a
simplification task. When the domain is part of the task, this check also asks that the key and the answer are defined at the same
real points.

SymPy cannot decide in general where an expression is defined, so the check looks at real points where a difference is most likely: the
real zeros of every denominator, of every root and logarithm argument, and of the cosine or sine under a tangent or cotangent
(with a point on each side), and a few ordinary points. An expression is defined at a point when every step of it is a finite real
number there (so sqrt(x)**2 is not defined for negative x). The check can only reject answers that differ at a point it
tried: a difference at a point of an unusual shape (the zeros of a denominator that SymPy cannot solve) is not seen."""
from itertools import product

from sympy import Add, Expr, Function, Integer, Interval, Mul, Pow, Rational, S, Symbol, cos, log, nan, oo, sin, solveset, zoo
from sympy.sets.sets import FiniteSet

_ORDINARY = (Integer(-3), Rational(-1, 2), Rational(1, 2), Integer(2), Rational(7, 3))
_WHOLE = (Integer(-3), Integer(-1), Integer(0), Integer(1), Integer(2), Integer(5))
_MAX_POINTS = 300
_MAX_ROOTS = 8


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
    from sympy import cot, csc, preorder_traversal, sec, tan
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


def _points(expressions):
    symbols_ = sorted(set().union(*[e.free_symbols for e in expressions]), key=str)
    if not symbols_:
        return [{}]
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
    bases = [base for expr in expressions for base in _special_bases(expr)]
    for base in bases:
        for symbol in base.free_symbols:
            others = [s for s in symbols_ if s != symbol]
            rests = [dict(zip(others, combination)) for combination in product(*[samples[symbols_.index(s)][:2] for s in others])][:4]
            for rest in rests:
                try:
                    roots = solveset(base.xreplace(rest), symbol, Interval(-10, 10))
                except Exception:
                    continue
                if not isinstance(roots, FiniteSet):
                    continue
                for root in list(roots)[:_MAX_ROOTS]:
                    if not (isinstance(root, Expr) and root.is_real):
                        continue
                    for shift in (S.Zero, Rational(-1, 2), Rational(1, 2)):
                        if _allowed(symbol, root + shift):
                            add({**rest, symbol: root + shift})
    return points


def same_domain(a, b):
    """True if the two expressions are defined at the same real points among those tried (see the module text). Anything that is not a
    plain expression (a matrix, a set) has no domain here and passes."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        return True
    for point in _points([a, b]):
        if defined_at(a, point) != defined_at(b, point):
            return False
    return True
