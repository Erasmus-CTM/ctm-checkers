"""The authored tests (`#| tests:`) of a math-exercise question that has drag-and-drop inputs.

The question's options carry `parsons`, the JSON list of the inputs (name, keys, columns, rows, headers, clone, answer, depends,
partial, compare; see check.py). A test names the answer of every input in the notation of syntax.py, as YAML: for an
ordering `[a, c, b]` (the keys in the order the learner has put them), for a grouping or matching `{Even: [a, c], Odd: [b]}`;
the verdict is expected as in other declarative tests (`expect: correct | wrong | partial`, `score:`).

Before the tests run, the model answer of each input is checked as a learner's answer, with the page's request
(require_model_answers): one that does not earn full credit, or that the checker refuses, stops the build. Mode custom is
the exception, as for the other inputs: its checker grades, so the author's tests are the only check.
"""
import json


def _quote(key):
    safe = key and all(c.isalnum() or c in "_.:-" for c in key)
    return key if safe else json.dumps(key, ensure_ascii=False)


def notation(value):
    """The author's notation of a YAML value: a list is a proof, a mapping a grouping or matching."""
    if value is None:
        return "-"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(notation(v) if not isinstance(v, str) else _quote(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join("%s: %s" % (_quote(str(k)), notation(v)) for k, v in value.items()) + "}"
    raise ValueError("a drag-and-drop answer is written as a list or a mapping of keys")


def learner_json(spec, text):
    """The JSON the editor would write for the answer `text` of the input `spec` (what a learner who has put these keys there gives)."""
    from .proof import Proof, proof_flatten
    from .syntax import Cell, parse_mapping, parse_proof
    keys = list(spec["keys"])
    columns, rows, clone = spec.get("columns"), spec.get("rows"), bool(spec.get("clone"))
    if columns is None:
        used = [[list(proof_flatten(parse_proof(text)).args)]]
    else:
        mapping = parse_mapping(text)
        if len(mapping) != columns:
            raise ValueError("the answer needs %d column%s, it has %d" % (columns, "" if columns == 1 else "s", len(mapping)))
        headers = spec.get("headers")
        names = [str(i + 1) for i in range(columns)] if not headers else list(headers)
        ordered = [None] * columns
        for index, (name, cells) in enumerate(mapping):
            position = names.index(name) if name in names else index
            if ordered[position] is not None:
                raise ValueError("the answer names a column twice")
            ordered[position] = cells
        if rows is None:
            used = [[[c for c in cells if isinstance(c, str)]] for cells in ordered]
        else:
            used = [[[c] if isinstance(c, str) else [] for c in (list(cells) + [None] * rows)[:rows]] for cells in ordered]
    placed = [k for column in used for cell in column for k in cell]
    # The widget of an input that clones keeps every item in the available list, and the learner takes copies of them.
    available = list(keys) if clone else [k for k in keys if k not in placed]
    return json.dumps([[{"used": used, "available": available}, 1]], separators=(",", ":"))


def _request(spec, text):
    """The page's request (call `parsons.check`) for the answer `text` of the input `spec`."""
    return {"mode": "parsons", "student": learner_json(spec, text),
            "parsons": {k: spec.get(k) for k in ("keys", "columns", "rows", "headers", "clone")},
            "answer": spec.get("answer", ""), "depends": spec.get("depends", ""),
            "partial": bool(spec.get("partial", False)), "compare": spec.get("compare", "")}


def require_model_answers(specs):
    """Grade the model answer of each input as the page grades a learner who gives it; stop at one that does not earn full credit.

    `specs` is the list of `parsons`. An input with no answer (graded by `depends` alone) has nothing to check. A question in mode
    custom is not checked here: its checker grades, and the author's tests are the check."""
    from .check import check
    for spec in specs:
        answer = spec.get("answer")
        if answer is None or (isinstance(answer, str) and not answer.strip()):
            continue
        try:
            result = check(_request(spec, notation(answer)))
        except ValueError as error:
            found = str(error)
        else:
            if result["status"] == "correct":
                continue
            found = "%s, score %g" % (result["status"], result["score"])
        shown = notation(answer) if not isinstance(answer, str) else answer.strip()
        if len(shown) > 120:
            shown = shown[:117] + "..."
        raise ValueError("The model answer of {} ({}) does not earn full credit when it is checked as a student's answer ({}). "
                         "Check the answer against the items and the options of the input.".format(spec.get("name"), shown, found))


def run_question(options, base=None):
    from ..testing import run_declarative
    from .check import check
    from ..math_exercise.authored import _tests
    specs = json.loads(options["parsons"])
    tests = _tests(options["tests"])
    if tests is None:
        raise ValueError("tests of a drag-and-drop question are a declarative list")
    fields = [spec["name"] for spec in specs]
    if len(set(fields)) != len(fields):
        raise ValueError("the drag-and-drop inputs of a question need different names")
    if options.get("mode") != "custom":
        require_model_answers(specs)

    def grade(payload):
        if options.get("mode") == "custom":
            # The author's checker, with the inputs as the page gives them.
            from ..math_exercise import check_custom
            if not str(options.get("checker", "")).strip():
                raise ValueError("mode custom requires a checker")
            inputs = {}
            for spec in specs:
                inputs[spec["name"]] = {"type": "parsons", "keys": spec["keys"], "columns": spec.get("columns"), "rows": spec.get("rows"), "clone": bool(spec.get("clone")),
                                        "json": learner_json(spec, notation(payload["answers"][spec["name"]]))}
            result = check_custom({"vars": options.get("vars", ""), "checker": options["checker"],
                                   "response": {"kind": "expressions", "raw": [], "inputs": inputs}})
            if result.get("status") == "error":
                result["score"] = 0
            return result
        if "response" in payload:
            raise ValueError("response fixtures need mode custom with a checker")
        checked = {}
        for spec in specs:
            request = _request(spec, notation(payload["answers"][spec["name"]]))
            try:
                checked[spec["name"]] = check(request)
            except ValueError as error:
                checked[spec["name"]] = {"status": "error", "message": str(error)}
        if any(r["status"] == "error" for r in checked.values()):
            return {"status": "invalid", "score": 0, "fields": checked}
        score = sum(r["score"] for r in checked.values()) / len(checked)
        if not any(spec.get("partial") for spec in specs) and score < 1:
            score = 0
        status = "correct" if score >= 1 else "partial" if score > 0 else "wrong"
        return {"status": status, "score": score, "fields": checked}

    return run_declarative(tests, grade, fields=fields, resolve=lambda value: value)
