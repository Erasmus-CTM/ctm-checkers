"""The agent path of variant review: export proposals, record an agent's decisions.

An agent never edits an approval file. It reads the proposals as JSON
(``export_proposals``), judges each one, and hands the verdicts back as a JSON
document (``decision_selections``), which goes through the same leased,
validated writer as the human review page. Every agent decision is recorded
with ``by: agent``, the agent's name and a reason; a person's decision on the
same variant always wins (see ``model.decide``).

No file access, source execution or grading happens here.
"""
import datetime
import json

from ctm_variants.model import VariantError, classify, is_agent, person_decision_stands
from ctm_variants.rejection_hint import rejection_hint
from ctm_variants.review import request, teacher_display

EXPORT_KIND = "ctm-variants-agent-proposals"
DECISIONS_KIND = "ctm-variants-agent-decisions"

# What an agent judges. The same text is in every export, in `--help` and in the docs.
JUDGE = (
    "Does the variant fit the intent of the template? Compare it with the question as authored: "
    "the sizes and ranges of the numbers, nice numbers rather than awkward ones, and the same difficulty as the other variants.",
    "Does the variant hit an exceptional case? Look for a division by zero, a degenerate matrix, a = b, "
    "a zero or repeated root, an answer that is also what a typical mistake gives, a model answer that the checks "
    "would not accept, and feedback or a worked solution that no longer matches the values.",
    "Approve only when the variant fits and hits no exceptional case. Otherwise reject it. "
    "Give a short reason for every decision, approvals and rejections alike: a person reads it later to decide whether to override you.",
)

_LIMITS = {"reason": 2000, "agent": 200}


def _text(value, name, limit):
    if not isinstance(value, str) or not value.strip():
        raise VariantError(name + " must be nonempty text")
    if len(value) > limit or any(ord(char) < 32 and char not in "\n\t" for char in value):
        raise VariantError(name + " is too long or has control characters")
    return value.strip()


def agent_name(value):
    value = _text(value, "agent name", _LIMITS["agent"])
    if "\n" in value or "\t" in value:
        raise VariantError("agent name must be one line")
    return value


def _decision(entry):
    if entry is None:
        return None
    result = {"status": entry["status"], "by": "agent" if is_agent(entry) else "person"}
    for key in ("agent", "reason", "date"):
        if entry.get(key):
            result[key] = entry[key]
    if result["by"] == "person" and entry.get("by"):
        result["person"] = entry["by"]
    return result


def _feedback(options):
    """The resolved texts a student sees besides the question and the solution."""
    result = {key: value for key, value in options.items()
              if "feedback" in key.lower() and isinstance(value, (str, list, dict))}
    translations = options.get("translations")
    if isinstance(translations, dict) and translations:
        result["translations"] = translations
    return result


def template_from(payload):
    """The authored template of a review request, when the request carries it.

    The wrappers' requests hold the source text of the exercise (``source``) and
    its file; an agent compares each variant with it. Nothing here reads a file.
    """
    source = payload.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    result = {"sourceFile": payload.get("sourceFile") or payload.get("file"), "source": source[:200000]}
    variables = _xml_variables(payload)
    if variables is not None:
        result["questionvariables"] = variables
    return result


def _xml_variables(payload):
    """The question variables (the random ranges) of a STACK question's XML, when the request names it.

    A STACK block holds only a few options; the ranges that decide what a variant
    looks like are in the XML. The file is read from inside the project, at most 2 MB.
    """
    options = payload.get("options")
    if not isinstance(options, dict) or not isinstance(options.get("file"), str) or not options["file"].endswith(".xml"):
        return None
    try:
        import posixpath
        import xml.etree.ElementTree as ET
        from ctm_variants.review import _path
        here = posixpath.dirname(payload.get("sourceFile") or payload.get("file") or "")
        path = _path(payload["projectRoot"], posixpath.normpath(posixpath.join(here, options["file"])))
        if path.stat().st_size > 2 * 1024 * 1024:
            return None
        for question in ET.parse(str(path)).getroot().iter("question"):
            name = question.findtext("name/text")
            if question.get("type") == "stack" and (options.get("question") in (None, name)):
                return (question.findtext("questionvariables/text") or "")[:50000]
    except Exception:
        return None
    return None


def _plan_text(data):
    """Question text and feedback that a STACK record keeps in its frozen plan."""
    plan = data.get("plan") if isinstance(data, dict) else None
    if not isinstance(plan, dict):
        return {}
    names = {"question_html": "questionHtml", "generalfeedback_html": "generalFeedbackHtml",
             "specificfeedback_html": "specificFeedbackHtml", "questionnote_html": "questionNoteHtml"}
    return {names[key]: plan[key] for key in names if isinstance(plan.get(key), str) and plan[key]}


def export_proposals(response, *, teacher_displays=None, template=None):
    """Everything the human review page shows for each proposal, as JSON data.

    ``response`` is what ``review.request`` returned. Each proposal carries its
    values, model answer, worked solution, feedback, test results, its earlier
    decision (who made it, and why) and whether an agent may still decide it.
    ``math`` and ``grading`` are the approved snapshot: the generated question
    text and the grading rules (for STACK, the inputs and the response trees).
    ``template`` is the authored source of the exercise, from ``template_from``.
    """
    teacher_displays = {} if teacher_displays is None else teacher_displays
    value = response["manifest"]
    classified = classify(value["decisions"], response["records"])
    rows = {row["candidate"]["id"]: row for row in classified["entries"] if row["candidate"] is not None}
    proposals = []
    for index, item in enumerate(response["records"]):
        row = rows.get(item["id"])
        entry = row["entry"] if row else None
        state = row["state"] if row else "new"
        current = entry is not None and state in ("current", "moved")
        tests = item.get("tests")
        passed = tests.get("passed") if isinstance(tests, dict) else None
        options = item.get("data", {}).get("options", {})
        options = options if isinstance(options, dict) else {}
        displays = teacher_displays.get(item["id"], item.get("teacherDisplay", {}))
        displays = displays if isinstance(displays, dict) else {}
        teacher = []
        for field, answer in item["snapshot"]["teacher"]:
            shown = teacher_display(displays.get(field))
            teacher.append({"field": field, "input": answer, **({"latex": shown["latex"]} if shown and shown["latex"] else {})})
        locked = entry is not None and person_decision_stands(entry, item["hash"])
        proposal = {
            "id": item["id"], "hash": item["hash"], "number": entry["n"] if entry else None,
            "state": state,
            "status": entry["status"] if current else "undecided",
            "needsDecision": not current,
            "decision": _decision(entry),
            "canDecide": not locked,
            "note": item.get("note", ""),
            "variables": item["snapshot"]["variables"],
            "modelAnswer": teacher,
            "studentView": options.get("question", ""),
            "workedSolution": options.get("solution", ""),
            "feedback": _feedback(options),
            "contextText": options.get("context-text", ""),
            "authoredTests": options.get("tests", []),
            "math": item["snapshot"]["math"],
            "grading": item["snapshot"]["grading"],
            **({"stack": _plan_text(item.get("data"))} if _plan_text(item.get("data")) else {}),
            "tests": tests if tests is not None else {},
            "testsPassed": passed is True,
            "canApprove": passed is True,
        }
        if locked:
            proposal["lockedBy"] = ("a person's decision on this variant stands; "
                                    "an agent cannot change it" if entry["hash"] == item["hash"]
                                    else "a person rejected this variant; an agent cannot change that")
        if state == "changed":
            before, after = entry["snapshot"], item["snapshot"]
            proposal["answersUnchanged"] = dict(before["teacher"]) == dict(after["teacher"])
            changes = []
            for category in ("variables", "teacher"):
                old, new = dict(before[category]), dict(after[category])
                for key in dict.fromkeys([*old, *new]):
                    changes.append({"category": category, "name": key, "was": old.get(key), "now": new.get(key),
                                    "changed": old.get(key) != new.get(key)})
            proposal["changes"] = changes
        proposals.append(proposal)
    gone = [{"id": row["entry"]["id"], "hash": row["entry"]["hash"], "number": row["entry"]["n"],
             "status": row["entry"]["status"], "decision": _decision(row["entry"]),
             "note": "absent from the current source; an agent cannot decide it"}
            for row in classified["entries"] if row["state"] == "gone"]
    return {
        "version": 1, "kind": EXPORT_KIND, "question": value["question"], "baseHash": response["baseHash"],
        "judge": list(JUDGE),
        "template": template,
        "howToDecide": ("Write {\"version\": 1, \"baseHash\": <baseHash from this file>, \"decisions\": [{\"id\", \"hash\", "
                        "\"status\": \"approved\" or \"rejected\", \"reason\"}]} and record it with "
                        "--agent NAME --decisions FILE. Record decisions only this way: never edit the approval files, "
                        "never run a decide or decide-many request, never apply a review page download and never tick the "
                        "pull request checklist, because those record a person's decision."),
        "counts": {name: sum(item["state"] == name for item in proposals) for name in ("new", "changed", "current", "moved")}
                  | {"gone": len(gone), "needDecision": sum(item["needsDecision"] for item in proposals)},
        "rejectionHint": rejection_hint(value["decisions"]),
        "proposals": proposals, "gone": gone,
    }


def _document(document):
    if isinstance(document, list):
        document = {"version": 1, "decisions": document}
    if (not isinstance(document, dict) or document.get("version") != 1
            or set(document) - {"version", "kind", "baseHash", "decisions"}):
        if isinstance(document, dict) and "agent" in document:
            raise VariantError("name the agent with --agent, not in the decisions file")
        raise VariantError("decisions file must be {\"version\": 1, \"baseHash\": ..., \"decisions\": [...]}")
    if document.get("kind", DECISIONS_KIND) != DECISIONS_KIND:
        raise VariantError("decisions file has the wrong kind")
    if "baseHash" not in document:
        raise VariantError("decisions file needs the baseHash copied from the export (null when the export has null), "
                           "so that a change made meanwhile, by a person or an agent, is not overwritten")
    base = document["baseHash"]
    if base is not None and not isinstance(base, str):
        raise VariantError("baseHash must be text or null")
    items = document.get("decisions")
    if not isinstance(items, list) or not items:
        raise VariantError("decisions file needs a nonempty decisions list")
    return base, items


def decision_selections(response, document, agent, *, date=None):
    """Check an agent's decisions against the current proposals and return selections.

    All problems are collected, and nothing is returned unless there are none, so
    a bad decision never leaves the batch half recorded. The selections are what
    ``review.apply_decisions`` takes; the lease is the baseHash of the document.
    """
    agent = agent_name(agent)
    base, items = _document(document)
    date = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    current = {item["id"]: item for item in response["records"]}
    rows = {row["candidate"]["id"]: row for row in classify(response["manifest"]["decisions"], response["records"])["entries"]
            if row["candidate"] is not None}
    selections, problems, seen = [], [], set()
    for index, item in enumerate(items, 1):
        where = "decision {}".format(index)
        if (not isinstance(item, dict) or set(item) != {"id", "hash", "status", "reason"}):
            problems.append(where + ": needs exactly id, hash, status and reason")
            continue
        locator = item["id"]
        where += " ({})".format(locator if isinstance(locator, str) else "?")
        if not isinstance(locator, str) or locator not in current:
            problems.append(where + ": not a current proposal; export again")
            continue
        if locator in seen:
            problems.append(where + ": decided twice")
            continue
        seen.add(locator)
        record = current[locator]
        if item["hash"] != record["hash"]:
            problems.append(where + ": hash differs from the current proposal; export again")
            continue
        if item["status"] not in ("approved", "rejected"):
            problems.append(where + ": status must be approved or rejected")
            continue
        try:
            reason = _text(item["reason"], "reason", _LIMITS["reason"])
        except VariantError as error:
            problems.append(where + ": a reason is required for every agent decision (" + str(error) + ")")
            continue
        tests = record.get("tests")
        if item["status"] == "approved" and not (isinstance(tests, dict) and tests.get("passed") is True):
            problems.append(where + ": a variant whose tests did not pass cannot be approved")
            continue
        row = rows.get(locator)
        if row is not None and person_decision_stands(row["entry"], record["hash"]):
            problems.append(where + ": a person's decision stands; an agent cannot change it")
            continue
        selections.append({"id": locator, "hash": record["hash"], "status": item["status"],
                           "reason": reason, "agent": agent, "date": date})
    if problems:
        raise VariantError("agent decisions not recorded: " + "; ".join(problems))
    return base, selections


def approve_again_selections(response, agent, *, reason=None, date=None):
    """A blind bulk re-approval as the agent, for use after a pin or package change.

    It takes every changed variant whose earlier decision was an approval (a person's
    stale one too, which is then recorded as the agent's) when the model answers are
    unchanged and the tests pass. It does not read the changed text and it touches no
    current decision. It is not the review page's button, which leaves out what an agent decided.
    """
    agent = agent_name(agent)
    reason = _text(reason or "Approved again by the bulk action: the question changed, the model answers are unchanged "
                   "and the tests pass.", "reason", _LIMITS["reason"])
    date = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    selections = []
    for row in classify(response["manifest"]["decisions"], response["records"])["entries"]:
        candidate, entry = row["candidate"], row["entry"]
        if (row["state"] != "changed" or entry["status"] != "approved"
                or dict(entry["snapshot"]["teacher"]) != dict(candidate["snapshot"]["teacher"])
                or not (isinstance(candidate.get("tests"), dict) and candidate["tests"].get("passed") is True)):
            continue
        selections.append({"id": candidate["id"], "hash": candidate["hash"], "status": "approved",
                           "reason": reason, "agent": agent, "date": date})
    if not selections:
        raise VariantError("no changed variant with unchanged answers and passing tests to approve again")
    return response["baseHash"], selections


def summary(after, selections, agent):
    """Short account of what was recorded, for the agent's own log."""
    decided = {item["id"] for item in selections}
    undecided = [row["candidate"]["id"] for row in classify(after["manifest"]["decisions"], after["records"])["entries"]
                 if row["candidate"] is not None and row["state"] not in ("current", "moved")]
    undecided += [item["id"] for item in classify(after["manifest"]["decisions"], after["records"])["new"]]
    return {"saved": True, "agent": agent, "baseHash": after["baseHash"],
            "approved": [item["id"] for item in selections if item["status"] == "approved"],
            "rejected": [item["id"] for item in selections if item["status"] == "rejected"],
            "stillUndecided": [key for key in undecided if key not in decided]}


def record(payload, document, agent, *, approve_again=False, reason=None, date=None):
    """Record an agent's decisions through the leased writer; return the summary.

    ``payload`` is the version 1 review request (action resolve) that names the
    manifest and carries the component-resolved records.
    """
    if payload.get("action", "resolve") != "resolve":
        raise VariantError("the agent path starts from a resolve request")
    response = request(payload)
    if approve_again:
        base, selections = approve_again_selections(response, agent, reason=reason, date=date)
    else:
        base, selections = decision_selections(response, document, agent, date=date)
    try:
        after = request({**payload, "action": "decide-many", "baseHash": base, "decisions": selections})
    except VariantError as error:
        if "manifest changed" in str(error) or "manifest is locked" in str(error):
            raise VariantError("{}; export again and decide again, nothing was recorded".format(error)) from error
        raise
    return summary(after, selections, agent_name(agent))


AGENT_ENVIRONMENT = ("CLAUDECODE", "AI_AGENT")


def refuse_person_request(payload, environ):
    """Stop an agent from recording a person's decision by a plain decide request.

    A decide or decide-many request without --agent records a person's decision.
    Agents announce themselves in the environment (Claude Code sets CLAUDECODE,
    others AI_AGENT); a person who runs this inside such a shell can unset it.
    """
    if payload.get("action", "resolve") in ("decide", "decide-many") and any(environ.get(name) for name in AGENT_ENVIRONMENT):
        raise VariantError("this is an agent session ({}): a decide request would record a person's decision. "
                           "Use --agent NAME with --decisions (see --help). A person who wants to record their own decision "
                           "runs this command in their own terminal, outside the agent session, or without {}"
                           .format(", ".join(name for name in AGENT_ENVIRONMENT if environ.get(name)),
                                   " and ".join(AGENT_ENVIRONMENT)))


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
