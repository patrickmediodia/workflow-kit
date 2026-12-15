# Review of 005 — Inspect workflow progress, ready steps and dependencies

**Decision requested** — Should [PR #6](https://github.com/patrickmediodia/workflow-kit/pull/6)
merge once its publication checks are complete? All three council reviewers
and the security specialist approved implementation `5572dd4`. Human approval
is still pending.

Contributors can see what blocks a step. An orchestrator can ask which steps
are ready together. Both read the same dependencies shown in the
[workflow diagram](../../examples/README.md). Actor labels identify who
does the work. The host still dispatches agents, records decisions and updates
ticket state. Only people can grant human approvals.

## User stories

- **US-001** As a contributor, I want to see completed and blocked steps so that I can resolve unmet prerequisites.
- **US-002** As an orchestrator, I want all ready steps in a predictable order so that I can delegate independent work in parallel.
- **US-003** As a maintainer, I want independent verdicts and a record of disagreements so that I can assess risks before merging.
- **US-004** As a contributor, I want a workflow diagram generated from the definition so that I can understand dependencies and detect outdated documentation.

## How the components interact

All three commands validate the YAML definition. Only readiness checks
need a JSON ticket. Stages group steps, while explicit `requires` links
determine which steps can start.

```mermaid
flowchart TD
    Y[Workflow YAML] -->|Steps and dependencies| V[Validation]
    J[Ticket JSON] -->|Completed steps| V
    V -->|Workflow and ticket| R[Readiness evaluator]
    V -->|Workflow only| G[Graph renderer]
    R -->|Ordered states| C[Status and next]
    C -->|Text or JSON| O[Standard output]
    G -->|Mermaid source| O
    G -->|Check or update marked section| D[Markdown document]
```

| Interface | Inputs | Output and effects | Failure |
| --- | --- | --- | --- |
| `workflow status` | Ticket path and `--workflow FILE` | Every state and unmet direct prerequisite, as text or `--json` | Rejects invalid definitions or incompatible tickets |
| `workflow next` | Same inputs | All ready steps in declaration order and a completion indicator | Same validation as status |
| `workflow graph FILE` | YAML alone | Mermaid source on stdout | Rejects invalid dependencies or actors |
| `graph FILE --output DOC` | YAML and existing marked Markdown | Atomically updates the diagram. Adding `--check` only tests freshness | Invalid markers or failed writes leave the file intact. A stale check fails |
| [Prepare review](../../skills/review-artifact/SKILL.md) | Approved plan and verified reports for one revision | A host agent writes this brief before merge approval | Missing or stale evidence pauses preparation |

The CLI returns 0 on success, 1 for input, file or freshness errors and 2
for usage errors such as `--check` without a destination. Diagnostics go to
stderr. Older tickets without explicit completion state need that information
before inspection.

## Typical interaction

In the [example ticket](../../examples/ticket.json), research and its human
approval are complete. The orchestrator can assign two independent tasks.

```mermaid
sequenceDiagram
    participant Host as Orchestrator
    participant CLI as workflow next
    participant V as Validation
    participant R as Readiness
    Host->>CLI: Supply ticket and workflow paths with --json
    CLI->>V: Validate dependencies and completed steps
    V-->>CLI: Matching workflow and ticket
    CLI->>R: Evaluate unmet prerequisites
    R-->>CLI: Ordered step states
    CLI-->>Host: Ready steps user-stories and technical-exploration
```

## Acceptance criteria

The [plan](plan.md) and [task map](plan/technical-plan.json) link each user
goal to the work. The tests below are representative checks selected for
this brief. The [synthesis](review/attempt/3/synthesis.json) records the
overall verdicts, including manual checks.

| Story | Criterion | Task | Result | Evidence or gap |
| --- | --- | --- | --- | --- |
| US-001, US-002 | AC-001 · Validate workflow and ticket | TASK-001 | Pass | [Declaration order](../../tests/test_validation.py#L32) and [ticket metadata](../../tests/test_validation.py#L107) |
| US-001, US-002 | AC-002 · Show progress and all ready work without writes | TASK-002 | Pass | [Ready steps](../../tests/test_cli.py#L141) and [step states](../../tests/test_cli.py#L181) |
| US-001, US-002 | AC-003 · Reject invalid inputs clearly | TASK-001, TASK-002 | Pass | [Invalid workflows](../../tests/test_validation.py#L85) and [legacy tickets](../../tests/test_cli.py#L222) |
| US-001, US-002 | AC-004 · Verify the four-stage example and installed CLI | TASK-002, TASK-004 | Pass | [Parallel work and join](../../tests/test_example.py#L18), [fresh-clone checks](review/attempt/3/council-a.json) |
| US-003 | AC-005 · Record independent verdicts and publish the brief | TASK-004–008 | Unverified | [Approval gate](../../tests/test_example.py#L56) and synthesis verified. Confirm the PR links this brief and records checks, gaps and dissent |
| US-004 | AC-006 · Render declared dependencies and actors | TASK-003 | Pass | [Exact edges](../../tests/test_graph.py#L36), [labels and shapes](../../tests/test_graph.py#L56) and [Firefox inspection](review/attempt/3/council-a.json) |
| US-004 | AC-007 · Preserve prose and avoid partial writes | TASK-003 | Pass | [Byte preservation](../../tests/test_graph.py#L111) and [failed replacement](../../tests/test_graph.py#L193) |
| US-004 | AC-008 · Detect stale diagrams without writing | TASK-003 | Pass | [Freshness checks](../../tests/test_graph.py#L126) and [checked-in diagram](../../tests/test_example.py#L13) |

## Risks and recommendation

**Recommend merging once AC-005 publication is verified and the product owner
approves.** The locked installation, Ruff, strict mypy and 115 tests passed
on Linux. Other platforms, concurrent edits and resource exhaustion remain
untested. Firefox showed arrows crossing three readable stage titles.

The [first review](review/attempt/1/synthesis.json) found that Markdown
examples could be overwritten. Reviewers disagreed over whether a check could
also mistake a literal example for a current diagram. Reproduction confirmed
both failures. The synthesis worker replayed all five original cases after
the fixes. No unresolved findings or disagreements remain.

[Implementation handoff](implement/attempt/1/summary.json) ·
[Latest refinement](implement/attempt/3/summary.json) ·
[Council A](review/attempt/3/council-a.json) ·
[Council B](review/attempt/3/council-b.json) ·
[Council C](review/attempt/3/council-c.json) ·
[Security](review/attempt/3/security.json)
