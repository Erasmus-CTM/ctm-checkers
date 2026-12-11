"""The learner's answer of a drag-and-drop input: the strict reader.

The text is STACK's JSON, as the Parsons input of STACK stores it (ctm-libs'
docs/parsons-input.md):

    [[{"used": USED, "available": [key, ...]}, TIMESTAMP]]

USED[column][row] is a list of keys: a proof (neither columns nor rows) is
1 x 1 x any, a grouping (columns) is n x 1 x any, a grid (columns and rows) is
n x m x (0 or 1). Several states (newest first) only with `log`. STACK's final
submission is the first state alone, `[{...}, ts]` (read with first_state=True).

Nothing here evaluates anything. The reader is the Python twin of
ParsonsInput.parseAnswer in ctm-libs: the same rules and the same vectors
(tests/parsons/vectors.json), so the editor, the grader and the STACK engine
refuse the same texts. A text is refused unless it is well-formed JSON without
repeated object keys, nested at most LIMITS["depth"] deep and at most
LIMITS["chars"] long, with the shapes above; every key must be a string of at
most LIMITS["keyLength"] characters and one of the question's keys; a key may
be used once unless the input clones.
"""

LIMITS = {"items": 400, "columns": 12, "rows": 30, "cells": 240, "keyLength": 200, "textLength": 20000,
          "states": 200, "usedTotal": 400, "chars": 262144, "depth": 8, "timestamp": 99999999999}


class AnswerError(ValueError):
    """The text is not an answer of this input."""


def _fail(message):
    raise AnswerError("parsons-input: " + message)


_WHITESPACE = " \t\n\r"
_NUMBER_START = "-0123456789"


def strict_parse(text, max_chars=None):
    """JSON text -> Python values; repeated object keys, deep nesting and
    trailing text are errors. Objects are dicts, numbers int or float."""
    if not isinstance(text, str):
        _fail("the answer is not text")
    if len(text) > (max_chars or LIMITS["chars"]):
        _fail("the answer is too long")
    n = len(text)
    pos = [0]

    def space():
        while pos[0] < n and text[pos[0]] in _WHITESPACE:
            pos[0] += 1

    def peek():
        return text[pos[0]] if pos[0] < n else ""

    def string():
        start = pos[0]
        pos[0] += 1
        while pos[0] < n:
            ch = text[pos[0]]
            if ch == "\\":
                pos[0] += 2
            elif ch == '"':
                pos[0] += 1
                import json
                try:
                    return json.loads(text[start:pos[0]], strict=True)
                except ValueError:
                    _fail("a string of the answer is not well-formed")
            else:
                pos[0] += 1
        _fail("a string of the answer is not closed")

    def number():
        import re
        m = re.match(r"-?(?:0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", text[pos[0]:pos[0] + 40])
        if not m:
            _fail("the answer is not well-formed JSON")
        pos[0] += len(m.group(0))
        if m.group(1) or m.group(2):
            return float(m.group(0))
        return int(m.group(0))

    def value(depth):
        if depth > LIMITS["depth"]:
            _fail("the answer is nested too deeply")
        space()
        c = peek()
        if c == "{":
            pos[0] += 1
            obj = {}
            space()
            if peek() == "}":
                pos[0] += 1
                return obj
            while True:
                space()
                if peek() != '"':
                    _fail("an object key must be a string")
                key = string()
                if key in obj:
                    _fail("the answer repeats the key " + repr(key[:40]))
                space()
                if peek() != ":":
                    _fail("a colon is missing")
                pos[0] += 1
                obj[key] = value(depth + 1)
                space()
                d = peek()
                pos[0] += 1
                if d == "}":
                    return obj
                if d != ",":
                    _fail("a comma or } is missing")
        if c == "[":
            pos[0] += 1
            items = []
            space()
            if peek() == "]":
                pos[0] += 1
                return items
            while True:
                items.append(value(depth + 1))
                space()
                e = peek()
                pos[0] += 1
                if e == "]":
                    return items
                if e != ",":
                    _fail("a comma or ] is missing")
        if c == '"':
            return string()
        if c and c in _NUMBER_START:
            return number()
        for word, result in (("true", True), ("false", False), ("null", None)):
            if text.startswith(word, pos[0]):
                pos[0] += len(word)
                return result
        _fail("the answer is not well-formed JSON")

    result = value(0)
    space()
    if pos[0] != n:
        _fail("the answer has text after the JSON")
    return result


def _is_int(x):
    # JavaScript has one number type: 1.0 and 1e2 are whole numbers there.
    if isinstance(x, float):
        return x == x and abs(x) != float("inf") and x == int(x)
    return isinstance(x, int) and not isinstance(x, bool)


def read_answer(text, keys=None, columns=1, rows=None, clone=False, log=False, max_chars=None, first_state=False, loose=False):
    """The strict reader: returns the states, newest first, each
    {"used": [[[key, ...] per row] per column], "available": [key, ...], "ts": int};
    raises AnswerError. `keys` are the question's item keys (None: not checked).
    `first_state` also takes STACK's final submission, the first state alone.
    `loose` does not hold `used` to the shape of `columns` and `rows`: it is a list of lists of lists of
    keys (any of them may be empty), as STACK's decoders (parsons_decode, match_decode) read it, which take the first cell of a column and the first
    key of a cell without looking at the rest; every other rule (JSON, sizes, key texts, `keys`, `clone`) is unchanged."""
    known = None
    if keys is not None:
        if not isinstance(keys, (list, tuple, set, frozenset)):
            _fail("keys must be a list")
        known = set(keys)
    columns = 1 if columns is None else columns
    grid = rows is not None
    parsed = strict_parse(text, max_chars)
    # The submitted value of STACK is the first state alone: [{...}, ts].
    if first_state and isinstance(parsed, list) and len(parsed) == 2 and isinstance(parsed[0], dict):
        parsed = [parsed]
    if not isinstance(parsed, list) or not parsed:
        _fail("the answer must be a list of states")
    if len(parsed) > (LIMITS["states"] if log else 1):
        _fail("the answer has too many states" if log else "the answer must hold exactly one state")
    states = []
    for entry in parsed:
        if not isinstance(entry, list) or len(entry) != 2:
            _fail("a state is a list of an object and a timestamp")
        body, ts = entry
        if not isinstance(body, dict):
            _fail("a state needs an object")
        if sorted(body) != ["available", "used"]:
            _fail("a state object has exactly the keys used and available")
        if not _is_int(ts) or ts < 0 or ts > LIMITS["timestamp"]:
            _fail("the timestamp must be a whole number of seconds")
        seen = set()
        total = [0]

        def key_list(items, where, maximum):
            if not isinstance(items, list):
                _fail(where + " must be a list")
            if len(items) > maximum:
                _fail(where + " is too long")
            for k in items:
                if not isinstance(k, str):
                    _fail(where + " may hold text keys only")
                if len(k) > LIMITS["keyLength"]:
                    _fail("a key is too long")
                if known is not None and k not in known:
                    _fail("unknown key " + repr(k[:40]))
                if not clone:
                    if k in seen:
                        _fail("the key " + repr(k[:40]) + " is used twice")
                    seen.add(k)
            return list(items)

        used = body["used"]
        if not isinstance(used, list) or (len(used) != columns and not loose):
            _fail("used must have %d column%s" % (columns, "" if columns == 1 else "s"))
        used_out = []
        for column in used:
            expected = rows if grid else 1
            if not isinstance(column, list) or (len(column) != expected and not loose):
                _fail("every column of used must have %d %s" % (expected, "cells" if grid else "list"))
            cells = []
            for cell in column:
                limit = 1 if grid and not loose else (LIMITS["usedTotal"] if clone else (len(known) if known is not None else LIMITS["usedTotal"]))
                lst = key_list(cell, "a list of used", limit)
                total[0] += len(lst)
                cells.append(lst)
            used_out.append(cells)
        if total[0] > LIMITS["usedTotal"]:
            _fail("too many used items")
        available = key_list(body["available"], "available", LIMITS["usedTotal"])
        states.append({"used": used_out, "available": available, "ts": int(ts)})
    return states
