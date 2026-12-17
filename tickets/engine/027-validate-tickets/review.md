# Review of #27 · Validate structured tickets offline

**Decision requested** — After required hosted checks pass, approve or decline
merging the linked pull request for plan revision 1 and the implementation
reviewed at `04e01e0..773b94c`. [Approved plan](plan.md) ·
[Plan approval](plan-approval.md)

## What needs your attention

- **Blocker** — GitHub publication and required hosted CI were pending when
  this brief was written. The publication worker will link #27, verify Ruff
  format, Ruff lint, mypy and pytest on the current PR head, and record the
  latest results in the PR. [Classification](review/attempt/4/classification.json)
- **Risk** — An internally consistent replacement of the original issue binding
  can pass with another effective approval. Detecting that replacement or
  entirely omitted, unreferenced history requires independent evidence. V1
  synthesis pins resolutions to whole reports. Installed-wheel verification
  covered Linux on CPython 3.14.10. [Verification limits](review/attempt/4/synthesis.json)

**Review outcome** — Both fresh reviewers approved all nine criteria. Synthesis
resolved all five prior findings and recorded no dissent or open findings.
Final classification confirmed Standard coverage without additional review.
[Synthesis](review/attempt/4/synthesis.json) ·
[Classification](review/attempt/4/classification.json)

**Recommended action** — Wait for the publication worker to confirm current
hosted checks, then make the separate human merge decision.

## Overview

Ticket authors and reviewers can run `workflow validate TICKET_DIR` offline
before handing off a structured v1 ticket. The command checks links among
planning records, approvals, attempts and cited evidence. Validation accepts
accurately recorded failures and pending decisions. Readiness still uses
explicit `completedSteps`. Review covered a supplied directory and its published
basename. Discovery, domain grouping and migration are deferred.
[Usage and retention](../../docs/workflow.md#validate-one-structured-ticket)

## User stories

- **US-001** As a ticket author, I want repeatable offline diagnostics that
  locate invalid records so that I can correct a handoff without modifying
  the evidence or supplying results for future stages.
- **US-002** As an implementer, I want to find gaps between stories, criteria,
  tasks and planned checks so that I know which outcomes lack verification.
- **US-003** As a product owner, I want to verify which approved draft became
  the published issue so that I can trace my decision after later edits.
- **US-004** As a reviewer, I want to check each attempt against its retained
  inputs and explicit reuse records so that I can identify stale or
  unverifiable evidence.
- **US-005** As a review coordinator, I want to find missing or mismatched
  reports behind a review conclusion so that I can request the right follow-up.
- **US-006** As a merge approver, I want to check the inputs behind later
  classification, CI, publication and decision records so that I can tell
  which claims apply to the revision under consideration.

## How the components interact

```mermaid
flowchart LR
    CLI -->|Explicit ticket directory| Validator
    Validator -->|Active and retained records| Planning["Planning and approval checks"]
    Validator -->|Supplied attempts and decisions| Attempts["Attempt and decision checks"]
    Planning -->|Files, revisions and pins| Context["Ticket context"]
    Attempts -->|Files, revisions and pins| Context
    Context -->|Record data| Schemas["Packaged v1 schemas"]
    Context -->|Commit and artifact path| Git["Local Git objects"]
    Validator -->|Sorted diagnostics| CLI
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| CLI | One explicit ticket directory | Exit 0 for valid data | Exit 1 with sorted stderr by path and JSON Pointer for invalid or unverifiable data. Exit 2 for usage errors. |
| Planning and approvals | Six planning records, ordered decisions, rendered plan for CLI use, retained revisions and any reuse record | Linked revision and approval checks. The shared planning entry point can run before rendering. | Rejects missing approvals, invalid revision coverage and mismatched issue or reuse pins. |
| Ticket context | Local bytes, paths, packaged schemas and cited commit or digest pins | Schema-checked records and exact bytes for the cited revision | Rejects invalid records, escaping paths, missing local history and mismatched pins. |
| Attempt and decision checks | Supplied stage records, planned criteria and cited evidence | Checks attempt order, coverage and gate inputs | Rejects missing prerequisites, stale or conflicting pins and evidence gaps. |

## Typical interaction

```mermaid
sequenceDiagram
    participant Author
    participant CLI as workflow validate
    participant Validator
    participant Context as Ticket context
    Author->>CLI: Pass the ticket directory
    CLI->>Validator: Validate the ticket
    Validator->>Context: Load records and resolve cited pins locally
    Context-->>Validator: Records and verified bytes or diagnostics
    Validator-->>CLI: Sorted planning and attempt diagnostics
    alt Ticket validates
        CLI-->>Author: Exit 0
    else Invalid or unverifiable record
        CLI-->>Author: Exit 1 with stderr locations and reasons
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | Read-only draft and pre-render validation with repeatable diagnostics and defined exits | Pass | [V-001 in self-review](implement/attempt/4/self-review.json) |
| AC-002 | Strict parsing, packaged schemas and local, contained references | Pass | [V-001 and V-007 in synthesis](review/attempt/4/synthesis.json) |
| AC-003 | Revision-local story, criterion, task and check coverage | Pass | [V-002 in independent review](review/attempt/4/independent.json) |
| AC-004 | Effective approvals and correct issue binding, stable basename and plan pin | Pass | [V-003 in acceptance review](review/attempt/4/acceptance.json) |
| AC-005 | Exact retained bytes, historical Git roots and explicit research reuse | Pass | [V-003 in synthesis](review/attempt/4/synthesis.json) |
| AC-006 | Numbered attempts, matching inputs, evidence and self-review coverage | Pass | [V-004 in synthesis](review/attempt/4/synthesis.json) |
| AC-007 | Review routes, independent identities, frozen reports and synthesis coverage | Pass | [V-005 in synthesis](review/attempt/4/synthesis.json) |
| AC-008 | Current classification, CI and publication pins and ordered human decisions | Pass | [V-006 in acceptance review](review/attempt/4/acceptance.json) |
| AC-009 | Installed offline CLI, staged fixture matrix, historical failure and legacy parity | Pass | [V-007 in implementation handoff](implement/attempt/4/summary.json) |

## Risks and recommendation

Final local checks passed Ruff format and lint, strict mypy and 370 pytest
tests. These covered nine staged examples, 43 structural failures and 13
semantic failures. The installed wheel ran outside the checkout against a
temporary Git history through publication, plan edit, retry, missing history
and recovery. File snapshots and legacy CLI behavior matched. Synthesis reran
33 focused cases. [Implementation handoff](implement/attempt/4/summary.json) ·
[Independent review](review/attempt/4/independent.json) ·
[Acceptance review](review/attempt/4/acceptance.json)

The fixes enforce effective research approval, current cited CI and review
blockers, separation of synthesis workers, and exact planning bytes at the
declared revision. The final fix rejected eight stale-pin variants and
accepted matching commit or digest pins. [Final remediation](implement/attempt/4/summary.json) ·
[Finding dispositions](review/attempt/4/synthesis.json)

Verified OpenAI settings were `gpt-6.2-sol` medium for implementation and this
brief, `gpt-6.2-sol` high for both reviewers, `gpt-6.3-astra` medium for
synthesis and `gpt-6.2-sol` low for classification. Classification checked
the full reviewed diff against trusted base policy. [Synthesis provenance](review/attempt/4/synthesis.json) ·
[Classification provenance](review/attempt/4/classification.json)
