"""math-exercise's authored question tests (`#| tests:`), run at build time
and by the documented command
`python _extensions/math-exercise/question-tests.py lesson.qmd`, which calls
main() (moved from math-exercise 0.10.0's question-tests.py; its checker
namespace comes from custom.namespace instead of decoding math-exercise.js)."""
import json
from pathlib import Path
import re
import sys

# question-tests.py's usage text: main() reports it when it has no arguments.
USAGE = """Run trusted author assertions next to custom math-exercise checkers.

Usage: python _extensions/math-exercise/question-tests.py lesson.qmd [...]
Quarto invokes --stdin for a single exercise containing #| tests: |."""


def _legacy_question(options, base):
    # SymPy is imported here, not with the module: main() reports a missing
    # SymPy as question-tests.py did.
    from sympy import Symbol
    from ..testing import run_tests
    from .custom import namespace
    from .parsing import build_locals
    if options.get('mode') != 'custom' or not options.get('checker', '').strip():
        raise ValueError('Authored tests currently require mode: custom and checker: |')
    scope = namespace({'vars': options.get('vars', '')})
    symbols = {k: v for k, v in build_locals(options.get('vars', '')).items()
               if isinstance(v, Symbol)}
    exec(options['checker'], scope)
    if str(options.get('givens', '')).strip():
        # The exercise's givens reach the checker as on the page, unless a
        # test supplies its own variables.
        from ..variants import decode_context
        from .generated import givens_context
        _, values, _, _ = decode_context(givens_context(options['givens'], options.get('vars', ''), ['1']))
        authored = scope['check']
        def check(response, symbols):
            if isinstance(response, dict) and 'variables' not in response:
                response = dict(response, variables=dict(values))
            return authored(response, symbols)
        scope['check'] = check
    run_tests(None, symbols, options['tests'], namespace=scope, base=base)



def _tests(value):
    if isinstance(value, list):
        return value
    if not isinstance(value, str):
        raise ValueError("tests must be Python code or a declarative list")
    if "\n" not in value and value.endswith(".py"):
        return None
    first = next((line.strip() for line in value.splitlines() if line.strip() and not line.lstrip().startswith("#")), "")
    if first.startswith(("-", "[")):
        try:
            import yaml
        except ImportError as error:
            raise ValueError("declarative question tests need PyYAML on the render machine") from error
        class UniqueKeys(yaml.SafeLoader):
            pass
        def mapping(loader, node):
            result = {}
            for key_node, value_node in node.value:
                key = loader.construct_object(key_node)
                if key in result:
                    raise ValueError("duplicate tests key: " + str(key))
                result[key] = loader.construct_object(value_node)
            return result
        UniqueKeys.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
        return yaml.load(value, Loader=UniqueKeys)
    return None



def _question_math(text):
    """The component's existing plain-text math-delimiter transport."""
    out, position = "", 0
    while position < len(text):
        if text[position] == "\x60" and (position == 0 or text[position-1] != "\\"):
            end = text.find("\x60", position+1)
            newline = text.find("\n", position+1)
            if end > position+1 and (newline < 0 or end < newline):
                out += text[position:end+1]
                position = end+1
                continue
        if text[position] == "$" and position and text[position-1] == "\\":
            out = out[:-1] + "\ue024"
            position += 1
            continue
        if text[position] != "$":
            out += text[position]
            position += 1
            continue
        delimiter = "$$" if text.startswith("$$", position) else "$"
        end = text.find(delimiter, position+len(delimiter))
        while end >= 0:
            slashes, before = 0, end-1
            while before >= 0 and text[before] == "\\":
                slashes += 1
                before -= 1
            if slashes % 2 == 0:
                break
            end = text.find(delimiter, end+len(delimiter))
        if end < 0:
            out += "$"
            position += 1
            continue
        display = delimiter == "$$"
        out += ("\\[" if display else "\\(") + text[position+len(delimiter):end] + ("\\]" if display else "\\)")
        position = end+len(delimiter)
    return out


def _teacher_fields(question):
    """Extract author keys in scalar/vector/fixed-matrix field order."""
    from .parsing import split_top
    question = _question_math(question)
    keys, position = [], 0
    while position < len(question):
        match = re.match(r"(_+|vec|mat)\[", question[position:])
        if not match or (match[1] in ("vec", "mat") and position and re.match(r"[A-Za-z0-9_]", question[position-1])):
            position += 1
            continue
        start, depth, index = position + len(match[0]), 1, position + len(match[0])
        while index < len(question) and depth:
            if question[index] == "[": depth += 1
            elif question[index] == "]": depth -= 1
            index += 1
        if depth:
            position += 1
            continue
        content = question[start:index-1].replace("\ue024", "$")
        if match[1] == "vec":
            keys.extend(split_top(content))
        elif match[1] == "mat":
            rows = [split_top(row) for row in split_top(content, ";")]
            if rows and len({len(row) for row in rows}) != 1:
                raise ValueError("matrix rows have different lengths")
            keys.extend(item for row in rows for item in row)
        else:
            keys.append(content)
        position = index
    return keys


def _grading_options(options):
    """The same grading request for teacher self-checks and authored cases."""
    defaults = {key: str(options.get(key, "")) for key in (
        "vars", "reject", "tolerance", "decplaces", "sigfigs", "form")}
    # the options that most exercises do not use are in the request only when set; `vars` carries the kinds (x real, n integer) as written
    from .parsing import normalized_kinds, parse_vars
    names, kinds = parse_vars(defaults["vars"])
    if kinds:
        defaults["vars"] = " ".join(names)
        defaults["var_kinds"] = normalized_kinds(kinds)
    if options.get("check-domain") in (True, "true"):
        defaults["check_domain"] = True
    if str(options.get("decimals", "")).strip() not in ("", "close"):
        defaults["decimals"] = str(options["decimals"]).strip()
    # (a text of names separated by commas, or a YAML list; a name that is not one stops the build here)
    from .calls import forbidden_calls
    forbidden = forbidden_calls(options.get("forbid-calls"))
    if forbidden:
        defaults["forbid_calls"] = ", ".join(forbidden)
    return defaults


def _key_errors(options, keys):
    """Grade each resolved built-in key against itself with the page's options."""
    mode = options.get("mode", "equivalent")
    if options.get("parsons") or mode not in ("equivalent", "exact", "numeric", "set", "string", "string_ci"):
        return
    from .checks import check, ungraded_field
    from ..testing import input_text
    defaults = _grading_options(options)
    # The author's own answer may use the functions that `forbid-calls` refuses in an answer (integrate(x^2, (x, 0, 1))).
    defaults.pop("forbid_calls", None)
    for key in keys:
        key = (key if isinstance(key, str) else input_text(key)).strip()
        if not key:
            yield key, "empty", "the answer is blank"
            continue
        request = dict(defaults, student=key, correct=key, mode=mode, partial_credit=False, form_credit=0.5)
        result = check(request)
        if result["status"] == "correct":
            # The key alone, as for a blank answer, with its sums, integrals and limits evaluated: a key with no value
            # (Sum((-1)**n, (n, 0, oo))) is the same text as itself, but every other answer would give an error.
            result = ungraded_field(request, result, key_value=True)
        if result["status"] != "correct":
            yield key, result["status"], result.get("message", "")


def refused_keys(options, keys):
    """The author's own answers that the page would refuse, as (key, status) pairs."""
    return [(key, status) for key, status, _ in _key_errors(options, keys)]


def _uncheckable(message):
    return message.startswith("This answer cannot be checked:") or message == "the key could not be evaluated"


def _require_unrefused_keys(options, keys, *, tested=False):
    for key, found, message in _key_errors(options, keys):
        # A declarative test can explicitly assert an invalid field. Its real
        # result carries the key diagnostic and excludes it from the score.
        if tested and found == "error" and _uncheckable(message):
            continue
        break
    else:
        return
    if len(key) > 120:
        key = key[:117] + "..."
    if found == "rejected":
        raise ValueError("reject: {} is written the same way as the answer you gave ({}), so the page would refuse your own answer. "
                         "Change `reject` to the unfinished expression only, or change the answer.".format(str(options["reject"]).strip(), key))
    if found == "not_form":
        raise ValueError("form: {} does not accept the answer you gave ({}), because it is not written in that form. "
                         "Write the answer in the form you ask students for.".format(str(options["form"]).strip(), key))
    if found != "not_exact":
        raise ValueError("The answer key ({}) does not earn full credit when checked against itself ({}). "
                         "Check the answer and the grading options.".format(key, message or found))
    raise ValueError("mode: exact does not accept the answer you gave ({}), because exact mode asks for the answer written exactly as the key, "
                     "and that is written in a form it refuses (a fraction that is not reduced, "
                     "such as 6/8 or 2*x/4). Write the key as you want students to type it.".format(key))


def run_question(options, base, *, variables=None, teacher=None, variant=None):
    """Declarative cases use real grading; legacy assertions stay unchanged.

    variables/teacher are resolved question data from the variants adapter.
    This runner neither generates variants nor unifies custom runners.
    """
    if options.get("parsons"):
        from ..parsons.authored import run_question as run_parsons
        return run_parsons(options, base)
    from ..testing import Raw, input_text, run_declarative
    from sympy import Number
    import math
    from . import check, check_custom
    from .checks import ungraded_field
    from .inputs import admit
    from .parsing import build_locals
    tests = _tests(options["tests"])
    if tests is None:
        return _legacy_question(options, base)
    mode = options.get("mode", "equivalent")
    if mode not in ("equivalent", "numeric", "exact", "set", "string", "string_ci", "custom"):
        raise ValueError("unknown math-exercise mode: " + mode)
    # Kinds do not change the numeric check or the expressions used to test it.
    local = build_locals(options.get("vars", ""), plain=mode == "numeric")
    local.update(variables or {})
    local.update(options.get("question-variables", {}))
    keys = teacher if teacher is not None else options.get("teacher")
    if keys is None:
        keys = _teacher_fields(options.get("question", ""))
    labels = options.get("field-labels", "")
    labels = [item.strip() for item in labels.split(",")] if isinstance(labels, str) and labels else list(labels)
    if isinstance(keys, dict):
        fields = list(keys)
        keys = list(keys.values())
    else:
        keys = list(keys)
        fields = labels or [str(n) for n in range(1, len(keys) + 1)]
    if len(fields) != len(keys) or any(not field for field in fields) or len(set(fields)) != len(fields):
        raise ValueError("field-labels must give one unique label per answer field")
    context = None
    if mode == "custom" and ((variables is not None and isinstance(teacher, dict)) or variant is not None):
        from ..variants import question_context
        if variables is None or teacher is None or not isinstance(teacher, dict):
            raise ValueError("question context requires resolved variables and named teacher values")
        context = question_context(fields, variables, teacher, variant)
    teacher_text = [] if context is not None else [str(value) if isinstance(value, str) else input_text(value) for value in keys]
    _require_unrefused_keys(options, teacher_text, tested=True)
    defaults = _grading_options(options)
    partial = options.get("partial-credit", False) in (True, "true")
    try:
        form_credit = float(options.get("form-credit", 0.5))
    except (TypeError, ValueError):
        form_credit = 0.5
    if not math.isfinite(form_credit) or not 0 <= form_credit <= 1:
        form_credit = 0.5
    if mode == "custom" and not options.get("checker", "").strip():
        raise ValueError("mode custom requires a checker")

    def grade(payload):
        if mode == "custom":
            response = payload.get("response")
            if response is None:
                response = {"kind": "expressions", "raw": [input_text(payload["answers"][field]).strip() for field in fields], "inputs": {}}
            if isinstance(response, dict) and response.get("kind") == "expressions" and not options.get("response"):
                response = dict(response, raw=[str(value).strip() for value in response.get("raw", [])])
                values = response["raw"]
                if (not values and not response.get("inputs")) or any(not value for value in values):
                    return {"status": "empty", "score": 0, "fields": {}}
            def literal(value):
                if isinstance(value, Raw): return str(value)
                if isinstance(value, dict): return {key: literal(item) for key, item in value.items()}
                if isinstance(value, list): return [literal(item) for item in value]
                if isinstance(value, Number):
                    # JSON numbers cross the browser's IEEE754 boundary before
                    # reaching Python; exact question variables stay outside it.
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError("custom response numbers must be finite")
                    return int(number) if number.is_integer() else number
                return value
            request = {"vars": defaults["vars"], "response": literal(response), "checker": options["checker"]}
            if context is not None:
                request["question_context"] = context
            elif options.get("givens"):
                request.update(givens=options["givens"], fields=fields)
            try:
                admit(request)
                result = check_custom(request)
            except ValueError as error:
                result = {"status": "error", "score": 0, "message": str(error)}
            if result.get("status") == "error":
                result["score"] = 0
            result["fields"] = result.get("assessment", {}).get("fields", {})
            return result
        if "response" in payload:
            raise ValueError("response fixtures require mode custom")
        checked = {}
        for field, correct in zip(fields, teacher_text):
            request = dict(defaults, mode=mode, student=input_text(payload["answers"][field]).strip(),
                           correct=correct, partial_credit=partial, form_credit=form_credit)
            if not request["student"] or not correct.strip():
                checked[field] = ungraded_field(request, {"status": "empty", "score": 0})
                continue
            try:
                admit(request)
                checked[field] = check(request)
            except ValueError as error:
                checked[field] = ungraded_field(request, {"status": "error", "message": str(error)})
        if not checked:
            raise ValueError("declarative built-in tests need answer fields")
        # Match the page's aggregateResults. An empty or unreadable answer earns
        # zero, but the other answers keep their marks. A key that the checker
        # cannot evaluate is left out of the denominator and must be reported.
        graded, key_errors = [], []
        for field, result in checked.items():
            if result["status"] == "error":
                message = result.get("message", "")
                if _uncheckable(message):
                    key_errors.append("field {} ({})".format(field, message))
                    continue
                result["score"] = 0
            graded.append(result)
        details = {"fields": checked}
        if key_errors:
            details["key_errors"] = key_errors
        if not any(result["status"] not in ("error", "empty") for result in graded):
            return {"status": "invalid", "score": 0, **details}
        score = sum(result["score"] for result in graded) / len(graded)
        if not partial and score < 1:
            score = 0
        status = "correct" if score >= 1 else "partial" if score > 0 else "wrong"
        return {"status": status, "score": score, **details}
    return run_declarative(tests, grade, fields=fields, variables=local)


_FENCE = re.compile(r'^([ \t]*)(`{3,}|~{3,})[ \t]*(?:\{([^}\n]*)\}|(math-exercise))[ \t]*$')


def _is_exercise_opening(attributes):
    """The filter's rule: the class math-exercise (any spelling of the attributes around it: `{.math-exercise}`,
    `{#q .math-exercise}`, `{.exam .math-exercise key=value}`) or, on older pages, the bare `{math-exercise}`.
    A fence with the bare word (```math-exercise) has no attributes: it is None, and it is an exercise too."""
    if attributes is None:
        return True
    words = attributes.split()
    return words == ['math-exercise'] or '.math-exercise' in words


def _exercise_blocks(text):
    """The bodies of the exercise blocks of a page: a fence of three or more backticks or tildes, optionally followed by
    spaces, then the attributes; it closes with a fence of the same character and at least that length."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        opening = _FENCE.match(lines[i])
        i += 1
        if not opening:
            continue
        fence = opening.group(2)
        body = []
        while i < len(lines):
            closing = lines[i].strip()
            i += 1
            if closing and closing == fence[0] * len(closing) and len(closing) >= len(fence):
                if _is_exercise_opening(opening.group(3)):
                    yield '\n'.join(body) + ('\n' if body else '')
                break
            body.append(lines[i - 1])


def authored_questions(path):
    # The block opens with ```{.math-exercise} (the class may come with other attributes, as in the filter), the bare
    # ```math-exercise or, on older pages, ```{math-exercise}.
    for block in _exercise_blocks(path.read_text()):
        options = {}
        question = []
        lines = block.splitlines()
        i = 0
        while i < len(lines):
            match = re.match(r'^#\|\s*([^:]+):\s*(.*?)\s*$', lines[i])
            i += 1
            if not match:
                if not lines[i-1].startswith('#|'):
                    question.append(lines[i-1])
                continue
            key, value = match.groups()
            if value == '|' or (key == 'tests' and not value):
                body = []
                while i < len(lines) and (lines[i].startswith('#|   ') or lines[i].strip() == '#|'):
                    body.append(lines[i][5:] if lines[i].startswith('#|   ') else '')
                    i += 1
                value = '\n'.join(body)
            options[key] = value
        options['question'] = '\n'.join(question)
        yield options


def run(argv):
    # SymPy first, as question-tests.py built its checker runtime before
    # reading anything: without it, the one message is "No module named 'sympy'".
    from . import custom  # noqa: F401
    if argv == ['--stdin']:
        questions = [(None, json.load(sys.stdin))]
    else:
        if len(argv) == 0:
            raise ValueError(USAGE)
        questions = [(path, question) for path in map(Path, argv) for question in authored_questions(path)]
    tested = untested = 0
    for path, options in questions:
        # The variants adapter validates each resolved teacher vector. The
        # raw template can contain placeholders that are not expressions.
        if options.get("variables"):
            continue
        label = options.get('label', '(unlabelled exercise)')
        try:
            if 'tests' not in options or (isinstance(options['tests'], str) and not options['tests'].strip()):
                if options.get('mode') == 'custom':
                    untested += 1
                elif options.get("parsons"):
                    from ..parsons.authored import require_model_answers
                    require_model_answers(json.loads(options["parsons"]))
                else:
                    keys = options.get("teacher")
                    if keys is None:
                        keys = _teacher_fields(options.get('question', ''))
                    _require_unrefused_keys(options, keys.values() if isinstance(keys, dict) else keys)
                continue
            run_question(options, Path(options.get('tests-base', Path.cwd())))
        except Exception as error:
            raise RuntimeError(f'{path or "Quarto"}: {label}: {type(error).__name__}: {error}') from error
        tested += 1
    print(f'{tested} authored question tests passed; {untested} custom questions without tests.')


def main(argv=None):
    """question-tests.py's command line: `--stdin` (one question as JSON, as
    Quarto passes it) or .qmd files. Returns the exit status and prints the
    messages question-tests.py printed."""
    if sys.version_info < (3, 9):
        print(f'math-exercise question tests failed: ctm-checkers needs Python 3.9 or later, not {sys.version.split()[0]}', file=sys.stderr)
        return 1
    try:
        run(sys.argv[1:] if argv is None else list(argv))
    except Exception as error:
        print(f'math-exercise question tests failed: {error}', file=sys.stderr)
        return 1
    return 0
