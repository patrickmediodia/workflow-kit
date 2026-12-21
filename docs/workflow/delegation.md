# Delegation

Follow the [workflow index](../workflow.md) for required reading and gates.

## Worker separation

Delegate planning, implementation, verification, each review, fixes, rechecks,
synthesis and publication to separate fresh workers. Workers perform only
their assigned step. The orchestrator checks gates and presents decisions to
designated humans for approval.

## Dispatch and handoff

Use the concise Markdown dispatch in `templates/dispatch.md` or equivalent
direct instructions. In worker role definitions and dispatches, explicitly
instruct workers to follow their assigned role’s procedure, naming its path.
Use the workflow index for shared, stage-specific and conditional reading and
gates. Questions, discoveries and progress updates can be ordinary messages. Return each final handoff as a single raw
JSON object conforming to the
[authoritative worker result schema](../../schemas/handoff.schema.json), using the
same contract in direct and template exchanges, including review assignments.
Read the schema before returning a result. Use optional Markdown fields for
additional facts, free-form technical rationale and observations. Keep required
outcomes in their JSON fields. See the
[worker result examples](../../examples/handoffs/) for illustration. If the worker
templates were adopted, see `templates/handoff.md` and `templates/review.md`.
The host validates the single raw JSON object with
`scripts/workflow_handoff.py` (source: `src/workflow_monitor/handoff.py` in the
kit), and renders its human summary from the result and trusted assignment
context in either reporting mode. Preserve the result for inspection.

## Worker settings

Treat preferred worker models and reasoning efforts as best-effort. If a
preference is unavailable, use an available, permitted assignment. Where no
preference is specified, prefer the permitted host defaults. The orchestrator
records verified provider, model and reasoning effort from trusted dispatch or
session metadata, with one outcome (Preferred for a verified preferred
assignment, Fallback for a verified alternative or Unverified when actual
settings cannot be verified). A settings mismatch, unavailable
preference or unverifiable setting alone requires no additional report,
verification step, manual handoff or human approval and does not block work.
Follow host and managed restrictions, stronger project rules and applicable
one-provider review council requirements.

## Coordinate assignments

In the issue or existing work record, first define each deliverable (parent)
with a stable ID, title, outcome and completion criteria. Then define its
child tasks, each with a run-wide stable task ID, title, objective, role,
inputs, dependencies, constraints and expected evidence. Include planning,
verification, reviews, fixes, rechecks and publication. Assign each child to
exactly one parent. Keep ticket artifact IDs stable according to
[artifact rules](artifacts.md#ticket-files). The planner proposes this decomposition.
Only the orchestrator finalizes membership, eligibility and assignments.

Keep one current attempt per child with an owner, globally unique UUID4
assignment ID and assignment revision. Dispatch only eligible tasks. Bind the
attempt to its trusted worker session or authenticated reporting channel at
dispatch and record the association durably. For detached manual exchanges,
carry the opaque assignment ID in the dispatch and reply envelope and verify
the sender against the recorded owner. The ID alone grants no authority.
On retry or owner change retire the prior attempt (even if silent), issue a
fresh UUID4 and increase its assignment revision. Regroup established tasks
only in a fresh run after reconciling outstanding work. Keep eligibility,
decisions and acceptance in the work record.

Send workers a concise brief with their objective, scope, relevant inputs and
revision, constraints and criteria or expected evidence. Include the parent
outcome when it helps the task. Keep correlation, assignment context, settings
and reporting metadata with the orchestrator or adapter. Workers need not
repeat them in message bodies. Apply the same contract with or without live
reporting.

Resolve each reply through its bound session or manual envelope to the
current assignment in the durable record. Validate the actual worker JSON,
including review requirements and assigned criteria. Reject duplicate,
unexpected or conflicting fields and malformed results. Keep acceptance
pending for unknown, missing, misbound or superseded attempts, required handoff facts
that are absent, or evidence that is missing, stale or mismatched.
Independently inspect evidence against the current work and revision. Recheck
current identity if inspection could outlive the attempt and serialize
acceptance and reassignment. All children done means parent worker progress
is complete. Acceptance, review verdicts, publication and human approvals
require separate decisions.

## Live reporting

This reporting guidance awaits the combined monitor cutover. Use the same
minimal worker contract offline until matching host reporting tools and guide
are available in the approved revision.

When adopting live reporting, follow `docs/monitor.md` in the approved
Workflow Kit checkout or verified extracted archive. The orchestrator manages
one writer for its state root, including an ordered in-memory queue for
updates. Publish and verify the ordered manifest projection of every planned
parent, child and current assignment before dispatch, and again when adding
tasks or reassigning work. Keep dispatch pending on publication failure and
inspect durable state before retry.

The orchestrator or adapter captures actual lifecycle events and worker
messages through the bound session or host proxy, including read-only workers,
whether or not the viewer is open. It generates identity, time and sequence
metadata, records current progress and handoffs independently and confirms
saves against durable state. Persist one `state.json` per run and reconcile
uncertain saves before retrying. Silence or elapsed time does not establish a
progress change or early exit.

Before acceptance the orchestrator verifies the current saved handoff and its
assignment and independently inspects the underlying evidence. Recheck
identity and saved state if inspection could outlive either. Keep acceptance
pending for missing, invalid, superseded or mismatched reports, failed or
uncertain saves, or unavailable evidence. Progress and handoff outcomes
cannot authorize acceptance, review, publication or approval.

## Worker unavailability

If sub-agents are unavailable, arrange manual separate-worker handoffs or
keep the step pending.
