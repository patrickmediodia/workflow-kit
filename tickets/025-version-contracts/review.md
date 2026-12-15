# Review of issue #25 — Version the contracts for structured tickets

**Decision requested** — Approve the Standard change reviewed at
`ace2e7318a64136d2d3ec76fdc2da5ecc9035e95` for merge after the linked pull
request records passing required CI on its current inputs.

## What needs your attention

- **Blocker** — GitHub CI is pending at the time of this brief. The publication
  worker must link the PR to issue #25 and record the current results for Ruff
  format, Ruff lint, mypy and pytest in the PR. [Final classification](review/attempt/2/classification.json)
- **Decision** — Once CI passes, the designated approver can approve the
  reviewed v1 contract for merge or hold it and specify which contract
  requirement needs another revision. Approval adopts a shared offline format
  that future tools can build on. If consumers adopt v1, withdrawing it would
  require a compatibility assessment.
  [Approved plan](plan.md) · [Final classification](review/attempt/2/classification.json)
- **Risk** — A structurally valid record can still cite stale or mismatched
  evidence. Authors and reviewers must verify bindings and human authority
  across the pinned inputs. The fixture review checked ticket-local references
  against retained bytes. Repository commits and remote links in the fixtures
  are illustrative. [Stage guide](../../workflows/software-development/schemas/v1/README.md) ·
  [Acceptance report](review/attempt/2/acceptance.json)
- **Awareness** — All eight acceptance criteria passed. Both independent
  reviewers passed the four locked local checks, including 230 pytest tests.
  Attempt 2 resolved all five findings raised in attempt 1. Existing tickets
  need no migration. The domain layout and discovery proposal requires a
  separate scope decision. [Verified synthesis](review/attempt/2/synthesis.json) ·
  [Final classification](review/attempt/2/classification.json)

**Review outcome** — Approved by the independent reviewer, with all criteria
confirmed by supplemental acceptance review and verified synthesis. The final
classification confirmed Standard and recorded no additional review route.
The synthesis records no dissent.

**Recommended action** — Wait for the linked PR and passing required GitHub
CI, then present the current evidence for a separate human merge decision.

## Overview

The opt-in v1 contract gives ticket authors a common offline format for
planning, implementation, review and publication. Authors can prepare a
planning handoff before GitHub assigns an issue number. The issue binding
preserves the approved revision and stable directory basename. Review
artifacts bind findings and checks to a plan revision and attempt, and later
classification, CI and publication records preserve the original review.
The existing CLI still determines readiness from explicit completion
records. Future work covers runtime validation, rendering and freshness.
[Approved plan](plan.md) · [Stage guide](../../workflows/software-development/schemas/v1/README.md)

## User stories

- **US-001** As a ticket author, I want to identify the artifact format and
  required inputs for my current stage so that I can prepare a complete
  handoff offline without inventing later results.
- **US-002** As a product owner, I want to follow the exact draft revision I
  approved into its published issue so that I can verify what I authorized
  even after the ticket changes.
- **US-003** As an implementer, I want to trace each story through its
  acceptance criteria to tasks and planned checks so that I can distinguish
  work still to verify from work backed by evidence.
- **US-004** As a reviewer, I want to identify the revision and attempt each
  finding and check covers so that I can tell which evidence applies after
  a change.
- **US-005** As a merge approver, I want to distinguish the original review
  conclusions from subsequent classification, publication results and human
  decisions so that I can reconstruct what was known at each decision.
- **US-006** As a CLI user, I want to keep checking readiness from explicit
  completion records so that I can continue existing work without migrating
  my tickets or rewriting historical records.

## How the components interact

The v1 schemas define the structure of each JSON artifact. The offline test
harness loads the local schema registry and materializes fixture snapshots.
Schema assertions and targeted comparisons verify structure and demonstrate
the cross-file rules. The CLI continues to read the ticket state and workflow
definition supplied by its caller.
[Offline harness](../../tests/test_ticket_contracts.py) ·
[Compatibility evidence](review/attempt/2/independent.json)

```mermaid
flowchart LR
    Schemas["Local v1 schema registry"] -->|Schema IDs and references| Harness["Offline test harness"]
    Fixtures["Versioned fixture layers"] -->|Stage artifacts and failure cases| Harness
    Harness -->|Structural results and relationship checks| Evidence["Verification evidence"]
    Ticket["Ticket state"] -->|Explicit completedSteps| CLI["Readiness CLI"]
    Workflow["Workflow definition"] -->|Version and prerequisites| CLI
    CLI -->|Ready steps or input error| Operator["CLI user"]
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| Local schema validation | Pinned v1 schema registry and one JSON artifact | Structural validity, including required fields, supported schema version and asserted formats | Invalid documents fail validation. Schema references resolve locally. |
| Stage handoff and publication binding | Ticket artifacts, approved revision, pinned references and, at publication, the assigned issue | Linked records with stable identity and ordered decisions | A missing required input, mismatched pin or unapproved revision is a stage gap or semantic failure. |
| Review evidence | Implementation summary, plan and source pins, checks and applicable frozen brief | Attempt-bound verdicts and findings, with separate later results | Missing required pins fail validation. Cross-file mismatches and stale coverage require review before reuse. |
| Readiness CLI | Supplied workflow and ticket with explicit `completedSteps` | `status` and `next --json` produce readiness for the supplied state | Both commands exit nonzero for omitted `completedSteps` or a completed step with unmet prerequisites. |

## Typical interaction

This is the artifact handoff shown by the examples. The draft is checked
offline before publication. The author records publication using the
assigned number and the original approval pin.
[Fixture guide](../../tests/fixtures/contracts/v1/README.md)

```mermaid
sequenceDiagram
    participant Author
    participant Validator as Offline validator
    participant Owner as Product owner
    participant GitHub
    participant Ticket as Ticket records
    Author->>Validator: Check draft ticket and planning artifacts against v1
    alt Structural failure
        Validator-->>Author: Return validation error
    else Structural pass
        Validator-->>Author: Return passing document results
        Author->>Owner: Present rendered plan and revision
        Owner-->>Author: Record explicit approval of that revision
        Author->>GitHub: Publish the approved issue
        GitHub-->>Author: Return assigned issue number
        Author->>Ticket: Add issue binding with stable basename and original plan pin
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | Map required stage artifacts and validate the pinned schema set offline | Pass | All 17 schemas meta-validated and resolved locally. Schema v1 and workflow v3 coexist. Missing and unsupported schema versions fail. [Independent report](review/attempt/2/independent.json) |
| AC-002 | Support a planning-only handoff and show a required-field failure for each artifact type | Pass | The example contains six planning JSON artifacts and the rendered plan. All 16 artifact types have a valid and missing-field case. Missing research leaves a named approval gap. [Acceptance report](review/attempt/2/acceptance.json) |
| AC-003 | Preserve the draft and approved revision through publication and rename | Pass | The same approval pin resolves in the draft and published fixture. Missing issue binding fails structurally. Wrong numbered basename and unapproved revision fail the identity comparisons. [Acceptance report](review/attempt/2/acceptance.json) |
| AC-004 | Trace stories, criteria, tasks and checks, and distinguish planned from completed | Pass | Fixtures link US-001 through AC-001 and TASK-001 to evidence for V-001 and V-002. Duplicate, dangling, uncovered and unsupported completion examples were checked. [Independent report](review/attempt/2/independent.json) |
| AC-005 | Bind evidence to ticket, stage, attempt, revision and reviewed inputs | Pass | Reviewers verified pin requirements and checked attempt zero and mismatches. Acceptance verification resolved 243 ticket-local digest references. Earlier attempt bytes survive the edit and retry. [Independent report](review/attempt/2/independent.json) · [Acceptance report](review/attempt/2/acceptance.json) |
| AC-006 | Preserve frozen synthesis when later events arrive | Pass | Fixture synthesis preserves the original outcomes, dissent, resolution and pending V-002. Its bytes match after subsequent CI, classification, publication and retry. [Verified synthesis](review/attempt/2/synthesis.json) |
| AC-007 | Append ordered, explicit human decisions tied to a revision | Pass | The explicit merge decision records the actor, gate, outcome, time, plan revision and source while preserving prior decisions. Favorable review and later records leave merge approval pending. [Acceptance report](review/attempt/2/acceptance.json) |
| AC-008 | Preserve historical tickets and readiness results | Pass | All 159 historical entries matched the trusted base. All six CLI comparisons matched stdout, stderr and exit code. Only `user-stories` and `technical-exploration` were ready in the example. Both commands exited 1 for each invalid copy. [Independent report](review/attempt/2/independent.json) · [Acceptance report](review/attempt/2/acceptance.json) |

## Risks and recommendation

The first review requested changes for draft approval paths, missing review
pins, timestamp and URI checks, classifier retry evidence, and identifier
patterns that accepted trailing line breaks. Attempt 2 scoped artifact
references, required applicable pins, enforced formats, gave the fixture
retry a fresh classifier and CI pin, and corrected pattern endings.
Independent review rechecked the fixes, and synthesis closed all five
findings. [First report](review/attempt/1/independent.json) ·
[Remediation handoff](implement/attempt/2/summary.json) ·
[Self-review](implement/attempt/2/self-review.json) ·
[Verified synthesis](review/attempt/2/synthesis.json)

The classification covers the complete diff from
`92c49a4c03640ec47254d9f9826389d4ceebd1df` to
`ace2e7318a64136d2d3ec76fdc2da5ecc9035e95`. GitHub CI for issue #25 is
separate from CI examples in the contract fixtures. Record current CI in
the linked PR before seeking the human decision. The product owner's
recorded revision 1 approval covers publication and implementation.
[Plan approval](plan-approval.md) ·
[Final classification](review/attempt/2/classification.json)
