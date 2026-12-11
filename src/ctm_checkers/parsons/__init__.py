"""Drag-and-drop answers (STACK's Parsons, matching and grouping inputs) for
math-exercise and the STACK engine: the strict reader of the learner's JSON,
the ports of STACK's proof and matching functions, and the checker of
math-exercise's drag-and-drop input. Standard library only, so it is in the
base wheel. Names load their module when first used (PEP 562)."""

_EXPORTS = {
    'read_answer': 'answer', 'strict_parse': 'answer', 'AnswerError': 'answer', 'LIMITS': 'answer',
    'Proof': 'proof', 'NULLPROOF': 'proof', 'proof': 'proof', 'proofp': 'proof', 'proof_validatep': 'proof', 'proof_commutep': 'proof',
    'proof_flatten': 'proof', 'proof_normal': 'proof', 'proof_keys_sub': 'proof', 'proof_keys_int': 'proof',
    'proof_alternatives': 'proof', 'proof_assessment': 'proof', 'proof_assessment_dag': 'proof',
    'damerau_levenshtein': 'proof', 'maxima_cmp': 'proof', 'maxima_sorted': 'proof', 'maxima_set': 'proof',
    'parsons_answer': 'match', 'match_answer': 'match', 'group_answer': 'match', 'parsons_decode': 'match',
    'match_decode': 'match', 'parsons_encode': 'match', 'match_encode': 'match', 'hash_keys_array': 'match',
    'base64_encode': 'match', 'base64_decode': 'match', 'match_transpose': 'match',
    'match_column_set': 'match', 'match_row_set': 'match', 'match_set_column': 'match', 'match_set_row': 'match',
    'check': 'check', 'parse_proof': 'syntax',
}

__all__ = sorted(_EXPORTS)


def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module
    value = getattr(import_module('.' + module, __name__), name)
    globals()[name] = value
    return value
