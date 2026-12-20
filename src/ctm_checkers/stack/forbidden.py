# SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later
"""The forbidden words of a STACK input, as STACK reads them.

An input's "forbidden words" is a comma separated list. STACK turns it into a
set of exact, case sensitive identifiers (stack_cas_security::list_to_map in
stack/cas/cassecurity.class.php, commit 3338304): an item that names a keyword
list (`[[BASIC-ALGEBRA]]`, `[[BASIC-TRIG]]`, `[[BASIC-CALCULUS]]`,
`[[BASIC-MATRIX]]`, in any case) stands for the functions of that list, and an
identifier also forbids its noun form and its aliases (`int` forbids `integrate`
and `nounint`; `pi` forbids `%pi`). The set is consulted for function names,
variable names and operators of the student's answer
(is_allowed_to_call, is_allowed_to_read, is_allowed_as_operator). The operators include
`(` `)`, `[` `]`, `{` `}` and `,`, which student_input.operator_messages and admission.js add for
the calls, groups, lists, sets and indexes of the answer (998_security.filter.php).

The keyword lists and the alias table are STACK's data, copied here by hand
(the alias table holds the entries of stack/cas/security-map.json that have
one of the features nounfunction, aliasfunction, aliasfunctions, aliasvariable
or aliasvariables); the quirks are STACK's too (`' diag_matrix'` has a leading
space in the pinned list, `\\,` becomes the item `COMMA_TAG`).

Copyright of STACK: the University of Edinburgh (Chris Sangwin and others),
Aalto University and the other contributors named in STACK's
doc/en/About/Credits.md. STACK states its licence as GPL version 3 or (at your
option) any later version. This module is part of ctm-checkers and carries
STACK's work. It is licensed AGPL-3.0-or-later AND GPL-3.0-or-later: the terms
of both licences apply (LICENSE, and STACK's licence text in the STACK wheel,
GPL-3.0-STACK.txt). NOTICE lists the STACK files it comes from.
"""

from __future__ import annotations

KEYWORD_LISTS = {
    '[[basic-algebra]]': (
        'coeff', 'conjugate', 'cspline', 'disjoin', 'divisors', 'ev', 'eliminate', 'equiv_classes', 'expand',
        'expandwrt', 'facsum', 'factor', 'find_root', 'fullratsimp', 'gcd', 'gfactor', 'imagpart', 'intersection',
        'lcm', 'logcontract', 'logexpand', 'member', 'nroots', 'nthroot', 'numer', 'partfrac', 'polarform',
        'polartorect', 'ratexpand', 'ratsimp', 'realpart', 'round', 'radcan', 'num', 'denom', 'solve', 'allroots',
        'simp', 'setdifference', 'sort', 'subst', 'trigexpand', 'trigexpandplus', 'trigexpandtimes', 'triginverses',
        'trigrat', 'trigreduce', 'trigsign', 'trigsimp', 'truncate', 'decimalplaces', 'simplify',
    ),
    '[[basic-trig]]': (
        'sin', 'cos', 'tan', 'sec', 'csc', 'cot', 'asin', 'acos', 'atan', 'asec', 'acsc', 'acot', 'atan2',
        'sinh', 'cosh', 'tanh', 'sech', 'csch', 'coth', 'asinh', 'acosh', 'atanh', 'asech', 'acsch', 'acoth',
    ),
    '[[basic-calculus]]': (
        'defint', 'diff', 'int', 'integrate', 'limit', 'partial', 'desolve', 'express', 'taylor',
    ),
    '[[basic-matrix]]': (
        'addmatrices', 'adjoin', 'augcoefmatrix', 'blockmatrixp', 'charpoly', 'coefmatrix', 'col', 'columnop',
        'columnspace', 'columnswap', 'covect', 'ctranspose', 'determinant', ' diag_matrix', 'diagmatrix',
        'dotproduct', 'echelon', 'eigenvalues', 'eigenvectors', 'eivals', 'eivects', 'ematrix', 'invert',
        'matrix_element_add', 'matrix_element_mult', 'matrix_element_transpose', 'nullspace', 'resultant', 'rowop',
        'rowswap', 'transpose',
    ),
}

# security-map.json: identifier -> (nounfunction, aliasfunction, aliasfunctions, aliasvariable, aliasvariables)
_ALIASES = {
    '%pi': (None, None, (), None, ('pi', 'π')),
    'diff': ('noundiff', None, (), None, ()),
    'int': ('nounint', None, ('integrate',), None, ()),
    'integrate': ('nounint', 'int', (), None, ()),
    'intersect': ('%intersection', None, (), None, ()),
    'intersection': ('%intersection', None, (), None, ()),
    'limit': ('nounlimit', None, (), None, ()),
    'pi': (None, None, (), '%pi', ()),
    'root': ("'root", None, (), None, ()),
    'union': ('%union', None, (), None, ()),
    'π': (None, None, (), '%pi', ()),
}


def split_items(text) -> list[str]:
    """The items of a forbidden-words text, as list_to_map reads them: an
    escaped comma is the text COMMA_TAG, the rest is split at commas, trimmed,
    and empty items dropped. Items are not otherwise changed."""
    items = str(text or '').replace('\\,', 'COMMA_TAG').split(',')
    return [item.strip() for item in items if item.strip()]


def expand_forbidden_words(items) -> list[str]:
    """The sorted identifiers that the items forbid (list_to_map's keys).

    `items` is the text or the list that `split_items` gives. The result is a
    list of exact, case sensitive identifiers."""
    if isinstance(items, str):
        items = split_items(items)
    result = {}
    for item in items:
        item = str(item).strip()
        if not item:
            continue
        if item in KEYWORD_LISTS:
            result.update(dict.fromkeys(KEYWORD_LISTS[item], True))
            continue
        if item.lower() in KEYWORD_LISTS:
            result.update(dict.fromkeys(KEYWORD_LISTS[item.lower()], True))
            continue
        result[',' if item == 'COMMA_TAG' else item] = True
        noun, alias, aliases, variable, variables = _ALIASES.get(item, (None, None, (), None, ()))
        if noun is not None:
            result[noun] = True
        if alias is not None:
            result[alias] = True
            for key in _ALIASES.get(alias, (None, None, (), None, ()))[2]:
                result[key] = True
        result.update(dict.fromkeys(aliases, True))
        if variable is not None:
            result[variable] = True
            result.update(dict.fromkeys(_ALIASES.get(variable, (None, None, (), None, ()))[4], True))
        result.update(dict.fromkeys(variables, True))
    return sorted(result)


def unsafe_allowed_words(items) -> list[str]:
    """The words of an input's allowed words that the native engine refuses to unlock (unsafe_words.is_unsafe_word), as written.

    A keyword list ([[basic-algebra]] and the like) is not refused: admission ignores its unsafe members. A word that an author writes
    is refused, together with the words that it stands for."""
    from .unsafe_words import is_unsafe_word
    if isinstance(items, str):
        items = split_items(items)
    return [item for item in items if str(item).strip() not in KEYWORD_LISTS and str(item).strip().lower() not in KEYWORD_LISTS
            and any(is_unsafe_word(word) for word in expand_forbidden_words([item]))]
