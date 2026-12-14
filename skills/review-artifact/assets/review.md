# Review of {ticket ID and title}

**Decision requested** — {action under consideration for the reviewed revision}

{Briefly explain what changes, who benefits and what stays out of scope.}

## User stories

- **{story ID}** {approved story}

## How the components interact

{Explain how these components deliver the change.}

```mermaid
flowchart LR
    Caller -->|Request| Service
    Service -->|Query| Store
    Store -->|Records| Service
    Service -->|Result| Caller
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| {operation} | {accepted data} | {result and side effects} | {failure and recovery} |

## Typical interaction

```mermaid
sequenceDiagram
    Caller->>Service: Submit request
    Service->>Store: Query records
    Store-->>Service: Matching records
    Service-->>Caller: Return result
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| {ID} | {criterion} | {pass, fail or unverified} | {linked check or missing evidence} |

## Risks and recommendation

{Describe remaining risks, disagreements, resolutions and verification gaps.
State the recommendation and any conditions for the human decision.}

{Link the approved plan, implementation handoff, synthesis and review reports.}
