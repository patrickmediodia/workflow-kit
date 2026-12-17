# Review of issue #34 · Remove temporary Ruff suppressions

**Decision requested** — Approve the revision 2 change for merge after the
hosted checks pass on the pull request head. [Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)

## What needs your attention

- **Blocker** — Hosted CI awaits publication. The publication worker must
  confirm the published source diff and evidence pins, then record Ruff
  format, both Ruff lint invocations, mypy and pytest after wheel priming on
  the PR head. [Checks workflow](../../.github/workflows/checks.yml)
- **Decision** — Once hosted CI passes, approve merging the reviewed cleanup
  under the revision 2 compatibility boundary, or hold it if that boundary
  needs reconsideration. The product owner's plan approval covers the
  documented Python compatibility differences. The designated human's merge
  decision is still pending. [Plan approval](plan-approval.md)
- **Risk** — Python callers that inspect the optional signature or parse
  messages from malformed calls can observe the approved differences detailed
  below. Supported calls and validation results match baseline.
  [Independent review](review/attempt/3/independent-review.md.txt)

**Review outcome** — Self-review and fresh independent review passed. The
final classification is **Standard**. Reconciliation found no open findings
or dissent. [Synthesis](review/attempt/3/synthesis.json) ·
[Classification](review/attempt/3/final-classification.json)

**Recommended action** — Publish for hosted verification and hold merge for
passing hosted checks and the designated human's approval.

## Overview

The change removes 51 suppressed Ruff findings and their 41 temporary TODOs
across 11 files. Extracted checks and explicit argument names let the affected
code pass the existing policy without a Ruff exception. The refactor covers
strict JSON handling, workflow loading, planning and approval replay, ticket
attempt evidence and their tests.

## User story

- **US1** As a Workflow Kit maintainer, I want to refactor the existing code
  tracked by the Ruff rollout’s targeted temporary suppressions so that the
  shared lint rules apply to that code and its behaviour stays predictable.
  [Approved plan](plan.md)

## How the components interact

```mermaid
flowchart LR
    CLI["Workflow CLI"] -->|YAML workflow and readiness JSON| Loader["Workflow and ticket loaders"]
    Loader -->|Parsed steps and completions| Readiness["Readiness evaluator"]
    Readiness -->|Step statuses| CLI
    CLI -->|Structured ticket directory| Validator["Ticket validator"]
    Validator -->|Ticket records| Context["TicketContext"]
    Context -->|Record bytes| JSON["Strict JSON parser"]
    Validator -->|Ticket context| Planning["Planning and approval checks"]
    Validator -->|Ticket context| Attempts["Attempt and decision checks"]
    Planning -->|Plan links and approval inputs| Context
    Attempts -->|Review and merge evidence references| Context
    Context -->|Collected diagnostics| Validator
    Validator -->|Sorted diagnostics| CLI
```

| Interface | Inputs | Outputs | Failure behavior |
| --- | --- | --- | --- |
| Workflow and ticket loaders | Workflow YAML and readiness JSON | Steps and completed steps | First invalid field, dependency or completion makes the CLI exit 1. |
| Strict JSON parser | Record bytes | Normalized JSON values | Invalid JSON, duplicate keys and numeric bounds retain their diagnostic locations. |
| Planning, approval and attempt checks | Plan links, decisions and pinned attempt records | Coverage and chronological approval replay feed validation | Invalid links, references, approvals or review coverage produce diagnostics in the existing order. |
| `TicketContext.check_pins` | Origin, pointer, value and optional revision | Traversal checks referenced bytes against ticket and Git evidence | Invalid pins add diagnostics. Malformed calls raise `TypeError` before traversal. |

## Typical interaction

```mermaid
sequenceDiagram
    actor Maintainer
    participant CLI as Workflow CLI
    participant Validator as Ticket validator
    participant Planning as Planning and approval checks
    participant Context as TicketContext
    participant Attempts as Attempt and decision checks
    Maintainer->>CLI: Run workflow validate with a structured ticket directory
    CLI->>Validator: Validate the ticket directory
    Validator->>Planning: Check plan links and replay ticket decisions
    Planning->>Context: Check decision pin references against the applicable revision
    Context-->>Planning: Return verified bytes for approval pins or record diagnostics
    Validator->>Attempts: Check implementation, review and merge evidence
    Attempts->>Context: Resolve cited records and pins
    Context-->>Attempts: Return cited data or record diagnostics
    Validator-->>CLI: Return sorted diagnostics
    alt Ticket has diagnostics
        CLI-->>Maintainer: Print diagnostics to stderr and exit 1
    else Validation succeeds
        CLI-->>Maintainer: Exit 0
    end
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC1 (US1) | Account for each of the 41 baseline TODOs and all 51 findings across 11 files. | Pass | The inventory maps every baseline line and rule to a replacement and check. Independent Ruff probes reproduced all 51 findings. [Inventory](implement/attempt/3/verification.md#ac1-and-ac2) |
| AC2 (US1) | Remove the TODOs and associated suppressions under the existing Ruff policy. | Pass | Both locked lint commands passed. The diff adds zero replacement or moved suppressions and preserves existing policy and unrelated exceptions. [Lint evidence](review/attempt/3/independent-review.md.txt) |
| AC3 (US1) | Preserve results and ordered failures within the approved revision 2 boundary. | Pass | 353 validator and loader results and six CLI comparisons matched baseline. Local Ruff format, both lint invocations, mypy and pytest passed after wheel priming. The suite passed 506 tests and retained all 489 baseline case IDs. [Verification](implement/attempt/3/verification.md#ac3) · [Independent review](review/attempt/3/independent-review.md.txt) |

## Compatibility and resolved findings

Revision 2 permits differences in interpreter spelling suggestions, error
precedence and text for combinations of binding faults where AC3 allows a
different first error, and reflection of the optional `revision` parameter. The reflected
signature now shows typed argument collectors. Its binder can accept some
malformed shapes that the method rejects. All 21 malformed calls in the
independent probes raised `TypeError` before side effects. The earlier
keyword-order failure is resolved, including for explicit `None`. The first
of `revision` and `unknown` still determines the required error when both
follow a positional revision. [Approval](plan-approval.md#revision-2) ·
[Synthesis](review/attempt/3/synthesis.json)

Both attempt 2 regressions were reproduced and resolved. Traversal now
matches baseline at the recursion boundary, succeeding through depth 998
and raising the same error at 999. Recursive calls and approval replay pass
the resolved revision positionally so positional-only overrides still work.
This dispatch differs from the plan's suggested keyword calls and preserves
the supported behavior required by AC3.
[Prior findings](review/attempt/2/independent-review.md.txt) ·
[Verification](implement/attempt/3/verification.md#ac3)

## Reviewed revisions and evidence

- Trusted base `13d437420e981e6aefd4d11f3bdfc4ce4f48481b`, frozen source
  `fac5a1c9d06d05a6b2c49a1ecb1d478e54b3c5d7`, and reviewed evidence head
  `aa2982118b65db98117d0a20286cfaf53cfe8098`. The frozen source and
  evidence head match outside the ticket files.
- Owner-approved plan revision 2 at
  `6cc08172d5d1fd3cd8b87b3aece36750a655055a` has SHA-256
  `5fc7fb07da8add437f6b4e0ba44cefb51fff6fe0c843a50d0c370ca50e72e458`.
  The published issue scope was checked against this revision.
  [Plan approval](plan-approval.md) · [Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
- Reconciliation at `cc4182acf6c99006da4113bf6749e370daf6c7bf` verified
  the reviewed diff and the plan, policy, handoff and report hashes. Use the
  archived independent report when checking the classifier's report pin.
  [Pinned inputs and diff hashes](review/attempt/3/final-classification.json) ·
  [Reconciliation](review/attempt/3/synthesis.json) ·
  [Archived report](review/attempt/3/independent-review.md.txt) ·
  [Self-review](implement/attempt/3/self-review.md)
