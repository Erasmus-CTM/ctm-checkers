"""Hints for a wrong answer that SymPy read in another way than the student meant. They change no grade: a wrong answer stays
wrong, with a field `hint` that the page turns into a sentence in the student's language (ctm-libs' math-exercise catalogue):

- `"hint": "missing-times", "name": "xsin"`: the answer has a name that is a variable of the exercise joined to a function
  (`xsin(x)`, `tcos(t)`, `xexp(x)`) or to another variable that SymPy does not split off (`x_1x_2`, `rtheta`). SymPy reads
  `xsin(x)` as x*s*i*n*x. `name` is the name as the student typed it.

A name that the key itself has gives no hint (the teacher meant it). The text is
tokenized as the parser reads it, never evaluated."""
import unicodedata

# The functions a student writes, so that a variable typed in front of one without * is seen (x*sin(x) typed as xsin(x)).
FUNCTIONS = frozenset((
    'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'asin', 'acos', 'atan', 'acot', 'asec', 'acsc',
    'sinh', 'cosh', 'tanh', 'coth', 'asinh', 'acosh', 'atanh', 'acoth',
    'exp', 'log', 'ln', 'sqrt', 'cbrt', 'root', 'Abs', 'abs'))


def _names(text):
    """The names in the text, in order, or None when it does not tokenize."""
    import io
    import tokenize
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(str(text).strip()).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError, ValueError):
        return None
    return [token.string for token in tokens if token.type == tokenize.NAME]


def _splits(name):
    """True if SymPy's parse splits the unknown name into its characters (x*y for xy): no underscore, not the name of a Greek letter."""
    if '_' in name or len(name) < 2:
        return False
    try:
        unicodedata.lookup('GREEK SMALL LETTER ' + name)
        return False
    except KeyError:
        return True


def _missing_times(name, declared):
    """True if the unknown name is a variable joined to a function (xsin) or to another variable, where SymPy does not read the
    two as a product: it splits a name only into single characters, so xy is x*y for the variables x and y, but x_1x_2 and
    rtheta are not the products of their variables."""
    if _splits(name) and all(char in declared for char in name):
        return False
    for cut in range(1, len(name)):
        head, tail = name[:cut], name[cut:]
        if head in declared and (tail in FUNCTIONS or tail in declared):
            return True
    return False


def hint(student, correct, variables):
    """Explain a missing multiplication sign only on a name absent from the key."""
    from .inputs import _namespace_names
    from .parsing import parse_vars
    declared = set(parse_vars(variables)[0])
    namespace = _namespace_names()
    key_names = set(_names(correct) or ())
    for name in _names(student) or ():
        if name in declared or name in namespace:
            continue
        if _missing_times(name, declared):
            if name in key_names:
                return {}
            return {"hint": "missing-times", "name": name}
    return {}
