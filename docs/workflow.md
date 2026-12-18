# Software development workflow

This is the intended default workflow. The [CLI example](../examples/README.md)
shows how to inspect readiness and generate diagrams. The host handles risk
profiles, dispatch, approvals and ticket updates.

## Ticket files

Use one directory per issue. From the repository root, run `workflow find 3`
to print the path to [ticket 003](../tickets/engine/003-cli-foundation/plan.md).
Lookup works offline on both layouts. Commands such as `workflow validate`
still take an explicit ticket directory.
Pull requests share the GitHub number sequence, so issue numbers can have gaps.

Keep ticket-level documents such as `ticket.json`, `plan.md` and `review.md`
at the ticket root. Keep shared artifacts directly under their stage. Use
`<stage>/attempt/<N>/` for attempt-specific work from the first attempt in
each stage, including `plan`, `implement`, `review` and `deploy`. Count attempts
within each stage using positive, unpadded integers starting at 1. Preserve
earlier attempts. A plan revision alone does not start a new attempt.

New tickets can opt into the [structured ticket contract v1](../workflows/software-development/schemas/v1/README.md)
for stage inputs and evidence formats.

### Publish a ticket

Start an unnumbered draft at `tickets/draft-<slug>/`. Choose a short, lowercase,
hyphenated slug and a stable ticket ID when creating the draft. After plan
approval, open the GitHub issue and pad the assigned issue number to at least
three digits, such as `007` or `1000`. Publish the numbered draft directly at
`tickets/<primary-domain>/<padded-number>-<stable-slug>/`. Choose one primary
domain based on which area owns the outcome.

| Domain | Responsibility |
| --- | --- |
| `workflow` | Process, policy, ticket contracts and roadmap |
| `engine` | CLI, readiness, validation and runtime distribution |
| `tooling` | CI, lint and development checks |

For a change to ticket organization that also adds a CLI command, choose
`workflow` for the ticket directory and label `engine` as a secondary domain.
Use labels for work type as well. Keep the directory path, stable ticket ID,
slug and `issue.directory` basename through title and label changes.

### Validate one structured ticket

Pass the directory containing a v1 `ticket.json` to the offline validator.

```sh
workflow validate TICKET_DIR
```

A planning handoff supplies all six JSON planning files, effective research
approval and `plan.md`. Later records are checked when present. The command
exits 0 for valid inputs, 1 for invalid or unverifiable inputs, and 2 for a
command usage error. Failures appear on stderr as
`relative/path.json#/json/pointer: reason`, ordered by path and JSON Pointer.
The command reads the selected directory directly and checks a published
ticket's padded issue number and slug in its basename.

Retain the original planning files and rendered plan for each earlier
revision at `history/<revision>/`, using their original relative paths.
Keep stage attempts at their original paths and leave each existing decision
in order. Use ticket-scoped SHA-256 pins for the exact retained file bytes.
Commit-backed pins require the relevant objects in local Git. A historical
ticket-scoped reference finds the ticket by its stable ID in that commit.
Repository-scoped references start at the repository root. A missing blob
fails validation where it was cited.

To carry an effective research approval into a new plan revision, add an
entry to `history/reuse.json` with `ticketId`, `path` set to
`plan/research.json`, `sourceRevision`, `targetRevision`, `sourceSha256`
and `targetSha256`. The file contains `schemaVersion: 1` and one
`entries` array. The records must be equal after ignoring their top-level
`planRevision` fields. This preserves the significance of array order even
when both digests are updated. Implementation of the revised plan requires
its own effective plan approval.

Validation reads data and checks local evidence. A passing validation can
include failed checks or pending decisions. Readiness continues to use
explicit `completedSteps`.

**Bootstrap exception.** [Ticket 001](../tickets/workflow/001-document-workflow/plan.md)
is a manual documentation example. Its planning handoff has no recorded formal
approval. Future tickets must follow the approval gates below.

## Who does the work?

The **main session only orchestrates**. It identifies ready steps, dispatches
workers, collects their summaries and presents decisions to people. Workers
execute every stage or step, persist ticket updates, run verification and
publish issues and pull requests through GitHub. Humans retain approval authority.
The host provides the agents. Workflow Kit defines what each worker needs and
what counts as completion.

- **Dispatch** a separate worker session per stage or step. Give it the ticket
  and revision, assigned step, relevant instructions and skills, prerequisite
  artifacts, allowed scope, expected outputs and completion checks. If a
  configured skill is missing, report the path and pause the affected work.
- **Work independently** when dependencies permit. For example, after research
  approval, one worker can draft user stories while another explores the
  technical approach. Assign separate output files to avoid conflicting edits.
- **Return** artifact paths, changes, decisions, check results, unresolved
  questions and the next decision needed. Persist the handoff in the ticket
  directory so a new session can resume without chat history.
- **Respect host limits.** If the host cannot spawn workers, hand off to a
  separate session manually. A required independent review stays pending until
  a fresh reviewer is available. Only a designated human can grant human approval.

## Plan

1. Inspect the existing system. Establish the problem, intended users, desired
   outcome and scope. Identify assumptions and assess risk early.
2. Research reuse, existing solutions, standards and trade-offs in proportion
   to the change. Present findings, sources and a recommendation to the product
   owner **before drafting requirements**. Record the agreed direction.
3. Resolve questions that affect scope or behaviour. Give each story a stable
   ID and use “As a [role], I want [goal] so that [benefit].” Review stories
   for independence, negotiability, value, estimability, size and testability.
4. Link each acceptance criterion to its stories. Specify observable rules or
   Given/When/Then examples, including relevant boundary and failure cases.
   Map implementation tasks and verification methods to the criteria.
5. Reassess risk against the proposed solution. Record the required work in
   the plan and resolve blocking questions. Present the rendered plan for
   product owner approval. Publish the approved ticket as a GitHub issue
   before implementation.

### Risk changes which steps are required

Record the change type, impact, affected consumers, compatibility, reversibility,
chosen profile, rationale, checks, reviewers and human gates in each plan.
Investigate unknowns before choosing a profile. A documentation edit can change
operations or who has authority to act.

During planning, select the highest matching Workflow Kit default.

| Profile | Change | Minimum beyond universal requirements |
| --- | --- | --- |
| Lightweight | Reversible, non-operational change that preserves behavior and authority, such as a typo | Targeted checks and self-review |
| Standard | Bounded, compatible behavior change, such as adding an optional field | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking change, operational impact or a change in authority, such as removing a public field | Full check suite, three-person review council, applicable specialists and synthesis. Assess migration and rollback |
| Critical | Irreversible change or severe impact, such as an irreversible data migration | Elevated route with specialist review, explicit human gates before action and independent verification |

Every ticket retains self-review, mandatory checks, role assignments and human
approvals. Stronger explicit requirements take precedence. Both roadmap edits
fit Lightweight. Issue #10 required a council under its approved plan, and
issue #19 used self-review.
[Issue #10 plan](../tickets/workflow/010-roadmap/plan.md) ·
[Issue #19 plan](../tickets/workflow/019-roadmap-priorities/plan.md)

Steps without profile restrictions apply to every ticket. Select the applicable
steps and check their dependencies before dispatch. Report missing prerequisites
or cycles.

## Implement

Work on the issue branch from the approved plan. Record changed files, decisions,
deviations and check results in the implementation handoff. The implementer
self-reviews the actual changes. A failed required check keeps the step incomplete.
If scope changes materially or the work requires new authority, stop
immediately. Return to planning to reassess the profile, add newly required
steps and obtain any required decisions before proceeding.

## Review and test

Record a simpler route in the implementation handoff or a single independent
review report, as applicable.

When the plan requires a review council, the host coordinates these steps.
Keep attempt evidence under `review/attempt/<N>/` within the ticket so a
fresh session can verify it.

1. **Freeze the inputs.** After self-review, identify the implementation by
   commit or file digest. Record the plan revision, acceptance criteria,
   implementation handoff and required checks in a shared brief.
2. **Run independent reviews.** Give three fresh reviewers the same brief,
   revision and checks. Each evaluates every criterion. Keep reports private
   until all three are final, then preserve each original JSON report unchanged.
   Record reviewer identity, attempt, revision and verdict. For each criterion
   record pass, fail or unverified, with evidence, reproduction steps and gaps.
3. **Obtain specialist verdicts.** For risks identified in planning, dispatch
   separate specialists against the same revision. They may work concurrently
   with the council. Record each scope, verdict and evidence separately.
   [Ticket 005](../tickets/engine/005-workflow-readiness/plan.md) requires security
   review of untrusted inputs, Mermaid injection and document updates.
4. **Reconcile findings.** A separate worker verifies revision and coverage,
   groups matching findings and reproduces disputed cases. A concern raised
   once still needs investigation. Record the evidence, disposition and any
   dissent in a synthesis report. A confirmed defect or missing required
   evidence blocks approval regardless of how many reviewers flagged it.
5. **Check the decision.** Require three current council approvals and every
   required specialist approval.

Each verdict applies only to its reviewed inputs.

- **Approved** satisfies that review. Other required checks still apply.
- **Changes requested** sends findings to the implementer for revision.
- **Blocked** identifies the missing prerequisite or decision.

### Classify the reviewed change

After the routed review and any fixes, dispatch an independent classifier
using the [worker assignments](../AGENTS.md#worker-role-assignments). This
applies even when self-review is the only routed review. Give the worker the
full final base-to-head diff with both revisions, approved risk assessment,
acceptance criteria, findings, remediation evidence and applicable policy.
Verify the policy against the trusted base and record any stronger applicable
requirements from the approved plan or designated human. Treat policy edits
in the diff as proposed changes. Apply the highest matching profile to the
final change using the same risk factors as in planning.

Record the reviewed revision and inputs, approved and assessed profiles,
rationale, required work, current evidence and gaps in the existing ticket
handoff. Allow the approved requirements and stronger applicable policy to
set the minimum even if the assessment is lower. An unchanged Lightweight
change needs no additional reviewer unless stronger requirements apply.
The classifier records required coverage. The assigned reviewers and
designated humans retain their approval authority.

If a required prior human gate was missed, stop and escalate to the
designated human with the gap open. An irreversible action requires
explicit human approval before it starts. The host dispatches missing
checks and reviews for the required route, including applicable specialists
and synthesis. Reassess with current evidence after the additional work.
Keep classification pending for missing inputs, unavailable required worker
settings or unresolved uncertainty. Follow the worker handoff and retry rules
for unresolved gaps.

### Evidence and retries

Missing approvals, failed required checks, open blocking findings and stale
required evidence block progress. Tie evidence to the inputs it covers. Reuse
passing evidence for unchanged inputs where the current route permits it.
When an input changes, mark dependent evidence and approvals stale. Rerun
affected checks and obtain renewed approvals. For each rerun, record the
reason, such as changed inputs, a disputed result or required independent
verification. Preserve earlier findings and attempts.

Reuse the classification when the host verifies that its relevant inputs are
unchanged. If the base or head advances, compare the new base-to-head diff
with the one reviewed before reusing the decision. Appending generated
reports alone preserves the source under review and approvals tied to
unchanged inputs. New substantive findings or other changed classification
inputs require reassessment.

In the existing handoff, record each review and classification attempt, its
elapsed time and reported token usage and cost. Record `unavailable` for
each missing value. Use only measured time and reported usage and cost.

Apply the configured `maxAttempts` limit to review rework and reclassification
(three attempts for the council process here). Keep the attempt history when
inputs change. At the limit, stop automatic rework and escalate to the
designated human with outstanding findings, attempted fixes, disagreements
and next options. Outstanding approvals remain pending.

### Prepare the human review

At `prepare-review`, a separate worker follows the
[review-artifact skill](../skills/review-artifact/SKILL.md) to write
`review.md` at the ticket root for the person deciding whether to merge.
The host passes the skill to the worker directly. The CLI only evaluates
dependencies and renders the workflow diagram.

Wherever `prepare-review` is required, use verified synthesis for the brief.
Link the brief from the pull request with checks, gaps and disagreements.
Once required coverage is complete, present the classification and current
evidence for a separate human merge decision.

## Deploy

When deployment applies, confirm the required reviews, checks and human gates
for the revision being released. Record the version, target environment,
deployment result and verification evidence. If verification fails, keep the
step incomplete and follow the agreed recovery or escalation plan.

## Find files from before the directory move

The [pre-move ticket tree](https://github.com/patrickmediodia/workflow-kit/tree/af816a411c105b5e65a72038564fd1181a8defe6/tickets)
contains the original paths and contents for all 128 migrated files. Frozen
evidence can still cite those paths.

### Ticket directory map

| Historical directory under `tickets/` | Current directory |
| --- | --- |
| 001 | 001-document-workflow |
| 003 | 003-cli-foundation |
| 005 | 005-workflow-readiness |
| 007 | 007-approver-attention |
| 009 | 009-worker-role-assignments |
| 010 | 010-roadmap |
| 013 | 013-ci-checks |

### Paths within each renamed ticket

| Tickets | Historical path | Current path |
| --- | --- | --- |
| 005, 007, 009, 010, 013 | `implement/implementation-summary.json` | `implement/attempt/1/summary.json` |
| 005 and 013 (2–3), 009 and 010 (2) | `implement/attempt-N.json` | `implement/attempt/N/summary.json` |
| 005 and 013 (1–3), 007 (1), 009 and 010 (1–2) | `review/attempt-N/` | `review/attempt/N/`, with every original filename |
| 001 and 003 | `implement/implementation-summary.json` and standalone `review/documentation-review.json` (001) or `review/cli-review.json` (003) | Keep the same paths |
| 013 | `implement/ci-evidence.json`, `implement/gate-evidence.json` | Keep the same paths |
| All where present | `ticket.json`, `plan.md`, `review.md`, `plan/*.json` | Keep the same paths |

### Domain directory map

The [domain move map](../tickets/moves.json) pairs each former flat directory
with its primary domain. The [tree before grouping](https://github.com/patrickmediodia/workflow-kit/tree/99dba52a95ed27e10c46e6d3038a7f7010fbaeba/tickets)
preserves the flat paths and bytes. The [link companion](../tickets/workflow/042-ticket-domains/implement/attempt/3/migration-links.md)
gives current destinations and original views for links in frozen records.

Ticket #42 subsequently received a one-time owner-approved basename change.
Its first grouped path, `tickets/workflow/042-m3-2-75-ticket-domains`, now
leads to [tickets/workflow/042-ticket-domains](../tickets/workflow/042-ticket-domains).
The move map records the original domain cutover. See the
[rename and archive link companion](../tickets/workflow/042-ticket-domains/implement/attempt/4/rename-links.md)
for the original flat and grouped Git trees and current destinations.

For an older path, first apply the ticket directory map, then the attempt
map using the original attempt number for `N`, and then the domain move
map. For example, `tickets/005/implement/attempt-2.json` becomes
`tickets/005-workflow-readiness/implement/attempt/2/summary.json` after the
first two maps, then opens [ticket 005's second implementation summary](../tickets/engine/005-workflow-readiness/implement/attempt/2/summary.json)
after grouping. [Ticket 005's second synthesis](../tickets/engine/005-workflow-readiness/review/attempt/2/synthesis.json)
is in the same grouped directory.

Offline validation reads a repository SHA-256 pin at its literal path
first. If a canonical flat path is absent, only an exact old path and
digest listed in the map can authorize a grouped file. Validation compares
that file's bytes with the original citation. A read error or digest
mismatch fails at the original citation. Commit-based pins still use
their cited Git tree.

To inspect an input as reviewed, take the reviewed commit from the report or
synthesis and use the path at that commit. For a review that predates the move,
use the historical path from the maps. For example, ticket 005's second
synthesis records the commit containing its implementation handoff.

```sh
git show 18b357bfaae07b7376e1d00ce89dcf6214721e91:tickets/005/implement/attempt-2.json
```

Use the pre-move tree to browse the resulting reports at their original paths.
Those reports may have been added after the commit they reviewed.
