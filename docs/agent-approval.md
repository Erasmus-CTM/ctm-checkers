# Agent approval of generated variants

A variant is a generated version of a question with its own numbers. Before a
variant reaches students, someone decides whether it is good. Until now that
someone was always a person. `approval: agent` adds a second way: an agent
(a language model working in the author's session) reads the proposals and
approves or rejects them, and says why. It is better than no approval at all,
and a person can look at every agent decision afterwards and override it.

The code is `authoring/ctm_variants/` (`model.py`, `history.py`, `review.py`,
and `agent.py` for the agent path). It is installed beside the checkers as
`native-authoring` (`tools/build_authoring.py`) and used by the math-exercise
and ctm-stack wrappers; it is not part of the browser wheels, and grading is not
touched.

## The three levels

The level is the `approval` setting of the project (`ctm-assessment: variants:
approval:`), read by `history.publication()`.

| Level | Which decisions let a variant publish |
| --- | --- |
| `required` (the default) | Only decisions made by a person. |
| `agent` | Decisions made by a person or by an agent. |
| `optional` | Unapproved variants may publish too (unchanged). |

A rejection by anyone, a person or an agent, keeps a variant out at every level.
A changed question makes decisions stale for persons and agents alike: the
variant must be decided again.

At `required`, a variant that only an agent approved is not published, and the
build says how many there are. At `agent`, the build says how many of the
published variants were approved by an agent only.

## What a decision records

Every decision in the approval file has the fields it always had. Decisions made
by an agent have three more:

```yaml
by: agent
agent: Claude Opus 5.5 via Claude Code   # the model or tool that decided
reason: Numbers of the same size as the other variants; the root is simple.
```

A reason is required for an agent, for approvals and rejections alike. A record
is an agent decision when it has `by: agent` and an `agent` name. Every other
record is a person's decision, which includes all records written before agents
existed: their content hashes and their files are unchanged, and they still
count at every level. (Records written by the review bot keep the GitHub login
of the person in `by`; that is still a person.)

If a person's and an agent's decisions disagree for the same variant, the
person's wins. An agent cannot replace a person's decision on the same variant,
and cannot overturn a person's rejection. A person can replace an agent's
decision at any time, in the review page or with the review bot; the new
decision is the person's, and the agent's earlier one stays in the history.

## What an agent should judge

An agent decides two things for every variant, and gives a reason for its choice:

1. **Does the variant fit what the template is meant to do?** Compare it with
   the question as the author wrote it: the sizes and ranges of the numbers,
   nice numbers rather than awkward ones, and the same difficulty as the other
   variants.
2. **Does it hit an exceptional case?** Look for a division by zero, a
   degenerate matrix, `a = b`, a zero or repeated root, an answer that is also
   what a typical mistake gives, a model answer that the checks would not
   accept, and feedback or a worked solution that no longer matches the values.

Approve when the variant fits and hits no exceptional case. Otherwise reject it
and say which case. An agent cannot approve a variant whose tests did not pass.
Rejection reasons feed the authoring hint on the review page (a suggested
`require(...)` condition), so a concrete reason helps the author.

## The commands an agent runs

The agent never edits an approval file. The review tool does the writing, with
the same lease and checks as the review page. The commands are options of
`ctm-variants.py`, which takes the review request (a JSON file that names the
manifest and carries the current records); the wrappers of math-exercise and
ctm-stack offer the same two steps for their own questions.

```
# 1. Export the proposals, with everything the review page shows.
ctm-variants.py request.json --agent-export proposals.json

# 2. Judge each proposal, then write decisions.json:
#    {"version": 1, "baseHash": "<copied from proposals.json>",
#     "decisions": [{"id": "...", "hash": "...", "status": "approved", "reason": "..."}]}

# 3. Record the decisions as the agent's.
ctm-variants.py request.json --agent "Claude Opus 5.5 via Claude Code" --decisions decisions.json
```

The export holds, for each proposal: the variable values, the model answer, the
student view, the worked solution, the feedback and translations, the test
results, the earlier decision (who made it and why), what changed since the last
approval, and whether an agent may still decide it (`canDecide`) and approve it
(`canApprove`). It also carries the list of what to judge. Check
`ctm-variants.py --help` for the same steps.

The `baseHash` in the decisions file is the lease: if anything is recorded in
the meantime, by a person or by another agent, the write is refused and nothing
is saved; export again. A file with one bad decision (no reason, a stale hash,
a variant a person has decided) records nothing and names every problem.

The review page's bulk action "Approve again: changed, answers unchanged" stays
a person's action. In agent mode it is recorded as the agent's:

```
ctm-variants.py request.json --agent "Claude Opus 5.5 via Claude Code" --approve-again [--reason "..."]
```

## The review page

A person opens the same review page as before. Agent decisions are marked
"Decided by agent", with the agent's name, the date and the reason, and a
checkbox shows only the variants an agent decided. A person overrides an agent
by approving or rejecting the variant in the page; that decision is the
person's and wins.
