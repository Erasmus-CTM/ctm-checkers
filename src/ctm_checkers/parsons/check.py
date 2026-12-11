"""The checker of math-exercise's drag-and-drop input.

The request (from the page, ctm_checkers.browser call "parsons.check"):

    {"mode": "parsons",
     "student": '[[{"used": [[["a", "b"]]], "available": ["c"]}, 123]]',   # the input's JSON
     "parsons": {"keys": ["a", "b", "c"], "columns": null, "rows": null, "headers": null, "clone": false},
     "answer": "[a, b]",            # the author's notation (syntax.py)
     "depends": "",                 # optional chains: [[a, b, c], [a, d, c]]
     "partial": true,
     "compare": ""}                 # a matching's or grouping's way of comparing (below)

`clone` (default false) is the input's option of the same name: every item may then be used any number of times. The
learner's list, and the model answer, may repeat a key (as in STACK's proof.mac and matchlib.mac, which do not look for
repeats); without `clone` a key used twice, by the learner or in a grouping's or matching's model answer, is an error.

An ordering (no columns) is graded as proof_assessment of STACK's library does:
the learner's list against every alternative of the model proof (the parts of
c(), iff(), cases(), goal() and ind() in every allowed order, opt() with and
without its step), by the Damerau-Levenshtein distance; correct at distance 0.
With `depends` it is graded as proof_assessment_dag does: correct when the
steps are exactly those of the chains and every chain is in order. Partial
credit (partial true) is 1 - distance/length of the proof, or
1 - problems/number of steps, never below 0.

A grouping (columns) or matching (columns and rows) is compared with the
model's columns as the helpers of matchlib.mac compare them:
    cells         every cell holds the model's key (the default of a matching)
    column-sets   the order within a column is ignored (the default of a grouping)
    row-sets      the order within a row is ignored (match_row_set)
    set-columns   the order of the columns is ignored (match_set_column)
    set-rows      the order of the rows is ignored (match_set_row)
Partial credit is the keys in the right place less those in a wrong place,
over the keys of the model (cells, column-sets, row-sets); the set-* ways are
all or nothing.

The result is {"status": "correct" | "partial" | "wrong", "score": 0..1,
"feedback": text, "assessment": {...}}. A text that is not an answer of this
input (unknown or repeated keys, the wrong shape, too large) is an error.
"""
from .answer import LIMITS, read_answer
from .match import match_column_set, match_row_set, match_set_column, match_set_row, match_transpose
from .proof import Proof, maxima_set, proof_alternatives, proof_assessment, proof_assessment_dag, proof_flatten, proof_validatep
from .syntax import Cell, EMPTY, parse_chains, parse_mapping, parse_proof, tree_keys

COMPARISONS = ("cells", "column-sets", "row-sets", "set-columns", "set-rows")


def _spec(request):
    spec = request.get("parsons")
    if not isinstance(spec, dict):
        raise ValueError("parsons: the request has no parsons specification")
    keys = spec.get("keys")
    if (not isinstance(keys, list) or not keys or len(keys) > LIMITS["items"]
            or any(not isinstance(k, str) or not k or len(k) > LIMITS["keyLength"] for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("parsons: keys must be a list of 1 to %d different texts" % LIMITS["items"])
    columns, rows = spec.get("columns"), spec.get("rows")
    for name, value, top in (("columns", columns, LIMITS["columns"]), ("rows", rows, LIMITS["rows"])):
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= top):
            raise ValueError("parsons: %s must be a whole number from 1 to %d" % (name, top))
    if rows is not None and columns is None:
        raise ValueError("parsons: rows need columns")
    clone = spec.get("clone")
    if clone is not None and not isinstance(clone, bool):
        raise ValueError("parsons: clone must be true or false")
    return keys, columns, rows, bool(clone)


def _flag(request, name, default):
    value = request.get(name, default)
    if not isinstance(value, bool):
        raise ValueError("parsons: %s must be true or false" % name)
    return value


def _result(score, feedback, assessment):
    score = min(1.0, max(0.0, score))
    status = "correct" if score >= 1.0 - 1e-9 else ("wrong" if score <= 1e-9 else "partial")
    return {"status": status, "score": score, "feedback": feedback, "assessment": assessment}


# The most (items placed x steps of all alternatives) that the grading of an ordering that clones does: about a second.
MAX_CLONE_WORK = 1000000


def check(request):
    keys, columns, rows, clone = _spec(request)
    partial = _flag(request, "partial", True)
    states = read_answer(request.get("student"), keys=keys, columns=columns or 1, rows=rows, clone=clone, log=False)
    state = states[0]
    if columns is None:
        return _check_proof(request, keys, state, partial, clone)
    return _check_columns(request, keys, columns, rows, state, partial, clone)


# ---------------------------------------------------------------- an ordering
def _check_proof(request, keys, state, partial, clone=False):
    student = list(state["used"][0][0])
    known = set(keys)
    chains_text = request.get("depends") or ""
    if chains_text.strip():
        chains = parse_chains(chains_text)
        for chain in chains:
            for k in chain:
                if k not in known:
                    raise ValueError("parsons: the dependencies use the unknown key %r" % k)
        problems = proof_assessment_dag(student, chains)
        steps = len({k for chain in chains for k in chain})
        out = [_problem(p) for p in problems]
        score = 1.0 if not problems else (max(0.0, 1.0 - len(problems) / max(1, steps)) if partial else 0.0)
        return _result(score, _problems_text(out), {"kind": "dependencies", "problems": out})
    tree = parse_proof(request.get("answer"))
    if not proof_validatep(tree):
        raise ValueError("parsons: iff() has two parts, opt() one and ind() four")
    if isinstance(tree, Proof) and tree.op == "proof_opt":
        raise ValueError("parsons: the answer cannot be a single opt(); put it in a list with the steps that are required")
    used_keys = tree_keys(tree)
    for k in used_keys:
        if k not in known:
            raise ValueError("parsons: the answer uses the unknown key %r" % k)
    if not clone and len(set(used_keys)) != len(used_keys):
        raise ValueError("parsons: the answer uses a key twice")
    alternatives = proof_alternatives(tree)
    if clone:
        # An input that clones lets the learner put as many copies as the reader allows; the distance is computed against every alternative,
        # so the work is bounded before it is done.
        work = len(student) * sum(len(proof_flatten(a).args) for a in alternatives)
        if work > MAX_CLONE_WORK:
            raise ValueError("parsons: the arrangement has too many items to be graded (%d); take some copies away" % len(student))
    distance, actions = proof_assessment(student, alternatives)
    length = max(len(student), max(len(proof_flatten(a).args) for a in alternatives))
    score = 1.0 if distance == 0 else (max(0.0, 1.0 - distance / max(1, length)) if partial else 0.0)
    acts = [list(a) for a in actions]
    return _result(score, _actions_text(acts), {"kind": "order", "distance": distance, "actions": acts})


def _problem(p):
    if p.op == "proof_step_must":
        return {"problem": "order", "before": p.args[0], "after": p.args[1]}
    return {"problem": "extra" if p.op == "proof_step_extra" else "missing", "keys": list(p.args[0].args)}


def _problems_text(problems):
    lines = []
    for p in problems:
        if p["problem"] == "extra":
            lines.append("Steps that do not belong: " + ", ".join(p["keys"]) + ".")
        elif p["problem"] == "missing":
            lines.append("Missing steps: " + ", ".join(p["keys"]) + ".")
        else:
            lines.append("%s must come before %s." % (p["before"], p["after"]))
    return " ".join(lines)


def _actions_text(actions):
    n = sum(1 for a in actions if a[0] not in ("dl_ok", "dl_swap_follow"))
    return "" if n == 0 else "%d change%s needed." % (n, "" if n == 1 else "s")


# ---------------------------------------------------------------- a grouping or matching
def _model(request, keys, columns, rows, clone=False):
    spec = request["parsons"]
    headers = spec.get("headers")
    if headers is not None and (not isinstance(headers, list) or len(headers) != columns
                                or any(not isinstance(h, str) for h in headers)):
        raise ValueError("parsons: headers: one text for each of the %d columns" % columns)
    mapping = parse_mapping(request.get("answer") if isinstance(request.get("answer"), str) else "")
    if len(mapping) != columns:
        raise ValueError("parsons: the answer needs %d column%s, it has %d" % (columns, "" if columns == 1 else "s", len(mapping)))
    names = [str(i + 1) for i in range(columns)] if headers is None else list(headers)
    by_name = {}
    for index, (name, cells) in enumerate(mapping):
        position = index
        if name in names:
            position = names.index(name)
        if position in by_name:
            raise ValueError("parsons: the answer names a column twice")
        by_name[position] = cells
    known = set(keys)
    model = []
    for position in range(columns):
        cells = by_name[position]
        if rows is not None:
            if len(cells) > rows:
                raise ValueError("parsons: the column %d of the answer has more than %d cells" % (position + 1, rows))
            cells = list(cells) + [EMPTY] * (rows - len(cells))
        else:
            if any(isinstance(c, Cell) for c in cells):
                raise ValueError("parsons: - is an empty cell, which only a matching has")
        for c in cells:
            if isinstance(c, str) and c not in known:
                raise ValueError("parsons: the answer uses the unknown key %r" % c)
        model.append(cells)
    flat = [c for column in model for c in column if isinstance(c, str)]
    if not clone and len(set(flat)) != len(flat):
        raise ValueError("parsons: the answer uses a key twice")
    return model


def _student_columns(state, rows):
    if rows is not None:
        return [[cell[0] if cell else EMPTY for cell in column] for column in state["used"]]
    return [list(column[0]) for column in state["used"]]


def _plain(columns):
    return [[c for c in column if isinstance(c, str)] for column in columns]


def _check_columns(request, keys, columns, rows, state, partial, clone=False):
    model = _model(request, keys, columns, rows, clone)
    student = _student_columns(state, rows)
    way = request.get("compare") or ("cells" if rows is not None else "column-sets")
    if way not in COMPARISONS:
        raise ValueError("parsons: compare must be one of " + ", ".join(COMPARISONS))
    if way == "cells":
        if rows is None:
            raise ValueError("parsons: cells need a matching (columns and rows)")
        right = sum(1 for sc, mc in zip(student, model) for s, m in zip(sc, mc) if isinstance(m, str) and s == m)
        placed = sum(1 for sc in student for s in sc if isinstance(s, str))
        total = sum(1 for mc in model for m in mc if isinstance(m, str))
        same = student == model
        wrong = placed - right
    elif way in ("column-sets", "row-sets"):
        a, b = _plain(student), _plain(model)
        if way == "row-sets":
            if rows is None:
                raise ValueError("parsons: row-sets need a matching (columns and rows)")
            a, b = match_transpose(student), match_transpose(model)
            a, b = _plain(a), _plain(b)
        sets_a, sets_b = match_column_set(a), match_column_set(b)
        same = sets_a == sets_b
        right = sum(len(set(x) & set(y)) for x, y in zip(sets_a, sets_b))
        placed = sum(len(x) for x in sets_a)
        total = sum(len(y) for y in sets_b)
        wrong = placed - right
    else:
        if rows is None and way == "set-rows":
            raise ValueError("parsons: set-rows need a matching (columns and rows)")
        func = match_set_column if way == "set-columns" else match_set_row
        a, b = _normal(student), _normal(model)
        same = func(a) == func(b)
        right = total = wrong = 0
        partial = False
    if same:
        return _result(1.0, "", {"kind": way, "right": right, "wrong": 0})
    score = max(0.0, (right - wrong) / max(1, total)) if partial else 0.0
    return _result(score, "", {"kind": way, "right": right, "wrong": wrong, "total": total})


def _normal(columns):
    # Empty cells are the empty string in matchlib's arrays (decoded as []).
    return [[c if isinstance(c, str) else "" for c in column] for column in columns]
