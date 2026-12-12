"""Conservative adapter for Moodle STACK XML exports.

The output contains only JSON values and retains the source for diagnostics.
Unsupported assessment semantics raise a contextual error at build time.
"""

from __future__ import annotations

import re
import math
from pathlib import Path
from xml.etree import ElementTree as ET

from .forbidden import split_items, unsafe_allowed_words
from .qtest import fix_approximate_thirds


NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
TESTS = {"AlgEquiv", "Sets", "SameType", "EqualComAss", "FacForm", "SingleFrac", "LowestTerms",
         "NumAbsolute", "NumRelative", "NumDecPlaces"}
TESTS |= {"PythonChecker"}
# The answer tests of STACK's controller that the native Maxima engine runs (stack/answertest/controller.class.php:38-80;
# `Validator` applies a function that the teacher names (apply(SO,[SA]), stackmaxima.mac:1810), which the native engine does not accept). The
# Units* tests are run with the units declaration that a question with a units input or a Units* node makes (question.php:2268-2294) and with the units
# input. Each is a call of the library's AT<name> function from a PRT node (prt.class.php:603-637).
NATIVE_TESTS = TESTS | {
    "AlgEquivNouns", "EqualComAssRules", "CasEqual", "SubstEquiv", "SysEquiv", "Expanded", "PartFrac", "CompSquare",
    "PropLogic", "Equiv", "EquivFirst", "GT", "GTE", "SigFigsStrict", "NumSigFigs", "NumDecPlacesWrong",
    "Diff", "Int", "Antidiff", "AddConst", "String", "StringSloppy", "Levenshtein", "SRegExp",
    "Units", "UnitsStrict", "UnitsAbsolute", "UnitsStrictAbsolute", "UnitsRelative", "UnitsStrictRelative",
}
INPUT_TYPES = {"algebraic", "numerical", "matrix"}
# The multiple choice inputs of STACK (stack/input/dropdown, checkbox, radio, boolean); only the native engine has them.
CHOICE_TYPES = {"dropdown", "checkbox", "radio", "boolean"}
# The text and list inputs of STACK (stack/input/freetext, singlechar, textarea, notes, varmatrix); only the native engine has them.
TEXT_TYPES = {"freetext", "singlechar", "textarea", "notes", "varmatrix"}
# The drag-and-drop input of STACK (stack/input/parsons: ordering a proof, grouping, matching); only the native engine has it. Its
# value is the JSON of the shared widget (ctm-libs' ui/ctm-parsons-input.js), a Maxima string that proof.mac's functions decode.
PARSONS_TYPES = {"parsons"}
# The units input of STACK (stack/input/units): a number and units, checked by the library's stack_validate_units; only the native engine has it.
UNITS_TYPES = {"units"}
# The equivalence reasoning input of STACK (stack/input/equiv): a list of lines, each an expression, an equation, a `let` line or (with
# the `comments` option) a quoted comment, checked line by line and as an argument; only the native engine has it. The shared line
# admission is admitEquiv in admission.js.
EQUIV_TYPES = {"equiv"}
NATIVE_INPUT_TYPES = INPUT_TYPES | CHOICE_TYPES | TEXT_TYPES | PARSONS_TYPES | UNITS_TYPES | EQUIV_TYPES

# The question-level options of a STACK question that the SymPy engine does not
# read (S-07): the values it can honour, the default first. A question that
# sets another value would be graded or displayed as if it had not, so the
# build stops. An absent option is the default. The second value of the last
# two options only changes how a question writes products and matrices; the
# engine writes both its own way, and the example questions use those values.
# (The native Maxima engine applies every option: STACK_OPTIONS.)
QUESTION_OPTIONS = {
    "complexno": ("i",),
    "decimals": (".",),
    "scientificnotation": ("*10",),
    "inversetrig": ("cos-1",),
    "logicsymbol": ("lang",),
    "sqrtsign": ("1",),
    "multiplicationsign": ("dot", "none"),
    "matrixparens": ("[", "("),
}
# The question options of STACK (stack_options, stack/options.class.php, commit 3338304):
# the values each accepts, the site default of a STACK without settings first. A value outside
# the list is an error of STACK itself (its set_option throws). The native engine applies
# the options before each CAS session as STACK does (get_cas_commands: make_multsgn,
# make_complexJ, make_arccos, make_logic, texput_decimal, texput_scientificnotation, sqrtdispflag,
# lmxchar); the question then carries `options`, the values that differ from the default.
STACK_OPTIONS = {
    "complexno": ("i", "j", "symi", "symj"),
    "decimals": (".", ","),
    "scientificnotation": ("*10", "E"),
    "inversetrig": ("cos-1", "acos", "arccos", "arsinh"),
    "logicsymbol": ("lang", "symbol"),
    "sqrtsign": ("1", "0"),
    "multiplicationsign": ("dot", "cross", "onum", "none", "space"),
    "matrixparens": ("[", "(", "", "{", "|"),
}
# Input options (the `options` field of an input). STACK gives each input type its own set of "extra options" with
# their default (stack/input/*/*.class.php, `$extraoptions`); the Maxima engine honours the ones listed in
# NATIVE_OPTIONS and stops the build for any other option that a question sets.
FLAG, INTEGER, FNAME, ALIGN = "flag", "integer", "name", "align"
_BASE = {"hideanswer": FLAG, "allowempty": FLAG}
EXTRA_OPTIONS = {
    "algebraic": {**_BASE, "simp": FLAG, "rationalized": FLAG, "nounits": FLAG, "align": ALIGN, "consolidatesubscripts": FLAG,
                  "checkvars": INTEGER, "validator": FNAME, "feedback": FNAME, "monospace": FLAG, "basen": FLAG, "manualgraded": FLAG},
    "numerical": {**_BASE, "nounits": FLAG, "simp": FLAG, "novars": FLAG, "floatnum": FLAG, "intnum": FLAG, "rationalnum": FLAG,
                  "realnum": FLAG, "rationalized": FLAG, "mindp": INTEGER, "maxdp": INTEGER, "minsf": INTEGER, "maxsf": INTEGER,
                  "align": ALIGN, "validator": FNAME, "monospace": FLAG, "manualgraded": FLAG},
    "matrix": {**_BASE, "nounits": FLAG, "simp": FLAG, "consolidatesubscripts": FLAG, "checkvars": INTEGER, "validator": FNAME,
               "feedback": FNAME, "manualgraded": FLAG},
    "boolean": dict(_BASE), "dropdown": dict(_BASE), "checkbox": dict(_BASE), "radio": dict(_BASE),
    # $extraoptions of the classes (freetext/freetext.class.php, singlechar, textarea, notes, varmatrix).
    "freetext": {**_BASE, "validator": FNAME, "align": ALIGN, "monospace": FLAG, "manualgraded": FLAG},
    "singlechar": {**_BASE, "nounits": FLAG, "validator": FNAME, "feedback": FNAME},
    "textarea": {**_BASE, "nounits": FLAG, "simp": FLAG, "consolidatesubscripts": FLAG, "align": ALIGN, "monospace": FLAG, "manualgraded": FLAG},
    "notes": {**_BASE, "manualgraded": FLAG},
    "varmatrix": {**_BASE, "simp": FLAG, "rationalized": FLAG, "consolidatesubscripts": FLAG, "checkvars": INTEGER, "validator": FNAME,
                  "monospace": FLAG, "manualgraded": FLAG},
    # stack_json_input::$extraoptions, which stack_parsons_input extends.
    "parsons": {**_BASE, "validator": FNAME, "manualgraded": FLAG},
    # stack_equiv_input::$extraoptions (equiv.class.php:37-60).
    "equiv": {**_BASE, "nounits": FLAG, "hideequiv": FLAG, "hidedomain": FLAG, "firstline": FLAG, "comments": FLAG, "assume_pos": FLAG,
              "assume_real": FLAG, "calculus": FLAG, "consolidatesubscripts": FLAG, "checkvars": INTEGER, "align": ALIGN,
              "monospace": FLAG, "manualgraded": FLAG},
    # stack_units_input::$extraoptions (units.class.php:28-45).
    "units": {**_BASE, "simp": FLAG, "negpow": FLAG, "mindp": INTEGER, "maxdp": INTEGER, "minsf": INTEGER, "maxsf": INTEGER, "align": ALIGN,
              "consolidatesubscripts": FLAG, "validator": FNAME, "feedback": FNAME, "monospace": FLAG, "manualgraded": FLAG},
}
# The options that the native engine applies. A flag is stored when set; a number option keeps STACK's text (it prints it).
NATIVE_OPTIONS = {
    "algebraic": {"hideanswer", "allowempty", "nounits", "align", "monospace"},
    "numerical": {"hideanswer", "allowempty", "nounits", "novars", "floatnum", "intnum", "rationalnum", "realnum",
                  "mindp", "maxdp", "minsf", "maxsf", "align", "monospace"},
    "matrix": {"hideanswer", "allowempty", "nounits"},
    "boolean": {"hideanswer", "allowempty"}, "dropdown": {"hideanswer", "allowempty"}, "checkbox": {"hideanswer", "allowempty"},
    "radio": {"hideanswer", "allowempty"},
    "freetext": {"hideanswer", "allowempty", "align", "monospace"}, "singlechar": {"hideanswer", "nounits"},
    "textarea": {"hideanswer", "nounits", "align", "monospace"}, "notes": {"hideanswer", "allowempty"},
    "varmatrix": {"hideanswer", "monospace"},
    "parsons": {"hideanswer", "allowempty"},
    "equiv": {"hideanswer", "allowempty", "nounits", "hideequiv", "hidedomain", "firstline", "comments", "assume_pos", "assume_real",
              "calculus", "checkvars", "align", "monospace"},
    "units": {"hideanswer", "allowempty", "negpow", "mindp", "maxdp", "minsf", "maxsf", "align", "monospace"},
}
# The input types whose `manualgraded` extra option is true unless the question says otherwise.
MANUAL_BY_DEFAULT = {"freetext"}
# The extra words of the choice inputs (stack_dropdown_input::internal_construct): how an option is displayed.
CHOICE_DISPLAY = {"latex": "LaTeX", "latexinline": "LaTeX", "latexdisplay": "LaTeXdisplay", "latexdisplaystyle": "LaTeXdisplaystyle",
                  "casstring": "casstring"}
INPUT_OPTIONS = ("hideanswer", "allowempty")


def _matrix_config(q, element, where):
    """Explicit port extension: bounded learner dimensions, never native options."""
    matrix = element.find("matrix")
    if matrix is None:
        return None  # Native matrix inputs use the evaluated teacher's shape.
    _check(q, where + "/matrix", not matrix.attrib and len(matrix) == 2
           and {axis.tag for axis in matrix} == {"rows", "cols"},
           "matrix requires exactly rows and cols")
    result = {}
    for axis in matrix:
        _check(q, where + "/matrix/" + axis.tag,
               set(axis.attrib) == {"initial", "min", "max", "resizable"} and not len(axis),
               "axis requires initial, min, max and resizable attributes")
        values = {}
        for key in ("initial", "min", "max"):
            raw = axis.get(key, "")
            _check(q, where + "/matrix/" + axis.tag, bool(re.fullmatch(r"[0-9]+", raw)),
                   "matrix dimensions must be positive integers")
            values[key] = int(raw)
        _check(q, where + "/matrix/" + axis.tag,
               1 <= values["min"] <= values["initial"] <= values["max"] <= 16,
               "matrix dimensions require 1 <= min <= initial <= max <= 16")
        _check(q, where + "/matrix/" + axis.tag, axis.get("resizable") in {"0", "1"},
               "resizable must be 0 or 1")
        values["auto"] = axis.get("resizable") == "1"
        _check(q, where + "/matrix/" + axis.tag,
               values["auto"] or values["min"] == values["initial"] == values["max"],
               "fixed dimensions require min = initial = max")
        result[axis.tag] = values
    _check(q, where + "/matrix", result["rows"]["max"] * result["cols"]["max"] <= 64,
           "matrix maximum dimensions exceed 64 entries")
    return result


class UnsupportedQuestion(ValueError):
    def __init__(self, question: str, location: str, reason: str):
        self.question, self.location, self.reason = question, location, reason
        super().__init__(f"{question}: {location}: {reason}")


def _text(element, path, default=""):
    found = element.find(path)
    return default if found is None or found.text is None else found.text


def _rich(element, path):
    return _text(element, f"{path}/text")


def _check(question, location, condition, reason):
    if not condition:
        raise UnsupportedQuestion(question, location, reason)


def _boolean(q, element, field, default="0"):
    value = _text(element, field, default).strip()
    _check(q, field, value in {"0", "1"}, "expected 0 or 1")
    return value == "1"


_PHP_NUMERIC = re.compile(r"[ \t\n\r\v\f]*[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?[ \t\n\r\v\f]*")


def _php_numeric(text):
    """PHP's is_numeric() for a decimal string: optional sign, ASCII digits with an optional point, an exponent, surrounding ASCII blanks (no Unicode digit)."""
    return bool(_PHP_NUMERIC.fullmatch(text))


def _approximate_thirds(value):
    return None if value is None else fix_approximate_thirds(value)


def _optional_number(q, element, field):
    """A number that STACK stores as null when the XML leaves it empty (questiontype.php, save of the
    expected results), or None."""
    raw = _text(element, field, "").strip()
    if raw == "":
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise UnsupportedQuestion(q, field, f"invalid number {raw!r}") from exc
    _check(q, field, math.isfinite(value), "number must be finite")
    return value


def _number(q, element, field, default="0"):
    raw = _text(element, field, default).strip()
    try:
        value = float(raw or default)
    except ValueError as exc:
        raise UnsupportedQuestion(q, field, f"invalid number {raw!r}") from exc
    _check(q, field, math.isfinite(value), "number must be finite")
    return value


def _node(q, prtname, element, native=False):
    where = f"prt[{prtname}]/node[{_text(element, 'name')} ]".replace(" ]", "]")
    test = _text(element, "answertest").strip()
    _check(q, where + "/answertest", test in (NATIVE_TESTS if native else TESTS), f"unsupported answer test {test!r}")
    node = {
        "name": _text(element, "name").strip(),
        "test": test,
        "student": _text(element, "sans").strip(),
        "teacher": _text(element, "tans").strip(),
        "options": _text(element, "testoptions").strip(),
        "quiet": _boolean(q, element, "quiet"),
    }
    _check(q, where + "/name", node["name"].isdigit(), "node name must be a nonnegative integer")
    for branch in ("true", "false"):
        mode = _text(element, branch + "scoremode", "=").strip()
        _check(q, where + "/" + branch + "scoremode", mode in {"=", "+", "-"}, f"unsupported scoring mode {mode!r}")
        nextnode = _text(element, branch + "nextnode", "-1").strip()
        _check(q, where + "/" + branch + "nextnode", re.fullmatch(r"-?\d+", nextnode), "invalid next node")
        penalty = _text(element, branch + "penalty").strip()
        if not native:
            _check(q, where + "/" + branch + "penalty", not penalty, "branch-specific penalties are unsupported")
        node[branch] = {
            "mode": mode,
            "score": _number(q, element, branch + "score"),
            "next": int(nextnode),
            "note": _text(element, branch + "answernote").strip(),
            "feedback": _rich(element, branch + "feedback"),
        }
        if penalty:
            # questiontype.php:448-491: a number goes through fix_approximate_thirds, an empty value is null (the
            # question's penalty then applies); anything else is a CAS expression (prt.class.php:705-730).
            node[branch]["penalty"] = (fix_approximate_thirds(float(penalty)) if _php_numeric(penalty) else penalty)
    return node


def prt_root(nodes):
    """The first node of a response tree: the one node that no branch of another node leads to.

    questiontype.php:380-402 builds the tree's graph from the node names (+1) and takes its only root as the first node; a
    tree with no root or several roots is malformed (the import then fails). Node names are non-negative integers and need
    not start at 0 (the question editor numbers them from 0, but a library may delete the first node).
    """
    targets = {str(n[b]["next"]) for n in nodes for b in ("true", "false") if n[b]["next"] != -1}
    roots = [n["name"] for n in nodes if n["name"] not in targets]
    return roots[0] if len(roots) == 1 else None


def _prt(q, element, native=False):
    name = _text(element, "name").strip()
    _check(q, "prt/name", bool(NAME.fullmatch(name)), f"invalid response tree name {name!r}")
    nodes = [_node(q, name, n, native) for n in element.findall("node")]
    ids = {n["name"] for n in nodes}
    _check(q, f"prt[{name}]", bool(nodes) and len(nodes) == len(ids), "requires unique node names")
    root = prt_root(nodes)
    if root is None:
        # No node free of incoming branches means a cycle through every node; several mean nodes that nothing leads to.
        targets = {str(n[b]["next"]) for n in nodes for b in ("true", "false") if n[b]["next"] != -1}
        _check(q, f"prt[{name}]", any(n["name"] not in targets for n in nodes),
               "cycle in response tree (no node is free of incoming branches)")
        _check(q, f"prt[{name}]", False, "requires exactly one root node (a node that no other node leads to)")
    style = _text(element, "feedbackstyle", "1").strip()
    _check(q, f"prt[{name}]/feedbackstyle", style in {"0", "1", "2", "3"} and (native or style == "1"),
           "unsupported feedback style")
    edges = {}
    for node in nodes:
        edges[node["name"]] = []
        for branch in ("true", "false"):
            nextnode = node[branch]["next"]
            _check(q, f"prt[{name}]/node[{node['name']}]/{branch}nextnode",
                   nextnode == -1 or str(nextnode) in ids, "dangling next node")
            if nextnode >= 0:
                edges[node["name"]].append(str(nextnode))
    # Depth-first walk with an explicit stack (a long chain of nodes must not reach the interpreter's recursion limit).
    active, done = set(), set()
    _check(q, f"prt[{name}]/node[{root}]", root not in active, "cycle in response tree")
    active.add(root)
    stack = [(root, iter(edges[root]))]
    while stack:
        identifier, destinations = stack[-1]
        for dest in destinations:
            _check(q, f"prt[{name}]/node[{dest}]", dest not in active, "cycle in response tree")
            if dest in done:
                continue
            active.add(dest)
            stack.append((dest, iter(edges[dest])))
            break
        else:
            stack.pop()
            active.remove(identifier)
            done.add(identifier)
    _check(q, f"prt[{name}]", len(done) == len(nodes), "unreachable node")
    prt = {"name": name, "value": _number(q, element, "value", "1"),
           "autosimplify": _boolean(q, element, "autosimplify", "1"),
           "feedbackvariables": _rich(element, "feedbackvariables"), "nodes": nodes}
    if style != "1":
        # Only the native engine renders the other styles (0 formative, 2 compact, 3 symbolic); the key is absent for the
        # standard style so that existing question models are unchanged.
        prt["feedbackstyle"] = int(style)
    return prt


def _input(q, element, native=False):
    name = _text(element, "name").strip()
    where = f"input[{name}]"
    typ = _text(element, "type").strip()
    _check(q, where, bool(NAME.fullmatch(name)) and typ in (NATIVE_INPUT_TYPES if native else INPUT_TYPES),
           f"unsupported input name or type {name!r}/{typ!r}")
    stars = _text(element, "insertstars", "0").strip()
    _check(q, where + "/insertstars", stars in ({"0", "1", "2", "3", "4", "5", "6", "7"} if native else {"0", "1"}),
           f"unsupported multiplication insertion mode {stars!r}; "
           + ("STACK's modes are 0 to 7" if native else "only 0 (explicit *) and 1 (adjacent implied products) are supported"))
    _check(q, where + "/strictsyntax", _text(element, "strictsyntax", "1").strip() == "1", "non-strict syntax is unsupported")
    attribute = _text(element, "syntaxattribute", "0").strip()
    if native:
        _check(q, where + "/syntaxattribute", attribute in {"0", "1"},
               f"unsupported syntax attribute {attribute!r}: 0 (the hint fills the box) and 1 (the hint is a placeholder) are supported")
        flags, choice = _input_options(q, where, typ, _text(element, "options"))
    else:
        _check(q, where + "/syntaxattribute", attribute == "0", "syntax attributes are unsupported")
        _check(q, where + "/options", not _text(element, "options").strip(), "input-specific options are unsupported")
        flags, choice = {}, {}
    # STACK reads the forbidden words as comma separated items, whole (stack_cas_security::list_to_map);
    # expand_forbidden_words turns them into the identifiers they forbid.
    forbidwords = split_items(_text(element, "forbidwords"))
    allowwords = split_items(_text(element, "allowwords"))
    unsafe = unsafe_allowed_words(allowwords)
    _check(q, where + "/allowwords", not unsafe,
           f"the allowed word {unsafe[0]!r} is not supported: it names a function or a variable that the native engine never runs" if unsafe else "")
    box = _text(element, "boxsize", "15").strip()
    _check(q, where + "/boxsize", bool(re.fullmatch(r"\d+", box)) and 1 <= int(box) <= 200,
           "boxsize must be an integer between 1 and 200")
    show = _text(element, "showvalidation", "1").strip()
    _check(q, where + "/showvalidation", show in ({"0", "1", "2", "3"} if native else {"0", "1", "3"}),
           f"unsupported validation style {show!r}")
    result = {"name": name, "type": typ, "teacher": _text(element, "tans").strip(),
            "boxsize": int(box),
            "strictsyntax": _boolean(q, element, "strictsyntax", "1"),
            "insertstars": int(stars),
            "forbidwords": forbidwords,
            "forbidfloat": _boolean(q, element, "forbidfloat"),
            "requirelowestterms": _boolean(q, element, "requirelowestterms"),
            "checkanswertype": _boolean(q, element, "checkanswertype"),
            # An absent mustverify is STACK's default, 1 (questiontype::import_xml_input).
            "mustverify": _boolean(q, element, "mustverify", "1"),
            "showvalidation": show != "0",
            "syntaxhint": _text(element, "syntaxhint")}
    # Only values that differ from STACK's defaults are added, so that questions without them keep their model.
    if native and show in {"2", "3"}:
        result["validationstyle"] = int(show)
    if attribute == "1":
        result["syntaxattribute"] = 1
    if allowwords:
        # The input's allowed words (stack_cas_security::set_allowedwords): identifiers that the student may type.
        result["allowwords"] = allowwords
    if flags:
        result["inputoptions"] = flags
    if typ in {"dropdown", "checkbox", "radio"}:
        result["choice"] = {"display": choice.get("display", "casstring" if typ == "dropdown" else "LaTeX"),
                            "notanswered": not choice.get("nonotanswered", False)}
    if element.find("matrix") is not None:
        _check(q, where, typ == "matrix", "matrix configuration requires matrix input type")
    if typ == "matrix":
        result["matrix"] = _matrix_config(q, element, where)
    return result


def _input_options(q, where, typ, text):
    """The `options` of an input as STACK reads them (inputbase::internal_construct, stack_dropdown_input::internal_construct,
    inputbase::validate_extra_options): comma separated `name` or `name:argument`, the name case insensitive. Returns
    ({option: value} of the options the engine applies, the choice words). An option that STACK refuses, or that this
    engine does not apply, stops the build."""
    kinds = EXTRA_OPTIONS.get(typ, _BASE)
    values = {key: (True if key == "novars" else False if kind != ALIGN else "left") for key, kind in kinds.items()}
    # stack_freetext_input::$extraoptions: a free text is graded by hand unless the question says `manualgraded:false` (the other inputs: false).
    if typ in MANUAL_BY_DEFAULT:
        values["manualgraded"] = True
    choice, errors, given = {}, [], []
    if str(text or "").strip():
        for item in str(text).split(","):
            name, argument = item, ""
            if ":" in item:
                parts = item.split(":")
                name, argument = parts[0], parts[1].strip()
            name = name.strip().lower()
            if kinds is not None and typ in {"dropdown", "checkbox", "radio"} and name in kinds:
                values[name] = True if argument == "" else argument.lower() if name not in {"validator", "feedback"} else argument
                given.append(name)
                continue
            if typ in {"dropdown", "checkbox", "radio"}:
                # The display words are matched on the whole option (a switch on the lower-cased text): `latex:x` is no option.
                word = item.strip().lower()
                if word in CHOICE_DISPLAY:
                    choice["display"] = CHOICE_DISPLAY[word]
                elif word == "nonotanswered":
                    choice["nonotanswered"] = True
                else:
                    errors.append(f"This input does not support the option '{word}'.")
                continue
            if name not in kinds:
                errors.append(f"This input does not support the option '{name}'.")
                continue
            if name not in {"validator", "feedback"}:
                argument = argument.lower()
            values[name] = True if argument == "" else False if argument == "false" else True if argument == "true" else argument
            given.append(name)
    if typ not in {"dropdown", "checkbox", "radio"}:
        errors.extend(_validate_extra_options(values, kinds))
    _check(q, where + "/options", not errors, " ".join(re.sub(r"<[^>]*>", "", e) for e in errors))
    # manualgraded: Moodle's attempt behaviour for the whole question (question.php:326-353), which the native engine does not run. An input whose
    # effective value is true (the default of a free text, or `manualgraded` and `manualgraded:true`) is refused; `manualgraded:false` is the default of
    # the other inputs and is accepted, and the input is graded automatically.
    given_all = list(given)
    manual = values.get("manualgraded") is not False and "manualgraded" in kinds
    unsupported = [n for n in dict.fromkeys(given) if n not in NATIVE_OPTIONS.get(typ, set()) and n != "manualgraded"]
    if manual and not unsupported:
        unsupported = ["manualgraded"]
    given = [n for n in given if n != "manualgraded"]
    if unsupported == ["manualgraded"]:
        implicit = " (the default of this input type)" if typ in MANUAL_BY_DEFAULT and "manualgraded" not in given_all else ""
        reason = (f"input option 'manualgraded' is unsupported for {typ} inputs: it is true here{implicit}, and STACK then leaves the grading "
                  "to a person, which the native engine does not do. Set the input option manualgraded:false to have the input graded automatically")
    else:
        reason = (f"input option {unsupported[0]!r} is unsupported for {typ} inputs (supported: {', '.join(sorted(NATIVE_OPTIONS.get(typ, ())))})"
                  if unsupported else "")
    _check(q, where + "/options", not unsupported, reason)
    flags = {}
    for name in dict.fromkeys(given):
        value = values[name]
        if name in {"mindp", "maxdp", "minsf", "maxsf"}:
            flags[name] = value if isinstance(value, str) else None
            if flags[name] is None:
                del flags[name]
        elif name == "align":
            flags[name] = value
        elif typ in {"dropdown", "checkbox", "radio"} and name in {"hideanswer", "allowempty"}:
            # stack_dropdown_input keeps the argument as a string: `allowempty:false` is the non-empty string "false", which PHP reads as true.
            flags[name] = value is not False and value != "" and value != "0"
        else:
            flags[name] = bool(value) if isinstance(value, bool) else value
    return flags, choice


def _validate_extra_options(values, kinds):
    """inputbase::validate_extra_options: the errors of the values that the options have."""
    errors = []

    def is_number(value):
        return value is False or (isinstance(value, str) and _php_numeric(value))
    for name, value in values.items():
        kind = kinds.get(name)
        if kind == FLAG and not isinstance(value, bool):
            errors.append(f"The value of the option <code>{name}</code> should be boolean, but in fact it is <code>{value}</code>.")
        elif kind == INTEGER and not is_number(value):
            errors.append(f"The value of the option <code>{name}</code> should be an integer, but in fact it is <code>{value}</code>.")
        elif kind == ALIGN and value not in ("left", "right"):
            errors.append(f"The value of the option <code>{name}</code> cannot be given as <code>{value}</code>.")
        elif kind == FNAME and value is not False and not re.fullmatch(r"([a-zA-Z]+|[a-zA-Z]+[0-9a-zA-Z_]*[0-9a-zA-Z]+)", str(value)):
            errors.append("The name of a validator function must be a valid maxima identifier in the form of letters a-zA-Z optionally followed by digits.")

    def numeric(name):
        value = values.get(name, False)
        return isinstance(value, str) and _php_numeric(value)
    if numeric("mindp") and numeric("maxdp") and float(values["mindp"]) > float(values["maxdp"]):
        errors.append("The required minimum number of numerical places exceeds the maximum number of places!")
    if numeric("minsf") and numeric("maxsf") and float(values["minsf"]) > float(values["maxsf"]):
        errors.append("The required minimum number of numerical places exceeds the maximum number of places!")
    if (numeric("mindp") or numeric("maxdp")) and (numeric("minsf") or numeric("maxsf")):
        errors.append("Do not specify requirements for both decimal places and significant figures in the same input.")
    return errors


def _question_options(name, element, native=False):
    """The question options that the engine does not read must be STACK's default
    (S-07): the build stops with every option that is not, and the values it
    supports. With `native`, every value of STACK's (STACK_OPTIONS) is read, and
    the options that differ from the default are returned as {name: value}; a
    value that STACK's list does not hold stops the build, as it stops STACK."""
    chosen, unsupported = {}, []
    for option, supported in (STACK_OPTIONS if native else QUESTION_OPTIONS).items():
        found = element.find(option)
        if found is None:
            continue
        value = (found.text or "").strip()
        if value not in supported:
            unsupported.append((option, value, supported))
        elif value != supported[0]:
            chosen[option] = value
    if unsupported and native:
        raise UnsupportedQuestion(
            name, "question/" + unsupported[0][0],
            "invalid question option" + ("s: " if len(unsupported) > 1 else ": ")
            + "; ".join(f"{option} is {value!r}, STACK accepts " + ", ".join(repr(v) for v in supported)
                        for option, value, supported in unsupported))
    if unsupported:
        raise UnsupportedQuestion(
            name, "question/" + unsupported[0][0],
            "unsupported question option" + ("s: " if len(unsupported) > 1 else ": ")
            + "; ".join(f"{option} is {value!r}, the engine supports " + " and ".join(repr(v) for v in supported)
                        for option, value, supported in unsupported)
            + ". The engine does not read these options, so the question would be graded as if they were not set")
    return chosen


def _question(element, native=False):
    name = _text(element, "name/text", "(unnamed)").strip()
    if element.get("type") != "stack":
        raise UnsupportedQuestion(name, "question/@type", f"unsupported question type {element.get('type')!r}")
    options = _question_options(name, element, native)
    inputs = [_input(name, x, native) for x in element.findall("input")]
    prts = [_prt(name, x, native) for x in element.findall("prt")]
    # An information item (no input and no response tree) is a question of STACK; only the native engine reads one. A tree with no input
    # (it would grade an empty answer) and an input with no tree are not that, and are refused as before.
    _check(name, "inputs", (bool(inputs) or (native and not prts)) and len({x["name"] for x in inputs}) == len(inputs), "requires unique inputs")
    _check(name, "prts", len({x["name"] for x in prts}) == len(prts), "requires unique response trees")
    for prt in prts:
        for node in prt["nodes"]:
            _check(name, f"prt[{prt['name']}]/node[{node['name']}]/sans", bool(node["student"]), "empty student expression")
            if node["test"] == "PythonChecker":
                from .check import checker_spec
                try:
                    checker_spec(node["options"])
                except ValueError as exc:
                    raise UnsupportedQuestion(name, f"prt[{prt['name']}]/node[{node['name']}]/testoptions", str(exc)) from exc
                _check(name, f"prt[{prt['name']}]/node[{node['name']}]/sans",
                       node["student"] in {inp["name"] for inp in inputs},
                       "PythonChecker requires a direct input name")
            # The SymPy engine reads these tests from the input itself; the Maxima engine, like STACK, passes any expression.
            if not native and node["test"] in {"EqualComAss", "FacForm", "SingleFrac", "LowestTerms"}:
                _check(name, f"prt[{prt['name']}]/node[{node['name']}]/sans",
                       node["student"] in {inp["name"] for inp in inputs},
                       f"{node['test']} requires a direct input to preserve answer form")
    qtests = []
    for test in element.findall("qtest"):
        qtests.append({"testcase": _text(test, "testcase"),
                       "description": _text(test, "description"),
                       "inputs": {_text(v, "name"): _test_value(_text(v, "value"), native) for v in test.findall("testinput")},
                       # STACK (questiontype::import_xml_qtest, questiontestresult): an expected score or
                       # penalty left empty is null: the penalty then is the question's default penalty,
                       # -1 for either means "do not compare"; a missing answer note is "1-0-T".
                       "expected": {_text(v, "name"): {
                           "score": _optional_number(name, v, "expectedscore"),
                           "penalty": _approximate_thirds(_optional_number(name, v, "expectedpenalty")),
                           "note": ("1-0-T" if v.find("expectedanswernote") is None
                                    else _text(v, "expectedanswernote").strip())}
                           for v in test.findall("expected")}})
    return {"name": name, "questiontext": _rich(element, "questiontext"),
            "generalfeedback": _rich(element, "generalfeedback"),
            "specificfeedback": _rich(element, "specificfeedback"),
            "questionnote": _rich(element, "questionnote"),
            "variables": _rich(element, "questionvariables"),
            "defaultgrade": _number(name, element, "defaultgrade", "1"),
            # STACK's default penalty for a question whose XML has none is 0.1 (questiontype::import_from_xml).
            "penalty": fix_approximate_thirds(_number(name, element, "penalty", "0.1")),
            "simplify": _boolean(name, element, "questionsimplify", "1"),
            "assumepositive": _boolean(name, element, "assumepositive"),
            "assumereal": _boolean(name, element, "assumereal"),
            "inputs": inputs, "prts": prts, "qtests": qtests,
            "deployedseeds": [int(s.text) for s in element.findall("deployedseed") if s.text],
            **({"options": options} if options else {})}


def _test_value(value, native):
    """A test input `RAW:text` is the student's text unchanged (STACK itself would write a computed input with
    stack_dispvalue, so 17.50 would become 17.5). Only the native engine honours the prefix; the others read the text."""
    return value if native or not value.startswith("RAW:") else value[4:]


def import_xml(source: str | Path, *, checker: str | None = None, checker_value=1, tests=None, native=False) -> list[dict]:
    """Read a STACK Moodle XML path or XML string, omitting category entries.

    Description questions are omitted as presentational Moodle content. Every
    other unknown question type raises instead of being silently translated.

    `native` reads what only the native Maxima engine honours: every value of
    the question options, a syntax hint as placeholder, the validation styles,
    the input options hideanswer and allowempty.
    """
    if isinstance(source, Path) or (isinstance(source, str) and not source.lstrip().startswith("<")):
        root = ET.parse(source).getroot()
    else:
        root = ET.fromstring(source)
    if root.tag != "quiz":
        raise ValueError("STACK XML requires a <quiz> root")
    if checker is not None:
        from .check import validate_source
        validate_source(checker)
        if type(checker_value) not in (int, float) or not math.isfinite(checker_value) or checker_value <= 0:
            raise ValueError('checker-value must be a positive finite number')
    result = []
    for q in root.findall("question"):
        if q.get("type") in {"category", "description"}:
            continue
        question = _question(q, native)
        if checker is not None:
            _check(question['name'], 'checker', not any(p['name'] == 'checker' for p in question['prts']),
                   'The checker response-tree name is reserved when a block checker is present')
            question.update(checker=checker, checker_value=checker_value)
        # a block checker grades the inputs: it needs one
        if checker is not None:
            _check(question['name'], 'inputs', bool(question['inputs']), 'requires unique inputs')
        _check(question['name'], 'prts', bool(question['prts']) or bool(checker) or (native and not question['inputs']),
               'requires response trees or a block checker:')
        if tests is not None:
            question['authored_tests'] = tests
        result.append(question)
    return result
