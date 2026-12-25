"""The teacher's `forbid-calls` (the request field forbid_calls): functions that an answer must not call, such as `diff` and
`integrate` in an exercise that asks the student to differentiate or integrate. Without it SymPy carries out the call, and
diff(x^2, x) is the same as the key 2*x.

The learner's text is tokenized as the parser reads it, never evaluated. A name is a call when the parse's namespace defines
it (SymPy's functions and classes, Python's builtins) and it is not a variable of the exercise: in mathematical input such a
name is always applied, with brackets (diff(x^2, x)) or without (`diff x^2` is read as diff(x^2)). A name the namespace does
not define is a symbol or an unknown function, so a listed name that is not a function never matches."""

# The spellings of one operation: forbidding one forbids them all. SymPy keeps the class unevaluated (Derivative(x^2, x)),
# and the comparison with the key would evaluate it.
_SPELLINGS = (
    frozenset(("diff", "Derivative", "idiff", "differentiate_finite")),
    frozenset(("integrate", "Integral", "line_integrate")),
    frozenset(("limit", "Limit", "limit_seq")),
    frozenset(("sum", "summation", "Sum")),
    frozenset(("product", "Product")),
    frozenset(("log", "ln", "lg", "log_10")),
    frozenset(("csc", "cosec")),
    frozenset(("Matrix", "matrix")),
    frozenset(("root", "sqrt")),
)


def forbidden_calls(value):
    """The names of forbid_calls, in order and without repeats: a text of names separated by commas ("diff, integrate") or a
    list of names; None or "" is none. Anything else, or an entry that is not a name, raises ValueError with the message
    that the teacher reads."""
    if value is None:
        return ()
    if isinstance(value, str):
        entries = value.split(",")
    elif isinstance(value, (list, tuple)) and all(isinstance(entry, str) for entry in value):
        entries = list(value)
    else:
        raise ValueError("forbid-calls: write the names of functions separated by commas, for example 'diff, integrate'")
    names = []
    for entry in entries:
        name = entry.strip()
        if not name:
            continue
        if not name.isidentifier():
            raise ValueError("forbid-calls: '%s' is not the name of a function; write names such as diff, integrate" % name)
        if name not in names:
            names.append(name)
    return tuple(names)


def _spellings(name):
    return next((group for group in _SPELLINGS if name in group), frozenset((name,)))


def forbidden_call(text, names, variables=()):
    """The listed name (one of `names`, as the teacher wrote it) of the first call in the learner's text to a function that
    `names` forbids, or None. `variables` are the exercise's variables: a variable named like a function is no call."""
    import io
    import tokenize
    import builtins
    import sympy
    from .inputs import _namespace_names
    if not names:
        return None
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(str(text).strip()).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError, ValueError):
        return None         # text that does not tokenize is refused by admission and does not parse
    namespace = _namespace_names()
    declared = set(variables)
    for token in tokens:
        if token.type != tokenize.NAME or token.string in declared:
            continue
        if token.string not in namespace and token.string not in ('lg', 'log_10', 'cosec', 'matrix'):
            continue
        if token.string in namespace and not callable(getattr(sympy, token.string, getattr(builtins, token.string, None))):
            continue
        for name in names:
            if token.string in _spellings(name):
                return name
    return None
