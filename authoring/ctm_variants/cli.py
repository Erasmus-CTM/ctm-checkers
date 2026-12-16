"""File/request adapter for the native manifest engine."""
import argparse
import json
import os
from pathlib import Path
import sys

AGENT_HELP = """
review by an agent (no api key; the agent is the one running these commands).
an agent records decisions only with --agent. never run a decide or decide-many request, apply a
review page download or tick the pull request checklist: those record a person's decision, and
this command refuses a plain decide request when CLAUDECODE or AI_AGENT is set.
request.json is the review request: version 1, projectRoot, manifest, label, the current records
and, to give the agent the template, source and sourceFile (for STACK also options.file and
options.question, to read the question variables). take it from the review output of the
wrapper (question-variants.py review of math-exercise or ctm-stack): copy its records unchanged
into the envelope, because the test results inside the records decide what may be approved.
  1. export the proposals as JSON, with everything the review page shows:
       ctm-variants.py request.json --agent-export proposals.json
  2. judge every proposal (see "judge" in the export) and write decisions.json:
       {"version": 1, "baseHash": "<baseHash from proposals.json>",
        "decisions": [{"id": "...", "hash": "...", "status": "approved" or "rejected",
                       "reason": "one or two sentences"}]}
     id, hash and baseHash are copied from the export. A reason is required for
     every decision, approvals too. Only proposals with canDecide true can be decided.
  3. record the decisions (they are stored as made by an agent, with its name):
       ctm-variants.py request.json --agent "Claude Opus 5.5 via Claude Code" --decisions decisions.json
  also: --agent NAME --approve-again   a blind bulk re-approval as the agent, for use after a pin or
        package change: it takes the changed variants whose earlier decision was an approval (a
        person's stale approval too, recorded as the agent's) when their model answers are unchanged
        and their tests pass. it does not read the changed text and touches no current decision.
never edit the approval files by hand. a person's decision on the same variant always wins,
and the review page marks the agent's decisions so that a person can override them.
"""


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog=AGENT_HELP,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("request", nargs="?", type=Path, help="JSON operation request")
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--html", type=Path, help="write disconnected keyboard review")
    agent = parser.add_argument_group("review by an agent")
    agent.add_argument("--agent-export", type=Path, metavar="FILE",
                       help="write the proposals as JSON for an agent to judge (- for standard output)")
    agent.add_argument("--agent", metavar="NAME",
                       help="name of the model or tool that decides, e.g. 'Claude Opus 5.5 via Claude Code'")
    agent.add_argument("--decisions", type=Path, metavar="FILE",
                       help="record the agent's decisions from this JSON file (needs --agent)")
    agent.add_argument("--approve-again", action="store_true",
                       help="as the agent: approve again the changed variants with unchanged answers and passing tests (needs --agent)")
    agent.add_argument("--reason", help="reason recorded by --approve-again")
    args = parser.parse_args(argv)
    if args.stdin == (args.request is not None):
        parser.error("provide one request file or --stdin")
    modes = [bool(args.agent_export), bool(args.decisions), args.approve_again]
    if sum(modes) > 1:
        parser.error("use one of --agent-export, --decisions, --approve-again")
    if (args.decisions or args.approve_again) and not args.agent:
        parser.error("--decisions and --approve-again need --agent NAME")
    if args.agent and not (args.decisions or args.approve_again):
        parser.error("--agent goes with --decisions or --approve-again")
    if args.reason and not args.approve_again:
        parser.error("--reason goes with --approve-again")
    try:
        from ctm_variants.review import request, document
        payload = json.load(sys.stdin) if args.stdin else _read(args.request)
        if not (args.agent_export or args.decisions or args.approve_again):
            from ctm_variants import agent as guard
            guard.refuse_person_request(payload, os.environ)
        if args.agent_export or args.decisions or args.approve_again:
            from ctm_variants import agent as agent_path
            if payload.get("action", "resolve") != "resolve":
                raise ValueError("the agent path starts from a resolve request")
            if args.agent_export:
                result = request(payload)
                content = agent_path.dump(agent_path.export_proposals(result, template=agent_path.template_from(payload)))
                if str(args.agent_export) == "-":
                    sys.stdout.write(content)
                else:
                    args.agent_export.write_text(content, encoding="utf-8")
                    print(json.dumps({"exported": len(result["records"]), "file": str(args.agent_export),
                                      "baseHash": result["baseHash"]}))
            else:
                result = agent_path.record(payload, _read(args.decisions) if args.decisions else None, args.agent,
                                           approve_again=args.approve_again, reason=args.reason)
                print(json.dumps(result, ensure_ascii=False, allow_nan=False))
            if args.html is not None:
                args.html.write_bytes(document(request(payload)).encode("utf-8"))
            return 0
        result = request(payload)
        if args.html is not None:
            args.html.write_bytes(document(result).encode("utf-8"))
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
        return 0
    except Exception as error:
        print("variant authoring failed: {}".format(error), file=sys.stderr)
        return 1
