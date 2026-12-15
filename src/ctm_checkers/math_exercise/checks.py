"""math-exercise's checks of typed answers: string, set, numeric,
equivalent and exact modes, forms and the reject rule (moved verbatim from
math-exercise 0.10.0's _math_check; the request's fields replace the
_math_* globals that the page set)."""
import cmath
from decimal import Decimal
from math import isfinite

from sympy import Basic, Expr, Rational, S, floor as sym_floor, log as sym_log, cancel, expand, factor, simplify, together

from .numeric import exact_within_tolerance, round_places, sigfigs_round, within_tolerance
from .parsing import TRANSFORMATIONS, build_locals, numeric_not_reduced, parse_expr, split_top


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
    is not a number, so the difference tests below cannot decide these."""
    if not (isinstance(a, Expr) and isinstance(b, Expr)):
        return False        # a matrix or a set is graded by the usual test only
    a, b = _evaluated(a), _evaluated(b)
    return bool(a == b) and not a.has(S.NaN)


def _evaluated(e):
    """The expression with its Sum, Integral and Limit evaluated, so that a divergent key such as
    Limit(x**2, x, oo) is the infinity it stands for; unchanged when SymPy cannot evaluate it."""
    try:
        return e.doit()
    except Exception:
        return e


_MAX_EXPONENT = 10000


def big_num_equal(es, ec, request):
    """numeric mode for values SymPy keeps finite but a float cannot hold (1e400): the same rules as
    num_equal. A tolerance (absolute or in percent) is compared in SymPy; for significant figures, and with no
    rule, both values are scaled by 10**-k (k the exponent of the key), which keeps the comparison exact. None when the rules cannot be applied."""
    if not (es.is_real and ec.is_real and es.is_finite and ec.is_finite):
        return None
    try:
        # Bound the work: a power of ten of a billion digits (exp(10**9)) would hang the page.
        if any(abs(int(str(v).lower().partition("e")[2] or 0)) > _MAX_EXPONENT for v in (es, ec)):
            return None
        if not request["sigfigs"].strip() and not request["decplaces"].strip() and request["tolerance"].strip():
            spec = request["tolerance"].strip()
            number = spec[:-1].strip() if spec.endswith("%") else spec
            written = Decimal(number)
            if not written.is_finite() or abs(written.as_tuple().exponent) > _MAX_EXPONENT or len(written.as_tuple().digits) > 64:
                return None
            # the values as the decimals they print (15 digits), so 1.01e400 is 1% from 1e400 exactly
            rs, rc = Rational(str(es)), Rational(str(ec))
            tolerance = abs(rc) * Rational(number) / 100 if spec.endswith("%") else Rational(number)
            return bool(abs(rs - rc) <= tolerance)
        k = int(sym_floor(sym_log(abs(ec), 10))) if ec != 0 else 0
        sv, cv = float(es / S(10)**k), float(ec / S(10)**k)
        if not (isfinite(sv) and isfinite(cv)):
            return None
        if request["decplaces"].strip():
            return format(sv, ".15g") == format(cv, ".15g")     # as round_places reads a value: at 15 digits
        return num_equal(sv, cv, request)
    except Exception:
        return None


def num_equal(sv, cv, request, exact=None):
    if request["decplaces"].strip():
        n = int(request["decplaces"])
        return round_places(sv, n) == round_places(cv, n)
    if request["sigfigs"].strip():
        n = int(request["sigfigs"])
        return sigfigs_round(sv, n) == sigfigs_round(cv, n)
    if request["tolerance"].strip():
        decided = exact() if exact else None
        return within_tolerance(sv, cv, request["tolerance"]) if decided is None else decided
    return abs(sv - cv) <= 1e-8 * max(1.0, abs(cv))


def check(request):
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

        _local = build_locals(request["vars"])

        if mode == "set":
            s_items = [parse_expr(p, local_dict=_local, transformations=TRANSFORMATIONS) for p in split_top(request["student"])]
            c_items = [parse_expr(p, local_dict=_local, transformations=TRANSFORMATIONS) for p in split_top(request["correct"])]
            unmatched = list(c_items)
            matched = 0
            for si in s_items:
                found = None
                for ci in unmatched:
                    d = simplify(si - ci)
                    same = d == 0 or (d.is_number and abs(complex(d.evalf())) < 1e-8)
                    if not same and non_finite(d):
                        same = same_non_finite(si, ci)
                    if same:
                        found = ci
                        break
                if found is not None:
                    unmatched.remove(found)
                    matched += 1
            exact = matched == len(c_items) == len(s_items)
            if exact:
                return {"status": "correct", "score": 1.0}
            extra = len(s_items) - matched
            score = (max(0.0, matched - extra) / len(c_items)) if (request["partial_credit"] and c_items) else 0.0
            return {"status": "partial" if score > 0 else "wrong", "score": score}

        _ms = parse_expr(request["student"], local_dict=_local, transformations=TRANSFORMATIONS)
        _mc = parse_expr(request["correct"],  local_dict=_local, transformations=TRANSFORMATIONS)

        if mode == "numeric":
            sv, cv = complex(_ms.evalf()), complex(_mc.evalf())
            if not (cmath.isfinite(sv) and cmath.isfinite(cv)):
                # oo, -oo, or a number beyond the range of a float (1e400): compare in SymPy, which
                # keeps them apart (a float comparison of inf with 1 or 1e308 accepts them).
                es, ec = _ms.evalf(), _mc.evalf()
                ok = big_num_equal(es, ec, request)
                if ok is None:
                    ok = bool(es == ec) and not es.has(S.NaN)
                return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}
            if abs(sv.imag) > 1e-9 or abs(cv.imag) > 1e-9:
                return {"status": "wrong", "score": 0.0}
            ok = num_equal(sv.real, cv.real, request, exact=lambda: exact_within_tolerance(
                request["student"], request["correct"], request["tolerance"], _local))
            return {"status": "correct" if ok else "wrong", "score": 1.0 if ok else 0.0}

        _d  = simplify(_ms - _mc)
        _eq = (_d == 0) or (_d.is_number and abs(complex(_d.evalf())) < 1e-10)
        if not _eq and non_finite(_d):
            _eq = same_non_finite(_ms, _mc)
        if not _eq:
            return {"status": "wrong", "score": 0.0}
        if mode == "exact":
            if str(_ms) != str(_mc):
                return {"status": "not_exact", "score": request["form_credit"] if request["partial_credit"] else 0.0}
            # SymPy auto-reduces Rationals on parse, so an un-reduced
            # numeric fraction (e.g. "2/4" inside "1/4 + 2/4") is
            # invisible to the string check above; "exact" is meant to
            # be the strictest mode, so catch it on the raw text too.
            if not _ms.free_symbols and numeric_not_reduced(request["student"]):
                return {"status": "not_exact", "score": request["form_credit"] if request["partial_credit"] else 0.0}
        if request["form"].strip():
            if request["form"] == "lowest_terms" and not _ms.free_symbols:
                if numeric_not_reduced(request["student"]):
                    return {"status": "not_form", "score": request["form_credit"] if request["partial_credit"] else 0.0}
            elif _ms != canon_form(_ms, request["form"]):
                return {"status": "not_form", "score": request["form_credit"] if request["partial_credit"] else 0.0}
        if request["reject"].strip():
            _mr  = parse_expr(request["reject"], local_dict=_local, transformations=TRANSFORMATIONS)
            if str(_ms) == str(_mr):
                return {"status": "rejected", "score": 0.0}
        return {"status": "correct", "score": 1.0}
    except Exception as _me:
        return {"status": "error", "message": str(_me)}
