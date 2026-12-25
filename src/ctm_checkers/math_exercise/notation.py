"""Additional input spellings shared by the ordinary and generated math fields."""
import io
from token import NAME, NUMBER, OP
import tokenize

# The engineering spelling is a course convention, separate from STACK's i.
ENGINEERING_UNIT = 'j'  # Set to None to leave j undeclared.
IMAGINARY = ('i', ENGINEERING_UNIT) if ENGINEERING_UNIT else ('i',)
_CALLS = {'lg', 'log_10', 'cosec', 'root', 'matrix'}
_BINDERS = {'Sum', 'Product', 'Integral', 'Limit', 'summation', 'product', 'integrate', 'limit'}


def set_body(text, variables):
    """Unwrap just one whole set. Commas inside elements still belong to those elements."""
    text = text.strip()
    if text.startswith('{') and text.endswith('}'):
        return text[1:-1]
    if text.startswith('set(') and text.endswith(')') and 'set' not in variables.replace(',', ' ').split():
        return text[4:-1]
    return text


def notation(tokens, local_dict, global_dict):
    """SymPy transformation before number and implicit product handling.

    Work on whole tokens. A number such as 2e-3 has already been recognized.
    Track the parentheses of a call so nested commas never count as its own.
    """
    from sympy import Symbol
    result, frames = [], []
    for kind, value in tokens:
        if kind == NUMBER and ENGINEERING_UNIT and value.endswith(ENGINEERING_UNIT):
            # Python tokenizes 2j as one number even if j denotes a variable.
            result.extend([(NUMBER, value[:-1]), (OP, '*'), (NAME, ENGINEERING_UNIT)])
            continue
        if kind == NAME and value in ('e', 'i', 'pi') and result and result[-1][1] == '%':
            if len(result) == 1 or result[-2][0] == OP and result[-2][1] not in (')', ']', '}'):
                result.pop()  # Prefix only. Keep a % b as remainder.
        if kind == OP:
            if value in ('(', '[', '{'):
                name = result[-1][1] if result and value == '(' and result[-1][0] == NAME else None
                frames.append((name, len(result), []))
            elif value == ',' and frames:
                frames[-1][2].append(len(result))
            elif value in (')', ']', '}') and frames:
                name, start, commas = frames.pop()
                if name in _CALLS and not isinstance(local_dict.get(name), Symbol):
                    if name in ('lg', 'log_10'):
                        result[start - 1] = (NAME, 'log')
                        if not commas:
                            result.extend([(OP, ','), (NUMBER, '10')])
                    elif name == 'cosec':
                        result[start - 1] = (NAME, 'csc')
                    elif name == 'root' and not commas:
                        result[start - 1] = (NAME, 'sqrt')
                    elif name == 'matrix':
                        result[start - 1] = (NAME, 'Matrix')
                        result.insert(start + 1, (OP, '['))
                        result.append((OP, ']'))
                elif name in _BINDERS and commas:
                    # A locally bound index in Sum(i, (i, 1, n)) is a variable
                    # only in that call, even if a free i elsewhere means I.
                    for comma in commas[:1] if name in ('Limit', 'limit') else commas:
                        pos = comma + 1
                        if pos < len(result) and result[pos][1] == '(':
                            pos += 1
                        if pos >= len(result) or result[pos][0] != NAME:
                            continue
                        index = result[pos][1]
                        if index not in ('e', *IMAGINARY) or isinstance(local_dict.get(index), Symbol):
                            continue
                        alias = '__ctm_index_' + index
                        local_dict[alias] = Symbol(index)
                        result[pos] = (NAME, alias)
                        for k in range(start + 1, commas[0]):
                            if result[k] == (NAME, index):
                                result[k] = (NAME, alias)
        result.append((kind, value))
    return result


def generated_text(text, local):
    """Use the same aliases before the bounded generated-expression interpreter."""
    try:
        tokens = [(t.type, t.string) for t in tokenize.generate_tokens(io.StringIO(text.strip()).readline)]
        result = []
        for kind, value in notation(tokens, dict(local), {}):
            # The generated-key interpreter has no implicit products of its own.
            # Keep declared names and the Greek letter xi intact, as SymPy does.
            if kind == NAME and value not in local and value != 'xi' and len(value) == 2 \
                    and value[0] in local and value[1] in ('e', 'E', 'I', *IMAGINARY):
                result.extend([(NAME, value[0]), (OP, '*')])
                value = value[1]
            if kind == NAME and value in ('e', 'E', 'I', *IMAGINARY) and result and result[-1][0] == NUMBER:
                result.append((OP, '*'))
            result.append((kind, value))
        return tokenize.untokenize(result).strip()
    except (tokenize.TokenError, IndentationError, ValueError):
        raise ValueError('Unsupported generated mathematics') from None
