# SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later
"""How STACK compares the result of a question test with its expected result.

A port of stack_question_test_result (stack/questiontestresult.php, commit
3338304: round_prt_scores, get_prt_states, test_answer_note) and of
stack_utils::rational_approximation / fix_to_continued_fraction
(stack/utils.class.php). The JavaScript twin is the `qtest` part of the
native question engine of ctm-stack (question-engine.js); the two are tested
with the same cases.

Copyright of STACK: the University of Edinburgh (Chris Sangwin and others),
Aalto University and the other contributors named in STACK's
doc/en/About/Credits.md. STACK states its licence as GPL version 3 or (at your
option) any later version. This module is part of ctm-checkers and carries
STACK's work. It is licensed AGPL-3.0-or-later AND GPL-3.0-or-later: the terms
of both licences apply (LICENSE, and STACK's licence text in the STACK wheel,
GPL-3.0-STACK.txt). NOTICE lists the STACK files it comes from.
"""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP

# stack_prt_evaluatable::unpack rounds to this many decimal places of accuracy;
# questiontestresult rounds the compared scores to this many digits.
ACCURACY = 4
DIGITS = 3
# STACK compares scores and penalties up to 10E-6.
TOLERANCE = 10e-6


def rational_approximation(n: float, accuracy: int):
    """stack_utils::rational_approximation: the continued fraction convergent of
    n that is within 10^-accuracy of it, as (numerator, denominator)."""
    accuracy = 10.0 ** -accuracy
    sign = -1 if n < 0 else 1
    n = abs(float(n))
    if math.floor(n) == n:
        return sign * n, 1
    p0, q0 = 1.0, 0.0
    p1, q1 = float(math.floor(n)), 1.0
    x1 = n
    steps = 0
    while steps < 100:
        steps += 1
        approximation = p1 / q1
        if abs(approximation - n) <= accuracy:
            break
        fraction = x1 - math.floor(x1)
        if fraction == 0.0:
            break
        x1 = 1.0 / fraction
        a = float(math.floor(x1))
        p2 = a * p1 + p0
        q2 = a * q1 + q0
        p0, q0 = p1, q1
        p1, q1 = p2, q2
    return sign * p1, q1


def fix_approximate_thirds(fraction):
    """stack_utils::fix_approximate_thirds: Moodle stores a fraction between 0.33 and 0.34 as
    0.3333333 and one between 0.66 and 0.67 as 0.6666667, and STACK applies this to the
    question penalty and the expected penalty of a question test when it saves them."""
    fraction = float(fraction)
    if 0.33 <= fraction <= 0.34:
        return 0.3333333
    if 0.66 <= fraction <= 0.67:
        return 0.6666667
    return fraction


def fix_to_continued_fraction(n, accuracy: int = ACCURACY) -> float:
    """stack_utils::fix_to_continued_fraction."""
    numerator, denominator = rational_approximation(float(n), accuracy)
    return numerator / denominator


def php_round(value: float, digits: int = DIGITS) -> float:
    """PHP's round(): half away from zero, on the shortest decimal form of the number."""
    if not math.isfinite(value):
        return value
    quantum = Decimal(1).scaleb(-digits)
    return float(Decimal(repr(float(value))).quantize(quantum, rounding=ROUND_HALF_UP))


def round_prt_score(value) -> float:
    """questiontestresult::round_prt_scores."""
    return php_round(fix_to_continued_fraction(float(value) + 0, ACCURACY), DIGITS)


def prt_value(value) -> float:
    """The score or penalty of a PRT as STACK reads it from Maxima (prt_evaluatable::unpack)."""
    return fix_to_continued_fraction(float(value), ACCURACY)


def answer_note_matches(expected: str, actual) -> tuple[bool, list[str]]:
    """questiontestresult::test_answer_note: whether the expected final answer note
    matches the answer notes that the PRT gave, and the reasons it does not.

    A `[` at the start anchors the first note, a `)` at the end releases the last;
    the notes between must occur in order, others of the actual notes are ignored."""
    expected = expected.strip()
    actual = list(actual)
    if expected == "":
        return False, ["The expected answer note is empty"]
    if expected == "()":
        return True, []
    if not actual:
        if expected == "NULL":
            return True, []
        return False, ["The expected answer note is not NULL, but no answer note was given"]
    if expected == "NULL":
        return False, ["The expected answer note is NULL, but the answer note was " + str(actual[-1])]
    last_actual = actual[-1]
    anchor_start = False
    if expected[:1] == "[":
        anchor_start = True
        expected = expected[1:]
    if expected[:1] == "(":
        expected = expected[1:]
    anchor_end = True
    if expected[-1:] == "]":
        expected = expected[:-1]
    if expected[-1:] == ")":
        anchor_end = False
        expected = expected[:-1]
    notes = [note.strip() for note in expected.split("|")]
    messages = []
    if anchor_start and notes[0] != actual[0]:
        messages.append(f"The first answer note should be {notes[0]}, but was {actual[0]}")
    if anchor_end and notes[-1] != last_actual:
        messages.append(f"The last answer note should be {notes[-1]}, but was {last_actual}")
    if messages:
        return False, messages
    for wanted in notes:
        found = next((index for index, note in enumerate(actual) if wanted.strip() == note.strip()), None)
        if found is None:
            messages.append(f"The answer note {wanted} was expected but did not occur")
        else:
            actual = actual[found + 1:]
    return not messages, messages


def prt_outcome(prt_name: str, expected: dict, actual, question_penalty) -> tuple[bool, list[str]]:
    """The outcome of one PRT of a question test (get_prt_states).

    `expected` is {"score", "penalty", "note"} as the importer reads them (None for an
    empty score or penalty); `actual` is None for a PRT that was not evaluated (an
    input it needs was not valid), else {"score", "penalty", "notes"}. Returns
    (passed, reasons)."""
    reasons = []
    expected_score = None if expected.get("score") is None else round_prt_score(expected["score"])
    expected_penalty = None if expected.get("penalty") is None else round_prt_score(expected["penalty"])
    score = penalty = None
    notes = []
    if actual is not None:
        if actual.get("score") is not None:
            score = round_prt_score(actual["score"])
        if actual.get("penalty") is not None:
            penalty = round_prt_score(actual["penalty"])
        notes = list(actual.get("notes") or [])
    if (expected_score is None) != (score is None) or abs((expected_score or 0) - (score or 0)) > TOLERANCE:
        # When the expected score is -1 the test does not fail.
        if expected_score != -1:
            reasons.append("score")
    # An empty expected penalty is the question's default penalty.
    wanted = expected_penalty if expected_penalty is not None else question_penalty
    note = expected.get("note", "")
    if note != "NULL" and note != prt_name + "-bail":
        if penalty is None or abs((wanted or 0) - penalty) > TOLERANCE:
            # When the expected penalty is -1 the test does not fail.
            if wanted != -1:
                reasons.append("penalty")
    matches, messages = answer_note_matches(note, notes)
    if not matches:
        reasons.append("answer note: " + " ".join(messages))
    return not reasons, reasons


def empty_test_case(responses: dict, inputs, expected: dict) -> bool:
    """stack_question_test::process_results: a test whose inputs are all empty and whose expected
    answer notes are all NULL is an empty test case, which does not pass (the check is on the
    responses that the test computes, for the inputs the question still has)."""
    names = {inp["name"] if isinstance(inp, dict) else inp for inp in inputs}
    if any(str(value if value is not None else "") != "" for key, value in responses.items() if key in names):
        return False
    return all((wanted.get("note") if isinstance(wanted, dict) else wanted) == "NULL" for wanted in expected.values())
