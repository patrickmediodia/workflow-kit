# Software development workflow

```mermaid
flowchart TD
    subgraph plan["Plan"]
        research["Research"] --> researchApproval{"Product owner approves research"}
        researchApproval --> stories["User stories"] --> criteria["Acceptance criteria"]
        researchApproval --> exploration["Technical exploration"] --> risk["Risk assessment and review route"]
        criteria --> technicalPlan["Technical plan"]
        risk --> technicalPlan
        technicalPlan --> planApproval{"Product owner approves plan"}
    end

    planApproval --> issue["Publish GitHub issue and branch from main"]
    issue --> actionGate["Obtain pre-action human approval where required"]
    actionGate --> implementation["Implement and run required checks"]
    implementation --> selfReview["Self-review"]
    selfReview --> route{"Review route"}
    route -->|Lightweight| evidence{"Routed review complete and blockers resolved?"}
    route -->|Standard| independent["Fresh independent review"] --> evidence
    route -->|Elevated or Critical| dispatch["Freeze inputs and dispatch reviews"]
    dispatch --> council["Three independent council reviews"] --> synthesis["Synthesis"]
    dispatch --> specialists["Applicable specialist reviews"] --> synthesis
    synthesis --> evidence
    evidence -->|Fix and recheck| implementation
    evidence -->|Yes| e2e["Run planned end-to-end checks after fixes, if required"]
    e2e -.->|Required check fails| implementation
    e2e --> classify["Fresh final classification"]
    classify -->|More coverage required| route

    classify -->|Coverage complete| brief["Prepare human review brief where required"]
    brief --> pr["Open or update the linked pull request"]
    pr --> ci{"Required PR checks pass for this revision?"}
    ci -.->|Fix and recheck if needed| implementation
    ci -->|Yes| mergeApproval{"Designated human approves merge"}
    mergeApproval --> merge["Merge through GitHub"]
    merge -->|If deployment applies| deploy["Confirm release gates, deploy and verify"]
```

The diagram summarizes current host policy. The main session coordinates and
dispatches separate workers. Designated humans make the approval decisions.
[Host policy](../../docs/workflow.md) · [Worker roles](../../AGENTS.md#worker-role-assignments)

The readiness CLI example defines 17 steps on a fixed council and security
review route. [Example YAML](../../examples/workflow.yaml) ·
[Generated dependency diagram](../../examples/README.md#dependencies)

## Plan

- `research` defines the problem and investigates reuse, prior work and trade-offs.
- `research-approval` records the product owner's agreed direction before
  requirements drafting.
- `user-stories` states user goals and benefits. `technical-exploration` examines
  implementation options in parallel after research approval.
- `acceptance-criteria` defines observable outcomes and failure cases for the
  stories. `risk-assessment` selects the required review route, checks and
  approval gates using the proposed approach.
- `technical-plan` waits for criteria and risk assessment, then maps tasks and
  checks to criteria. `plan-approval` records the product owner's decision on the
  rendered plan. After approval, publish the issue before implementation and
  branch from `main`. [Planning policy](../../docs/workflow.md#plan)

## Implement

- `implementation` follows the approved plan and records changes, deviations and
  check results. Obtain required human approval before irreversible action.
  Return to planning if scope or authority changes materially.
- `self-review` checks the actual change against the plan. A failed required
  check keeps the step incomplete. [Implementation policy](../../docs/workflow.md#implement)

## Review and test

- `dispatch-reviews` freezes the input for the council route and assigns the
  review work. Lightweight uses self-review. Standard adds one fresh independent
  reviewer. Elevated and Critical both require the full check suite and an
  assessment of migration and rollback. Elevated uses a council, applicable
  specialists and synthesis. Critical requires the council route with
  specialist review, explicit human gates before action and independent
  verification. The approved plan can require stronger coverage.
- `council-review` collects three independent reports on the same frozen inputs.
  `security-review` is the example's specialist step and can run in parallel.
  `synthesis` reconciles the reports, evidence, findings and dissent.
- Resolve blocking findings and rerun affected checks and reviews. If the plan
  calls for a final end-to-end check, run it after fixes on the updated candidate
  and record the result with the evidence for review. For #27 this means
  rebuilding and installing the wheel in a clean environment, then exercising
  the installed CLI offline against temporary Git history outside the checkout.
  [Issue #27 final checks](../../tickets/027-validate-tickets/plan.md#final-checks)
- A fresh classifier assesses the final diff after routed review and fixes.
  Complete any missing required work and reassess with current evidence. If a
  required human gate was missed, stop and escalate to the designated human.
  Escalate unresolved gaps when the applicable attempt limit is reached.
  [Classification and retries](../../docs/workflow.md#classify-the-reviewed-change)
- Where required, `prepare-review` turns verified synthesis into `review.md`
  for the human merge decision. Link the brief from the pull request with current
  checks, gaps and disagreements. [Human review brief](../../docs/workflow.md#prepare-the-human-review)

## Merge and deploy

- Open or update the pull request against `main`. Link the issue with
  `Closes #<issue-number>` and report checks and remaining gaps. Workflow Kit
  requires the Ruff format, Ruff lint, mypy and pytest PR checks.
  [GitHub checks](../../README.md#check-a-change)
- `merge-approval` records a separate human decision once required coverage is
  current. `merge` lands the change through GitHub after that approval and the
  required PR checks.
- When deployment applies, confirm the reviews, checks and human gates for the
  release revision. Record the version, target, result and verification.
  [Deployment policy](../../docs/workflow.md#deploy)

## Validate a structured ticket before handoff

Run the offline validator manually on the directory containing a v1
`ticket.json`.

```sh
workflow validate TICKET_DIR
```

For a planning handoff, supply the six planning JSON files, effective research
approval and `plan.md`. Add later records as work proceeds. Validation checks
supplied records and their prerequisites, including ID and coverage links,
retained inputs and pins, and the bindings behind review, classification, CI,
publication and decisions. Exit 0 means the supplied records passed validation.
Exit 1 reports invalid or unverifiable inputs on stderr in path and JSON Pointer
order. Exit 2 indicates a usage error. The command reads local files and Git
objects without editing the ticket or running its recorded checks.
[Ticket contract and retention](schemas/v1/README.md) ·
[Validator usage](../../docs/workflow.md#validate-one-structured-ticket)

A valid handoff can record a failed check, an unverified criterion or a pending
decision. Reviewers judge whether the evidence supports the claims. The host
checks authority and operational freshness using current inputs. Designated
humans decide approvals. The `status` and `next` commands calculate readiness
from the configured dependencies and explicit `completedSteps`. Validation
leaves those steps unchanged.
[Readiness inputs](../../examples/README.md#input-rules)
