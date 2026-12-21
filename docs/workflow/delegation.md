# Delegation

## Worker separation

Assign each planning, implementation, verification, review, fix, recheck,
synthesis and publication step to a fresh worker. Workers perform only their
assigned step, following the role procedure and required reading in the
[workflow index](../workflow.md). The orchestrator checks gates and designated
humans make approval decisions.

## Dispatch and handoff

Name the role procedure in role definitions and each dispatch. Give the worker
an objective, current inputs and revision, scope, constraints and expected
evidence. Use `templates/dispatch.md` if adopted, or a direct brief.

Workers may send ordinary questions, discoveries and progress messages. Return
one raw JSON object (no code fence, at most 64 KiB of UTF-8) as the final
reply. Read and conform to the authoritative
[worker result schema](../../schemas/handoff.schema.json). See the
[example replies](../../examples/handoffs/). Optional Markdown fields carry
rationale and observations. Keep required outcomes in their structured fields.
The same contract applies to direct and template exchanges, including reviews,
and to offline and live reporting.

## Worker settings

Use preferred worker settings when available, otherwise permitted alternatives
or host defaults. The orchestrator verifies actual provider, model and effort
from trusted metadata. Record Preferred for verified preferred settings,
Fallback for a verified alternative or Unverified when settings cannot be
verified. Settings gaps alone neither block work nor require extra verification,
approval or manual handoff. Respect stronger project and host rules and any one-provider
council requirement.

## Coordinate assignments

The planner proposes the work breakdown. Only the orchestrator defines
membership, eligibility and assignments. In the durable work record, define
parents (stable ID, title, outcome, criteria) and their children (stable
run-wide task ID, title, objective, role, inputs, dependencies, constraints,
expected evidence) before dispatch.
Each child belongs to one parent and counts once in its parent and run. Keep
[artifact IDs](artifacts.md#ticket-files) stable and regroup only in a fresh run
after reconciling outstanding work.

Dispatch eligible tasks only. Keep one current attempt per child. Durably bind
it (owner, globally unique UUID4, assignment revision) to its trusted session
or authenticated channel. Detached manual dispatch and reply envelopes carry
the UUID. Verify the sender against the recorded owner. On retry or owner change, retire the old
attempt, including silent ones, and issue a fresh UUID4 with an increased
revision. Keep identity, settings, eligibility, decisions and acceptance in
the host's record. Workers need not repeat metadata.

Resolve replies against the current binding. Preserve and validate the raw
JSON. Derive its deterministic human summary with `scripts/workflow_handoff.py`
(kit source: `src/workflow_monitor/handoff.py`), supplying trusted context and
assigned review criteria. Keep supporting evidence inspectable. Reject malformed
results, missing required fields, duplicate, unknown or conflicting fields and
stale, misbound or superseded replies. Keep acceptance pending while identity,
required facts or current evidence remain unverified. Independently inspect
evidence against the current work and revision. Recheck identity if
inspection could outlive the attempt and serialize reassignment with
acceptance. When all children are done, parent worker progress is complete.
Acceptance, review, publication and approval have separate gates.

## Live reporting

Live reporting with this contract awaits the combined monitor cutover. Use the
worker contract offline until matching tools and guidance are available in the
approved revision. The current monitor guide describes the preceding reporting
protocol. At cutover, follow the matching `docs/monitor.md` in the approved
checkout or verified archive. The host verifies manifest saves before dispatch
and independently confirms current handoff saves before acceptance. Keep either
gate pending on failed or uncertain saves.

## Worker unavailability

Arrange manual separate-worker handoffs when sub-agents are unavailable, or
keep the step pending.
