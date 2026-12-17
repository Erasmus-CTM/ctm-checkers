"""The feedback of the `#| checker:` namespace's assess_basis names the rows or columns it means, so it does not
depend on colour. Scores and per-vector statuses are those of ctm_checkers.matrix.assess_basis."""
import re

from sympy import Matrix

from ctm_checkers.basis import assess_basis
from ctm_checkers.matrix import assess_basis as scored_basis, basis


def _digits_outside_names(feedback):
    """Digits left once the row and column numbers are removed (the feedback must not give the dimension)."""
    return [c for c in re.sub(r"\b(?:Columns?|columns?|Rows?|rows?) \d[\d, and]*", "", feedback) if c.isdigit()]


def col_result(matrix, dimension, belongs=lambda vector: True):
    return assess_basis(matrix, axis="columns", target_dimension=dimension,
                        belongs=belongs, name="B", space_name="test space")


def test_feedback_names_the_columns_that_depend_on_each_other():
    result = col_result(Matrix([[1, 2, 0, 1], [0, 0, 1, 1]]), 2)
    assert result["assessment"]["B"]["columns"] == ["dependent"] * 4
    assert result["feedback"] == ("Columns 1, 2, 3 and 4 belong to the test space, but together they are "
                                  "linearly dependent. Remove one or more of them until an independent basis remains.")
    two = col_result(Matrix([[1, 2], [0, 0]]), 2, lambda vector: vector[1, 0] == 0)
    assert two["feedback"].startswith("Columns 1 and 2 belong to the test space")
    assert "add independent columns until it spans" in two["feedback"]


def test_feedback_names_zero_or_outside_columns_and_the_dependent_ones_separately():
    outside = col_result(Matrix([[1, 0], [0, 0]]), 2)
    assert outside["feedback"] == ("Column 2 is the zero vector. Remove or replace it. "
                                   "Then add independent columns until the family spans the whole test space.")
    both = col_result(Matrix([[1, 0, 2, 3], [0, 0, 0, 0]]), 2, lambda vector: vector[1, 0] == 0)
    assert both["assessment"]["B"]["columns"] == ["dependent", "incorrect", "dependent", "dependent"]
    assert both["feedback"] == (
        "Column 2 is the zero vector. Columns 1, 3 and 4 belong to the test space, but together "
        "they are linearly dependent. Remove or replace column 2, choose an independent subset of columns 1, 3 and 4, "
        "and check that the result spans the whole test space.")
    several = col_result(Matrix.eye(4), 2, lambda vector: vector[0, 0] == 1 or vector[1, 0] == 1)
    assert several["feedback"].startswith("Columns 3 and 4 are not in the test space.")
    assert several["feedback"].endswith("Remove them.")


def test_a_zero_vector_is_told_apart_from_one_outside_the_space():
    mixed = col_result(Matrix([[1, 0, 0], [0, 0, 1]]), 3, lambda vector: vector[1, 0] == 0)
    assert mixed["assessment"]["B"]["columns"] == ["correct", "incorrect", "incorrect"]
    assert mixed["feedback"].startswith("Column 2 is the zero vector. Column 3 is not in the test space. ")
    two_zero = col_result(Matrix([[0, 0], [0, 0]]), 2)
    assert two_zero["feedback"].startswith("Columns 1 and 2 are zero vectors. Remove or replace them.")


def test_a_bad_vector_is_only_removed_when_the_others_already_span_the_space():
    spanning = col_result(Matrix([[1, 0, 0], [0, 0, 1]]), 2)
    assert spanning["assessment"]["B"]["columns"] == ["correct", "incorrect", "correct"]
    assert spanning["feedback"] == "Column 2 is the zero vector. Remove it."
    two = col_result(Matrix([[1, 0, 0, 0], [0, 1, 0, 0]]), 2)
    assert two["feedback"] == "Columns 3 and 4 are zero vectors. Remove them."
    short = col_result(Matrix([[1, 0], [0, 0]]), 2)
    assert "Remove or replace it." in short["feedback"]


def test_feedback_names_rows_when_the_vectors_are_rows():
    result = assess_basis(Matrix([[1, 0], [2, 0], [0, 1]]), axis="rows", target_dimension=2,
                          belongs=lambda vector: True, name="R", space_name="test row space")
    assert result["feedback"].startswith("Rows 1, 2 and 3 belong to the test row space")
    zero_row = assess_basis(Matrix([[1, 0], [0, 0]]), axis="rows", target_dimension=2,
                            belongs=lambda vector: True, name="R", space_name="test row space")
    assert zero_row["feedback"].startswith("Row 2 is the zero vector.")


def test_a_correct_incomplete_family_is_named_and_a_complete_basis_has_no_feedback():
    incomplete = col_result(Matrix([[1], [0]]), 2)
    assert incomplete["feedback"] == ("Column 1 is valid and independent. "
                                      "Add more independent columns until they span the whole test space.")
    pair = col_result(Matrix([[1, 0], [0, 1]]), 3)
    assert pair["feedback"].startswith("Columns 1 and 2 are valid and independent.")
    assert col_result(Matrix.eye(2), 2)["feedback"] == ""


def test_feedback_does_not_use_colours_and_the_order_of_vectors_only_moves_the_numbers():
    base = [Matrix([1, 0]), Matrix([0, 1]), Matrix([1, 1])]
    for order in ((0, 1, 2), (2, 0, 1), (1, 2, 0)):
        result = col_result(Matrix.hstack(*(base[i] for i in order)), 2)
        text = result["feedback"].lower()
        assert not any(colour in text for colour in ("red", "yellow", "green"))
        assert result["feedback"].startswith("Columns 1, 2 and 3 belong to")
        assert result["assessment"]["B"]["columns"] == ["dependent"] * 3
    # Moving the zero column moves the number in the message with it.
    first = col_result(Matrix([[1, 0], [0, 0]]), 2)
    second = col_result(Matrix([[0, 1], [0, 0]]), 2)
    assert first["feedback"].startswith("Column 2 is the zero vector")
    assert second["feedback"].startswith("Column 1 is the zero vector")


def test_the_numbers_in_feedback_are_only_row_or_column_numbers():
    for matrix, dimension in ((Matrix([[1, 2, 0, 1], [0, 0, 1, 1]]), 3), (Matrix([[1], [0]]), 2),
                              (Matrix.eye(3), 2), (Matrix([[1, 0], [0, 0]]), 2)):
        result = col_result(matrix, dimension, lambda vector: vector[2, 0] == 0 if vector.rows > 2 else True)
        assert not _digits_outside_names(result["feedback"]), result["feedback"]


def test_the_trivial_space_message_is_unchanged():
    result = col_result(Matrix([[1, 0], [0, 1]]), 0)
    assert result["feedback"] == "The test space is trivial, so its basis is empty. Remove every column."


def test_scores_and_statuses_are_those_of_the_matrix_module_for_every_shape_of_answer():
    cases = [(Matrix([[1, 2, 0, 1], [0, 0, 1, 1]]), 2, lambda v: True),
             (Matrix([[1, 0], [0, 0]]), 2, lambda v: True),
             (Matrix([[1, 0, 2, 3], [0, 0, 0, 0]]), 2, lambda v: list(v)[1] == 0),
             (Matrix([[1], [0]]), 2, lambda v: True),
             (Matrix.eye(2), 2, lambda v: True),
             (Matrix(0, 0, []), 2, lambda v: True),
             (Matrix([[1, 0], [0, 1]]), 0, lambda v: True)]
    for matrix, dimension, belongs in cases:
        for axis in ("columns", "rows"):
            ours = assess_basis(matrix, axis=axis, target_dimension=dimension, belongs=belongs, name="B", space_name="plane")
            theirs = scored_basis(matrix, axis=axis, target_dimension=dimension, belongs=belongs, name="B", space_name="plane")
            assert ours["score"] == theirs["score"]
            assert ours["assessment"] == theirs["assessment"]
            assert ours["show_score"] is False
            assert (ours["feedback"] == "") == (theirs["feedback"] == "")


def test_a_space_name_with_an_article_does_not_double_it():
    result = assess_basis(Matrix([[1, 0], [0, 0]]), axis="columns", target_dimension=2,
                          belongs=lambda vector: True, name="B", space_name="the plane")
    assert result["feedback"].startswith("Column 2 is the zero vector.")


def test_a_basis_of_the_wrong_size_says_so_instead_of_naming_every_column():
    wrong = assess_basis(Matrix([[1, 0], [0, 1]]), axis="columns", target_dimension=2,
                         belongs=lambda vector: True, name="Z", space_name="plane", vector_length=3)
    assert wrong["score"] == 0
    assert wrong["assessment"]["Z"]["columns"] == ["incorrect", "incorrect"]
    assert wrong["feedback"] == ("Each column needs 3 entries, but yours have 2. "
                                 "Change the number of rows so that each column has 3 entries.")
    wrong_rows = assess_basis(Matrix([[1, 0, 0, 1]]), axis="rows", target_dimension=1,
                              belongs=lambda vector: True, name="R", space_name="row space", vector_length=3)
    assert wrong_rows["feedback"] == ("Each row needs 3 entries, but yours have 4. "
                                      "Change the number of columns so that each row has 3 entries.")
    right = assess_basis(Matrix([[1, 0], [0, 1], [0, 0]]), axis="columns", target_dimension=2,
                         belongs=lambda vector: True, name="Z", space_name="plane", vector_length=3)
    assert right["score"] == 1 and right["feedback"] == ""
    one = assess_basis(Matrix([[1, 0]]), axis="columns", target_dimension=1,
                       belongs=lambda vector: True, name="Z", space_name="line", vector_length=2)
    assert one["feedback"] == ("Each column needs 2 entries, but yours have 1. "
                               "Change the number of rows so that each column has 2 entries.")
    single = assess_basis(Matrix([[1]]), axis="columns", target_dimension=1,
                          belongs=lambda vector: True, name="Z", space_name="line", vector_length=1)
    assert single["feedback"] == ""
    wrong_single = assess_basis(Matrix([[1, 1], [0, 0]]), axis="columns", target_dimension=1,
                                belongs=lambda vector: True, name="Z", space_name="line", vector_length=1)
    assert wrong_single["feedback"] == ("Each column needs 1 entry, but yours have 2. "
                                        "Change the number of rows so that each column has 1 entry.")
    # Without vector_length nothing about the size is checked here: that stays with belongs.
    unchecked = assess_basis(Matrix([[1, 0], [0, 1]]), axis="columns", target_dimension=2,
                             belongs=lambda vector: True, name="Z", space_name="plane")
    assert unchecked["score"] == 1


def test_the_namespace_offers_this_assess_basis_and_the_stack_predicate_uses_it():
    from ctm_checkers.core.namespace import public_names
    assert public_names()["assess_basis"] is assess_basis
    defining = Matrix([[1, 2, 3], [2, 4, 6]])
    for candidate in ([[-2, 1], [1, 0], [0, 0]], [[-2, -4], [1, 2], [0, 0]], [[0, 0], [0, 0], [0, 0]], [[-2], [1], [0]]):
        matrix = Matrix(candidate)
        stack = basis(matrix, defining, {"space": "nullspace"})
        shared = assess_basis(matrix, axis="columns", target_dimension=2, name="answer", space_name="null space",
                              belongs=lambda vector: defining * vector == Matrix([0, 0]), vector_length=3)
        assert stack["feedback"] == shared["feedback"]
        assert stack["assessment"] == {"columns": shared["assessment"]["answer"]["columns"]}
        assert not any(colour in stack["feedback"] for colour in ("red", "yellow", "green"))
