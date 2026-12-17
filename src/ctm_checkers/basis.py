"""Basis assessment for the `#| checker:` namespace of math-exercise.

`assess_basis` here gives the score and the status of every vector exactly as
`ctm_checkers.matrix.assess_basis` does (it calls it), and writes feedback that
names the rows or columns it means ("Columns 1 and 3 ..."), so that a student
does not have to tell colours apart. The STACK `basis` predicate keeps the
wording of `ctm_checkers.matrix.assess_basis`; its feedback changes in a
separate change, because STACK's and math-exercise's golden rows do not change
in one pull request.
"""
from sympy import Matrix

from .matrix import _bare_noun
from .matrix import assess_basis as _scored_basis


def _names(singular, numbers, capital=True):
    """'Column 2', 'Columns 2 and 4' or 'Columns 1, 2 and 4' (numbers counted from 1)."""
    labels = [str(number) for number in numbers]
    if not labels:
        return ""
    noun = singular.capitalize() if capital else singular
    if len(labels) == 1:
        return f"{noun} {labels[0]}"
    return f"{noun}s {', '.join(labels[:-1])} and {labels[-1]}"


def _entries(number):
    return f"{number} entry" if number == 1 else f"{number} entries"


def assess_basis(matrix, *, axis, target_dimension, belongs, name, space_name="space", vector_length=None):
    """Assess a row- or column-basis submission without privileging vector order.

    ``belongs(vector)`` decides only whether a nonzero vector belongs to the
    target space.  This helper owns rank, dependence, scoring, assessment
    statuses, and standard feedback so individual checkers do not duplicate them.
    The feedback names the rows or columns it means. ``vector_length``, when
    given, is the number of entries every vector needs; a vector of another
    size is wrong, and the feedback then says what size is needed.
    """
    if axis not in ("rows", "columns"):
        raise ValueError("Basis assessment axis must be rows or columns")

    def size(vector):
        return vector.shape[0] if axis == "columns" else vector.shape[1]

    def has_wrong_size(vector):
        return vector_length is not None and size(vector) != int(vector_length)

    result = _scored_basis(matrix, axis=axis, target_dimension=target_dimension,
                           belongs=lambda vector: not has_wrong_size(vector) and belongs(vector),
                           name=name, space_name=space_name)
    statuses = result["assessment"][name][axis]
    count = len(statuses)
    if not result["feedback"] or count == 0 or int(target_dimension) < 0:
        return result
    if int(target_dimension) == 0:
        return result  # the trivial space: "Remove every column." names no single one

    # What the feedback needs: which vectors are outside, which are valid, and the rank of the valid ones.
    singular = "row" if axis == "rows" else "column"
    plural = singular + "s"
    vectors = [matrix[i, :] for i in range(count)] if axis == "rows" else [matrix[:, i] for i in range(count)]
    invalid = [i + 1 for i, status in enumerate(statuses) if status == "incorrect"]
    valid = [i + 1 for i, status in enumerate(statuses) if status != "incorrect"]
    dependent = any(status == "dependent" for status in statuses)
    space = _bare_noun(space_name)
    target_dimension = int(target_dimension)

    def rank_of_valid():
        # Only the dependent cases need the rank: an independent family has rank len(valid).
        if not valid:
            return 0
        family = [vectors[i - 1] for i in valid]
        return int((Matrix.vstack(*family) if axis == "rows" else Matrix.hstack(*family)).rank())

    def problems():
        zero = [i for i in invalid if all(entry == 0 for entry in vectors[i - 1])]
        outside = [i for i in invalid if i not in zero]
        parts = []
        if zero:
            parts.append(f"{_names(singular, zero)} {'is the zero vector' if len(zero) == 1 else 'are zero vectors'}.")
        if outside:
            parts.append(f"{_names(singular, outside)} {'is' if len(outside) == 1 else 'are'} not in the {space}.")
        return " ".join(parts)

    valid_names = _names(singular, valid)
    invalid_inline, valid_inline = _names(singular, invalid, False), _names(singular, valid, False)
    valid_verb = "belongs" if len(valid) == 1 else "belong"
    those = "it" if len(invalid) == 1 else "them"
    if vector_length is not None and len(invalid) == count and has_wrong_size(vectors[0]):
        other = "rows" if axis == "columns" else "columns"
        needed, have = _entries(int(vector_length)), size(vectors[0])
        feedback = (f"Each {singular} needs {needed}, but yours have {have}. "
                    f"Change the number of {other} so that each {singular} has {needed}.")
    elif invalid and dependent:
        feedback = (f"{problems()} "
                    f"{valid_names} {valid_verb} to the {space}, but together they are linearly dependent. "
                    f"Remove or replace {invalid_inline}, choose an independent subset of {valid_inline}, "
                    f"and check that the result spans the whole {space}.")
    elif invalid:
        # The valid vectors are independent here, so their rank is their number.
        if len(valid) >= target_dimension:
            feedback = f"{problems()} Remove {those}."
        else:
            feedback = (f"{problems()} Remove or replace {those}. "
                        f"Then add independent {plural} until the family spans the whole {space}.")
    elif dependent and rank_of_valid() == target_dimension:
        feedback = (f"{valid_names} {valid_verb} to the {space}, but together they are linearly dependent. "
                    f"Remove one or more of them until an independent basis remains.")
    elif dependent:
        feedback = (f"{valid_names} {valid_verb} to the {space}, but together they are linearly dependent. "
                    f"Choose an independent subset, then add independent {plural} until it spans the whole {space}.")
    else:
        feedback = (f"{valid_names} {'is' if len(valid) == 1 else 'are'} valid and independent. "
                    f"Add more independent {plural} until they span the whole {space}.")
    return {**result, "feedback": feedback}

