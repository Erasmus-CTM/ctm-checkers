"""The rules for the text of a student's answer, with STACK's messages,
before the answer is parsed (expressions.parse; since ctm-checkers 0.6.0).

The engine replaces known Unicode symbols and letters (π: pi, α: alpha, −: -,
×: *), rejects other characters outside the ASCII set (x²: "CAS commands may
not contain the following characters: ²."), rejects spaces between two terms
("Illegal spaces found in expression 2_x."), and checks every identifier: a
student may use a variable name of one or two letters, one that ends in a
digit, or one from the list of known names (alpha, theta, pi, ...); every
other name of three letters or more is forbidden ("Forbidden variable or
constant: sinx."), part by part at underscores; a function or variable that
is known in another case is "case sensitive" (Sin(x), PI); In(x) is not
ln(x). The engine also refuses the names of the question variables and of
the response trees' feedback variables (since ctm-checkers 0.3.0).

STACK's data for these rules is in stack_data.py, generated from STACK's
own files by tools/stack_native/stack_input_data.py.
"""

from __future__ import annotations

import re

from .expressions import _AUTHOR_FUNCTIONS, INVERSE_TRIG_SYNONYMS, MAX_CHARS, MAX_TOKENS, InvalidAnswer, LOGIC_OPERATORS, _LEX, parse
from . import stack_data, stack_forbidden_data, stack_protected_data
from .unsafe_words import is_unsafe_word

# STACK's messages (lang/en/qtype_stack.php), as plain text.
FORBIDDEN_CHAR = "CAS commands may not contain the following characters: {char}."
SPACES = "Illegal spaces found in expression {expr}."
TRIG_SPACE = "To apply a trig function to its arguments you must use brackets, not spaces.  For example use {trig} instead."
COMMA = ("A comma in your expression appears in a strange way.  Commas are used to separate items in lists, sets etc.  "
         "You need to use a decimal point, not a comma, in floating point numbers.")
FORBIDDEN_VARIABLE = "Forbidden variable or constant: {name}."
FORBIDDEN_FUNCTION = "Forbidden function: {name}."
FORBIDDEN_OPERATOR = "Forbidden operator: {name}."
FORBIDDEN_WORD = "The expression {name} is forbidden."
VARIABLE_CASE = "Input is case sensitive: {name} is an unknown variable. Did you mean {lower}?"
FUNCTION_CASE = "Input is case sensitive: {name} is an unknown function. Did you mean {lower}?"
BAD_LOG_IN = ('You have typed in the expression In.  The natural logarithm is entered as ln in lower case.  '
              '("Lima November" not "India November")')

# corrective_parser.php: the characters an answer may contain once the
# known symbols and letters are replaced.
_ALLOWED = frozenset('0123456789,./\\%#&{}[]()$@!"\'?`^~*_+qwertyuiopasdfghjklzxcvbnmQWERTYUIOPASDFGHJKLZXCVBNM:;=>< |-')
_CONTROL = {"\n": "\\n", "\r": "\\r", "\t": "\\t", "\v": "\\v", "\x1b": "\\e", "\f": "\\f"}
# Spaces STACK keeps (logic and control flow keywords) and those it reads as
# a missing operator between two terms.
_SAFE_SPACES = [(" or ", "STACKOR"), (" and ", "STACKAND"), ("not ", "STACKNOT"), ("nounnot ", "STACKNOUNNOT"),
                (" nor ", "STACKNOR"), (" nand ", "STACKNAND"), (" xor ", "STACKXOR"), (" xnor ", "STACKXNOR"),
                (" implies ", "STACKIMPLIES"), (" nounor ", "STACKNOUNOR"), (" nounand ", "STACKNOUNAND"),
                (" else if ", "%%STACKELSEIF%%"), (" if ", "%%STACKIF%%"), (":if ", ":%%STACKIF%%"),
                (" then ", "%%STACKTHEN%%"), (" else ", "%%STACKELSE%%")]
_FIXED_SPACE = re.compile(r"([A-Za-z0-9_)]+)[ ]([A-Za-z0-9_(%{]+)", re.ASCII)
_FIXED_SPACE_AFTER_BRACKET = re.compile(r"([\]}])[ ]([A-Za-z0-9_%{]+)", re.ASCII)
_MARK = "@@Is@@"


def _cases(names):
    out = {}
    for name in names:
        out.setdefault(name.lower(), []).append(name)
    return out


_VARIABLE_CASES = _cases(stack_data.VARIABLES)
_FUNCTION_CASES = _cases(stack_data.FUNCTIONS)
_FUNCTION_NAMES = frozenset(stack_data.FUNCTIONS)


def student_text(raw: str) -> str:
    """The answer as STACK reads it: known Unicode symbols and letters
    replaced (in STACK's order); any other character outside STACK's set is
    an error, which names the first such character (as STACK does)."""
    text = raw
    for old, new in stack_data.REPLACEMENTS:
        if old in text:
            text = text.replace(old, new)
    for character in text:
        if character not in _ALLOWED:
            raise InvalidAnswer(FORBIDDEN_CHAR.format(char=_CONTROL.get(character, character)))
    return text


def mark_spaces(text: str):
    """The text with a mark for each space between two terms (STACK's lexer reads such a space as a multiplication that
    it tags as a fixed space), or None when there is none."""
    collapsed = re.sub(r"[ \t\n\r\f\v]+", " ", text.strip())
    if " " not in collapsed:
        return None
    marked = collapsed
    for key, placeholder in _SAFE_SPACES:
        marked = marked.replace(key, placeholder)
    fixed = False
    # A list or a set followed by a bracket is a call of it (STACK keeps {1} (x) as it is): no fixed space there.
    for pattern in (_FIXED_SPACE, _FIXED_SPACE_AFTER_BRACKET):
        while pattern.search(marked):
            fixed = True
            marked = pattern.sub(r"\1" + _MARK + r"\2", marked)
    for key, placeholder in _SAFE_SPACES:
        marked = marked.replace(placeholder, key)
    return marked if fixed else None


def space_messages(text: str):
    """A space between two terms (2 x, sin x, (x+1) (x-1)): STACK shows the answer with an underscore for each such
    space, and a trigonometric function followed by a space gets its own hint. Returns the messages and the names of
    those functions. (fix_stars is the rule of the modes of `insertstars`; this is the text without them.)"""
    marked = mark_spaces(text)
    if marked is None:
        return [], set()
    messages, trig = [SPACES.format(expr=_input_form(marked))], set()
    for name in re.findall(r"([A-Za-z0-9_%]+)" + re.escape(_MARK), marked):
        if name in stack_data.TRIG_FUNCTIONS:
            messages.append(TRIG_SPACE.format(trig=name + "(...)"))
            trig.add(name)
    return messages, trig


def _input_form(marked: str) -> str:
    """The answer as STACK prints it in the spaces message: no spaces around
    operators, an underscore for each space between two terms."""
    text = re.sub(r"[ \t\n\r\f\v]*([-+*/^=,()\[\]{}<>])[ \t\n\r\f\v]*", r"\1", marked)
    return text.replace(_MARK, "_")


# The input's `insertstars` mode as STACK's filters (stack_input_factory::convert_legacy_insert_stars):
# 1 stars, 2 spaces, 4 single-letter variables, 16 unknown functions. Mode 0 allows neither stars nor spaces.
MODE_BITS = (0, 1, 1 | 4, 2, 1 | 2, 1 | 4 | 2, 1 | 2 | 16, 1 | 2 | 16 | 4)
MISSING_STARS = "You seem to be missing * characters. Perhaps you meant to type {cmd}."
_ITEM = re.compile(r"([ \t\n\r\f\v]*)(?:(@@Is@@)|((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([%_A-Za-z][%_A-Za-z0-9]*)|(\*\*|\+\-|[=+*/^(),{}\[\]-]))")
_OPEN, _CLOSE = ("(", "[", "{"), (")", "]", "}")


class _Item:
    """A token of the answer: `pre` is the whitespace before it, `star` the star that precedes it (None, "insert": a
    missing *, "space": a fixed space, "func": an unknown function's), `call` is true for a function's name."""
    __slots__ = ("k", "v", "pre", "star", "call", "frozen", "trig", "made", "group", "skip")

    def __init__(self, k, v, pre="", star=None, call=False):
        self.k, self.v, self.pre, self.star, self.call = k, v, pre, star, call
        self.frozen = self.trig = self.made = self.skip = False
        self.group = None

    def copy(self, **changes):
        item = _Item(self.k, self.v, self.pre, self.star, self.call)
        item.frozen, item.trig, item.made, item.group, item.skip = self.frozen, self.trig, self.made, self.group, self.skip
        for name, value in changes.items():
            setattr(item, name, value)
        return item


def _is_word(value: str) -> bool:
    return value in LOGIC_OPERATORS or value in ("true", "false")


def star_items(marked: str):
    """The text as items, or None when the grammar's lexer refuses a character of it."""
    items, pos, space = [], 0, False
    while pos < len(marked):
        if not marked[pos:].strip():
            break
        match = _ITEM.match(marked, pos)
        if match is None:
            return None
        pos = match.end()
        if match.group(2) is not None:
            space = True
            continue
        value = match.group(3) or match.group(4) or match.group(5)
        if value == "+-":
            return None
        kind = "number" if match.group(3) is not None else "name" if match.group(4) is not None else "op"
        items.append(_Item(kind, value, match.group(1), "space" if space else None))
        space = False
    for index, item in enumerate(items):
        item.call = item.k == "name" and index + 1 < len(items) and items[index + 1].v == "(" and items[index + 1].star != "space"
    # STACK's preparser trims the answer: the whitespace before the first item is no whitespace that a star has seen.
    if items:
        items[0].pre = ""
    return items


def _part(value: str, star) -> _Item:
    return _Item("number" if value.isascii() and value.isdigit() else "name", value, "", star)


def _mark_call(items, index, group):
    """The items of a call, from its name to its closing bracket, belong to the product that STACK builds."""
    depth = 0
    for j in range(index, len(items)):
        if items[j].group is None:
            items[j].group = group
        depth += 1 if items[j].v == "(" else -1 if items[j].v == ")" else 0
        if depth == 0 and j > index:
            break


def _seen_space(items, index: int) -> bool:
    """STACK's parser calls an inserted star a fixed space when it has seen whitespace since its last reduction: the
    whitespace before the operand that ends at items[index], or before the opening brackets and prefix operators that
    lead to it; a closing bracket, an infix operator or an earlier star reduces first."""
    def leading(k):
        item = items[k]
        if item.v in ("(", "[", "{", "not", "nounnot"):
            return True
        if item.v not in ("+", "-"):
            return False
        # The whitespace before the sign of an exponent (a^ -2b) and before a sign that follows `not` is not seen by the star: STACK's
        # parser has reduced it.
        if k > 0 and items[k - 1].v in ("^", "**", "not", "nounnot"):
            return False
        return k == 0 or (items[k - 1].k == "op" and items[k - 1].v not in _CLOSE) or (
            items[k - 1].v in LOGIC_OPERATORS and items[k - 1].k != "number")

    if items[index].v in _CLOSE or items[index].star is not None:
        return False
    for k in range(index, -1, -1):
        if k < index and (not leading(k) or items[k].star is not None):
            return False
        if items[k].pre != "":
            return True
    return False


# The filter 025_no_trig_power (stack/cas/parsingrules): the power of a trigonometric function written without brackets. It runs before the
# filters that insert stars, on the tree of the lexer's and the parser's own stars, and refuses three shapes (the invalid node is skipped by
# the security check). The first is a star that the lexer inserted before a bracket (sin^2(x), sin^-2(x), 2sin^2(x)) whose right operand is
# that bracket alone (not (x)*y, (x)/y, (x)^2, (x)(y), (x)[1], (x)!, nor a logic word after it) and whose left operand is a power whose base is a
# trigonometric function by itself (a^b^sin^2(x) has the base a; not sin^2(x), which is the power of a prefix operator). The second is a
# power whose base is a trigonometric function and whose exponent is a call (sin^y(x), but not sin^y(x)^2). The third (a name of a
# trigonometric function that has a superscript character) cannot occur: the characters are refused before.
TRIG_POWER = ("You cannot take a power of a trig function by writing {name}^. The square of the value of \\({name_tex}(x)\\) is typed in as "
              "{name}(x)^2.  The inverse of \\({name_tex}(x)\\) is written a{name}(x) and not \\({name_tex}^{{-1}}(x)\\) .")


def trig_power_message(name: str) -> str:
    return TRIG_POWER.format(name=name, name_tex="\\" + name)


def _is_op(item, *values) -> bool:
    return item.k == "op" and item.v in values


def trig_powers(items):
    """The nodes that the filter 025 refuses, as (name, first, last) item indices, in the order of their first item."""
    def closer(open_index):
        depth = 0
        for j in range(open_index, len(items)):
            if items[j].k == "op" and items[j].v in _OPEN:
                depth += 1
            elif items[j].k == "op" and items[j].v in _CLOSE:
                depth -= 1
                if depth == 0:
                    return j
        return -1

    def operand_start(end):
        """The first item of the operand that ends at items[end] (a name, a number, a bracket with the name of its call or the operand it
        indexes, and the factorials that follow), or -1."""
        j = end
        while True:
            while j >= 0 and _is_op(items[j], "!", "!!"):
                j -= 1
            if j < 0:
                return -1
            if not (items[j].k == "op" and items[j].v in _CLOSE):
                return j
            depth, opened = 0, j
            while opened >= 0:
                if items[opened].k == "op" and items[opened].v in _CLOSE:
                    depth += 1
                elif items[opened].k == "op" and items[opened].v in _OPEN:
                    depth -= 1
                    if depth == 0:
                        break
                opened -= 1
            if opened < 0:
                return -1
            before = items[opened - 1] if opened > 0 else None
            if before is not None and items[opened].v == "(" and before.k == "name" and before.call:
                return opened - 1
            if before is not None and items[opened].v == "[" and (before.k in ("name", "number") or (before.k == "op" and before.v in _CLOSE)):
                j = opened - 1
                continue
            return opened

    found = []
    for i, item in enumerate(items):
        # 1. sin^2(x): the star that the lexer inserted between a number and a bracket.
        if item.k == "op" and item.v == "(" and item.star == "insert" and i > 0 and items[i - 1].k == "number":
            end = closer(i)
            following = items[end + 1] if 0 <= end + 1 < len(items) else None
            if end < 0 or not (following is None or (following.k == "op" and following.star is None
                                                     and following.v in ("+", "-", "=", "<", ">", "<=", ">=", "#", ",", ")", "]", "}"))):
                continue
            # The left operand: a power chain (a^b^c^2 is a^(b^(c^2))) with the sign of an exponent (a^-b) on the way.
            p, powers, base = i - 1, 0, None
            while True:
                while p > 1 and _is_op(items[p - 1], "-", "+") and _is_op(items[p - 2], "^", "**"):
                    p -= 1
                if p > 1 and _is_op(items[p - 1], "^", "**"):
                    start = operand_start(p - 2)
                    if start < 0:
                        base = None
                        break
                    powers += 1
                    base, p = (start, p - 2, items[p - 1].v), start
                else:
                    break
            if base is None or not powers or base[0] != base[1] or base[2] != "^":
                continue
            name = items[base[0]]
            if (name.k != "name" or name.call or name.v not in stack_data.TRIG_FUNCTIONS
                    or (base[0] > 0 and items[base[0] - 1].v in ("not", "nounnot"))):
                continue
            found.append((name.v, base[0], end))
        # 2. sin^y(x): a power whose exponent is a call.
        if (item.k == "op" and item.v == "^" and i > 0 and items[i - 1].k == "name" and not items[i - 1].call
                and items[i - 1].v in stack_data.TRIG_FUNCTIONS and i + 1 < len(items) and items[i + 1].k == "name" and items[i + 1].call
                and not (i > 1 and items[i - 2].v in ("not", "nounnot"))):
            end = closer(i + 2)
            following = items[end + 1] if 0 <= end + 1 < len(items) else None
            # What follows the call decides whether it is the whole exponent: a power, a factorial, an index or a second call (without a
            # space) goes on with it, and so does a logic word (STACK's tree nests the logic operators under the power).
            if end < 0 or (following is not None and (
                    (following.k == "op" and ((following.v == "(" and following.star != "space")
                                              or (following.star is None and following.v in ("^", "**", "!", "!!", "["))))
                    or (following.k == "name" and following.v in LOGIC_OPERATORS))):
                continue
            found.append((items[i - 1].v, i - 1, end))
    return sorted(found, key=lambda node: node[1])


def fix_items(items, bits: int, no_split=frozenset(), powers=None):
    """STACK's filters that insert stars (stack/cas/parsingrules 402, 403, 406, 407, 410 and the lexer's own), in its
    order."""
    # STACK replaces the arc names (022) before the filters that split names.
    known_functions, known_variables = stack_protected_data.PROTECTED_FUNCTIONS | INVERSE_TRIG_SYNONYMS.keys(), stack_protected_data.PROTECTED_VARIABLES
    # The filters 402, 403 and 406 skip what a trigonometric function and a space have made invalid: the product
    # that starts with the function (sin x^2 is sin*(x^2): up to the end of the product).
    for index, item in enumerate(items):
        if not (item.k == "name" and not item.call and item.v in stack_data.TRIG_FUNCTIONS
                and index + 1 < len(items) and items[index + 1].trig):
            continue
        depth = 0
        for j in range(index, len(items)):
            v = items[j].v
            if j > index and depth == 0 and (v in ("+", "-", "=", ",", ")", "]", "}") or v in LOGIC_OPERATORS):
                break
            if v in _OPEN:
                depth += 1
            elif v in _CLOSE:
                depth -= 1
            items[j].frozen = True
    for index in range(1, len(items)):
        a, b = items[index - 1], items[index]
        if (b.star is None and b.pre == "" and b.v not in LOGIC_OPERATORS and (a.k == "number" or a.v in (")", "]", "}") or (a.k == "name" and not _is_word(a.v) and b.v == "{"))
                and not (a.v in ("]", "}") and b.v == "(")
                and (b.k == "name" or b.v in ("(", "{") or (a.k == "number" and b.v == "[") or (a.v in (")", "]", "}") and b.k == "number"))):
            b.star = "space" if _seen_space(items, index - 1) else "insert"
        # A number, whitespace and a list: the whitespace is a fixed space (3 [1]), as it is before a name.
        if b.star is None and b.pre != "" and a.k == "number" and b.v == "[":
            b.star, b.pre = "space", ""
    # 025: before the filters that split names; what it refuses is skipped by the security check and by the filters 402, 403 and 406.
    for node in trig_powers(items):
        if powers is not None:
            powers.append(node)
        for j in range(node[1], node[2] + 1):
            items[j].skip = items[j].frozen = True
    # 402: a prefix before the name of a known function (xsin(x)).
    index = 0
    while index < len(items):
        item = items[index]
        # An input's allowed word is not split (402: is_allowed_to_call('s', name)); `no_split` holds those that are.
        if item.call and len(item.v) > 1 and item.v not in known_functions and item.v not in no_split and not item.frozen:
            for n in range(len(item.v) - 1, 0, -1):
                suffix = item.v[-n:]
                if suffix not in known_functions:
                    continue
                group = object()
                prefix = item.copy(v=item.v[:len(item.v) - n], call=False, group=group)
                name = _Item("name", suffix, "", "insert", True)
                name.group, name.made, name.skip = group, True, item.skip
                items[index:index + 1] = [prefix, name]
                _mark_call(items, index + 1, group)
                index += 1
                break
        index += 1
    # 403: letters after digits (a2b3 is a2*b3).
    index = 0
    while index < len(items):
        item = items[index]
        if item.k == "name" and not item.call and not _is_word(item.v) and not item.frozen:
            splits, alpha, last = [], True, 0
            for j in range(1, len(item.v)):
                c = item.v[j]
                if alpha and "0" <= c <= "9":
                    alpha = False
                elif not alpha and c.isascii() and c.isalpha():
                    alpha = False
                    splits.append(item.v[last:j])
                    last = j
            splits.append(item.v[last:])
            if len(splits) > 1:
                group = item.group if item.group is not None else object()
                pieces = []
                for n, value in enumerate(splits):
                    if n:
                        piece = _part(value, "insert")
                        piece.group, piece.made, piece.skip = group, True, item.skip
                    else:
                        piece = item.copy(v=value, group=group)
                    pieces.append(piece)
                items[index:index + 1] = pieces
                index += len(splits) - 1
        index += 1
    # 406: a name that the answer also uses as a variable is not a function (x(x+1)).
    used = {item.v for item in items if item.k == "name" and not item.call and not _is_word(item.v)}
    for index, item in enumerate(items):
        if item.call and not item.frozen and item.v in used:
            item.call = False
            items[index + 1].star, items[index + 1].made = "insert", True
            if item.group is None:
                item.group = object()
            _mark_call(items, index, item.group)
    # 407: any other function is a product (f(x) is f*(x)).
    if bits & 16:
        for index, item in enumerate(items):
            if item.call and item.v not in known_functions:
                item.call = False
                items[index + 1].star = "func"
    # 410: names of several letters are products of single letters and known names.
    if bits & 4:
        index = 0
        while index < len(items):
            item = items[index]
            if (item.k == "name" and not item.call and not _is_word(item.v) and len(item.v) >= 2
                    and item.v not in known_variables):
                split = None
                for l in range(len(item.v) - 1, 0, -1):
                    if item.v[:l] not in known_variables:
                        continue
                    rest = item.v[l:]
                    split = False if rest[0] == "_" else (item.v[:l], rest)
                    break
                if split is None:
                    split = False if item.v[0] == "_" or item.v[1] == "_" else (item.v[0], item.v[1:])
                if split:
                    group = item.group if item.group is not None else object()
                    second = _part(split[1], "insert")
                    second.group, second.made, second.skip = group, True, item.skip
                    items[index:index + 1] = [item.copy(v=split[0], group=group), second]
            index += 1
    return items


def _written(items, space_mark: str, offsets=None) -> str:
    text = ""
    for index, item in enumerate(items):
        if index:
            text += item.pre
        if item.star:
            if offsets is not None and ((not offsets["spaces"] or item.trig) if item.star == "space"
                                        else item.star == "insert" and not offsets["stars"] and not item.made):
                offsets["set"].add(len(text))
            text += space_mark if item.star == "space" else "*"
        text += item.v
    return text


def _form_of(text: str) -> str:
    return re.sub(r"[ \t\n\r\f\v]*([-+*/^=,()\[\]{}<>])[ \t\n\r\f\v]*", r"\1", text)


class Fixed:
    """The result of fix_stars: STACK's errors for the stars and spaces its filters insert, the names of the
    trigonometric functions before a space, the starred text, and the products its security check does not look
    inside (`invalid`: offsets of their stars, `ranges`: token ranges)."""
    def __init__(self, errors, trig, text, invalid, ranges):
        self.errors, self.trig, self.text, self.invalid, self.ranges = errors, trig, text, invalid, ranges


def fix_stars(text: str, insertstars: int, no_split=frozenset()):
    """STACK's filters that insert stars and fix spaces, then the mode's verdict on them (S-13). None when the text
    has a character that the grammar's lexer refuses."""
    bits = MODE_BITS[insertstars]
    items = star_items(mark_spaces(text) or text)
    if items is None:
        return None
    # The limits are those of the answer as written; the starred text has up to twice the tokens.
    if not text.strip() or len(text) > MAX_CHARS:
        raise InvalidAnswer("Empty or oversized expression")
    if len(items) > MAX_TOKENS:
        raise InvalidAnswer("Too many tokens")
    # 030: a trigonometric function before a space (not the power of the next operand).
    trig_items = [item for index, item in enumerate(items)
                  if item.k == "name" and not item.call and item.v in stack_data.TRIG_FUNCTIONS
                  and index + 1 < len(items) and items[index + 1].star == "space"
                  and not (index > 0 and items[index - 1].v in ("^", "**"))]
    trig = [item.v for item in trig_items]
    for item in trig_items:
        items[items.index(item) + 1].trig = True
    powers = []
    fix_items(items, bits, no_split, powers)
    errors = []
    if not bits & 1 and any(item.star == "insert" for item in items):
        errors.append(MISSING_STARS.format(cmd=_form_of(_written(items, "*"))))
    if not bits & 2 and any(item.star == "space" for item in items):
        errors.append(SPACES.format(expr=_form_of(_written(items, "_"))))
    offsets = {"spaces": insertstars == 0 or bool(bits & 2), "stars": insertstars == 0 or bool(bits & 1), "set": set()}
    starred = _written(items, "*", offsets)
    groups, token, power_ranges = {}, -1, []
    for item in items:
        token += 2 if item.star else 1
        # The tokens of the products that the filter 025 refused.
        if item.skip:
            power_ranges.append((token, token + 1))
        if item.group is not None:
            first = groups.setdefault(id(item.group), [token - (1 if item.star else 0), token])
            first[1] = token
    ranges = [(a, b + 1) for a, b in groups.values()] if insertstars == 3 else []
    # One message for each name; the filter 025 comes before the filter 030 (a trigonometric function and a space).
    power_messages = [trig_power_message(name) for name in dict.fromkeys(node[0] for node in powers)]
    return Fixed(errors + power_messages + [TRIG_SPACE.format(trig=name + "(...)") for name in trig], trig, starred, offsets["set"],
                 ranges + power_ranges)


def skipped_tokens(fixed: Fixed):
    """The tokens inside the products that STACK has marked invalid, from a parse of the starred text."""
    report = {"invalid": fixed.invalid, "ranges": []}
    try:
        parse(fixed.text, insertstars=1, report=report, _written=True)
    except (InvalidAnswer, ValueError):
        report["ranges"] = []
    skipped = set()
    for start, end in report["ranges"] + list(fixed.ranges):
        skipped.update(range(start, end))
    return skipped


def _readable(name: str, keys, forbidden=frozenset(), allowed=frozenset()) -> bool:
    """Whether a student may read `name` as a variable, given the input's forbidden and allowed words."""
    if name in stack_data.UNREADABLE:
        return False
    if name in allowed:
        return True
    if name in forbidden:
        return False
    if name in stack_data.READABLE:
        return True
    if name in keys:
        return False
    if len(name) <= 2 and name not in _FUNCTION_NAMES:
        return True
    return name[-1:].isdigit()


def _callable(name: str, keys, forbidden=frozenset(), allowed=frozenset()) -> bool:
    """Whether a student may call `name`, given the input's forbidden and allowed words. A function of `FORBIDDEN_FUNCTIONS` is refused
    before anything else, even when it is an allowed word."""
    if name in stack_forbidden_data.FORBIDDEN_FUNCTIONS or name in forbidden:
        return False
    if name in stack_data.CALLABLE:
        return True
    if name in keys:
        return False
    if name in allowed:
        return True
    return name != "In" and len(name) <= 2


def _case_message(name: str, cases, template, allowed=frozenset()):
    # get_case_variants: the spellings of the security map, then the input's allowed words of the same letters; sorted, not unique.
    spellings = sorted(list(cases.get(name.lower(), [])) + [word for word in sorted(allowed) if word.lower() == name.lower()])
    if spellings and name not in spellings:
        return template.format(name=name, lower=", ".join(spellings))
    return None


def identifier_messages(text: str, question_variables, author_names, forbidden=frozenset(), skip=frozenset(), skip_tokens=frozenset(),
                        allowed=frozenset()) -> list[str]:
    """STACK's errors for the identifiers of an answer (998_security), in its
    order: the functions' (In, case), then the variables' (forbidden,
    three letters or more, case). `question_variables` are the names that
    the answer may not read; `author_names` (question and feedback variables,
    S-01) are forbidden. `forbidden` is the set of the input's forbidden words, as
    forbidden.expand_forbidden_words gives it: a function of that set is
    "Forbidden function", a variable of it "Forbidden variable or constant"
    (cassecurity::is_allowed_to_call and is_allowed_to_read). `allowed` is the set of the input's allowed words, as
    forbidden.expand_forbidden_words gives it for them (cassecurity::list_to_map); see _readable and _callable."""
    allowed = frozenset(word for word in allowed if not is_unsafe_word(word))
    try:
        tokens = [(m.lastgroup, m.group(m.lastgroup)) for m in _LEX.finditer(text)]
    except (TypeError, ValueError):
        return []
    functions, variables = [], []
    for index, (kind, value) in enumerate(tokens):
        if kind != "name" or value in LOGIC_OPERATORS or value in {"true", "false"} or index in skip_tokens:
            continue
        call = index + 1 < len(tokens) and tokens[index + 1][1] == "("
        target = functions if call else variables
        if value not in target:
            target.append(value)
    keys = frozenset(question_variables)
    messages = []
    for name in functions:
        if name == "In" and name not in allowed:
            messages.append(BAD_LOG_IN)
            continue
        message = _case_message(name, _FUNCTION_CASES, FUNCTION_CASE, allowed)
        if message:
            messages.append(message)
        elif name in forbidden or (name.lower() not in _AUTHOR_FUNCTIONS and not _callable(name, keys, forbidden, allowed)):
            messages.append(FORBIDDEN_FUNCTION.format(name=name))
    for name in variables:
        before = len(messages)
        if name in skip:
            continue
        if name in stack_data.GLOBALLY_FORBIDDEN:
            messages.append(FORBIDDEN_WORD.format(name=name))
            continue
        parts = [name] if _readable(name, keys, forbidden, allowed) else list(dict.fromkeys(name.split("_")))
        for part in parts:
            if not (_readable(part, keys, forbidden, allowed) or (part != name and _callable(part, keys, forbidden, allowed))):
                messages.append(_case_message(part, _VARIABLE_CASES, VARIABLE_CASE, allowed) or FORBIDDEN_VARIABLE.format(name=part))
            elif len(part) > 1:
                message = _case_message(part, _VARIABLE_CASES, VARIABLE_CASE, allowed)
                if message:
                    messages.append(message)
        if name in author_names and name not in allowed and len(messages) == before:
            # S-01: the names of question and feedback variables are forbidden.
            messages.append(FORBIDDEN_VARIABLE.format(name=name))
    return messages


def operator_messages(tree, text, forbidden) -> list[str]:
    """STACK's "Forbidden operator" errors for the operators of a parsed answer
    that the input forbids (998_security.filter.php, is_allowed_as_operator).

    STACK lists first the structural operators that the answer contains: `,` when
    a call, list or set has more than one item; `(` and `)` for a call or a
    bracketed group; `[` and `]` for a list or an index; `{` and `}` for a set.
    The operators of the answer follow, each once, in the order of the answer."""
    if not forbidden:
        return []
    found = []
    # Every parenthesis of a valid answer opens a call or a bracketed group, which STACK counts alike.
    commas, parentheses, brackets, braces = False, "(" in text, False, False

    def visit(node):
        nonlocal commas, brackets, braces
        operator = None
        if node.kind in ("binary", "unary", "logical"):
            operator = "^" if node.value == "**" else node.value
        elif node.kind == "equation":
            operator = "="
        if operator is not None and operator not in found:
            found.append(operator)
        if node.kind in ("list", "index"):
            brackets = True
        if node.kind == "set":
            braces = True
        if node.kind in ("call", "list", "set") and len(node.children) > 1:
            commas = True
        for child in node.children:
            visit(child)

    visit(tree)
    structural = ([","] if commas else []) + (["(", ")"] if parentheses else []) \
        + (["[", "]"] if brackets else []) + (["{", "}"] if braces else [])
    return [FORBIDDEN_OPERATOR.format(name=operator) for operator in structural + found if operator in forbidden]


# ---- The accuracy options of a numerical input (mindp, maxdp, minsf, maxsf, intnum, floatnum, rationalnum, realnum): STACK's
# stack_ast_container_silent::get_decimal_digits and is_int, and inputbase::validation_display. They look at the answer as it was
# typed (the parsed answer, not its value). The native engine's question-engine.js has the same port; tests/stack/test_numerical_options.py
# and tests/native/test_php_parity_inputs.py compare both with STACK's own output.

def plain_text(node) -> str:
    """The text of a node as STACK prints it: no spaces, nothing but the characters of the answer."""
    child = lambda i: plain_text(node.children[i])
    if node.kind in ("number", "name", "boolean"):
        return node.value
    if node.kind == "unary":
        return node.value + child(0)
    if node.kind == "binary":
        return child(0) + ("^" if node.value == "**" else node.value) + child(1)
    if node.kind == "call":
        return node.value + "(" + ",".join(plain_text(c) for c in node.children) + ")"
    if node.kind == "list":
        return "[" + ",".join(plain_text(c) for c in node.children) + "]"
    if node.kind == "set":
        return "{" + ",".join(plain_text(c) for c in node.children) + "}"
    if node.kind == "index":
        return child(0) + "[" + child(1) + "]"
    if node.kind == "equation":
        return child(0) + "=" + child(1)
    if node.kind == "logical":
        return node.value + " " + child(0) if len(node.children) == 1 else child(0) + " " + node.value + " " + child(1)
    return ""


def decimal_digits(tree) -> dict:
    """get_decimal_digits: the decimal places and the bounds of the significant figures of the first numerical part."""
    root = tree
    while True:
        if root.kind == "unary" and len(root.children) == 1:
            root = root.children[0]
        elif root.kind == "binary" and root.value in ("*", "/"):
            root = root.children[0]
        else:
            break
    leading = indefinite = trailing = meaningful = places = 0
    front, scientific = True, False
    for c in plain_text(root):
        if not front and c.isascii() and c.isdigit():
            places += 1
        if c.lower() == "e":
            if meaningful + leading + indefinite > 0:
                scientific = True
            else:
                continue
        if c == "0":
            if meaningful == 0:
                leading += 1
            elif front:
                indefinite += 1
            elif meaningful > 0:
                meaningful += 1 + indefinite + trailing
                indefinite = trailing = 0
            else:
                trailing += 1
        elif c in "-+" and meaningful == 0:
            continue
        elif c == "." and front:
            front = False
            meaningful += indefinite
            indefinite = leading = 0
        elif c.isascii() and c.isdigit():
            meaningful += indefinite + 1
            indefinite = 0
        elif meaningful + leading + indefinite > 0:
            break
    digits = {"decimalplaces": places}
    if meaningful == 0:
        digits["lowerbound"] = digits["upperbound"] = max(1, leading)
    elif not front:
        digits["lowerbound"] = digits["upperbound"] = meaningful
    else:
        digits["lowerbound"], digits["upperbound"] = meaningful, meaningful + indefinite
    return digits


_NUMBER_TEXT = re.compile(r"\s*[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\s*", re.ASCII)


def is_integer_answer(text: str) -> bool:
    """is_int: the answer, as typed, is an integer with an optional sign."""
    return re.fullmatch(r"\s*[+-]?\s*[0-9]+\s*", text, re.ASCII) is not None


def _truthy(value) -> bool:
    """PHP's truth of an option text: false, '' and '0' are false."""
    return value is not False and value not in ("", "0") and value is not None


def _php_number(value):
    return float(value) if isinstance(value, str) and _NUMBER_TEXT.fullmatch(value) else None


def _loose_equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return _truthy(a) == _truthy(b)
    return _php_number(a) is not None and _php_number(a) == _php_number(b)


def numerical_messages(options: dict, digits: dict, is_int: bool, flags: dict, valid: bool = True) -> list[str]:
    """The messages of the accuracy options for an answer that is valid so far, in the order of validation_display. `options`
    holds STACK's option texts (a flag is True, a number is its text); `flags` the Maxima results 'float', 'rational', 'real'."""
    messages = []
    if _truthy(options.get("floatnum")) and flags.get("float") == "false":
        messages.append("This input expects a floating point number.")
    if _truthy(options.get("intnum")) and not is_int:
        messages.append("This input expects an explicit integer.")
    mindp, maxdp, minsf, maxsf = (options.get(name, False) for name in ("mindp", "maxdp", "minsf", "maxsf"))
    if any(_truthy(value) for value in (mindp, maxdp, minsf, maxsf)):
        less = lambda n, value: _php_number(value) is not None and n < _php_number(value)
        more = lambda n, value: _php_number(value) is not None and n > _php_number(value)
        checked = False
        if not isinstance(mindp, bool) and not isinstance(maxdp, bool) and _loose_equal(mindp, maxdp):
            checked = True
            if less(digits["decimalplaces"], mindp) or more(digits["decimalplaces"], maxdp):
                messages.append(f"You must supply exactly \\( {mindp} \\) decimal places.")
        # STACK's second test reads minsf twice (the PHP source compares minsf with itself, then minsf with maxsf).
        if not isinstance(minsf, bool) and _loose_equal(minsf, maxsf):
            checked = True
            if less(digits["upperbound"], minsf) or more(digits["lowerbound"], maxsf):
                messages.append(f"You must supply exactly \\( {minsf} \\) significant figures.")
        if not checked and not isinstance(mindp, bool) and less(digits["decimalplaces"], mindp):
            messages.append(f"You must supply at least \\( {mindp} \\) decimal places.")
        if not checked and not isinstance(maxdp, bool) and more(digits["decimalplaces"], maxdp):
            messages.append(f"You must supply at most \\( {maxdp} \\) decimal places.")
        if not checked and not isinstance(minsf, bool) and less(digits["upperbound"], minsf):
            messages.append(f"You must supply at least \\( {minsf} \\) significant figures.")
        if not checked and not isinstance(maxsf, bool) and more(digits["lowerbound"], maxsf):
            messages.append(f"You must supply at most \\( {maxsf} \\) significant figures.")
    if _truthy(options.get("rationalnum")) and flags.get("rational") == "false":
        messages.append("This input expects a fraction or rational number.")
    if _truthy(options.get("realnum")) and valid and not messages and flags.get("real") != "true":
        messages.append("This input expects a real number.")
    return messages
