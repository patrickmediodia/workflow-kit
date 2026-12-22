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

For follow-up review or recheck, the orchestrator derives each assignment
under the [review scope rules](review.md#review-scope) and
[evidence renewal rules](verification.md#renew-evidence). Supply the prior
reviewed revision, current revision, intervening diff, open findings and
affected dependencies, criteria, invariants and evidence. Identify the
previous reports and the rationale for evidence reuse or invalidation. Explain
any unavailable baseline and the resulting full review scope. Ensure the
assignments together cover the required review scope.

Workers may send ordinary questions, discoveries and progress messages. Give a
clear final handoff in natural language, with optional Markdown, describing the
outcome, results, current evidence and outstanding work. Completed means the
assigned step meets its criteria. Explain blockers or decisions needed when
work cannot be completed. Include material deviations, links and the relevant
revision. For reviews, follow [review](review.md). The same guidance applies to
direct and template dispatch and to workers with read-only access.

## Worker settings

Use preferred worker settings when available, otherwise permitted alternatives
or host defaults. The orchestrator verifies actual provider, model and effort
from trusted metadata. Record Preferred for verified preferred settings,
Fallback for a verified alternative or Unverified when settings cannot be
verified. Settings gaps alone neither block work nor require extra verification,
approval or manual handoff. Respect stronger project and host rules and any
one-provider council requirement.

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
the UUID. Verify the sender against the recorded owner. On retry or owner
change, retire the old attempt, including silent ones, and issue a fresh UUID4
with an increased revision. Keep identity, settings, eligibility, decisions and
acceptance in the host's record. Workers need not repeat metadata.

Preserve the original handoff or an inspectable reference in the work record.
Resolve it against its current attempt binding, assignment, role and criteria.
The orchestrator interprets its meaning and independently checks the evidence
against the current work and revision. Record the resulting outcome (Completed,
Blocked or Needs decision), verdict if applicable, evidence and separate
acceptance decision in structured host-owned state, validated against the
current assignments and allowed state values. Blocked and Needs decision keep
the assigned work unresolved.

Keep acceptance pending while the binding, required facts or evidence are
missing, mismatched, conflicting, stale or unverified. Return previously
accepted work to pending when its evidence or binding is no longer valid,
including affected dependent work. Recheck prerequisites before
dispatch and acceptance. Recheck identity if inspection could outlive the
attempt and serialize reassignment with acceptance. When all children are
done, parent worker progress is complete. Acceptance, review, publication and
human approval have separate gates. A handoff or monitor report conveys no
human approval.

## Live reporting

Workflow state publication is required for every orchestrated run. The
orchestrator or its adapter owns reporting through one shared writer, which
durably publishes the ordered manifest, assignments and current reports to
`<root>/<run_id>/state.json`. The viewer is optional.

Use the matching `docs/monitor.md` in the approved Workflow Kit checkout or
verified archive outside the adopting project, and supply its location in
direct and template briefs. Confirm writer readiness and publish and verify
the current ordered manifest before any dispatch, including planning and
manual assignments. Start with the known work and extend the manifest as
additional tasks become known.

Record the trusted session binding and capture and publish actual lifecycle
events, including handoff reports derived from the original handoffs and
interpreted facts. Keep the original handoffs, exact pending intent, bindings,
acceptance and approval decisions in the private host work record, including
across restart. Reconcile pending
manifest and attempt requests before dispatch, further reporting or
reassignment. Verify the current saved handoff and independently inspect its
evidence before acceptance or dependent work.

Keep affected work pending if the host cannot use the matching tools, the
writer is unavailable, existing state is missing, invalid or unsafe, or a save
or verification fails or is uncertain. Follow the recovery procedure in the
matching guide. All publication goes through the writer. A work record alone
cannot satisfy publication or verification gates.

## Worker unavailability

Arrange manual separate-worker handoffs when sub-agents are unavailable, or
keep the step pending. Apply the same binding, publication and verification
requirements to manual assignments.
