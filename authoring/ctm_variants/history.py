"""Versioned review history and optimistic atomic writes. AGPL-3.0-or-later."""
import copy
import json
import os
from pathlib import Path
import tempfile

from ctm_variants.model import VariantError, _candidates, canonical, decide, digest, is_agent, validate_entries

APPROVAL_LEVELS = ("required", "agent", "optional")


def empty(question):
    if not isinstance(question, str) or not question:
        raise VariantError("history requires a question label")
    return {"version": 1, "question": question, "proposals": [], "decisions": [], "events": []}


def validate(value):
    keys = {"version", "question", "proposals", "decisions", "events"}
    # Keys beyond these five (``owner`` is one) are optional; a key this version does not know is accepted and not read,
    # so that a history written by a later version still loads.
    if (type(value) is not dict or not keys <= set(value)
            or type(value["version"]) is not int or value["version"] != 1):
        raise VariantError("invalid review history/version")
    # The question (page and component) that saved this history. Histories saved before it was recorded have none.
    owner = value.get("owner")
    if "owner" in value and (type(owner) is not dict or set(owner) != {"file", "component"}
            or any(type(item) is not str or not item for item in owner.values())):
        raise VariantError("invalid review history owner")
    empty(value["question"])
    validate_entries(value["decisions"])
    if type(value["proposals"]) is not list or type(value["events"]) is not list:
        raise VariantError("review history proposals/events must be lists")
    identities = set()
    for proposal in value["proposals"]:
        if type(proposal) is not dict or set(proposal) != {"record", "tape"}:
            raise VariantError("invalid proposal history record")
        record = proposal["record"]
        _candidates([record])
        identity = (record["id"], record["hash"])
        if identity in identities:
            raise VariantError("duplicate proposal version")
        identities.add(identity)
        canonical(proposal["tape"])
    replayed = []
    for event in value["events"]:
        if type(event) is not dict or set(event) != {"before", "after"}:
            raise VariantError("invalid decision event")
        validate_entries(event["before"])
        validate_entries(event["after"])
        if event["before"] != replayed:
            raise VariantError("decision history chain differs")
        replayed = event["after"]
    if replayed != value["decisions"]:
        raise VariantError("decision history does not match current decisions")
    canonical(value)
    return value


def append_proposals(value, proposals):
    result = copy.deepcopy(validate(value))
    known = {(p["record"]["id"], p["record"]["hash"]): p for p in result["proposals"]}
    for proposal in proposals:
        record = proposal["record"]
        key = (record["id"], record["hash"])
        if key in known:
            if known[key] != proposal:
                raise VariantError("existing proposal version was modified")
            continue
        result["proposals"].append(copy.deepcopy(proposal))
        known[key] = proposal
    return validate(result)


def decision(value, candidates, locator, status, **metadata):
    result = copy.deepcopy(validate(value))
    selected = next((item for item in candidates if item.get("id") == locator), None)
    def retained(proposal):
        record = proposal["record"]
        return (record["id"] == selected["id"] and record["hash"] == selected["hash"]
                and all(record["snapshot"][key] == selected["snapshot"][key]
                        for key in ("math", "teacher", "grading")))
    if selected is None or not any(retained(p) for p in result["proposals"]):
        raise VariantError("a decision requires its retained proposal and replay tape")
    updated = decide(result["decisions"], candidates, locator, status, **metadata)
    if updated != result["decisions"]:
        result["events"].append({"before": copy.deepcopy(result["decisions"]), "after": copy.deepcopy(updated)})
        result["decisions"] = updated
    return validate(result)


def retire(value, candidates, locator, content_hash, **metadata):
    """Reject a gone approval using its retained proof; never revive absent math."""
    from ctm_variants.model import classify
    validate(value)
    rows = classify(value["decisions"], candidates)["entries"]
    row = next((row for row in rows if row["entry"]["id"] == locator and row['entry']['hash'] == content_hash), None)
    if (row is None or row["state"] != "gone" or row["entry"]["hash"] != content_hash
            or row["entry"]["status"] != "approved" or not isinstance(metadata.get("reason"), str)
            or not metadata["reason"].strip()):
        raise VariantError("retirement requires a gone approved entry, exact hash and reason")
    entry = row["entry"]
    retained = next((p["record"] for p in value["proposals"]
        if p["record"]["id"] == locator and p["record"]["hash"] == content_hash
        and all(p["record"]["snapshot"][key] == entry["snapshot"][key]
                for key in ("math", "teacher", "grading"))), None)
    if retained is None:
        raise VariantError("retirement requires its retained proposal and replay tape")
    selected = copy.deepcopy(retained)
    selected["snapshot"] = copy.deepcopy(entry["snapshot"])
    selected["note"] = entry.get("note", "")
    return decision(value, [*candidates, selected], locator, "rejected", **metadata)


def publication(entries, candidates, *, approval="required", render_mode="publish", target=25):
    """Select current decisions only; changed/rejected records never deploy.

    The approval level says whose approvals count: ``required`` counts decisions
    by a person only, ``agent`` counts decisions by a person or by an agent, and
    ``optional`` lets variants without an approval publish too. A rejection by
    anyone keeps a variant out of every level.

    The result has ``warnings`` (things the teacher should look at, which a strict
    build stops on) and ``notes`` (information only). That some published variants
    were approved by an agent only is a note at ``agent``, because that level was
    chosen on purpose, and a warning at ``required``, where those variants are
    left out.
    """
    from ctm_variants.model import classify
    if approval not in APPROVAL_LEVELS or render_mode not in ("publish", "preview", "review"):
        raise VariantError("invalid approval/render mode")
    if type(target) is not int or target < 1:
        raise VariantError("variant target must be a positive integer")
    classified = classify(entries, candidates)
    approved, agent_only, rejected = set(), set(), set()
    for row in classified["entries"]:
        if row["candidate"] is not None and row["entry"]["status"] == "rejected":
            rejected.add(row["candidate"]["id"])
        if row["candidate"] is not None and row["state"] in ("current", "moved"):
            if row["entry"]["status"] != "approved":
                rejected.add(row["candidate"]["id"])
            elif approval == "required" and is_agent(row["entry"]):
                agent_only.add(row["candidate"]["id"])
            else:
                approved.add(row["candidate"]["id"])
                if is_agent(row["entry"]):
                    agent_only.add(row["candidate"]["id"])
    if render_mode == "publish" and approval != "optional" and not approved:
        if approval == "required":
            message = "required variants publishing needs at least one current approved variant"
            if agent_only:
                message += " (a person's approval; {} current {} only an agent's approval, which counts at approval: agent)".format(
                    len(agent_only), "variant has" if len(agent_only) == 1 else "variants have")
        else:
            message = "agent variants publishing needs at least one current approved variant (by a person or an agent)"
        raise VariantError(message)
    selected = [item["id"] for item in candidates if item["id"] in approved or
                ((approval == "optional" or render_mode != "publish") and item["id"] not in rejected)]
    warnings, notes = [], []
    if len(approved) < target:
        warnings.append("{} current approved variant{}; target {}".format(len(approved), "" if len(approved) == 1 else "s", target))
    if any(key not in approved for key in selected):
        warnings.append("unapproved variants are visible in explicit optional/review mode")
    if approval == "required" and agent_only:
        warnings.append("{} current {} approved by an agent only {} not published at approval: required".format(
            len(agent_only), "variant" if len(agent_only) == 1 else "variants", "is" if len(agent_only) == 1 else "are"))
    if approval == "agent" and agent_only:
        notes.append("{} of {} published {} {} approved by an agent only".format(
            len(agent_only), len(approved), "variant" if len(approved) == 1 else "variants",
            "was" if len(agent_only) == 1 else "were"))
    return {"ids": selected, "warnings": warnings, "notes": notes}


def load(path, question):
    path = Path(path)
    if not path.exists():
        return empty(question), None
    value = validate(json.loads(path.read_text(encoding="utf-8")))
    if value["question"] != question:
        raise VariantError("manifest belongs to another question")
    return value, digest(value)


def write(path, value, *, base_hash):
    """Reject concurrent/stale writes, then replace within the same directory."""
    validate(value)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    try:
        handle = lock.open("x", encoding="utf-8")
    except FileExistsError as error:
        raise VariantError("manifest is locked by another writer; retry after it finishes") from error
    temporary = None
    try:
        with handle:
            current, actual = load(path, value["question"])
            if actual != base_hash:
                raise VariantError("manifest changed; reload before saving decisions")
            for field in ("proposals", "events"):
                if value[field][:len(current[field])] != current[field]:
                    raise VariantError("existing {} history cannot be rewritten".format(field))
            with tempfile.NamedTemporaryFile(mode="wb", prefix=path.name + ".", suffix=".tmp",
                                             dir=str(path.parent), delete=False) as output:
                temporary = Path(output.name)
                output.write((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
                output.flush()
                os.fsync(output.fileno())
            os.replace(str(temporary), str(path))
        return digest(value)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        lock.unlink()
