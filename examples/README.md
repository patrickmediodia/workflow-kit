# Inspect a four-stage workflow

Run these commands from the repository root after [setup](../README.md#run-from-a-fresh-clone).

```sh
uv run --locked workflow status examples/ticket.json --workflow examples/workflow.yaml
uv run --locked workflow next examples/ticket.json --workflow examples/workflow.yaml --json
```

The [ticket](ticket.json) records research approval. The [workflow](workflow.yaml)
allows two workers to start in parallel. One can draft user stories while the
other explores the technical approach. The technical plan waits for both
acceptance criteria and risk assessment. For work tracked by an issue, follow
the [ticket file conventions](../docs/workflow.md#ticket-files).

## Dependencies

| Actor | Symbol | Responsibility |
| --- | --- | --- |
| Human | Amber diamond | Approve the research direction, plan and merge. |
| Agent | Blue rectangle | Research, plan, implement, review, synthesize or merge after approval. |
| Orchestrator | Green rectangle | Dispatch the council and security reviews after self-review. |

<!-- workflow-graph:start -->
```mermaid
flowchart TD
    classDef default fill:#ffffff,stroke:#64748b,stroke-width:1px,color:#172033
    linkStyle default interpolate linear stroke:#78879b,stroke-width:1.5px
    classDef human fill:#fef3c7,stroke:#a16207,stroke-width:1px,color:#172033
    classDef agent fill:#dbeafe,stroke:#2563eb,stroke-width:1px,color:#172033
    classDef orchestrator fill:#dcfce7,stroke:#15803d,stroke-width:1px,color:#172033
    subgraph stage_706c616e ["plan"]
        step_7265736561726368["Agent<br/>research"]:::agent
        step_72657365617263682d617070726f76616c{"Human<br/>research-approval"}:::human
        step_757365722d73746f72696573["Agent<br/>user-stories"]:::agent
        step_746563686e6963616c2d6578706c6f726174696f6e["Agent<br/>technical-exploration"]:::agent
        step_616363657074616e63652d6372697465726961["Agent<br/>acceptance-criteria"]:::agent
        step_7269736b2d6173736573736d656e74["Agent<br/>risk-assessment"]:::agent
        step_746563686e6963616c2d706c616e["Agent<br/>technical-plan"]:::agent
        step_706c616e2d617070726f76616c{"Human<br/>plan-approval"}:::human
    end
    style stage_706c616e fill:transparent,stroke:#94a3b8,stroke-width:1px
    subgraph stage_696d706c656d656e74 ["implement"]
        step_696d706c656d656e746174696f6e["Agent<br/>implementation"]:::agent
        step_73656c662d726576696577["Agent<br/>self-review"]:::agent
    end
    style stage_696d706c656d656e74 fill:transparent,stroke:#94a3b8,stroke-width:1px
    subgraph stage_7265766965772d616e642d74657374 ["review-and-test"]
        step_64697370617463682d72657669657773["Orchestrator<br/>dispatch-reviews"]:::orchestrator
        step_636f756e63696c2d726576696577["Agent<br/>council-review"]:::agent
        step_73656375726974792d726576696577["Agent<br/>security-review"]:::agent
        step_73796e746865736973["Agent<br/>synthesis"]:::agent
        step_707265706172652d726576696577["Agent<br/>prepare-review"]:::agent
    end
    style stage_7265766965772d616e642d74657374 fill:transparent,stroke:#94a3b8,stroke-width:1px
    subgraph stage_6465706c6f79 ["deploy"]
        step_6d657267652d617070726f76616c{"Human<br/>merge-approval"}:::human
        step_6d65726765["Agent<br/>merge"]:::agent
    end
    style stage_6465706c6f79 fill:transparent,stroke:#94a3b8,stroke-width:1px
    step_7265736561726368 --> step_72657365617263682d617070726f76616c
    step_72657365617263682d617070726f76616c --> step_757365722d73746f72696573
    step_72657365617263682d617070726f76616c --> step_746563686e6963616c2d6578706c6f726174696f6e
    step_757365722d73746f72696573 --> step_616363657074616e63652d6372697465726961
    step_746563686e6963616c2d6578706c6f726174696f6e --> step_7269736b2d6173736573736d656e74
    step_616363657074616e63652d6372697465726961 --> step_746563686e6963616c2d706c616e
    step_7269736b2d6173736573736d656e74 --> step_746563686e6963616c2d706c616e
    step_746563686e6963616c2d706c616e --> step_706c616e2d617070726f76616c
    step_706c616e2d617070726f76616c --> step_696d706c656d656e746174696f6e
    step_696d706c656d656e746174696f6e --> step_73656c662d726576696577
    step_73656c662d726576696577 --> step_64697370617463682d72657669657773
    step_64697370617463682d72657669657773 --> step_636f756e63696c2d726576696577
    step_64697370617463682d72657669657773 --> step_73656375726974792d726576696577
    step_636f756e63696c2d726576696577 --> step_73796e746865736973
    step_73656375726974792d726576696577 --> step_73796e746865736973
    step_73796e746865736973 --> step_707265706172652d726576696577
    step_707265706172652d726576696577 --> step_6d657267652d617070726f76616c
    step_6d657267652d617070726f76616c --> step_6d65726765
```
<!-- workflow-graph:end -->

At `dispatch-reviews`, the orchestrator gives three independent agents the same
brief for `council-review` and assigns a specialist to `security-review`.
Both steps must finish before synthesis. At `prepare-review`, a worker uses the
verified synthesis to write a [brief for the human reviewer](../docs/workflow.md#prepare-the-human-review).
Only then is `merge-approval` ready for a decision. The designated human
decides whether to approve the merge.

## Input rules

- Define a name, a positive integer version and at least one stage with steps.
  Use literal YAML 1.2 mappings and lists without anchors, aliases, merge keys
  or tags. Names and IDs must be nonempty printable strings. Quote identifiers
  such as `"001"` to keep them strings.
- Step IDs are unique across stages. Use `{}` for a step with no prerequisites
  or list direct prerequisites once each under `requires`. Stages group steps.
  Only declared dependencies constrain readiness. Unknown steps and cycles fail
  validation.
- Set an optional step-level `actor` to `human`, `agent` or `orchestrator` to
  show responsibility in the diagram. Omitting it leaves a neutral white
  rectangle, even for a step named `approval`. The CLI uses only `requires`
  and ticket state for readiness. It never dispatches agents or grants approval.
- Supply a JSON string `id`, matching `workflow` and `workflowVersion`, and a
  `completedSteps` list. Start with `[]` for a fresh ticket. Include every
  prerequisite of a completed step. Duplicate entries and duplicate keys fail
  validation. The CLI ignores extra ticket metadata and rejects unsupported
  workflow fields. Historical tickets without explicit state remain manual.

Both inspection commands accept `--json`. Results include `ticket` and
`complete`. Status lists all `steps` with stage, step, state and unmet direct
prerequisites. Next lists only `ready` stage and step pairs. Both preserve
declaration order. A finished ticket has `complete: true` and no ready steps.

## Refresh the diagram

```sh
uv run --locked workflow graph examples/workflow.yaml
uv run --locked workflow graph examples/workflow.yaml --output examples/README.md
uv run --locked workflow graph examples/workflow.yaml --output examples/README.md --check
```

The first command prints raw Mermaid. Each assigned step names its actor
so you can read the diagram without relying on color. Stage backgrounds are
transparent. Arrows use straight segments where the renderer supports them.

To add a graph to another existing
Markdown file, add `<!-- workflow-graph:start -->` and
`<!-- workflow-graph:end -->` on adjacent lines. Use exactly one pair. The
second command inserts or refreshes a single fenced Mermaid diagram between
the markers and preserves surrounding text. Choose a separate regular file
as the destination. A symlink is rejected.

The last command checks freshness without writing. Commands exit 0 on success,
1 for invalid inputs, file errors or a stale diagram during a check, and 2 for
usage errors such as `--check` without `--output`.
