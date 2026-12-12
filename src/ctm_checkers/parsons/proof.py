# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This module is part of ctm-checkers and is licensed AGPL-3.0-or-later (LICENSE).
#
# It is a Python port of functions of STACK's Maxima proof library. STACK is
# https://github.com/maths/moodle-qtype_stack; the port follows the files at
# commit 33383047af39c204bf4442802a058f8b918b2b1b:
#   stack/maxima/proof.mac             Author Chris Sangwin, University of Edinburgh;
#                                      Copyright (C) 2023 Chris Sangwin
#   stack/maxima/contrib/prooflib.mac  Author Chris Sangwin, University of Edinburgh;
#                                      Copyright (C) 2023 Chris Sangwin
#   Upstream licence header of these files, as written: "This program is free
#   software: you can redistribute it or modify it under the terms of the GNU
#   General Public License version two."
# See NOTICE at the root of the repository.
"""Proof trees and their assessment: Python ports of the functions of STACK's
proof library that a Parsons question uses (stack/maxima/proof.mac and
contrib/prooflib.mac of the STACK pin; the cross-test against Maxima is
tools/parsons_crosstest.py, replayed by tests/test_parsons.py).

A proof tree is a key (a str) or a Proof(op, args). The operators are those of
STACK: proof, proof_c (the arguments commute), proof_opt (optional step),
proof_iff (two sub-proofs, which commute), proof_cases (the first argument
justifies the cases, which commute), proof_goal (the last argument is the
goal), proof_ind (induction: first, two cases that commute, last).

The ports keep the order of results (alternatives, edit actions, problems)
because the first of equally good alternatives gives the feedback; the order
of Maxima's sets is reproduced by maxima_less.
"""
from collections import namedtuple
from itertools import permutations as _permutations

PROOF_TYPES = ("proof", "proof_c", "proof_opt", "proof_iff", "proof_cases", "proof_goal", "proof_ind")
# The largest number of alternatives a question may expand to (the algorithm
# is factorial; STACK's own documentation says "use with care").
MAX_ALTERNATIVES = 20000

Proof = namedtuple("Proof", ["op", "args"])
# Internal markers of proof_alternatives (pf_one and nullproof of prooflib.mac).
_PF_ONE = "pf_one"


class _NullProof:
    """nullproof of prooflib.mac: what a proof_opt without its step leaves; proof_alternatives of a bare opt() ends in it."""
    __slots__ = ()

    def __repr__(self):
        return "nullproof"


NULLPROOF = _NullProof()
_NULL = NULLPROOF


def proof(op, *args):
    return Proof(op, tuple(args))


def is_proof(x):
    return isinstance(x, Proof)


def proofp(x):
    """proofp: an atom or a node of a proof type."""
    return not isinstance(x, Proof) or x.op in PROOF_TYPES


def proof_validatep(x):
    """proof_validatep: proof_opt has one sub-proof, proof_iff two, proof_ind four."""
    if not isinstance(x, Proof):
        return True
    if x.op == "proof_opt":
        return len(x.args) == 1 and all(proof_validatep(a) for a in x.args)
    if x.op == "proof_iff":
        return len(x.args) == 2 and all(proof_validatep(a) for a in x.args)
    if x.op == "proof_ind":
        return len(x.args) == 4 and all(proof_validatep(a) for a in x.args)
    if x.op in PROOF_TYPES:
        return all(proof_validatep(a) for a in x.args)
    return False


def proof_commutep(x):
    return isinstance(x, Proof) and x.op in ("proof_c", "proof_iff")


# ---------------------------------------------------------------- Maxima's order of expressions
def maxima_cmp(x, y):
    """-1, 0 or 1: the order Maxima gives keys (strings) and proof nodes, as
    sort, setify and permutations use it. Strings compare by character code. A
    node compares by its arguments, one by one (a shorter list first), then by
    its operator's name; a string compares with a node by the node's first
    argument, and is the greater when they tie."""
    if isinstance(x, str) and isinstance(y, str):
        return (x > y) - (x < y)
    if isinstance(x, Proof) and isinstance(y, Proof):
        for a, b in zip(x.args, y.args):
            c = maxima_cmp(a, b)
            if c:
                return c
        if len(x.args) != len(y.args):
            return -1 if len(x.args) < len(y.args) else 1
        return (x.op > y.op) - (x.op < y.op)
    if isinstance(x, Proof):
        return -maxima_cmp(y, x)
    # x is a string, y a node
    if not y.args:
        return 1
    c = maxima_cmp(x, y.args[0])
    return c if c else 1


class _Key:
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        return maxima_cmp(self.v, other.v) < 0

    def __eq__(self, other):
        return maxima_cmp(self.v, other.v) == 0

    __hash__ = None


def maxima_sorted(items):
    return sorted(items, key=_Key)


def maxima_set(items):
    """setify: sorted, without duplicates."""
    out = []
    for item in maxima_sorted(items):
        if not out or maxima_cmp(out[-1], item) != 0:
            out.append(item)
    return out


def _permutation_list(items):
    """listify(permutations(items)): the distinct permutations, in Maxima's order."""
    if len(items) > 8:
        raise ValueError("too many alternatives: a proof_c, proof_iff or proof_cases with %d parts" % len(items))
    distinct = {}
    for p in _permutations(items):
        distinct.setdefault(p, None)
    return [list(p) for p in sorted(distinct, key=lambda p: [_Key(a) for a in p])]


# ---------------------------------------------------------------- flatten, normal form, keys
def proof_flatten(x):
    """proof_flatten: the keys of the tree in order, as Proof('proof', keys)."""
    out = []

    def walk(t):
        if isinstance(t, Proof):
            for a in t.args:
                walk(a)
        else:
            out.append(t)
    walk(x)
    return Proof("proof", tuple(out))


def proof_normal(x):
    if not isinstance(x, Proof):
        return x
    if x.op == "proof_opt":
        return x.args[0]
    if proof_commutep(x):
        return Proof(x.op, tuple(maxima_sorted([proof_normal(a) for a in x.args])))
    if x.op == "proof_cases":
        return Proof(x.op, (x.args[0],) + tuple(maxima_sorted([proof_normal(a) for a in x.args[1:]])))
    if x.op == "proof_goal":
        return Proof(x.op, tuple(maxima_sorted([proof_normal(a) for a in x.args[:-1]])) + (x.args[-1],))
    if x.op == "proof_ind":
        a = x.args
        return Proof(x.op, (a[0],) + tuple(maxima_sorted([proof_normal(a[1]), proof_normal(a[2])])) + (a[3],))
    return Proof(x.op, tuple(proof_normal(a) for a in x.args))


def proof_keys_sub(x, steps):
    """proof_keys_sub: integers (1-based) -> the keys of the steps ([key, text, ...] each)."""
    if isinstance(x, int) and not isinstance(x, bool):
        # Maxima's steps[x] is an error for 0, a negative number and a number past the end (Python's steps[x - 1] would wrap round).
        if not 1 <= x <= len(steps):
            raise ValueError("proof_keys_sub: no step number %d (there are %d)" % (x, len(steps)))
        return steps[x - 1][0]
    if isinstance(x, str):
        return x
    if not isinstance(x, Proof):
        raise ValueError("proof_keys_sub: a step number, a key or a proof, not " + repr(x))
    return Proof(x.op, tuple(proof_keys_sub(a, steps) for a in x.args))


def proof_keys_int(x, steps):
    """proof_keys_int: keys -> the 1-based index of the step."""
    if isinstance(x, int) and not isinstance(x, bool):
        return x
    if isinstance(x, str):
        for i, s in enumerate(steps):
            if s[0] == x:
                return i + 1
        raise ValueError("no step has the key " + repr(x))
    return Proof(x.op, tuple(proof_keys_int(a, steps) for a in x.args))


# ---------------------------------------------------------------- alternatives (prooflib.mac)
class _One:
    """pf_one(...): the alternatives of one place of a tree."""
    __slots__ = ("args",)

    def __init__(self, args):
        self.args = tuple(args)


def _one_alternatives(pr):
    if not isinstance(pr, Proof):
        return pr
    op, args = pr.op, pr.args
    if proof_commutep(pr):
        return _One(Proof(op, tuple(_one_alternatives(a) for a in perm)) for perm in _permutation_list(args))
    if op == "proof_opt":
        return _One([args[0], _NULL])
    if op == "proof_cases":
        return _One(Proof(op, (args[0],) + tuple(_one_alternatives(a) for a in perm))
                    for perm in _permutation_list(list(args[1:])))
    if op == "proof_goal":
        rest_reversed = list(reversed(args))[1:]
        return _One(Proof(op, tuple(_one_alternatives(a) for a in perm) + (args[-1],))
                    for perm in _permutation_list(rest_reversed))
    if op == "proof_ind":
        return _One(Proof(op, (args[0],) + tuple(_one_alternatives(a) for a in perm) + (args[3],))
                    for perm in _permutation_list([args[1], args[2]]))
    return Proof(op, tuple(_one_alternatives(a) for a in args))


def _free_of_one(x):
    if isinstance(x, _One):
        return False
    if isinstance(x, Proof):
        return all(_free_of_one(a) for a in x.args)
    if isinstance(x, list):
        return all(_free_of_one(a) for a in x)
    return True


def _one_distrib(x):
    if not isinstance(x, (Proof, _One, list)):
        return x
    if _free_of_one(x):
        return x
    if isinstance(x, _One):
        return list(x.args)
    if isinstance(x, list):
        out = []
        for a in x:
            r = _one_distrib(a)
            if isinstance(r, list):
                out.extend(r)  # flatten
            else:
                out.append(r)
        return out
    positions = [i for i, a in enumerate(x.args) if isinstance(a, _One)]
    if not positions:
        return Proof(x.op, tuple(_one_distrib(a) for a in x.args))
    i = positions[0]
    options = x.args[i].args
    return _One(Proof(x.op, x.args[:i] + (alt,) + x.args[i + 1:]) for alt in options)


def _remove_null(x):
    if not isinstance(x, Proof):
        return x
    if not _contains_null(x):
        return x
    return Proof(x.op, tuple(_remove_null(a) for a in x.args if a is not _NULL))


def _contains_null(x):
    if x is _NULL:
        return True
    if isinstance(x, Proof):
        return any(_contains_null(a) for a in x.args)
    return False


def _equal(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(p, q) for p, q in zip(a, b))
    if isinstance(a, _One) and isinstance(b, _One):
        return len(a.args) == len(b.args) and all(_equal(p, q) for p, q in zip(a.args, b.args))
    if isinstance(a, Proof) and isinstance(b, Proof):
        return a.op == b.op and len(a.args) == len(b.args) and all(_equal(p, q) for p, q in zip(a.args, b.args))
    return a is b or (isinstance(a, str) and isinstance(b, str) and a == b)


def proof_alternatives(x):
    """proof_alternatives: every tree that is an alternative to x (the arguments
    of proof_c and proof_iff in every order, the cases of proof_cases, proof_goal
    and proof_ind in every order, a proof_opt with and without its step), as a list."""
    if isinstance(x, str):
        return [x]
    p2 = _one_alternatives(x)
    while True:
        p1 = p2
        p2 = _one_distrib(p1)
        if _equal(p1, p2):
            result = p2 if isinstance(p2, list) else [p2]
            if len(result) > MAX_ALTERNATIVES:
                raise ValueError("too many alternatives")
            return [_remove_null(a) for a in result]
        if _size(p2) > MAX_ALTERNATIVES:
            raise ValueError("too many alternatives")


def _size(x):
    return len(x) if isinstance(x, list) else (len(x.args) if isinstance(x, _One) else 1)


# ---------------------------------------------------------------- Damerau-Levenshtein with the actions
def damerau_levenshtein(s, t):
    """proof_damerau_levenstein: [distance, actions] between two lists of keys.
    An action is a tuple: ("dl_ok", s), ("dl_add", t), ("dl_delete", s),
    ("dl_subs", s, t), ("dl_swap", s, s2), ("dl_swap_follow", s)."""
    s, t = list(s), list(t)
    if s == t:
        return [0, []]
    m, n = len(s), len(t)
    prev = list(range(n + 1))
    prev_act = [[("dl_add", t[k]) for k in range(i)] for i in range(n + 1)]
    for i in range(1, m + 1):
        cur = [0] * (n + 1)
        cur_act = [[] for _ in range(n + 1)]
        cur[0] = i
        cur_act[0] = [("dl_delete", s[k]) for k in range(i)]
        for j in range(1, n + 1):
            c = 0 if s[i - 1] == t[j - 1] else 1
            costs = [cur[j - 1] + 1, prev[j] + 1, prev[j - 1] + c]
            if i < m and j < n and s[i - 1] != s[i] and s[i - 1] == t[j] and s[i] == t[j - 1]:
                costs.append(prev[j - 1])
            lm = min(costs)
            li = max(k for k, v in enumerate(costs) if v == lm)
            tags = [cur_act[j - 1] + [("dl_add", t[j - 1])],
                    prev_act[j] + [("dl_delete", s[i - 1])],
                    prev_act[j - 1] + [("dl_ok", s[i - 1]) if c == 0 else ("dl_subs", s[i - 1], t[j - 1])]]
            if i < m and j < n:
                tags.append(prev_act[j - 1] + [("dl_swap", s[i - 1], s[i])])
            cur[j] = costs[li]
            cur_act[j] = tags[li]
        prev, prev_act = cur, cur_act
    return [prev[n], _tidy(prev_act[n])]


def _tidy(actions):
    out = []
    i = 0
    while i < len(actions):
        a = actions[i]
        if a[0] == "dl_swap":
            out.append(a)
            out.append(("dl_swap_follow", a[2]))
            i += 2
        else:
            out.append(a)
            i += 1
    return out


def proof_assessment(sa, alternatives):
    """proof_assessment: the student's proof (a Proof or a list of keys) against
    the list of alternatives; [distance, actions] of the nearest (the first of
    the nearest)."""
    sal = list(proof_flatten(sa).args) if isinstance(sa, Proof) else list(sa)
    best = None
    for alt in alternatives:
        if alt is NULLPROOF:
            raise ValueError("proof_assessment: an alternative is nullproof (the proof is a bare opt())")
        tl = list(proof_flatten(alt).args) if isinstance(alt, Proof) else list(alt)
        d = damerau_levenshtein(sal, tl)
        if best is None or d[0] < best[0]:
            best = d
    if best is None:
        raise ValueError("no alternative proofs")
    return best


# ---------------------------------------------------------------- the dependency assessment
def proof_assessment_dag(sa, dag):
    """proof_assessment_dag: the problems of the student's list `sa` against the
    chains of the teacher's graph `dag` (a list of lists of keys). A problem is
    ("proof_step_extra", [keys]), ("proof_step_missing", [keys]) or
    ("proof_step_must", a, b), without repeats, in Maxima's order."""
    if isinstance(sa, Proof):
        sa = list(sa.args)
    sa = list(sa)
    ttags = maxima_set([k for chain in dag for k in chain])
    stags = maxima_set(sa)
    problems = []
    if not set(stags) <= set(ttags):
        problems.append(Proof("proof_step_extra", (Proof("set", tuple(maxima_set(set(stags) - set(ttags)))),)))
    if not set(ttags) <= set(stags):
        problems.append(Proof("proof_step_missing", (Proof("set", tuple(maxima_set(set(ttags) - set(stags)))),)))
    for chain in dag:
        problems.extend(_dag_check_list(sa, list(chain)))
    out = maxima_set(problems)
    return out


def _dag_check_list(sa, chain):
    if len(chain) < 2:
        return []
    li1 = [i for i, k in enumerate(sa) if k == chain[0]]
    li2 = [i for i, k in enumerate(sa) if k == chain[1]]
    found = []
    if li1 and li2 and max(li1) > min(li2):
        found.append(Proof("proof_step_must", (chain[0], chain[1])))
    return found + _dag_check_list(sa, chain[1:])
