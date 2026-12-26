# Review of {issue or work record ID and title}

**Decision requested:** {action for the designated human, and the revision}

## What needs your attention

- **Blocker:** {requirement ID, owner, remedy, and evidence or gap}
- **Decision:** {question, options, trade-offs and consequence}
- **Risk:** {impact, mitigation and verification limits}
- **Awareness:** {context that needs no action}

**Review outcome:** {reviewers' verdicts}

**Decision readiness:** {ready, or pending}

**Recommended action:** {next action}

## Why this matters

{One sentence: who benefits and what gets easier.}

## Overview

{Approach, key design choices, behavior that is kept and where to focus.}

## How the components interact

{Responsibilities and boundaries.}

```mermaid
flowchart LR
    Caller -->|Request| Service
    Service -->|Query| Store
    Store -->|Records| Service
    Service -->|Result| Caller
```

| Interface | Inputs | Outputs and side effects | Failure and recovery |
| --- | --- | --- | --- |
| {operation} | {data} | {result and side effects} | {failure and recovery} |

## End-to-end walkthrough

{One concrete action, from trigger to result. Name evidence gaps.}

```mermaid
sequenceDiagram
    Caller->>Service: Submit request
    Service->>Store: Query records
    alt Query succeeds
        Store-->>Service: Matching records
        Service-->>Caller: Return result
    else Store unavailable
        Store-->>Service: Query failed
        Service-->>Caller: Return retryable error
    end
```

## User stories

- **{US ID}** {agreed story}

## Acceptance criteria and applicable invariants

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| {AC ID} | {agreed criterion} | {pass, fail or unverified} | {link or gap} |
| {INV ID} | {agreed invariant} | {pass, fail or unverified} | {link or gap} |

{Invariants left out, and why.}

## Required checks and review evidence

{Links to the record, amendments, plan, handoff, check results and review
reports.}

## Human decision history

{Earlier human decisions, with revisions and evidence links.}
