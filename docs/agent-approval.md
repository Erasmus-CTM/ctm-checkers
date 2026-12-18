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

## Which questions share a history

A generated math exercise or a STACK question keeps its decisions in
`_variants/<label>.yml` for the whole project. Use a distinct label for each
different question, even across components and file types. Identical copies of
a question can share its label, including copies reached through an include.

Before generating or saving, the authoring tools check the project's selected
`.qmd`, `.md`, `.Rmd` and `.ipynb` pages, their includes and any page built
separately. Page extensions are case-insensitive. The notebook check reads
Markdown cells and skips code, raw cells, outputs and metadata. A notebook
beside a same-named `.qmd` is treated as an intermediate file unless you
build the notebook separately.

If two questions use the same label, the message names both locations. In a
notebook, count cells from 1, then count lines from 1 inside the indicated
cell. Keep the label on the question that owns the saved decisions. Give the
other question a new label and rebuild. The existing approvals stay in place
and the new label starts with an empty history.

## The three levels

The level is the `approval` setting of the project (`ctm-assessment: variants:
approval:`), read by `history.publication()`. Until the matching change of
ctm-libs (which reads and checks that setting, ctm-libs #86) is released, a
project cannot select `agent`.

| Level | Which decisions let a variant publish |
| --- | --- |
| `required` (the default) | Only decisions made by a person. |
| `agent` | Decisions made by a person or by an agent. |
| `optional` | Unapproved variants may publish too (unchanged). |

A rejection by anyone, a person or an agent, keeps a variant out at every level.
A changed question makes decisions stale for persons and agents alike: the
variant must be decided again.

At `required`, a variant that only an agent approved is not published, and the
build warns and says how many there are. At `agent`, the build says how many
of the published variants were approved by an agent only, as a note and not as a
warning: the level was chosen on purpose, so a strict build
(`ctm-assessment: strict: true`) does not stop on it. `history.publication`
returns the two apart, as `warnings` and `notes`.

## What a decision records

Every decision in the approval file has the fields it always had. Decisions made
by an agent have three more:

```yaml
by: agent
agent: Claude Opus 5.5 via Claude Code   # the model or tool that decided
reason: Numbers of the same size as the other variants; the root is simple.
```

A reason is required for an agent, for approvals and rejections alike. The
`agent` key is what marks an agent decision (it must come with `by: agent` and a
reason). Every other record is a person's decision, which includes all records
written before agents existed: their content hashes and their files are
unchanged, and they still count at every level. (Records written by the review
bot keep the GitHub login of the person in `by`, whatever the login is.)

If a person's and an agent's decisions disagree for the same variant, the
person's wins. An agent cannot replace a person's decision on the same variant,
and cannot overturn a person's rejection. A person can replace an agent's
decision at any time, in the review page, by ticking the variant in the pull
request checklist (a variant an agent decided has its own tick there, and is
left out of the checklist's bulk tick) or with `/variants reject`; the new
decision is the person's, and the agent's earlier one stays in the history.

The pull request's strict check follows the level of the trusted configuration,
not of the pull request: `.github/ctm-variants.json` may hold `"approval":
"agent"` (the default is `required`).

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

An agent records decisions only with `--agent`. It never edits an approval file,
never runs a decide or decide-many request, never applies a download of the
review page and never ticks the pull request checklist: all of those record a
*person's* decision. `ctm-variants.py` refuses a plain decide request in an
agent session; a person records their own decisions in their own terminal or on
the review page.

The commands are options of `ctm-variants.py`. Its input, `request.json`, is the
review request: `version`, `projectRoot`, `manifest`, `label`, the current
`records` and, so that the agent can see the template, `source` and
`sourceFile` (for STACK also `options.file` and `options.question`, so that the
export carries the question variables with the random ranges). Until the
wrappers have their own agent commands (coming in their own changes), an agent
assembles it from the wrapper's `review` output: that envelope plus the
records copied unchanged, because the test results inside the records decide
what may be approved.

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
student view, the worked solution, the feedback and translations, the context
text, the authored tests and the test results, the approved snapshot (`math`, the
generated question text, and `grading`, the grading rules; for STACK the inputs
and response trees, with the question text and feedback of the variant), the
earlier decision (who made it and why), what changed since the last approval,
and whether an agent may still decide it (`canDecide`) and approve it
(`canApprove`). It also carries the authored template (`source`) when the
request has it, and the list of what to judge. Check
`ctm-variants.py --help` for the same steps.

The `baseHash` in the decisions file is the lease: if anything is recorded in
the meantime, by a person or by another agent, the write is refused and nothing
is saved; export again and decide again. A file with one bad decision (no reason, a stale hash,
a variant a person has decided) records nothing and names every problem.

The review page's bulk actions "Approve all passing variants" and "Approve again:
changed, answers unchanged" are a person's, and leave out the variants an agent
decided, now or earlier: a person approves those one by one, after looking at
them. The pull request checklist's bulk tick does the same. For an agent there is
`--approve-again`, a blind bulk re-approval for use after a pin or package change:
it takes the changed variants whose earlier decision was an approval (a person's
stale approval too, which is then recorded as the agent's) when the model answers
are unchanged and the tests pass, without reading the changed text, and it touches
no current decision:

```
ctm-variants.py request.json --agent "Claude Opus 5.5 via Claude Code" --approve-again [--reason "..."]
```

## The review page

A person opens the same review page as before. Agent decisions are marked
"Decided by agent", with the agent's name, the date and the reason, also when
the variant has changed since. At `required` they are listed among the variants
that need a decision, because a person still has to decide them. A checkbox shows
only the variants an agent decided. A person overrides an agent
by approving or rejecting the variant in the page; that decision is the
person's and wins.
