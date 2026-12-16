"""Component-neutral approved variant records. AGPL-3.0-or-later.

Native authoring code, deliberately outside the browser wheel. Components
supply canonical maths/teacher/grading data; this module does not grade answers.
"""
import copy
import hashlib
import json
import re


class VariantError(ValueError):
    pass


def is_agent(entry):
    """True for a decision that an agent recorded.

    The ``agent`` key is the marker; ``validate_entries`` requires it to come with
    ``by: agent``, a nonempty name and a ``reason``. Every other record is a
    person's decision, which includes all records written before agents existed
    (they have no ``agent`` key, whatever free text their ``by`` field holds: a
    name, a GitHub login, even "agent", or nothing).
    """
    return isinstance(entry, dict) and "agent" in entry


def decided_by(entry):
    return "agent" if is_agent(entry) else "person"


def person_decision_stands(entry, content_hash):
    """True when an agent may not replace this decision: a person decided this very
    content, or a person rejected the variant (whatever its content is now). A
    person's approval of older content is stale and may be replaced."""
    return (isinstance(entry, dict) and not is_agent(entry)
            and (entry["hash"] == content_hash or entry["status"] == "rejected"))


def _stack_record(row):
    return (isinstance(row, dict) and isinstance(row.get('snapshot'), dict)
            and isinstance(row['snapshot'].get('grading'), dict)
            and row['snapshot']['grading'].get('component') == 'ctm-stack')


def canonical(value):
    def validate(item):
        if isinstance(item, dict):
            if any(not isinstance(key, str) for key in item):
                raise VariantError("variant object keys must be strings")
            for child in item.values():
                validate(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                validate(child)
        elif item is not None and not isinstance(item, (str, int, float, bool)):
            raise VariantError("variant data is not JSON: " + type(item).__name__)
    validate(value)
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError) as error:
        raise VariantError(str(error)) from error


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def content_hash(value):
    """Hash ordered maths/teacher data and effective grading semantics."""
    return digest({key: value[key] for key in ("math", "teacher", "grading")})[:16]


def snapshot(math_segments, teacher, grading, variables=None):
    """Retain a verifiable approval payload independently of current source.

    Content excludes variable names/unused helpers; the full checksum also
    protects stored display values. Digests detect inconsistency, not authorship.
    """
    if not isinstance(math_segments, list) or any(not isinstance(value, str) for value in math_segments):
        raise VariantError("math segments must be an ordered list of canonical strings")
    if not isinstance(teacher, dict) or any(not isinstance(key, str) or not key or not isinstance(value, str)
                                          for key, value in teacher.items()):
        raise VariantError("teacher answers must be a named mapping of canonical strings")
    if not isinstance(grading, dict):
        raise VariantError("grading options must be a mapping")
    variables = {} if variables is None else variables
    if not isinstance(variables, dict) or any(not isinstance(key, str) or not isinstance(value, str)
                                            for key, value in variables.items()):
        raise VariantError("snapshot variable values must be canonical strings")
    value = {"math": list(math_segments), "teacher": list(map(list, teacher.items())),
             "grading": copy.deepcopy(grading), "variables": dict(variables)}
    value["checksum"] = digest(value)
    return value


def validate_snapshot(value):
    if not isinstance(value, dict) or set(value) != {"math", "teacher", "grading", "variables", "checksum"}:
        raise VariantError("invalid approved snapshot schema")
    checksum = value["checksum"]
    body = {key: item for key, item in value.items() if key != "checksum"}
    if not isinstance(checksum, str) or not re.fullmatch("[0-9a-f]{64}", checksum) or digest(body) != checksum:
        raise VariantError("approved snapshot checksum differs; regenerate it with the authoring tools")
    teacher = value["teacher"]
    if (not isinstance(teacher, list) or any(not isinstance(item, list) or len(item) != 2 for item in teacher)
            or any(not isinstance(item[0], str) for item in teacher)
            or len({item[0] for item in teacher}) != len(teacher)):
        raise VariantError("invalid or duplicate snapshot teacher fields")
    rebuilt = snapshot(value["math"], dict(teacher), value["grading"], value["variables"])
    if rebuilt != value:
        raise VariantError("approved snapshot is not canonical")
    return value


def candidate(locator, approved_snapshot, *, note="", data=None, tests=None):
    if not isinstance(locator, str) or not locator:
        raise VariantError("a candidate needs a nonempty locator")
    validate_snapshot(approved_snapshot)
    if not isinstance(note, str):
        raise VariantError("variant note must be text")
    data = {} if data is None else data
    tests = {} if tests is None else tests
    if not isinstance(data, dict) or not isinstance(tests, (dict, list)):
        raise VariantError("candidate data must be a mapping and tests a mapping or list")
    canonical(data)
    canonical(tests)
    return {"id": locator, "hash": content_hash(approved_snapshot), "note": note,
            "snapshot": copy.deepcopy(approved_snapshot), "data": copy.deepcopy(data),
            "tests": copy.deepcopy(tests)}


def validate_entries(entries):
    if not isinstance(entries, list):
        raise VariantError("manifest entries must be a list")
    numbers, ids = set(), set()
    stack = bool(entries) and all(_stack_record(e) for e in entries)
    allowed = {"n", "id", "hash", "status", "note", "snapshot", "by", "date", "reason", "agent"}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - allowed:
            raise VariantError("unknown manifest entry keys")
        if not {"n", "id", "hash", "status", "snapshot"}.issubset(entry):
            raise VariantError("manifest entry is missing identity, status or snapshot")
        n, locator = entry["n"], entry["id"]
        if type(n) is not int or n <= 0 or n in numbers:
            raise VariantError("variant numbers must be unique positive integers")
        identity = (locator, entry.get('hash')) if stack else locator
        if not isinstance(locator, str) or not locator or identity in ids:
            raise VariantError("variant locators must be unique nonempty strings")
        numbers.add(n)
        ids.add(identity)
        if entry["status"] not in ("approved", "rejected"):
            raise VariantError("manifest status must be approved or rejected")
        for name in ("note", "by", "date", "reason", "agent"):
            if name in entry and not isinstance(entry[name], str):
                raise VariantError(name + " must be text")
        if "agent" in entry and (entry.get("by") != "agent" or not entry["agent"].strip()
                                 or not entry.get("reason", "").strip()):
            raise VariantError("an agent decision needs by: agent, the agent's name and a reason")
        validate_snapshot(entry["snapshot"])
        if entry["hash"] != content_hash(entry["snapshot"]):
            raise VariantError("variant hash differs from the approved snapshot")
    return entries


def _candidates(items):
    if not isinstance(items, list):
        raise VariantError("candidates must be a list")
    by_id, by_hash = {}, {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise VariantError("invalid candidate identity")
        if item["id"] in by_id:
            raise VariantError("duplicate candidate locator: " + item["id"])
        validate_snapshot(item.get("snapshot"))
        if item.get("hash") != content_hash(item["snapshot"]):
            raise VariantError("candidate hash differs from its content")
        by_id[item["id"]] = item
        by_hash.setdefault(item["hash"], []).append(item)
    return by_id, by_hash


def classify(entries, candidates, *, hash_first=None):
    """Reserve exact identities, then move globally unambiguous content.

    Math retains a changed existing locator. STACK records carry their backend
    provenance in grading data and reserve unambiguous content before locators.
    """
    validate_entries(entries)
    if hash_first is None:
        rows = candidates or entries
        hash_first = bool(rows) and all(_stack_record(row) for row in rows)
    by_id, by_hash = _candidates(candidates)
    old_hashes = {}
    for entry in entries:
        old_hashes.setdefault(entry["hash"], []).append(entry)
    matches, used = {}, set()
    for entry in entries:
        exact = by_id.get(entry["id"])
        if exact is not None and exact["hash"] == entry["hash"]:
            matches[entry["n"]] = ("current", exact)
            used.add(exact["id"])
    if not hash_first:
        for entry in entries:
            exact = by_id.get(entry["id"])
            if entry["n"] not in matches and exact is not None and exact["id"] not in used:
                matches[entry["n"]] = ("changed", exact)
                used.add(exact["id"])
    for entry in entries:
        if entry["n"] in matches:
            continue
        same = by_hash.get(entry["hash"], [])
        if len(same) == 1 and len(old_hashes[entry["hash"]]) == 1 and same[0]["id"] not in used:
            matches[entry["n"]] = ("moved", same[0])
            used.add(same[0]["id"])
    for entry in entries:
        if entry["n"] in matches:
            continue
        exact = by_id.get(entry["id"])
        if exact is not None and exact["id"] not in used:
            matches[entry["n"]] = ("changed", exact)
            used.add(exact["id"])
        else:
            matches[entry["n"]] = ("gone", None)
    results = [{"state": matches[entry["n"]][0], "entry": copy.deepcopy(entry),
                "candidate": copy.deepcopy(matches[entry["n"]][1])} for entry in entries]
    return {"entries": results, "new": [copy.deepcopy(item) for item in candidates if item["id"] not in used]}


def decide(entries, candidates, locator, status, *, by="", date="", reason="", agent=""):
    """Update one decision from all candidates; never recycle a number.

    ``agent`` names the model or tool of an agent decision. It requires a
    reason, records ``by: agent``, and can never replace a person's decision of
    the same content or a person's rejection (a person's decision wins).
    """
    validate_entries(entries)
    by_id, unused = _candidates(candidates)
    if locator not in by_id:
        raise VariantError("decision locator is absent from the candidate set")
    if status not in ("approved", "rejected"):
        raise VariantError("decision must be approved or rejected")
    for value in (by, date, reason, agent):
        if not isinstance(value, str):
            raise VariantError("decision metadata must be text")
    if agent:
        if by not in ("", "agent"):
            raise VariantError("an agent decision cannot carry another by value")
        if not agent.strip() or not reason.strip():
            raise VariantError("an agent decision needs the agent's name and a reason")
        by = "agent"
    item = by_id[locator]
    if agent and status == "approved" and not (isinstance(item.get("tests"), dict) and item["tests"].get("passed") is True):
        raise VariantError("an agent cannot approve a variant whose tests did not pass: " + locator)
    stack = item['snapshot']['grading'].get('component') == 'ctm-stack'
    if stack:
        rows = classify(entries, candidates)['entries']
        # Carry the whole unambiguous mapping at once: seeds can exchange
        # content. Stable numbers belong to approved content, not a reused seed.
        entries = [dict(row['entry'], id=row['candidate']['id'])
                   if row['state'] == 'moved' else copy.deepcopy(row['entry']) for row in rows]
        matched = next((row for row in rows if row['candidate'] is not None and row['candidate']['id'] == locator), None)
        previous = next((entry for entry in entries if matched and entry['n'] == matched['entry']['n']), None)
    else:
        previous = next((entry for entry in entries if entry["id"] == locator), None)
    if previous is None:
        rows = classify(entries, candidates)["entries"]
        previous = next((row["entry"] for row in rows
                         if row["state"] == "moved" and row["candidate"]["id"] == locator), None)
    if agent and previous is not None and person_decision_stands(previous, item["hash"]):
        raise VariantError("a person's decision stands: an agent cannot change the decision on {}".format(locator))
    number = previous["n"] if previous else max([entry["n"] for entry in entries] + [0]) + 1
    updated = {"n": number, "id": locator, "hash": item["hash"], "status": status,
               "snapshot": copy.deepcopy(item["snapshot"]), "note": item.get("note", ""), "by": by, "date": date}
    if reason:
        updated["reason"] = reason
    if agent:
        updated["agent"] = agent
    result = [copy.deepcopy(entry) for entry in entries if previous is None or entry["n"] != previous["n"]]
    result.append(updated)
    result.sort(key=lambda entry: entry["n"])
    validate_entries(result)
    return result
