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

For a council, the host freezes the review inputs and sends the same brief to
all three reviewers and required specialists. Specialists can work in parallel
with the council. A separate worker checks coverage, investigates findings and
reconciles the evidence. Preserve the original reports and obtain every required
approval. [Council policy](../../docs/workflow.md#review-and-test)

Fix blocking findings and rerun affected checks and reviews. Keep earlier
attempts and record why you ran each check or review again. If the plan calls
for a final end-to-end check, run it after fixes on the updated candidate.
For #27, that means installing a rebuilt wheel in a clean environment and using
its CLI offline against temporary Git history outside the checkout.
[Evidence and retries](../../docs/workflow.md#evidence-and-retries) ·
[Issue #27 final checks](../../tickets/027-validate-tickets/plan.md#final-checks)

After any fixes, a fresh worker classifies the final change. They assess its
risk from the final diff and check whether the completed reviews and tests cover
what the approved plan and applicable policy require. If coverage is missing,
the host assigns the remaining work and requests a fresh assessment. If a
required human gate was missed, stop and escalate to the designated human.
Keep classification pending while required inputs, worker settings or the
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
