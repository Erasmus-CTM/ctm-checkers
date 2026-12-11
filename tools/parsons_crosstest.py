#!/usr/bin/env python3
"""Cross-test of the Python ports of STACK's proof and matching functions
(src/ctm_checkers/parsons) against Maxima running STACK's own proof.mac,
contrib/prooflib.mac and contrib/matchlib.mac at the pin.

    python tools/parsons_crosstest.py generate           # writes the cases (no Maxima needed)
    python tools/parsons_crosstest.py record --image DIR # runs Maxima and writes tests/parsons/golden.json.gz
    python tools/parsons_crosstest.py live   --image DIR # runs Maxima and compares with the ports now

DIR is a pristine STACK image made by tools/stack_native/prepare_native_image.py
(--stack-source is a checkout of the pin in tools/pins.json). A case is a function
and its arguments as JSON; the Maxima expression and the Python call are both made from
it, and both results are written as Maxima prints them (format below), so the
comparison is a comparison of text. tests/test_parsons.py replays the
recorded golden in every CI run (no Maxima there); the manual workflow
native-stack.yml records it again.

Standard library only (and the ports).
"""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "parsons" / "golden.json.gz"
sys.path.insert(0, str(ROOT / "src"))


# ---------------------------------------------------------------- the notation of results (what Maxima's string() prints)
class MSet(list):
    """A Maxima set: printed with braces."""


def q(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def fmt(x):
    from ctm_checkers.parsons.proof import NULLPROOF, Proof
    if x is NULLPROOF:
        return "nullproof"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, str):
        return q(x)
    if isinstance(x, MSet):
        return "{" + ",".join(fmt(a) for a in x) + "}"
    if isinstance(x, (list, tuple)) and not isinstance(x, Proof):
        if isinstance(x, tuple):  # an action: dl_ok("a")
            return x[0] + "(" + ",".join(fmt(a) for a in x[1:]) + ")"
        return "[" + ",".join(fmt(a) for a in x) + "]"
    if isinstance(x, Proof):
        if x.op == "set":
            return "{" + ",".join(fmt(a) for a in x.args) + "}"
        if x.op == "[":
            return "[" + ",".join(fmt(a) for a in x.args) + "]"
        return x.op + "(" + ",".join(fmt(a) for a in x.args) + ")"
    raise TypeError(repr(x))


# ---------------------------------------------------------------- trees in JSON
def tree_py(t):
    from ctm_checkers.parsons.proof import Proof
    if isinstance(t, dict):
        return Proof(t["op"], tuple(tree_py(a) for a in t["args"]))
    return t


def tree_mx(t):
    if isinstance(t, dict):
        return t["op"] + "(" + ",".join(tree_mx(a) for a in t["args"]) + ")"
    if isinstance(t, str):
        return q(t)
    return str(t)


def lst_mx(items):
    return "[" + ",".join(lst_mx(a) if isinstance(a, list) else tree_mx(a) if not isinstance(a, str) else q(a) for a in items) + "]"


def cols_py(cols):
    return [list(c) for c in cols]


# ---------------------------------------------------------------- the functions: (Maxima expression, Python result) of a case
def mx(case):
    f, a = case["f"], case["a"]
    if f == "alternatives":
        return "proof_alternatives(%s)" % tree_mx(a[0])
    if f == "flatten":
        return "proof_flatten(%s)" % tree_mx(a[0])
    if f == "normal":
        return "proof_normal(%s)" % tree_mx(a[0])
    if f == "validate":
        return "proof_validatep(%s)" % tree_mx(a[0])
    if f == "dl":
        return "proof_damerau_levenstein(%s,%s)" % (lst_mx(a[0]), lst_mx(a[1]))
    if f == "assessment":
        return "proof_assessment(proof(%s),proof_alternatives(%s))" % (",".join(q(k) for k in a[0]), tree_mx(a[1]))
    if f == "dag":
        return "proof_assessment_dag(proof(%s),%s)" % (",".join(q(k) for k in a[0]), lst_mx(a[1]))
    if f == "dag_list":
        return "proof_assessment_dag(%s,%s)" % (lst_mx(a[0]), lst_mx(a[1]))
    if f == "keys_sub":
        return "proof_keys_sub(%s,%s)" % (tree_mx(a[0]), lst_mx(a[1]))
    if f == "keys_int":
        return "proof_keys_int(%s,%s)" % (tree_mx(a[0]), lst_mx(a[1]))
    if f == "parsons_answer":
        return "parsons_answer(%s,%s)" % (tree_mx(a[0]), lst_mx(a[1]))
    if f == "match_answer":
        return "match_answer(%s,%s%s)" % (lst_mx(a[0]), lst_mx(a[1]), ",true" if a[2] else "")
    if f == "group_answer":
        return "group_answer(%s,%s)" % (lst_mx(a[0]), lst_mx(a[1]))
    if f == "parsons_decode":
        return "parsons_decode(%s)" % q(a[0])
    if f == "match_decode":
        return "match_decode(%s%s)" % (q(a[0]), ",true" if a[1] else "")
    if f == "pipeline":
        return "proof_assessment(parsons_decode(%s),proof_alternatives(%s))" % (q(a[0]), tree_mx(a[1]))
    if f in ("match_transpose", "match_column_set", "match_row_set", "match_set_column", "match_set_row"):
        return "%s(%s)" % (f, lst_mx(a[0]))
    if f == "sort":
        return "sort(%s)" % lst_mx_trees(a[0])
    if f == "set":
        return "setify(%s)" % lst_mx_trees(a[0])
    if f == "encode":
        return "parsons_encode(%s)" % lst_mx(a[0])
    raise ValueError(f)


def lst_mx_trees(items):
    return "[" + ",".join(tree_mx(t) for t in items) + "]"


def py(case):
    from ctm_checkers import parsons as P
    f, a = case["f"], case["a"]
    if f == "alternatives":
        return fmt(P.proof_alternatives(tree_py(a[0])))
    if f == "flatten":
        return fmt(P.proof_flatten(tree_py(a[0])))
    if f == "normal":
        r = P.proof_normal(tree_py(a[0]))
        return r if isinstance(r, str) else fmt(r)  # a string alone is printed without quotes
    if f == "validate":
        return fmt(P.proof_validatep(tree_py(a[0])))
    if f == "dl":
        return fmt(P.damerau_levenshtein(a[0], a[1]))
    if f == "assessment":
        return fmt(P.proof_assessment(P.Proof("proof", tuple(a[0])), P.proof_alternatives(tree_py(a[1]))))
    if f in ("dag", "dag_list"):
        return fmt(list(P.proof_assessment_dag(a[0], a[1])))
    if f in ("keys_sub", "keys_int"):
        r = (P.proof_keys_sub if f == "keys_sub" else P.proof_keys_int)(tree_py(a[0]), a[1])
        return r if isinstance(r, str) else fmt(r)  # a string alone is printed without quotes
    if f == "parsons_answer":
        return P.parsons_answer(tree_py(a[0]), a[1])
    if f in ("match_answer", "group_answer"):
        return P.match_answer(a[0], a[1], bool(a[2]) if f == "match_answer" else False)
    if f == "parsons_decode":
        return fmt(P.parsons_decode(a[0]))
    if f == "match_decode":
        return fmt(P.match_decode(a[0], rows=bool(a[1])))
    if f == "pipeline":
        return fmt(P.proof_assessment(P.parsons_decode(a[0]), P.proof_alternatives(tree_py(a[1]))))
    if f == "match_transpose":
        return fmt(P.match_transpose(a[0]))
    if f == "match_column_set":
        return fmt([MSet(s) for s in P.match_column_set(a[0])])
    if f == "match_row_set":
        return fmt([MSet(s) for s in P.match_row_set(a[0])])
    if f in ("match_set_column", "match_set_row"):
        out = getattr(P, f)(a[0])
        return fmt(MSet(out))
    if f == "sort":
        return fmt(P.maxima_sorted([tree_py(t) for t in a[0]]))
    if f == "set":
        return fmt(MSet(P.maxima_set([tree_py(t) for t in a[0]])))
    if f == "encode":
        return P.parsons_encode(a[0])
    raise ValueError(f)


def py_safe(case):
    """The Python port's text, or ERROR where Maxima's would be an error."""
    try:
        return py(case)
    except (ValueError, IndexError, KeyError, TypeError):
        return "ERROR"


# ---------------------------------------------------------------- the cases
def T(op, *args):
    return {"op": op, "args": list(args)}


def generate(seed=20261211):
    rng = random.Random(seed)
    cases = []

    def add(f, *a):
        cases.append({"f": f, "a": list(a)})

    alphabet = ["a", "b", "c", "d", "e", "f", "g", "h"]
    odd = ["A", "B", "a b", "a-b", "x_1", "é", "a\"b", "a\\b", "$x", "a;b", ":lisp", "10", "9", "Z", "", "α", "a1", "a10"]

    def key():
        return rng.choice(alphabet if rng.random() < 0.8 else alphabet + odd)

    def rand_tree(depth, budget):
        # A proof tree of a random type with up to `budget` leaves (drawn without repeats of a key in one tree).
        op = rng.choice(["proof", "proof", "proof_c", "proof_iff", "proof_cases", "proof_goal", "proof_ind", "proof_opt"])
        if depth >= 2 and op in ("proof_iff", "proof_ind"):
            op = "proof"
        if op == "proof_opt":
            return T(op, key() if rng.random() < 0.7 else T("proof", key(), key()))
        if op == "proof_iff":
            return T(op, T("proof", *[key() for _ in range(rng.randint(1, 3))]), T("proof", *[key() for _ in range(rng.randint(1, 3))]))
        if op == "proof_ind":
            return T(op, key(), T("proof", key(), key()), T("proof", key()), key())
        n = rng.randint(1, min(4, max(1, budget)))
        args = []
        for _ in range(n):
            if depth < 2 and rng.random() < 0.3:
                args.append(rand_tree(depth + 1, 3))
            else:
                args.append(key())
        return T(op, *args)

    def leaves(t):
        if isinstance(t, dict):
            return [x for a in t["args"] for x in leaves(a)]
        return [t]

    # The order of Maxima's sets and sorts.
    for _ in range(150):
        n = rng.randint(0, 6)
        items = [rand_tree(1, 2) if rng.random() < 0.4 else key() for _ in range(n)]
        add("sort", items)
        add("set", items)
    # Trees: validation, flatten, normal form, alternatives.
    for _ in range(300):
        t = rand_tree(0, 4)
        add("validate", t)
        if t["op"] != "proof_opt":
            add("flatten", t)
        add("normal", t)
    for _ in range(500):
        t = rand_tree(0, 4)
        if t["op"] == "proof_opt" or len(leaves(t)) > 9:
            continue
        add("alternatives", t)
    # Larger trees: four parts that commute, nested types, optional steps inside.
    for _ in range(200):
        keys4 = rng.sample(alphabet, 4)
        parts = [keys4[0], T("proof", keys4[1], rng.choice(alphabet)), T("proof_c", keys4[2], keys4[3]) if rng.random() < 0.5 else keys4[2], rng.choice(alphabet)]
        rng.shuffle(parts)
        op = rng.choice(["proof_c", "proof_cases", "proof_goal", "proof"])
        inner = T(op, *parts)
        if rng.random() < 0.4:
            inner = T("proof", rng.choice(alphabet), T("proof_opt", rng.choice(alphabet)), inner)
        add("alternatives", inner)
    # The edit distance with its actions, over small alphabets (many swaps and repeats).
    for _ in range(900):
        letters = rng.choice(["ab", "abc", "abcd", "aab", "abcde"])
        s = [rng.choice(letters) for _ in range(rng.randint(0, 7))]
        t = [rng.choice(letters) for _ in range(rng.randint(0, 7))]
        add("dl", s, t)
    for _ in range(300):
        t = [key() for _ in range(rng.randint(0, 6))]
        s = list(t)
        for _ in range(rng.randint(0, 3)):
            r = rng.random()
            if r < 0.4 and len(s) > 1:
                i = rng.randrange(len(s) - 1); s[i], s[i + 1] = s[i + 1], s[i]
            elif r < 0.6 and s:
                s.pop(rng.randrange(len(s)))
            elif r < 0.8:
                s.insert(rng.randrange(len(s) + 1), key())
            elif s:
                s[rng.randrange(len(s))] = key()
        add("dl", s, t)
    # The assessment of a student's list against the alternatives of a proof.
    for _ in range(500):
        t = rand_tree(0, 4)
        if t["op"] == "proof_opt" or len(leaves(t)) > 8:
            continue
        ls = leaves(t)
        s = list(ls)
        rng.shuffle(s) if rng.random() < 0.5 else None
        for _ in range(rng.randint(0, 2)):
            if s and rng.random() < 0.5:
                s.pop(rng.randrange(len(s)))
            else:
                s.insert(rng.randrange(len(s) + 1), key())
        add("assessment", s, t)
    # The dependency assessment.
    for _ in range(400):
        pool = rng.sample(alphabet, rng.randint(2, 6))
        chains = [rng.sample(pool, rng.randint(1, len(pool))) for _ in range(rng.randint(1, 3))]
        s = [rng.choice(alphabet) for _ in range(rng.randint(0, 7))] if rng.random() < 0.5 else rng.sample(pool, len(pool))
        add("dag", s, chains)
    for _ in range(40):
        add("dag_list", [], [["a", "b"]])
    # Keys and integers.
    steps = [[k, "text " + k] for k in ["s1", "s2", "s3", "s4"]]
    add("keys_sub", T("proof", 1, 2, T("proof_iff", T("proof", 3), T("proof", 4))), steps)
    add("keys_sub", T("proof", "s1", 2), steps)
    add("keys_int", T("proof", "s1", "s2", T("proof_c", "s4", "s3")), steps)
    add("keys_int", T("proof", 1, "s2"), steps)
    # Model answers and decoding of the input's JSON.
    for _ in range(120):
        ks = rng.sample(alphabet + odd, rng.randint(2, 8))
        steps = [[k, "t " + k] for k in ks]
        used = rng.sample(ks, rng.randint(0, len(ks)))
        add("parsons_answer", T("proof", *used), steps)
        t2 = T("proof", *used[:2], T("proof_iff", T("proof", *used[2:3]), T("proof", *used[3:4]))) if len(used) > 3 else T("proof", *used)
        if t2["args"]:
            add("parsons_answer", t2, steps)
        add("parsons_answer", T("proof", *[ks.index(k) + 1 for k in used]), steps)
        add("encode", steps)
        # Columns of keys: a grouping, a matching.
        cols = []
        pool = list(ks)
        rng.shuffle(pool)
        n = rng.randint(1, 3)
        for i in range(n):
            take = pool[:rng.randint(1, 2)]
            pool = pool[len(take):]
            cols.append(take)
        add("group_answer", cols, steps, False)
        add("match_answer", cols, steps, False)
        width = min(len(c) for c in cols)
        grid = [c[:width] for c in cols]
        add("match_answer", grid, steps, True)
        add("match_transpose", grid)
        add("match_column_set", cols)
        add("match_row_set", grid)
        add("match_set_column", cols)
        add("match_set_row", grid)
        add("match_transpose", cols)
    # The learner's JSON as STACK's input stores it (Base64 keys).
    import base64

    def b64(k):
        return base64.b64encode(k.encode("utf-8")).decode("ascii")

    for _ in range(200):
        ks = rng.sample(alphabet + odd, rng.randint(2, 8))
        used = rng.sample(ks, rng.randint(0, len(ks)))
        rest = [k for k in ks if k not in used]
        text = '[{"used":%s, "available":%s}, %d]' % (json.dumps([[[b64(k) for k in used]]]), json.dumps([b64(k) for k in rest]), rng.randint(0, 99))
        add("parsons_decode", text)
        n = rng.randint(1, 3)
        pool = list(ks); rng.shuffle(pool)
        columns = []
        for i in range(n):
            take = pool[:rng.randint(0, 2)]
            pool = pool[len(take):]
            columns.append(take)
        text = '[{"used":%s, "available":[]}, 0]' % json.dumps([[[b64(k) for k in c]] for c in columns])
        add("match_decode", text, False)
        rows = rng.randint(1, 3)
        cells = []
        for i in range(n):
            col = []
            for r in range(rows):
                if pool and rng.random() < 0.7:
                    col.append([b64(pool.pop())])
                else:
                    col.append([])
            cells.append(col)
        text = '[{"used":%s, "available":[]}, 0]' % json.dumps(cells)
        add("match_decode", text, True)
    # The whole path: the learner's JSON, decoded, against the alternatives.
    for _ in range(300):
        t = rand_tree(0, 4)
        if t["op"] == "proof_opt" or len(leaves(t)) > 8:
            continue
        ls = leaves(t)
        s = list(ls)
        rng.shuffle(s) if rng.random() < 0.6 else None
        if s and rng.random() < 0.3:
            s.pop(rng.randrange(len(s)))
        if rng.random() < 0.3 and s:
            s.insert(rng.randrange(len(s) + 1), rng.choice(s))  # an input that clones uses a key more than once
        text = '[{"used":%s, "available":[]}, 0]' % json.dumps([[[b64(k) for k in s]]])
        add("pipeline", text, t)
    extra(cases)
    return cases


def extra(cases):
    """The cases of the review of the pull requests (3211 of them, folded in), and the corners that the random generator above did
    not reach: a key used more than once (an input that clones), an opt() on top, integer keys that index no step, answers that
    are no proof, and decoders given the shapes of other inputs. Maxima is the judge of each."""
    rng = random.Random(7)
    al = list("abcdefgh")

    def add(f, *a):
        cases.append({"f": f, "a": list(a)})

    def rt(depth, maxd):
        op = rng.choice(["proof", "proof_c", "proof_iff", "proof_cases", "proof_goal", "proof_ind", "proof_opt"])
        if op == "proof_opt":
            return T(op, rt(depth + 1, maxd) if depth < maxd and rng.random() < 0.5 else rng.choice(al))
        if op == "proof_iff":
            return T(op, *(rt(depth + 1, maxd) if depth < maxd else T("proof", rng.choice(al)) for _ in range(2)))
        if op == "proof_ind":
            return T(op, rng.choice(al), rt(depth + 1, maxd) if depth < maxd else rng.choice(al), rng.choice(al), rng.choice(al))
        n = rng.randint(0, 3)
        return T(op, *[(rt(depth + 1, maxd) if depth < maxd and rng.random() < 0.4 else rng.choice(al)) for _ in range(n)])

    def leaves(t):
        return [x for a in t["args"] for x in leaves(a)] if isinstance(t, dict) else [t]

    for _ in range(400):
        t = rt(0, 3)
        if len(leaves(t)) > 7:
            continue
        add("validate", t); add("normal", t); add("flatten", t)
        add("alternatives", t)
        s = leaves(t); rng.shuffle(s)
        if rng.random() < 0.5 and s:
            s.append(rng.choice(s))  # a repeated key (clone mode)
        add("assessment", s, t)
    # empty proofs and an opt() on top: Maxima ends the list of alternatives in nullproof
    add("alternatives", T("proof")); add("assessment", [], T("proof")); add("assessment", ["a"], T("proof_c"))
    add("alternatives", T("proof_opt", T("proof_c", "a", "b")))
    add("assessment", ["a", "b"], T("proof_opt", T("proof_c", "a", "b")))
    add("assessment", [], T("proof_opt", "a"))
    for t in [T("proof_opt", "g"), T("proof_opt", T("proof", "a", "b")), T("proof_opt", T("proof_opt", "a")), T("proof_opt", T("proof_iff", T("proof", "a"), T("proof", "b"))),
              T("proof_opt", T("proof", "a", T("proof_opt", "b")))]:
        add("alternatives", t); add("assessment", [], t); add("assessment", ["g"], t); add("validate", t); add("normal", t)
    for _ in range(60):
        t = T("proof_opt", rt(1, 2))
        if len(leaves(t)) <= 6:
            add("alternatives", t)
    for _ in range(200):
        pool = rng.sample(al, rng.randint(2, 5))
        chains = [[rng.choice(pool) for _ in range(rng.randint(1, 4))] for _ in range(rng.randint(1, 3))]
        s = [rng.choice(pool) for _ in range(rng.randint(0, 8))]
        add("dag", s, chains)
    for _ in range(200):
        items = [rng.choice([T("proof"), T("proof_c"), T(rng.choice(["proof", "proof_c", "proof_iff"]), *rng.sample(al, rng.randint(0, 2))), rng.choice(al)]) for _ in range(rng.randint(0, 5))]
        add("sort", items); add("set", items)
    for _ in range(200):
        s = [rng.choice("abcdef") for _ in range(rng.randint(6, 11))]
        t = [rng.choice("abcdef") for _ in range(rng.randint(6, 11))]
        add("dl", s, t)
    for _ in range(150):
        ks = rng.sample(al, rng.randint(2, 6))
        steps = [[k, "t" + k] for k in ks]
        cols = [[rng.choice(ks + ["zz"]) for _ in range(rng.randint(0, 3))] for _ in range(rng.randint(1, 3))]
        add("group_answer", cols, steps, False); add("match_answer", cols, steps, True)
        add("match_transpose", cols); add("match_row_set", cols); add("match_set_row", cols)
    # Integer keys: in range, 0, negative, past the end; a bare key, a bare number, no steps, a key that is not text
    steps = [[k, "t"] for k in "abc"]
    for t in [T("proof", 1, "b", 3), T("proof", 4), T("proof", 0), T("proof", -1), T("proof", -2), T("proof", -3), T("proof", 3, -3), T("proof", "a", "a"),
              T("proof_c", 1, T("proof_iff", T("proof", 2), T("proof", 3))), T("proof", "zz"), T("proof_c", 0, 1), T("proof_opt", 0), T("proof_opt", 2),
              T("proof_opt", "a"), 0, -1, 1, 2, 3, 4, "a", "zz"]:
        add("parsons_answer", t, steps); add("keys_sub", t, steps); add("keys_int", t, steps)
        add("keys_sub", t, [])
        # parsons_answer without steps keeps its keys as they are; a number there is not a key (Maxima's base64 takes the bytes
        # of the number): the port refuses it (tests/test_parsons.py)
        if not any(isinstance(x, int) for x in leaves(T("proof", t)) if not isinstance(x, dict)):
            add("parsons_answer", t, [])
    for t in [T("proof", "a", "b"), T("proof", 1), T("proof_opt", "a"), "a", 1]:
        add("parsons_answer", t, [["a", "x"], ["b", "y"]])
    # decoders: a key used twice (clone), two columns, ragged columns, several cells, empty
    import base64
    b = lambda k: base64.b64encode(k.encode()).decode()
    texts = ['[{"used":[[["%s"]],[["%s"]]],"available":[]},0]' % (b("a"), b("b")),
             '[{"used":[[[]]],"available":["%s"]},0]' % b("a"),
             '[{"used":[[["%s","%s"]]],"available":[]},0]' % (b("a"), b("a")),
             '[{"used":[[["%s"],["%s"]]],"available":[]},0]' % (b("a"), b("b")),
             '[{"used":[[["%s","%s"],["%s"]]],"available":[]},0]' % (b("a"), b("a"), b("a")),
             '[{"used":[[["%s"],[]],[[],["%s"]]],"available":[]},0]' % (b("a"), b("a")),
             '[{"used":[[["%s","%s","%s"]],[["%s","%s"]]],"available":["%s"]},0]' % (b("a"), b("b"), b("a"), b("b"), b("b"), b("c")),
             '[{"used":[[[],["%s","%s"]],[["%s"]]],"available":[]},0]' % (b("a"), b("b"), b("a")),
             '[{"used":[],"available":[]},0]', '[{"used":[[]],"available":[]},0]', '[{"used":[[[]],[]],"available":[]},0]']
    for text in texts:
        add("parsons_decode", text); add("match_decode", text, False); add("match_decode", text, True)
        add("pipeline", text, T("proof", "a", "a")); add("pipeline", text, T("proof_c", "a", "b"))
    for _ in range(150):
        ks = rng.sample(al, rng.randint(1, 4))
        used = [rng.choice(ks) for _ in range(rng.randint(0, 6))]
        text = '[{"used":%s,"available":%s},%d]' % (json.dumps([[[b(k) for k in used]]]), json.dumps([b(k) for k in ks]), rng.randint(0, 9))
        add("parsons_decode", text); add("match_decode", text, False); add("match_decode", text, True)
        t = T("proof", *[rng.choice(ks) for _ in range(rng.randint(1, 5))])
        add("pipeline", text, t)
        cols = [[[b(rng.choice(ks))] if rng.random() < 0.6 else [] for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(1, 3))]
        text = '[{"used":%s,"available":[]},0]' % json.dumps(cols)
        add("match_decode", text, True); add("match_decode", text, False); add("parsons_decode", text)


# ---------------------------------------------------------------- Maxima
def batch_text(cases, source, offset=0):
    lines = ["display2d:false$", "linel:1000000$",
             'load("%s/stack/maxima/contrib/prooflib.mac")$' % source,
             'load("%s/stack/maxima/contrib/matchlib.mac")$' % source]
    for i, case in enumerate(cases):
        lines.append('block([r],r:errcatch(%s),print(sconcat("CASE|%d|",if r=[] then "ERROR" else (if stringp(first(r)) then first(r) else string(first(r))))))$' % (mx(case), i + offset))
    lines.append("quit()$")
    return "\n".join(lines) + "\n"


def run_maxima(cases, image, source):
    image, source = Path(image).resolve(), Path(source).resolve()
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        for name in ("tmp", "obj"):
            (home / name).mkdir(parents=True)
        env = dict(os.environ, MAXIMA_USERDIR=str(home), MAXIMA_TEMPDIR=str(home / "tmp"), MAXIMA_OBJDIR=str(home / "obj"),
                   GCL_GC_PAGE_THRESH="0.2", GCL_GC_ALLOC_MIN="0.01", GCL_GC_PAGE_MAX="0.05", GCL_MEM_MULTIPLE="0.2")
        for start in range(0, len(cases), 500):
            batch = Path(tmp) / ("b%d.mac" % start)
            batch.write_text(batch_text(cases[start:start + 500], str(source), start), encoding="utf-8")
            proc = subprocess.run([str(image / "stack-gcl"), "-eval", "(cl-user::run)", "-f", "--", "--very-quiet", "--batch=%s" % batch],
                                  capture_output=True, text=True, env=env, timeout=3000)
            for line in proc.stdout.splitlines():
                if line.startswith("CASE|"):
                    _, i, value = line.split("|", 2)
                    results[int(i)] = value.rstrip()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["generate", "record", "live"])
    parser.add_argument("--image")
    parser.add_argument("--stack-source")
    parser.add_argument("--seed", type=int, default=20261211)
    args = parser.parse_args()
    cases = generate(args.seed)
    if args.action == "generate":
        print(len(cases), "cases")
        return 0
    if not args.image or not args.stack_source:
        parser.error("--image and --stack-source are required")
    results = run_maxima(cases, args.image, args.stack_source)
    missing = [i for i in range(len(cases)) if i not in results]
    if missing:
        raise SystemExit("Maxima gave no result for %d cases, the first %s" % (len(missing), missing[:5]))
    bad = []
    for i, case in enumerate(cases):
        case["maxima"] = results[i]
        if py_safe(case) != results[i]:
            bad.append(i)
    print(len(cases), "cases,", len(bad), "differ")
    for i in bad[:15]:
        print("CASE", i, json.dumps(cases[i]["f"]), json.dumps(cases[i]["a"])[:200])
        print("  maxima:", cases[i]["maxima"][:300])
        print("  python:", py_safe(cases[i])[:300])
    if args.action == "record":
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(GOLDEN, "wt", encoding="utf-8", compresslevel=9) as out:
            sha = subprocess.run(["git", "-C", args.stack_source, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            json.dump({"schema": 1, "stack_sha": sha, "seed": args.seed, "cases": cases}, out, ensure_ascii=False, separators=(",", ":"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
