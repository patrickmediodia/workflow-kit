# Software development workflow

Workflow Kit takes a change from research to merge. The main session coordinates
the work and assigns each step to a separate worker. The product owner approves
the research and plan. A designated human decides whether to merge once the
required evidence is current. [Workflow policy](../../docs/workflow.md) ·
[Worker roles](../../AGENTS.md#worker-role-assignments)

```mermaid
flowchart TD
    research["Research"] --> researchApproval{"Approve research"}
    researchApproval --> stories["Stories and criteria"]
    researchApproval --> exploration["Exploration and risk"]
    stories --> plan["Write plan"]
    exploration --> plan
    plan --> planApproval{"Approve plan"}
    planApproval --> implementation["Open issue and implement"]
    implementation --> review["Review, classify and check PR"]
    review --> mergeApproval{"Approve merge"}
    mergeApproval --> merge["Merge and deploy if needed"]
```

## Plan

A worker defines the problem, researches available approaches and presents a
recommendation. After the product owner approves the direction, workers draft
user stories and define observable criteria, including failure cases. In
parallel, other workers explore technical options and assess risk. The
planning worker uses both results to map tasks and checks to the criteria and
record the review route and human gates. The product owner approves the
rendered plan. [Planning policy](../../docs/workflow.md#plan)

## Implement

The publication worker opens a GitHub issue for the approved plan. Work starts
on an issue branch from `main`. The implementer follows the plan, records
deviations and check results, and reviews the resulting change. Failed required
checks keep the step open. If scope or authority changes materially, stop and
return to planning. Obtain explicit human approval before irreversible action.
[Implementation policy](../../docs/workflow.md#implement)

## Review and test

The plan selects the highest applicable risk profile. Every route includes
self-review, mandatory checks and human approvals. The approved plan can
require stronger coverage.
[Risk policy](../../docs/workflow.md#risk-changes-which-steps-are-required)

| Profile | When it applies | Review and checks |
| --- | --- | --- |
| Lightweight | Reversible, non-operational change that preserves behavior and authority | Targeted checks and self-review |
| Standard | Bounded, compatible behavior change | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking change, operational impact or change in authority | Full check suite, three-person council, applicable specialists, synthesis, and migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements plus specialist review, explicit human approval before action, and independent verification |

### Review routes

Use the review route, checks and human decisions in the approved plan.

#### Lightweight

```mermaid
flowchart TD
    checks["Targeted checks"] --> selfReview["Self-review"]
```

#### Standard

```mermaid
flowchart TD
    checks["Relevant tests"] --> selfReview["Self-review"]
    selfReview --> independent["One fresh independent review"]
```

#### Elevated

```mermaid
flowchart TD
    checks["Full suite and self-review"] --> brief["Freeze the review inputs"]
    brief --> council["Three council reviews"] --> synthesis["Synthesis"]
    brief --> specialists["Specialists if required"] --> synthesis
```

#### Critical

```mermaid
flowchart TD
    approval{"Human approval"} --> action["Irreversible action"]
    action ~~~ checks["Full suite and self-review"]
    checks --> brief["Freeze the review inputs"]
    checks --> verification["Independent verification"]
    brief --> council["Three council reviews"] --> synthesis["Synthesis"]
    brief --> specialists["Required specialist review"] --> synthesis
```

### How the review council works

Elevated and Critical use a council by default. An approved plan can also
require one for a lower risk profile. Keep evidence under
`review/attempt/<N>/` in the ticket directory.

1. The host freezes the plan revision, criteria, implementation and required
   checks in a shared brief after self-review.
2. Three fresh reviewers independently evaluate every criterion against the
   same frozen inputs. Keep the reports private until all three are final,
   then preserve the originals.
3. Required specialists review the same revision and record separate
   verdicts. They can work in parallel with the council.
4. A separate synthesis worker checks coverage, reconciles the evidence and
   investigates concerns raised by even one reviewer. A confirmed defect or
   missing required evidence blocks approval.
5. Require three current council approvals and every required specialist
   approval for the reviewed revision.
6. Fix confirmed defects, rerun affected checks and reviews, and renew affected
   approvals. Preserve earlier attempts and record why you reran the work. In
   the council process, `maxAttempts` caps review rework and reclassification
   at **three attempts total**, including the first. If issues remain at
   the limit, stop automatic rework. Bring the open findings, attempted
   fixes, disagreements and options to the designated human. Outstanding
   approvals stay pending.

[Council policy](../../docs/workflow.md#review-and-test) ·
[Evidence and retries](../../docs/workflow.md#evidence-and-retries)

### After review and fixes

On every route, resolve blocking findings and renew affected checks and
approvals when inputs change. If the plan calls for a final end-to-end check,
run it after fixes on the updated candidate. For #27, that means installing a
rebuilt wheel in a clean environment and using its CLI offline against
temporary Git history outside the checkout.
[Issue #27 final checks](../../tickets/engine/027-validate-tickets/plan.md#final-checks)

A fresh worker classifies the final change on every route. They assess risk
from the final diff and check that completed reviews and tests cover what the
approved plan and applicable policy require. If coverage is missing, the host
assigns the remaining work and requests a fresh assessment. If a required
human gate was missed, stop and escalate to the designated human. Keep
classification pending while required inputs, worker settings or the
assessment remain unresolved. Escalate open gaps at the applicable attempt
limit.
[Final classification](../../docs/workflow.md#classify-the-reviewed-change)

## Merge and deploy

When a review brief is required, a worker writes `review.md` from verified
synthesis. The publication worker opens or updates the PR against
`main`, includes `Closes #<issue-number>`, and records checks, gaps and
disagreements. Link the brief when one is required.
[Human review brief](../../docs/workflow.md#prepare-the-human-review)

The designated human makes a separate merge decision after the required
coverage is current. Merge through GitHub after that approval and successful
Ruff format, Ruff lint, mypy and pytest PR checks. If deployment applies, confirm
the release checks and approvals. Record the version, target, result and
verification. [GitHub checks](../../README.md#check-a-change) ·
[Deployment policy](../../docs/workflow.md#deploy)

## Find a step in the CLI example

The readiness CLI example uses a fixed council and security review route. The
host follows the approved plan and risk profile for each real ticket.
[Example YAML](../../examples/workflow.yaml) ·
[Generated dependency diagram](../../examples/README.md#dependencies)

| Guide stage | Example step IDs |
| --- | --- |
| Plan | `research`, `research-approval`, `user-stories`, `technical-exploration`, `acceptance-criteria`, `risk-assessment`, `technical-plan`, `plan-approval` |
| Implement | `implementation`, `self-review` |
| Review and test | `dispatch-reviews`, `council-review`, `security-review`, `synthesis`, `prepare-review` |
| Merge and deploy | `merge-approval`, `merge` |

## Validate a structured ticket before handoff

Pass the directory that contains the v1 `ticket.json`. For a planning handoff,
include the six planning JSON files, effective research approval and `plan.md`.

```sh
workflow validate TICKET_DIR
```

Run this check manually and offline. It reads local files and Git history to
check schemas, links and pinned evidence for supplied records. Running the
recorded checks is a separate step. Exit 0 means the records passed validation.
Exit 1 reports invalid or unverifiable inputs on stderr, ordered by relative
path and JSON Pointer. Correct the reported inputs and rerun validation.
Exit 2 signals a usage error.
[Validator usage](../../docs/workflow.md#validate-one-structured-ticket) ·
[Ticket contract](schemas/v1/README.md)

For example, a correctly recorded test failure with its evidence can pass
validation. The failed test still blocks progress if the plan requires it.
Records can also pass validation with a pending approval or an unverified
criterion. Reviewers judge the evidence. The host checks that evidence is
current and decisions came from authorized people. The `status` and `next`
commands calculate readiness from the workflow dependencies and explicit
`completedSteps`. Validation leaves the ticket unchanged.
[Readiness inputs](../../examples/README.md#input-rules)
