# Delegation

Follow the [workflow index](../workflow.md) for required reading and gates.

## Worker separation

Delegate planning, implementation, verification, each review, fixes, rechecks,
synthesis and publication to separate fresh workers. Workers perform only
their assigned step. The orchestrator checks gates and presents decisions to
designated humans for approval.

## Dispatch and handoff

Use concise Markdown. Dispatch with `templates/dispatch.md` or specify the role,
task, inputs, constraints and completion criteria. In worker role definitions
and dispatches, explicitly instruct workers to follow their assigned role's
procedure, naming its path. Continue using the workflow index for shared,
stage-specific and conditional reading and gates. Use `templates/handoff.md`
for replies or require status (Completed, Blocked or Needs decision), results,
current evidence and outstanding items. Include the worker settings outcome
in every handoff, including reviews.

## Worker settings

Treat preferred worker models and reasoning efforts as best-effort. If a
preference is unavailable, use an available, permitted assignment. Where no
preference is specified, prefer the permitted host defaults. Based on available
evidence, record just one settings outcome: Preferred for a verified preferred
assignment, Fallback for a verified alternative or Unverified when the actual
settings cannot be verified. A settings mismatch, unavailable preference or
unverifiable setting alone requires no additional report, verification step,
manual handoff or human approval and does not block work. Follow host and
managed restrictions, project rules and applicable one-provider review council
requirements.

## Worker unavailability

If sub-agents are unavailable, arrange manual separate-worker handoffs or
keep the step pending.
