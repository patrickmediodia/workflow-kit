# Review of #31 · Install and verify the complete v1 schema set

**Decision requested** — Review the attempt 6 result in Codex desktop and
decide whether to approve merging [draft PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
once its current head passes the required checks. The merge decision is pending.

## What needs your attention

- **Blocker** — GitHub must rerun the four required jobs after the review
  evidence reaches the PR. The [cold-cache source run](https://github.com/patrickmediodia/workflow-kit/actions/runs/50033773644)
  passed all four jobs against the frozen source tree.
- **Awareness** — Attempt 5 exposed private resolver URNs in two public
  diagnostic forms. Attempt 6 displays the resolved public URI in `oneOf`
  and `not` messages while preserving resource selection and user-supplied
  strings. All three council findings on AC-003 are resolved.
  [Attempt 5 finding](review/attempt/5/synthesis.json) · [Resolution and exact examples](review/attempt/6/synthesis.json)

**Review outcome** — The three council reviewers and both specialists
approved the frozen source. Synthesis found no open findings or dissent.
[Verified synthesis](review/attempt/6/synthesis.json)

**Recommended action** — Review the draft in Codex desktop. Wait for current
PR checks before deciding whether to approve the merge.

## Overview

Workflow Kit installs all 17 v1 schemas from their canonical files in
`workflows/software-development/schemas/v1/`. Both Python validators verify the
full inventory before reading a ticket. The CLI reports installation faults
with the affected resource, JSON Pointer when available, and reason. A healthy
installation preserves validation of existing and historical tickets.

### User stories

- **US-001** As a ticket author, I want the same offline validation from a
  checkout without symlink support and from installed releases so that I can
  share a ticket without changing its contents or setup instructions.
- **US-002** As a workflow maintainer, I want edits to the documented schema
  sources to reach editable installs and future releases so that I can
  maintain one authoritative copy of each contract.
- **US-003** As a reviewer, I want validation to identify an incomplete or
  invalid schema installation even when my draft uses only part of it so that
  I can fix the installation before trusting a result or requesting ticket edits.
- **US-004** As an engine maintainer, I want to validate a local schema set
  independently of software development records so that I can reuse offline
  reference resolution and diagnostics across workflows.

## How validation works

```mermaid
flowchart LR
    CLI["workflow-kit validate"] -->|ticket path| API["Ticket validators"]
    API -->|request v1 registry| Contracts["Software development contracts"]
    Contracts -->|packaged resources, expected IDs and formats| Registry["Offline schema registry"]
    API -->|read after preflight| Records["Ticket files and pinned Git records"]
    API -->|check named schema and record| Registry
    Registry -->|sorted diagnostics| API
    API -->|diagnostics or empty result| CLI
```

| Interface | Input and result | Failure behavior |
| --- | --- | --- |
| Workflow contract loader | Takes the installed schema directory and fixed inventory. Caches a verified registry per process. | Returns sorted installation diagnostics for a damaged inventory. A later validation can retry after repair. |
| Schema registry | Checks a named schema against an in-memory record and resolves references within the local resources. | Returns path, escaped pointer and reason for installation or instance errors. |
| Ticket validators and CLI | `validate_planning(Path)` and `validate_ticket(Path)` return diagnostics. `workflow-kit validate` exits silently with 0 for a valid ticket. | Installation faults take precedence. Invalid tickets and installations exit 1 with diagnostics on stderr. A usage error exits 2. |

```mermaid
sequenceDiagram
    participant CLI
    participant Validator
    participant Registry
    participant Records as Ticket files and Git
    CLI->>Validator: Validate ticket directory
    Validator->>Registry: Preflight complete v1 inventory through contract loader
    alt Broken installation
        Registry-->>Validator: Sorted installation diagnostics
        Validator-->>CLI: Print to stderr and exit 1
    else Healthy installation
        Registry-->>Validator: Verified local registry
        Validator->>Records: Read live and pinned records
        Validator->>Registry: Check records against named schemas
        Registry-->>Validator: Instance diagnostics or empty result
        Validator-->>CLI: Report errors or exit silently with 0
    end
```

## Acceptance criteria

| ID | Verified outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | With symlinks disabled, editable install, direct wheel and wheel rebuilt from an unpacked sdist carry all 17 schemas exactly once, preserving names, bytes, IDs and 80 references. | Pass | [V-005](review/attempt/6/v005-verification.md) |
| AC-002 | An edit and restoration affect the next editable process with no reinstall. Built wheels keep their behavior outside the checkout. | Pass | [V-005 edit and isolation probes](review/attempt/6/v005-verification.md) |
| AC-003 | An unrelated registry resolves local 2020-12 references and fragments, checks unused targets, preserves strict numbers and escaped pointers, enforces formats and makes no network requests. | Pass | [Offline specialist](review/attempt/6/specialist-offline-validation.json) · [Resolution](review/attempt/6/synthesis.json) |
| AC-004 | The complete installation is checked before ticket reads, including unused schemas. Resource failures return sorted, repeatable diagnostics. | Pass | [V-005 damage and repair](review/attempt/6/v005-verification.md) · [Offline specialist](review/attempt/6/specialist-offline-validation.json) |
| AC-005 | Healthy installs match #27 across live and historical records. Planning and full validation, exit codes, read-only behavior and graph and readiness during package damage retain their behavior. | Pass | [V-005 parity and lifecycle checks](review/attempt/6/v005-verification.md) |

## Verification and decision record

- **Reviewed source** `567d3df0560c9be0cd7452a90079038c5cc0a152` against
  trusted main `ac310bfd1b976bf5c64672bb23585b602c56d7e3`.
  [Frozen inputs](review/attempt/6/brief.md) · [Implementation checks](implement/attempt/6/summary.json)
- **Hosted checks** Ruff format, Ruff lint, mypy and pytest passed on
  Ubuntu 26.04 with uv 0.13.12 and Python 3.14.4. The cold run restored no
  cache and primed the wheel builder for pytest. GitHub tested merge
  `55aa895e020815a76bfe3ecd771e9e02fef6dffc` with the same source tree.
  [Source run](https://github.com/patrickmediodia/workflow-kit/actions/runs/50033773644)
- **Installed verification** Independent V-005 passed for a symlinks-disabled
  editable checkout, a direct wheel and a wheel rebuilt from an unpacked sdist.
  All three matched nine #27 staged overlays, 43 structural faults and 13
  semantic faults with socket and Git transport guards in place. The verifier
  also exercised retained history, package damage and recovery. The locked
  suite passed 489 tests, and mypy caught an intentional type error in the
  mapped workflow module.
  [V-005 report](review/attempt/6/v005-verification.md)
- **Verification limits** The three installed modes were tested on Fedora
  x86-64. Ubuntu coverage came from hosted checks. An
  untracked, zero-byte `PanGPA.log` tripped the final cleanliness assertion.
  After preserving the log outside the verification checkout, the verifier
  matched the bytes and executable modes of all 382 tracked paths to the
  frozen source and confirmed clean Git status.
  The raw V-005 bundle is retained locally.
  [V-005 report](review/attempt/6/v005-verification.md)
- **Final classification** The independent classifier confirmed Elevated
  because packaging and registry changes affect every v1 installation.
  The required council and specialist coverage is complete.
  [Classification](review/attempt/6/classification.json)
- **Approval** Plan revision 1 and the bounded attempt 6 correction have
  recorded authorizations. The designated product owner's merge decision
  remains pending.
  [Approved plan](plan.md) · [Plan approval](plan-approval.md) · [Attempt 6 authorization](implement/attempt/6/authorization.md)
