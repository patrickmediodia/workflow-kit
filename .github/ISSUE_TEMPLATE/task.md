---
name: Task
about: Define the outcome, acceptance criteria and plan for a change.
---

<!-- Keep this body current, following "Issue body and comments" in
workflow/publication.md. -->

## Summary

<!-- Enough to decide on. Put detailed design, exact wording and research in the
change comment. -->

What the change gives.

- **Risk (level and main risk):**
- **Cost:**
- **Irreversible steps:**
- **Depends on:**
- **Decisions for the approver:**

## Status

| Stage | <!-- One or two words, set by the orchestrator from workflow/README.md --> |
| --- | --- |
| **Waiting for** | |
| **Approvals** | <!-- Initial and final: link each comment recording an approver and approved mandate --> |
| **Pull request** | |
| **Parent issue (if any)** | |
| **Latest change** | <!-- Link to the newest change comment --> |

## User stories

- **US-001** As a ..., I want ..., so that ...

## Acceptance criteria

<!-- Give each criterion a stable ID and include relevant failure cases.
Use the ticket-local ID rules in workflow/artifacts.md for all artifacts. -->

- [ ] **AC-001** ...

## Invariants

<!-- Optional: record conditions that must continue to hold. Remove if
inapplicable. -->

- [ ] **INV-001** ...

<!-- Check off criteria and invariants only with current passing evidence,
linked from the work record. Missing or stale evidence is unverified. -->

## Scope

- In scope:
- Out of scope:
- Impact (affected consumers, compatibility and reversibility):

## Decisions

<!-- One short sentence per decision in effect, linked to its comment. Remove
replaced decisions; the comments keep them. -->

- Decision (link to Change N)

## Human decisions

- Initial approval of the issue and plan
- Final approval before merge
- Standing approval for merges into a feature branch, if wanted
- Other decisions needed (who and when):

<!-- Obtain approval before issue creation and confirm the published issue,
including its approval comment, before implementation. Revisit the initial
approval gate for material changes beyond the approved mandate. -->

## Plan details

Open a section for the detail. Approval covers these too.

<details>
<summary><b>Risk and review</b> · level and reviewers</summary>

<br>

- Risk and rationale (highest applicable level in workflow/risk.md):
- Required review (based on workflow/risk.md):

| Lens | Selected | Reason |
| --- | --- | --- |
| | | |

</details>

<details>
<summary><b>Tasks</b> · number and short names</summary>

<br>

<!-- Define each parent ID, title, outcome and completion criteria before its
child tasks. Give each child an ID, title, objective, role, inputs,
dependencies, constraints and expected evidence. -->

**P-1 Outcome.** Done when ...

| Task | Work | Role | Depends on | Evidence |
| --- | --- | --- | --- | --- |
| **T-001** (P-1) | | | | |

**Inputs and constraints for T-001:** ...

</details>

<details>
<summary><b>Planned checks</b> · number of checks</summary>

<br>

<!-- Cover successful behavior, relevant failures and regressions. -->

**CHECK-001: Title** (AC-001)

- ...

</details>

<details>
<summary><b>Migration and rollback</b> · short answer</summary>

<br>

<!-- Remove this section if not needed. workflow/risk.md says when it is
required. -->

- **Migration:** ...
- **Rollback:** ...

</details>
