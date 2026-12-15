# Review of 017 — Give tickets descriptive names and group attempts by stage

**Decision requested** — Decide whether to merge [issue #17](https://github.com/patrickmediodia/workflow-kit/issues/17) once its pull request and required checks are verified. Attempt 1 reviewed commit `4439fb1d6b3b76e95baa9b87cfc2689a3e2232f9` against approved plan revision 2.

## What needs your attention

- **Blocker** — The publication worker needs to open the linked pull request, link this brief and record the four required passing checks on its current head. [Workflow guide](../../docs/workflow.md#review-and-test) · [Required checks](../../.github/rulesets/main.json)
- **Decision** — Approve the path migration after the checks pass, or request changes if consumers need time to update their links. Approval adopts one canonical path per ticket and moves existing attempts alongside their stages. [Approved plan](plan.md)
- **Risk** — External bookmarks and scripts using numeric-only directories or old attempt paths may break. The review verified repository links and pinned Git paths. External consumers and general external URL availability were outside verification. The published maps show current paths and the pinned tree provides historical recovery. [Recovery guide](../../docs/workflow.md#find-files-from-before-the-directory-move) · [Synthesis](review/attempt/1/synthesis.json)

**Review outcome** — The single independent migration review required by the approved plan approved attempt 1. Synthesis confirmed all four criteria passed, with no findings or dissent. Human merge approval is pending. [Migration review](review/attempt/1/migration.json) · [Synthesis](review/attempt/1/synthesis.json)

**Recommended action** — Wait for the pull request checks, then approve the migration if the external path risk is acceptable.

## Overview

Contributors can find tickets by number and topic, and reviewers can follow retries under each stage. The migration moved all 128 original files in seven tickets, updated live references and preserved all 67 frozen artifacts byte-for-byte. The workflow guide includes both path maps and a pinned pre-move tree. [Implementation handoff](implement/attempt/1/summary.json)

## User stories

- **US-001** As a contributor, I want to find a ticket by number and subject so that I can resume work from a checkout.
- **US-002** As a reviewer, I want to find each stage’s attempts in order so that I can trace changes across retries.
- **US-003** As a maintainer, I want to follow current links and recover historical evidence so that I can verify earlier decisions.

## How the components interact

The migration was a repository file move with live path updates. Contributors resolve current paths from the checkout and historical paths through the workflow guide and Git.

```mermaid
flowchart LR
    O["Pre-move Git tree"] -->|Original paths and blobs| M["Directory and attempt maps"]
    M -->|Canonical destinations| T["Current ticket tree"]
    R["Live Markdown and metadata"] -->|Relative paths| T
    G["Workflow recovery guide"] -->|Path mapping instructions| M
    G -->|Commit-pinned historical paths| O
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| Ticket and attempt layout | Issue ID, fixed slug, stage and attempt number | One canonical ticket directory and stage-local attempt paths | Migration checks reject duplicate IDs, path collisions and invalid attempt numbers. |
| Live references | Markdown links and metadata paths relative to their documented base | Intended current artifacts | Migration checks reject missing targets and stale paths. |
| Historical recovery | Old path, both maps and the reviewed commit | Current artifact or exact Git blob as reviewed | Git reports a missing object if the commit or path is wrong. Check the recorded revision and path at that revision. |

## Typical interaction

```mermaid
sequenceDiagram
    participant M as Maintainer
    participant G as Workflow guide
    participant T as Current ticket tree
    participant H as Git history
    M->>G: Look up a historical ticket 005 attempt path
    G-->>M: Map the directory and attempt path
    M->>T: Open the mapped synthesis
    T-->>M: Return the synthesis with the reviewed commit
    M->>H: Read the handoff at that commit and historical path
    H-->>M: Return the handoff as reviewed
```

## Acceptance criteria

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | One descriptive directory per issue with a stable ID and slug | Pass | Eight canonical directories, including issue 017. A four-digit ID and title change passed. A duplicate ID was rejected. [Migration review](review/attempt/1/migration.json) |
| AC-002 | Apply both maps and number attempts independently per stage from 1 | Pass | All 128 moves matched the maps. Invalid attempt numbers and occupied or duplicate destinations were rejected. [Migration review](review/attempt/1/migration.json) |
| AC-003 | Update live guidance, examples, links and metadata and reject invalid references | Pass | The review checked 173 repository-local Markdown references, 54 ticket metadata paths and six pinned targets. Missing and stale targets were rejected. [Migration review](review/attempt/1/migration.json) |
| AC-004 | Account for every original, preserve frozen evidence and document recovery | Pass | All 128 originals were accounted for, all 67 frozen artifacts matched byte-for-byte and the guide recovered the historical handoff. [Migration review](review/attempt/1/migration.json) · [Recovery guide](../../docs/workflow.md#find-files-from-before-the-directory-move) |

## Risks and recommendation

Ruff format and lint, strict mypy, all 115 tests and `git diff --check` passed locally. GitHub checks on the pull request head are unverified. If the migration needs to be reversed, revert the moves and the live reference edits together. [Approved plan](plan.md) · [Implementation handoff](implement/attempt/1/summary.json) · [Migration review](review/attempt/1/migration.json) · [Synthesis](review/attempt/1/synthesis.json)
