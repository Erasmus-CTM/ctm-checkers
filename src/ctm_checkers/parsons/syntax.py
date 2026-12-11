"""The author's notation of an answer (math-exercise's `#| answer:`).

    [a, b, c]                       a proof: the keys in order
    [a, iff([b, c], [d, e]), f]     nested proofs: the call's name is the type
    cases(g, [h], [i])              proof_cases: g justifies the cases, which may swap
    c(b, c)                         proof_c: the parts may come in any order
    opt(b)                          proof_opt: the step may be left out
    goal(b, c, g)                   proof_goal: the last part is the goal
    ind(b, [c], [d], e)             proof_ind: first, two cases that may swap, last
    {Even: [a, c], Odd: [b]}        a grouping or matching: the keys of each column, top down
    [[a, b, c], [a, d, c]]          chains of a dependency graph (see proof_assessment_dag)

A key is letters, digits and _ . : - (or text in "double" or 'single' quotes);
a name followed by "(" is a call, which is one of proof, c, opt, iff, cases,
goal, ind (each also with the prefix proof_). `-` alone is an empty cell of a
matching. Nothing is evaluated: this is a small reader of the notation, with
bounds on depth and size.
"""
from .proof import Proof, PROOF_TYPES

MAX_DEPTH = 8
MAX_CHARS = 20000
MAX_NODES = 2000
_KEY_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.:-")
_CALLS = {"proof": "proof", "c": "proof_c", "opt": "proof_opt", "iff": "proof_iff", "cases": "proof_cases",
          "goal": "proof_goal", "ind": "proof_ind"}
_CALLS.update({name: name for name in PROOF_TYPES})


class Cell:
    """An empty cell of a matching (`-`)."""


EMPTY = Cell()


class _Reader:
    def __init__(self, text):
        if not isinstance(text, str):
            raise ValueError("answer: the notation must be text")
        if len(text) > MAX_CHARS:
            raise ValueError("answer: the notation is too long")
        self.text, self.pos, self.nodes = text, 0, 0

    def space(self):
        while self.pos < len(self.text) and self.text[self.pos] in " \t\r\n":
            self.pos += 1

    def peek(self):
        self.space()
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def take(self, ch):
        if self.peek() != ch:
            raise ValueError("answer: expected %r at position %d" % (ch, self.pos + 1))
        self.pos += 1

    def name(self, colon=True):
        self.space()
        c = self.text[self.pos] if self.pos < len(self.text) else ""
        if c in ("'", '"'):
            end = self.text.find(c, self.pos + 1)
            if end < 0:
                raise ValueError("answer: a quote is not closed")
            word = self.text[self.pos + 1:end]
            self.pos = end + 1
            if not word or len(word) > 200:
                raise ValueError("answer: a quoted key must have 1 to 200 characters")
            return word, True
        start = self.pos
        while self.pos < len(self.text) and self.text[self.pos] in _KEY_CHARS and (colon or self.text[self.pos] != ":"):
            self.pos += 1
        if start == self.pos:
            raise ValueError("answer: unexpected %r at position %d" % (self.text[self.pos:self.pos + 1] or "end", self.pos + 1))
        word = self.text[start:self.pos]
        if len(word) > 200:
            raise ValueError("answer: a key is too long")
        return word, False

    def count(self):
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise ValueError("answer: the notation has too many parts")

    def items(self, close, depth):
        out = []
        if self.peek() == close:
            self.pos += 1
            return out
        while True:
            out.append(self.expr(depth + 1))
            c = self.peek()
            self.pos += 1
            if c == close:
                return out
            if c != ",":
                raise ValueError("answer: expected a comma or %r at position %d" % (close, self.pos))

    def expr(self, depth):
        if depth > MAX_DEPTH:
            raise ValueError("answer: nested too deeply")
        self.count()
        c = self.peek()
        if c == "[":
            self.pos += 1
            return Proof("proof", tuple(self.items("]", depth)))
        word, quoted = self.name()
        if not quoted and self.peek() == "(":
            if word not in _CALLS:
                raise ValueError("answer: %r is not a kind of proof (use one of %s)" % (word, ", ".join(sorted(_CALLS))))
            self.pos += 1
            return Proof(_CALLS[word], tuple(self.items(")", depth)))
        if not quoted and word == "-":
            return EMPTY
        return word

    def end(self):
        if self.peek() != "":
            raise ValueError("answer: unexpected text at position %d" % (self.pos + 1))


def parse_proof(text):
    """`[a, b]` or a call -> a proof tree (Proof / str). A bare `a, b, c` is a proof."""
    r = _Reader(text)
    if r.peek() == "":
        raise ValueError("answer: the notation is empty")
    first = r.expr(0)
    if r.peek() == ",":
        items = [first]
        while r.peek() == ",":
            r.pos += 1
            items.append(r.expr(1))
        first = Proof("proof", tuple(items))
    r.end()
    if isinstance(first, str):
        first = Proof("proof", (first,))
    if isinstance(first, Cell):
        raise ValueError("answer: - is only an empty cell of a matching")
    return first


def tree_keys(tree):
    """Every key of the tree, in order (with repeats)."""
    out = []

    def walk(t):
        if isinstance(t, Proof):
            for a in t.args:
                walk(a)
        elif isinstance(t, str):
            out.append(t)
    walk(tree)
    return out


def parse_chains(text):
    """`[[a, b, c], [a, d, c]]` -> [[a, b, c], [a, d, c]] (each chain a list of keys)."""
    tree = parse_proof(text)
    chains = []
    # A single chain [a, b, c] is one chain; a list of lists is several.
    if tree.args and all(isinstance(a, Proof) for a in tree.args):
        for a in tree.args:
            if not all(isinstance(k, str) for k in a.args):
                raise ValueError("answer: a chain holds keys only")
            chains.append(list(a.args))
    elif all(isinstance(a, str) for a in tree.args):
        chains.append(list(tree.args))
    else:
        raise ValueError("answer: dependencies are a list of chains of keys")
    return chains


def parse_mapping(text):
    """`{Even: [a, c], Odd: [b]}` -> [("Even", [a, c]), ("Odd", [b])] in the order written;
    a cell `-` is EMPTY."""
    r = _Reader(text)
    r.take("{")
    out = []
    if r.peek() == "}":
        r.pos += 1
    else:
        while True:
            name, _ = r.name(colon=False)
            r.take(":")
            r.take("[")
            cells = r.items("]", 1)
            if not all(isinstance(c, (str, Cell)) for c in cells):
                raise ValueError("answer: a column holds keys only")
            if any(name == n for n, _ in out):
                raise ValueError("answer: the column %r is given twice" % name)
            out.append((name, cells))
            c = r.peek()
            r.pos += 1
            if c == "}":
                break
            if c != ",":
                raise ValueError("answer: expected a comma or } at position %d" % r.pos)
    r.end()
    return out
