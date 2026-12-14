# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This module is part of ctm-checkers and is licensed AGPL-3.0-or-later (LICENSE).
#
# It is a Python port of functions of STACK's Maxima proof and matching
# libraries. STACK is https://github.com/maths/moodle-qtype_stack; the port
# follows the files at commit 33383047af39c204bf4442802a058f8b918b2b1b:
#   stack/maxima/proof.mac             Author Chris Sangwin, University of Edinburgh;
#                                      Copyright (C) 2023 Chris Sangwin
#   stack/maxima/contrib/matchlib.mac  Author Salvatore Mercuri, University of Edinburgh;
#                                      Copyright (C) 2024 Salvatore Mercuri
#   Upstream licence header of these files, as written: "This program is free
#   software: you can redistribute it or modify it under the terms of the GNU
#   General Public License version two."
# See NOTICE at the root of the repository.
"""STACK's answer shapes for drag-and-drop inputs: Python ports of
`parsons_answer`, `match_answer` and `group_answer` (the model answers the
input's JSON), of `parsons_decode` and `match_decode` (the learner's JSON as
a proof, or as columns of keys) and of the matchlib helpers `match_transpose`,
`match_column_set`, `match_row_set`, `match_set_column` and `match_set_row`
(stack/maxima/proof.mac and contrib/matchlib.mac of the STACK pin; the
cross-test against Maxima is tools/parsons_crosstest.py, replayed by
tests/test_parsons.py).

Keys in STACK's JSON are Base64 of the author's key (UTF-8); `hashed=False`
keeps the keys as they are, which is what math-exercise's drag-and-drop input
does. The results are Python lists; a "set" of Maxima is a sorted list
without repeats, in Maxima's order.
"""
import base64
import json

from .answer import read_answer, AnswerError
from .proof import Proof, maxima_set, proof_flatten, proof_keys_sub, maxima_cmp


def base64_encode(text):
    if not isinstance(text, str):
        raise ValueError("a key is a text, not " + repr(text))
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def base64_decode(text):
    # Maxima's base64_decode refuses the empty text: so does this.
    if not text:
        raise ValueError("not a Base64 key: empty")
    try:
        return base64.b64decode(text.encode("ascii"), validate=True).decode("utf-8")
    except (ValueError, UnicodeError):
        raise ValueError("not a Base64 key: " + repr(text[:40])) from None


def hash_keys_array(steps):
    """hash_keys_array: the first element (the key) of every step in Base64."""
    return [[base64_encode(step[0])] + list(step[1:]) for step in steps]


def parsons_encode(steps):
    """parsons_encode: JSON text of the steps with Base64 keys."""
    return _stringify(hash_keys_array(steps))


def _stringify(value):
    # stackjson_stringify of lists of strings: no spaces.
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _difference(first, second):
    drop = set(second)
    return [k for k in first if k not in drop]


def _answer_text(used, available):
    return '[[{"used":' + _stringify(used) + ', "available":' + _stringify(available) + '}, 0]]'


def parsons_answer(proof_ans, proof_steps):
    """parsons_answer: the model answer of an ordering input as STACK's JSON text.
    `proof_ans` is a proof tree (keys, or 1-based step numbers); `proof_steps` the
    list of steps [key, text, ...]. As in Maxima, a step number outside the steps, a key
    that is not text and an answer that is a single key (not a proof) are errors."""
    if proof_steps:
        proof_ans = proof_keys_sub(proof_ans, proof_steps)
    if not isinstance(proof_ans, Proof):
        raise ValueError("parsons_answer: the answer is not a proof")
    for key in list(proof_flatten(proof_ans).args) + [step[0] for step in proof_steps]:
        if not isinstance(key, str):
            raise ValueError("parsons_answer: a key is not text: " + repr(key))
    used = [base64_encode(k) for k in proof_flatten(proof_ans).args]
    all_keys = [base64_encode(step[0]) for step in proof_steps]
    return _answer_text([[used]], _difference(all_keys, used))


def match_answer(ans, steps, rows=False):
    """match_answer: the model answer of a grouping (columns of keys) or of a
    matching (rows=True: columns of cells, one key per cell) as STACK's JSON text."""
    hashed = [[base64_encode(k) for k in column] for column in ans]
    all_keys = [base64_encode(step[0]) for step in steps]
    flat = [k for column in hashed for k in column]
    used = [[[k] for k in column] for column in hashed] if rows else [[column] for column in hashed]
    return _answer_text(used, _difference(all_keys, flat))


group_answer = match_answer


def _first_state(text, keys=None, columns=1, rows=None, clone=False, loose=False):
    return read_answer(text, keys=keys, columns=columns, rows=rows, clone=clone, first_state=True, loose=loose)[0]


def parsons_decode(text, hashed=True, keys=None, clone=True):
    """parsons_decode: the submitted JSON of an ordering input -> Proof("proof", keys).
    Like the Maxima function it takes the first cell of the first column and does not mind
    a key that occurs twice (`clone`, the default: an input that clones puts one item in
    the list as often as the learner drops it); `clone=False` refuses a repeated key as the
    strict reader does, which is what check() uses for an input that does not clone."""
    state = _first_state(text, keys=keys, clone=clone, loose=True)
    if not state["used"] or not state["used"][0]:
        raise AnswerError("parsons-input: the answer has no list of keys")
    keys_used = state["used"][0][0]
    return Proof("proof", tuple(base64_decode(k) if hashed else k for k in keys_used))


def match_decode(text, rows=False, columns=None, hashed=True, clone=True):
    """match_decode: the submitted JSON of a grouping or matching -> a list of
    columns; a column is a list of keys (rows=False: the keys of its first cell) or a list
    of cells, a key or [] for an empty cell (rows=True: the first key of each cell). As in
    Maxima the shape is the answer's own and a key may occur twice (see parsons_decode).
    `columns`, if given, is the number of columns the answer must have."""
    state = _first_state(text, clone=clone, loose=True)
    if columns is not None and len(state["used"]) != columns:
        raise AnswerError("parsons-input: used must have %d column%s" % (columns, "" if columns == 1 else "s"))
    dec = base64_decode if hashed else (lambda k: k)
    out = []
    for column in state["used"]:
        if rows:
            out.append([dec(cell[0]) if cell else [] for cell in column])
        else:
            if not column:
                raise AnswerError("parsons-input: a column of the answer has no list of keys")
            out.append([dec(k) for k in column[0]])
    return out


def match_encode(steps):
    return parsons_encode(steps)


def match_transpose(ans):
    if not ans:
        return []
    width = len(ans[0])
    if any(len(row) != width for row in ans):
        raise ValueError("match_transpose: the columns differ in length")
    return [[row[i] for row in ans] for i in range(width)]


def _set_of(items):
    return maxima_set(items)


def _lst(items):
    return Proof("[", tuple(items))


def match_column_set(ans):
    """[[a, b], [c, d]] -> [{a, b}, {c, d}]: the order inside a column is ignored."""
    return [_set_of(column) for column in ans]


def match_row_set(ans):
    return match_column_set(match_transpose(ans))


def match_set_column(ans):
    """{[a, b], [c, d]}: the order of the columns is ignored (a sorted list of columns)."""
    return [list(p.args) for p in maxima_set([_lst(column) for column in ans])]


def match_set_row(ans):
    return match_set_column(match_transpose(ans))
