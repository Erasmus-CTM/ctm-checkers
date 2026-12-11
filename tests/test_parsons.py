"""Drag-and-drop answers: the ports of STACK's proof and matching functions
against Maxima's recorded results (tools/parsons_crosstest.py), the strict reader against
the vectors shared with ctm-libs and ctm-stack, the notation and the checker."""
import gzip
import json
import time
from pathlib import Path

import pytest

import parsons_crosstest as cross
from ctm_checkers import parsons as P
from ctm_checkers.parsons.answer import AnswerError, LIMITS, read_answer
from ctm_checkers.parsons.check import check
from ctm_checkers.parsons.syntax import parse_chains, parse_mapping, parse_proof

HERE = Path(__file__).resolve().parent / "parsons"


def golden():
    with gzip.open(HERE / "golden.json.gz", "rt", encoding="utf-8") as handle:
        return json.load(handle)


# ---------------------------------------------------------------- the ports against Maxima
def test_the_golden_was_recorded_from_the_cases_the_generator_makes():
    data = golden()
    cases = cross.generate(data["seed"])
    assert [(c["f"], c["a"]) for c in cases] == [(c["f"], c["a"]) for c in data["cases"]]
    assert len(cases) >= 10000


@pytest.mark.parametrize("function", sorted({c["f"] for c in golden()["cases"]}))
def test_every_port_gives_what_maxima_gave(function):
    cases = [c for c in golden()["cases"] if c["f"] == function]
    assert cases
    wrong = [(c["a"], c["maxima"], cross.py_safe(c)) for c in cases if cross.py_safe(c) != c["maxima"]]
    assert not wrong, wrong[:3]


def test_the_cross_test_covers_swaps_cases_and_errors():
    cases = golden()["cases"]
    assert sum("dl_swap(" in c["maxima"] for c in cases) > 100
    assert sum("proof_step_must" in c["maxima"] for c in cases) > 50
    assert sum(c["maxima"] == "ERROR" for c in cases) > 20     # an error of Maxima is an error of the port
    assert sum(c["f"] == "alternatives" and c["maxima"].count("proof_") > 12 for c in cases) > 50


def test_the_cross_test_covers_repeated_keys_an_opt_on_top_and_indices_that_index_no_step():
    cases = golden()["cases"]
    decode = [c for c in cases if c["f"] in ("parsons_decode", "match_decode")]
    assert sum(c["maxima"] not in ("ERROR",) and "YQ==\",\"YQ==" in c["a"][0] for c in decode) >= 3      # a key used twice is decoded
    assert sum(c["f"] == "alternatives" and c["maxima"].endswith(",nullproof]") for c in cases) >= 5      # an opt() on top
    assert sum(c["f"] in ("keys_sub", "parsons_answer") and c["maxima"] == "ERROR"
               and any(x in (0, -1, -2, -3, 4) for x in _numbers(c["a"][0])) for c in cases) >= 10        # 0, negative, past the end
    pipelines = [c for c in cases if c["f"] == "pipeline" and c["maxima"] != "ERROR"]
    assert sum(len(P.parsons_decode(c["a"][0]).args) != len(set(P.parsons_decode(c["a"][0]).args)) for c in pipelines) >= 3   # a repeated key is assessed


def _numbers(tree):
    if isinstance(tree, dict):
        return [x for a in tree["args"] for x in _numbers(a)]
    return [tree] if isinstance(tree, int) else []


# ---------------------------------------------------------------- the ports where Maxima does not look
def b64(*keys):
    import base64
    return [base64.b64encode(k.encode()).decode() for k in keys]


def test_the_decoders_take_a_key_used_twice_as_maxima_does_and_the_strict_reader_does_not():
    text = json.dumps([{"used": [[b64("a", "a")]], "available": []}, 0])
    assert P.parsons_decode(text) == P.Proof("proof", ("a", "a"))
    assert P.match_decode(text) == [["a", "a"]]
    assert P.match_decode(text, rows=True) == [["a"]]
    for call in (lambda: P.parsons_decode(text, clone=False), lambda: P.match_decode(text, clone=False), lambda: P.match_decode(text, rows=True, clone=False)):
        with pytest.raises(AnswerError, match="used twice"):
            call()
    # the shape of another input is read as Maxima reads it: the first list of the first column, the first cell of a column
    two = json.dumps([{"used": [[b64("a")], [b64("b")]], "available": []}, 0])
    assert P.parsons_decode(two) == P.Proof("proof", ("a",))
    assert P.match_decode(two) == [["a"], ["b"]]
    assert P.match_decode(json.dumps([{"used": [], "available": []}, 0])) == []
    with pytest.raises(AnswerError):
        P.parsons_decode(json.dumps([{"used": [], "available": []}, 0]))
    with pytest.raises(AnswerError):
        P.match_decode(two, columns=3)


def test_a_step_number_that_indexes_no_step_is_an_error_not_a_wrap_round():
    steps = [["a", "t"], ["b", "t"], ["c", "t"]]
    assert P.proof_keys_sub(P.Proof("proof", (1, 3)), steps) == P.Proof("proof", ("a", "c"))
    for number in (0, -1, -2, -3, 4, 99):
        with pytest.raises(ValueError, match="no step number"):
            P.proof_keys_sub(P.Proof("proof", (number,)), steps)
        with pytest.raises(ValueError):
            P.proof_keys_sub(number, steps)
        with pytest.raises(ValueError):
            P.parsons_answer(P.Proof("proof", (1, number)), steps)
    with pytest.raises(ValueError):          # a single key is no proof (Maxima's flatten refuses it)
        P.parsons_answer("a", steps)
    with pytest.raises(ValueError):          # without steps a number is no key
        P.parsons_answer(P.Proof("proof", (1,)), [])


def test_an_opt_on_top_ends_the_alternatives_in_nullproof_and_cannot_be_an_answer():
    alternatives = P.proof_alternatives(P.Proof("proof_opt", ("g",)))
    assert alternatives == ["g", P.NULLPROOF] and repr(P.NULLPROOF) == "nullproof"
    with pytest.raises(ValueError, match="nullproof"):
        P.proof_assessment(["g"], alternatives)
    with pytest.raises(ValueError, match="single opt"):
        check(request([[["a"]]], "opt(a)"))


# ---------------------------------------------------------------- the strict reader
def vectors():
    return json.loads((HERE / "vectors.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("vector", vectors(), ids=lambda v: v["name"])
def test_the_shared_vectors(vector):
    spec = vector["spec"]
    text = vector["text"].replace("{PAD}", "x" * vector["pad"]) if vector.get("pad") else vector["text"]
    try:
        read_answer(text, keys=spec["keys"], columns=spec["columns"], rows=spec["rows"], clone=spec["clone"], log=spec["log"])
        ok = True
    except AnswerError:
        ok = False
    assert ok == vector["ok"]


def test_the_reader_returns_the_states_and_the_first_state_form():
    text = '[[{"used":[[["a","b"]]],"available":["c"]},7]]'
    states = read_answer(text, keys=["a", "b", "c"])
    assert states == [{"used": [[["a", "b"]]], "available": ["c"], "ts": 7}]
    with pytest.raises(AnswerError):
        read_answer('[{"used":[[["a"]]],"available":[]},7]', keys=["a"])
    assert read_answer('[{"used":[[["a"]]],"available":[]},7]', keys=["a"], first_state=True)[0]["used"] == [[["a"]]]


@pytest.mark.parametrize("text", [
    '[[{"used":[[["a\\"; :lisp (quit)"]]],"available":[]},0]]',
    '[[{"used":[[["a"]]],"available":[]},0]] ; kill(all)',
    '[[{"used":[[["a"]]],"available":[]},0]]' + "x" * 300000,
    '[[{"used":[[["a"]]],"available":[],"used":[[["b"]]]},0]]',
    '[[{"used":[[[1]]],"available":[]},0]]',
    "\x00", "[" * 1000,
])
def test_adversarial_texts_are_refused_before_anything_else_sees_them(text):
    with pytest.raises(AnswerError):
        read_answer(text, keys=["a", "b"])


def test_a_response_that_is_not_text_is_refused():
    for value in (None, 1, [], {}, b"[]"):
        with pytest.raises(AnswerError):
            read_answer(value, keys=["a"])


# ---------------------------------------------------------------- the notation
def test_the_notation_of_a_proof():
    t = parse_proof("[a, iff([b, c], [d]), cases(e, [f], g), c(h, opt(i))]")
    assert t == P.Proof("proof", ("a", P.Proof("proof_iff", (P.Proof("proof", ("b", "c")), P.Proof("proof", ("d",)))),
                                  P.Proof("proof_cases", ("e", P.Proof("proof", ("f",)), "g")),
                                  P.Proof("proof_c", ("h", P.Proof("proof_opt", ("i",))))))
    assert parse_proof("a, b, c") == P.Proof("proof", ("a", "b", "c"))
    assert parse_proof('["x y", \'z"\']') == P.Proof("proof", ("x y", 'z"'))
    assert parse_proof("proof_iff([a],[b])").op == "proof_iff"


@pytest.mark.parametrize("text", ["", "[a,", "[a b]", "eval(a)", "[a](b)", "[[[[[[[[[[a]]]]]]]]]]", "-", "[a, ;]", "x" * 30000])
def test_notation_that_is_not_one_is_refused(text):
    with pytest.raises(ValueError):
        parse_proof(text)


def test_the_notation_of_mappings_and_chains():
    assert parse_mapping("{Even: [a, c], 'Odd numbers': [b]}") == [("Even", ["a", "c"]), ("Odd numbers", ["b"])]
    from ctm_checkers.parsons.syntax import EMPTY
    assert parse_mapping("{1: [a, -], 2: [b, c]}")[0][1][1] is EMPTY
    assert parse_chains("[[a, b, c], [a, d, c]]") == [["a", "b", "c"], ["a", "d", "c"]]
    assert parse_chains("[a, b]") == [["a", "b"]]
    with pytest.raises(ValueError):
        parse_mapping("{A: [a], A: [b]}")


# ---------------------------------------------------------------- the checker
def request(student_used, answer, keys=("a", "b", "c", "d"), **extra):
    state = {"used": student_used, "available": [k for k in keys if k not in [x for col in student_used for cell in col for x in cell]]}
    req = {"mode": "parsons", "student": json.dumps([[state, 1]]), "parsons": {"keys": list(keys), "columns": None, "rows": None},
           "answer": answer}
    req.update(extra)
    return req


def test_an_ordering_is_graded_by_the_distance_to_the_nearest_alternative():
    assert check(request([[["a", "b", "c"]]], "[a, b, c]"))["status"] == "correct"
    r = check(request([[["a", "c", "b"]]], "[a, b, c]"))
    assert (r["status"], r["assessment"]["distance"]) == ("partial", 1) and 0 < r["score"] < 1
    assert check(request([[["a", "c", "b"]]], "[a, b, c]", partial=False))["score"] == 0
    assert check(request([[["a", "c", "b"]]], "[a, c(b, c)]"))["status"] == "correct"
    assert check(request([[["a", "b", "c"]]], "[a, c(b, c)]"))["status"] == "correct"
    assert check(request([[["b", "a", "c"]]], "[a, c(b, c)]"))["status"] == "partial"
    assert check(request([[["a", "c"]]], "[a, opt(b), c]"))["status"] == "correct"
    assert check(request([[["a", "b", "c"]]], "[a, opt(b), c]"))["status"] == "correct"
    assert check(request([[["a", "d", "c"]]], "[a, b, c]"))["assessment"]["distance"] == 1
    assert check(request([[[]]], "[a, b]"))["score"] == 0.0


def test_iff_and_cases_alternatives():
    answer = "[a, iff([b, c], [d])]"
    assert check(request([[["a", "d", "b", "c"]]], answer))["status"] == "correct"
    assert check(request([[["a", "b", "c", "d"]]], answer))["status"] == "correct"
    assert check(request([[["a", "c", "b", "d"]]], answer))["status"] == "partial"


def test_dependencies_are_graded_as_proof_assessment_dag():
    chains = "[[a, b, d], [a, c, d]]"
    for order in (["a", "b", "c", "d"], ["a", "c", "b", "d"]):
        assert check(request([[order]], "", depends=chains))["status"] == "correct"
    r = check(request([[["a", "d", "b", "c"]]], "", depends=chains))
    assert r["status"] == "partial" and {p["problem"] for p in r["assessment"]["problems"]} == {"order"}
    r = check(request([[["a", "b", "d"]]], "", depends=chains))
    assert r["assessment"]["problems"] == [{"problem": "missing", "keys": ["c"]}]


def test_the_answer_must_use_the_questions_keys():
    with pytest.raises(ValueError, match="unknown key"):
        check(request([[["a"]]], "[a, z]"))
    with pytest.raises(ValueError, match="unknown key"):
        check(request([[["a"]]], "", depends="[[a, z]]"))
    with pytest.raises(AnswerError):
        check(request([[["a"]]], "[a]", student='[[{"used":[[["zz"]]],"available":[]},1]]'))
    with pytest.raises(ValueError):
        check(request([[["a"]]], "[a, iff([b])]"))     # iff needs two parts


def test_a_grouping_ignores_the_order_in_a_column_and_a_matching_checks_the_cells():
    req = {"mode": "parsons", "parsons": {"keys": ["a", "b", "c", "d"], "columns": 2, "rows": None, "headers": ["Even", "Odd"]},
           "answer": "{Even: [a, c], Odd: [b]}"}
    ok = dict(req, student='[[{"used":[[["c","a"]],[["b"]]],"available":["d"]},1]]')
    assert check(ok)["status"] == "correct"
    bad = dict(req, student='[[{"used":[[["c","b"]],[["a"]]],"available":["d"]},1]]')
    r = check(bad)
    assert r["status"] == "wrong" and r["score"] == 0.0
    half = dict(req, student='[[{"used":[[["a","c","d"]],[["b"]]],"available":[]},1]]')
    assert check(half)["status"] == "partial"
    grid = {"mode": "parsons", "parsons": {"keys": ["a", "b", "c", "d"], "columns": 2, "rows": 2}, "answer": "{1: [a, b], 2: [c, -]}"}
    good = dict(grid, student='[[{"used":[[["a"],["b"]],[["c"],[]]],"available":["d"]},1]]')
    assert check(good)["status"] == "correct"
    swapped = dict(grid, student='[[{"used":[[["b"],["a"]],[["c"],[]]],"available":["d"]},1]]')
    assert check(swapped)["status"] in ("partial", "wrong")
    assert check(dict(swapped, compare="column-sets"))["status"] == "correct"
    assert check(dict(grid, compare="set-columns", student='[[{"used":[[["c"],[]],[["a"],["b"]]],"available":["d"]},1]]'))["status"] == "correct"


def test_requests_with_a_bad_specification_are_errors():
    base = request([[["a"]]], "[a]")
    for spec in ({"keys": []}, {"keys": ["a", "a"]}, {"keys": ["a"], "columns": 0}, {"keys": ["a"], "rows": 2},
                 {"keys": [1]}, {"keys": ["a"], "columns": 99}):
        with pytest.raises(ValueError):
            check(dict(base, parsons=spec))
    with pytest.raises(ValueError):
        check(dict(base, partial="yes"))


def clone_request(used, answer, available=("a", "b", "c", "d"), **extra):
    req = request([[[]]], answer, **extra)
    req["student"] = json.dumps([[{"used": used, "available": list(available)}, 1]])
    req["parsons"] = dict(req["parsons"], clone=True)
    return req


def test_an_input_that_clones_keeps_every_item_available_and_may_use_one_twice():
    # What the widget writes: every key stays in `available`, and the list holds the copies.
    ok = check(clone_request([[["a", "b"]]], "[a, b]"))
    assert ok["status"] == "correct"
    twice = clone_request([[["a", "b", "a"]]], "[a, b, a]")
    assert check(twice)["status"] == "correct"
    # an answer that uses a copy too many is graded, not refused
    r = check(clone_request([[["a", "b", "a", "a"]]], "[a, b, a]"))
    assert (r["status"], r["assessment"]["distance"]) == ("partial", 1)
    assert check(clone_request([[[]]], "[a, b, a]"))["score"] == 0.0
    # without clone the same texts are the errors they always were
    for request_ in (dict(twice, parsons=dict(twice["parsons"], clone=False)), dict(twice, parsons={"keys": twice["parsons"]["keys"]})):
        with pytest.raises(AnswerError, match="used twice"):
            check(request_)
    with pytest.raises(ValueError, match="clone must be true or false"):
        check(dict(twice, parsons=dict(twice["parsons"], clone="yes")))
    # groupings: the model answer may repeat a key, a learner may use one twice
    grouping = {"mode": "parsons", "parsons": {"keys": ["a", "b", "c"], "columns": 2, "rows": None, "headers": ["Even", "Odd"], "clone": True},
                "answer": "{Even: [a, a], Odd: [b]}",
                "student": json.dumps([[{"used": [[["a", "a"]], [["b"]]], "available": ["a", "b", "c"]}, 1]])}
    assert check(grouping)["status"] == "correct"
    with pytest.raises(ValueError, match="uses a key twice"):
        check(dict(grouping, parsons=dict(grouping["parsons"], clone=False), student=json.dumps([[{"used": [[["a"]], [["b"]]], "available": ["c"]}, 1]])))


def test_declarative_tests_of_a_question_that_clones_build_the_answer_as_the_widget_does():
    from ctm_checkers.math_exercise.authored import run_question
    from ctm_checkers.parsons.authored import learner_json
    spec = {"name": "p", "keys": ["a", "b", "c"], "columns": None, "rows": None, "clone": True, "answer": "[a, b, a]", "partial": True}
    state = json.loads(learner_json(spec, "[a, b, a]"))[0][0]
    assert state == {"used": [[["a", "b", "a"]]], "available": ["a", "b", "c"]}
    assert json.loads(learner_json(dict(spec, clone=False), "[a, b]"))[0][0]["available"] == ["c"]
    options = {"parsons": json.dumps([spec]), "tests": (
        "- name: right\n  answers: {p: [a, b, a]}\n  expect: correct\n"
        "- name: one copy too few\n  answers: {p: [a, b]}\n  expect: partial\n"
        "- name: empty\n  answers: {p: []}\n  expect: wrong\n")}
    assert [r["passed"] for r in run_question(options, ".")] == [True] * 3
    grouping = {"name": "g", "keys": ["a", "b"], "columns": 2, "clone": True, "answer": "{1: [a, a], 2: [b]}"}
    options = {"parsons": json.dumps([grouping]), "tests": "- name: right\n  answers: {g: {1: [a, a], 2: [b]}}\n  expect: correct\n"}
    assert [r["passed"] for r in run_question(options, ".")] == [True]


def test_the_golden_names_the_stack_commit_it_was_recorded_with():
    assert len(golden()["stack_sha"]) == 40


# ---------------------------------------------------------------- the importer and the page call
def test_the_native_importer_takes_a_parsons_input_and_the_sympy_one_does_not():
    from ctm_checkers.stack.importer import UnsupportedQuestion, import_xml
    xml = (Path(__file__).resolve().parents[1] / "examples/stack/polynomial-expansion.xml").read_text()
    xml = xml.replace("<type>algebraic</type>", "<type>parsons</type>", 1)
    question = import_xml(xml, native=True)[0]
    assert question["inputs"][0]["type"] == "parsons"
    with pytest.raises(UnsupportedQuestion, match="unsupported input name or type"):
        import_xml(xml)
    # An option that STACK's parsons input does not have is STACK's own error; the ones it has are accepted.
    ok = xml.replace("<options></options>", "<options>hideanswer</options>").replace("<options/>", "<options>hideanswer</options>")
    assert import_xml(ok, native=True)[0]["inputs"][0]["inputoptions"] == {"hideanswer": True}
    with pytest.raises(UnsupportedQuestion, match="does not support the option 'simp'"):
        import_xml(ok.replace("hideanswer", "simp"), native=True)


def test_the_page_call_runs_the_checker():
    from ctm_checkers import browser
    ns = {"_ctm_request": json.dumps(request([[["a", "b"]]], "[a, b]"))}
    assert json.loads(browser.call("parsons.check", ns))["status"] == "correct"
    assert "_ctm_request" not in ns


# ---------------------------------------------------------------- authored tests and custom checkers
SPEC = [{"name": "proof", "keys": ["a", "b", "c", "x"], "columns": None, "rows": None, "answer": "[a, c(b, c)]", "partial": True}]


def test_declarative_tests_of_a_drag_and_drop_question():
    from ctm_checkers.math_exercise.authored import run_question
    options = {"parsons": json.dumps(SPEC), "tests": (
        "- name: right\n  answers: {proof: [a, b, c]}\n  expect: correct\n"
        "- name: either order\n  answers: {proof: [a, c, b]}\n  expect: correct\n"
        "- name: a swap\n  answers: {proof: [b, a, c]}\n  expect: partial\n"
        "- name: a distractor\n  answers: {proof: [a, x, c]}\n  expect: partial\n"
        "- name: empty\n  answers: {proof: []}\n  expect: wrong\n")}
    assert [r["passed"] for r in run_question(options, ".")] == [True] * 5
    options["tests"] = "- name: wrong claim\n  answers: {proof: [c, b, a]}\n  expect: correct\n"
    with pytest.raises(AssertionError):
        run_question(options, ".")


def test_declarative_tests_of_a_grouping_and_a_matching():
    from ctm_checkers.math_exercise.authored import run_question
    specs = [{"name": "g", "keys": ["a", "b", "c"], "columns": 2, "headers": ["Even", "Odd"], "answer": "{Even: [a, c], Odd: [b]}"},
             {"name": "m", "keys": ["p", "q", "r"], "columns": 2, "rows": 2, "answer": "{1: [p, q], 2: [r, -]}"}]
    options = {"parsons": json.dumps(specs), "tests": (
        "- name: right\n  answers:\n    g: {Even: [c, a], Odd: [b]}\n    m: {1: [p, q], 2: [r, -]}\n  expect: correct\n"
        "- name: one wrong\n  answers:\n    g: {Even: [a], Odd: [b, c]}\n    m: {1: [p, q], 2: [r, -]}\n  expect: wrong\n")}
    assert [r["passed"] for r in run_question(options, ".")] == [True, True]


def test_a_custom_checker_receives_the_validated_order_and_the_ports():
    from ctm_checkers.math_exercise import check_custom
    checker = ("def check(response, symbols):\n"
               "    item = response['inputs']['proof']\n"
               "    alts = parsons.proof_alternatives(parsons.parse_proof('[a, c(b, c)]'))\n"
               "    return {'score': 1.0 if parsons.proof_assessment(item['order'], alts)[0] == 0 else 0.0, 'feedback': ','.join(item['order'])}\n")
    item = {"type": "parsons", "keys": ["a", "b", "c"], "columns": None, "rows": None,
            "json": '[[{"used":[[["a","c","b"]]],"available":[]},1]]'}
    result = check_custom({"vars": "", "checker": checker, "response": {"kind": "expressions", "raw": [], "inputs": {"proof": item}}})
    assert (result["status"], result["feedback"]) == ("correct", "a,c,b")
    item["json"] = '[[{"used":[[["a","zz"]]],"available":[]},1]]'
    result = check_custom({"vars": "", "checker": checker, "response": {"kind": "expressions", "raw": [], "inputs": {"proof": item}}})
    assert result["status"] == "error" and "unknown key" in result["message"]


def test_declarative_tests_run_the_authors_checker_in_custom_mode():
    from ctm_checkers.math_exercise.authored import run_question
    checker = ("def check(response, symbols):\n    item = response['inputs']['proof']\n"
               "    return 1.0 if item['order'][:1] == ['a'] else 0.0\n")
    options = {"mode": "custom", "checker": checker, "parsons": json.dumps(SPEC), "tests": (
        "- name: starts with a\n  answers: {proof: [a, x]}\n  expect: correct\n"
        "- name: does not\n  answers: {proof: [b, a]}\n  expect: wrong\n")}
    assert [r["passed"] for r in run_question(options, ".")] == [True, True]


def test_an_ordering_answer_with_a_repeated_key_is_an_error_without_clone():
    request = {"mode": "parsons", "parsons": {"keys": ["b", "a", "n"], "columns": None, "rows": None, "clone": False}, "answer": "[a, a, b]",
               "student": json.dumps([[{"used": [[["a", "b"]]], "available": ["n"]}, 1]])}
    with pytest.raises(ValueError, match="uses a key twice"):
        check(request)
    # nested alternatives count too
    with pytest.raises(ValueError, match="uses a key twice"):
        check(dict(request, answer="c(a, [b, a])"))
    # with clone the same answer is graded (b is missing: partly right), and a key in two alternatives of the same tree is the author's to use
    graded = check(dict(request, parsons=dict(request["parsons"], clone=True), student=json.dumps([[{"used": [[["a", "b"]]], "available": ["b", "a", "n"]}, 1]])))
    assert graded["status"] == "partial"


def test_the_grading_work_of_an_ordering_that_clones_is_bounded():
    keys = list("abcdefg")
    def request(used):
        return {"mode": "parsons", "parsons": {"keys": keys, "columns": None, "rows": None, "clone": True}, "answer": "c(a, b, c, d, e, f, g)",
                "student": json.dumps([[{"used": [[used]], "available": keys}, 1]])}
    began = time.perf_counter()
    assert check(request(list("gfedcba")))["status"] == "correct"           # 7 steps, 5040 alternatives: graded
    with pytest.raises(ValueError, match="too many items"):
        check(request(["a"] * 400))
    assert time.perf_counter() - began < 10, "400 copies must be refused promptly"
    # a grouping that clones is cheap whatever its length
    began = time.perf_counter()
    grouping = {"mode": "parsons", "parsons": {"keys": ["a", "b"], "columns": 2, "rows": None, "headers": ["X", "Y"], "clone": True}, "answer": "{X: [a], Y: [b]}",
                "student": json.dumps([[{"used": [[["a"] * 200], [["b"] * 200]], "available": ["a", "b"]}, 1]])}
    check(grouping)
    assert time.perf_counter() - began < 5


def test_malformed_arguments_of_the_ports_are_value_errors():
    steps = [["a", "A"], ["b", "B"]]
    with pytest.raises(ValueError):
        P.match_answer([["a", []], ["b", "a"]], steps, True)
    with pytest.raises(ValueError):
        P.proof_keys_sub(P.Proof("proof", (True,)), steps)
    with pytest.raises(ValueError):
        P.proof_keys_sub(True, steps)
