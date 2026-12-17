"""assess_basis (moved from math-exercise's tests/basis-assessment.test.mjs,
which ran the same assertions on the library decoded from math-exercise.js)."""
from sympy import Matrix

from ctm_checkers.core.result import normalize_result
from ctm_checkers.matrix import assess_basis


def _digits_outside_names(feedback):
    """Digits left once the row and column numbers are removed (the feedback must not give the dimension)."""
    import re
    return [c for c in re.sub(r"\b(?:Columns?|columns?|Rows?|rows?) \d[\d, and]*", "", feedback) if c.isdigit()]


def col_result(matrix, dimension, belongs=lambda vector: True):
    return assess_basis(matrix, axis="columns", target_dimension=dimension,
                        belongs=belongs, name="B", space_name="test space")


def test_basis_assessment_is_symmetric_supports_rows_and_handles_empty_bases():
    dependent_columns = [Matrix([1, 0]), Matrix([0, 1]), Matrix([1, 1])]
    for order in ((0, 1, 2), (2, 0, 1), (1, 2, 0)):
        result = col_result(Matrix.hstack(*(dependent_columns[i] for i in order)), 2)
        assert abs(result["score"] - 2/3) < 1e-12
        assert result["show_score"] is False
        assert not _digits_outside_names(result["feedback"])
        assert result["assessment"]["B"]["columns"] == ["dependent"] * 3

    incomplete = col_result(Matrix([[1], [0]]), 2)
    assert incomplete["score"] == 0.5
    assert incomplete["show_score"] is False
    assert not _digits_outside_names(incomplete["feedback"])
    assert incomplete["assessment"]["B"]["columns"] == ["correct"]

    mixed = col_result(Matrix.eye(3), 2, lambda vector: vector[2, 0] == 0)
    assert abs(mixed["score"] - 2/3) < 1e-12
    assert mixed["show_score"] is False
    assert not _digits_outside_names(mixed["feedback"])
    assert mixed["assessment"]["B"]["columns"] == ["correct", "correct", "incorrect"]

    rows = assess_basis(Matrix([[1, 0], [0, 1], [1, 1]]), axis="rows",
                        target_dimension=2, belongs=lambda vector: True,
                        name="R", space_name="test row space")
    assert rows["assessment"]["R"]["rows"] == ["dependent"] * 3

    empty_nontrivial = col_result(Matrix(0, 0, []), 2)
    assert empty_nontrivial["score"] == 0
    assert empty_nontrivial["show_score"] is False
    assert empty_nontrivial["assessment"]["B"]["columns"] == []

    empty_trivial = col_result(Matrix(0, 0, []), 0)
    assert empty_trivial["score"] == 1
    assert empty_trivial["show_score"] is False
    assert empty_trivial["assessment"]["B"]["columns"] == []

    normalized = normalize_result({"score": 0.5, "show_score": False})
    assert normalized["status"] == "partial"
    assert normalized["show_score"] is False


def test_a_space_name_with_an_article_does_not_double_it():
    for given in ("plane", "the plane", "The plane", "a plane", "  the   plane"):
        for matrix, dimension in ((Matrix(0, 0, []), 2), (Matrix([[1], [1]]), 2),
                                  (Matrix([[1, 0, 1], [0, 1, 1]]), 2), (Matrix([[0], [0]]), 2)):
            result = assess_basis(matrix, axis="columns", target_dimension=dimension,
                                  belongs=lambda vector: vector[0, 0] == 1, name="B", space_name=given)
            text = result["feedback"].lower()
            assert "the the" not in text and "the a " not in text, (given, text)
            assert "plane" in text.split() or "plane." in text.split() or text == "", (given, text)
    trivial = assess_basis(Matrix([[1]]), axis="columns", target_dimension=0,
                           belongs=lambda vector: True, name="B", space_name="the zero space")
    assert trivial["feedback"].startswith("The zero space is trivial")


# ---- Feedback names the rows or columns, so it does not depend on colour ----

def _words(text):
    return text.lower()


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
    assert outside["feedback"].startswith("Column 2 is zero or outside the test space. Remove or replace it.")
    both = col_result(Matrix([[1, 0, 2, 3], [0, 0, 0, 0]]), 2, lambda vector: vector[1, 0] == 0)
    assert both["assessment"]["B"]["columns"] == ["dependent", "incorrect", "dependent", "dependent"]
    assert both["feedback"] == (
        "Column 2 is zero or outside the test space. Columns 1, 3 and 4 belong to the test space, but together "
        "they are linearly dependent. Remove or replace column 2, choose an independent subset of columns 1, 3 and 4, "
        "and check that the result spans the whole test space.")
    several = col_result(Matrix.eye(4), 2, lambda vector: vector[0, 0] == 1 or vector[1, 0] == 1)
    assert several["feedback"].startswith("Columns 3 and 4 are zero or outside the test space.")
    assert "Remove or replace them." in several["feedback"]


def test_feedback_names_rows_when_the_vectors_are_rows():
    result = assess_basis(Matrix([[1, 0], [2, 0], [0, 1]]), axis="rows", target_dimension=2,
                          belongs=lambda vector: True, name="R", space_name="test row space")
    assert result["feedback"].startswith("Rows 1, 2 and 3 belong to the test row space")
    zero_row = assess_basis(Matrix([[1, 0], [0, 0]]), axis="rows", target_dimension=2,
                            belongs=lambda vector: True, name="R", space_name="test row space")
    assert zero_row["feedback"].startswith("Row 2 is zero or outside the test row space.")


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
        text = _words(result["feedback"])
        assert not any(colour in text for colour in ("red", "yellow", "green"))
        assert result["feedback"].startswith("Columns 1, 2 and 3 belong to")
        assert result["assessment"]["B"]["columns"] == ["dependent"] * 3
    # Moving the zero column moves the number in the message with it.
    first = col_result(Matrix([[1, 0], [0, 0]]), 2)
    second = col_result(Matrix([[0, 1], [0, 0]]), 2)
    assert first["feedback"].startswith("Column 2 is zero")
    assert second["feedback"].startswith("Column 1 is zero")


def test_the_numbers_in_feedback_are_only_row_or_column_numbers():
    result = col_result(Matrix([[1, 2, 0, 1], [0, 0, 1, 1]]), 3)
    assert not _digits_outside_names(result["feedback"]), result["feedback"]


def test_the_trivial_space_message_is_unchanged():
    result = col_result(Matrix([[1, 0], [0, 1]]), 0)
    assert result["feedback"] == "The test space is trivial, so its basis is empty. Remove every column."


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
    # Without vector_length nothing about the size is checked here: that stays with belongs.
    unchecked = assess_basis(Matrix([[1, 0], [0, 1]]), axis="columns", target_dimension=2,
                             belongs=lambda vector: True, name="Z", space_name="plane")
    assert unchecked["score"] == 1


def test_the_stack_basis_predicate_keeps_its_verdicts_and_statuses():
    # Its feedback wording is changed separately, with its own golden rows; verdicts and statuses are what
    # the grading depends on.
    from ctm_checkers.matrix import basis
    defining = Matrix([[1, 2, 3], [2, 4, 6]])
    right = basis(Matrix([[-2, -3], [1, 0], [0, 1]]), defining, {"space": "nullspace"})
    assert right["correct"] and right["feedback"] == ""
    dependent = basis(Matrix([[-2, -4], [1, 2], [0, 0]]), defining, {"space": "nullspace"})
    assert not dependent["correct"] and dependent["assessment"]["columns"] == ["dependent", "dependent"]
    outside = basis(Matrix([[-2, 1], [1, 0], [0, 0]]), defining, {"space": "nullspace"})
    assert outside["assessment"]["columns"] == ["correct", "incorrect"]
    wrong_size = basis(Matrix([[1, 0], [0, 1]]), defining, {"space": "nullspace"})
    assert not wrong_size["correct"] and wrong_size["assessment"]["columns"] == ["incorrect", "incorrect"]
