# Version the worker role assignments for Workflow Kit

[Issue #9](https://github.com/patrickmediodia/workflow-kit/issues/9) · Revision 1 approved by the product owner.

## Scope and research

Use [AGENTS.md](../../AGENTS.md) as the authoritative source for assignments
when working on Workflow Kit itself. The [design](../../docs/design.md) makes
it the repository entry point and keeps agent execution outside the engine.
The [development workflow](../../docs/workflow.md) already defines separate
worker sessions, human approval and manual handoff. Reuse these conventions
and defer runtime role assignment support to M5.

## User stories

- **US-001** As a Workflow Kit maintainer, I want consistent worker dispatch across clones so that each session can apply the repository’s role assignments without relying on personal memory.

## Acceptance criteria

- [ ] **AC-001 · US-001** A fresh clone can discover all six authoritative role assignments in `AGENTS.md` — planning (`gpt-6.3-astra`, medium), implementation (`gpt-6.2-sol`, medium), independent and specialist review (`gpt-6.2-sol`, high), synthesis (`gpt-6.3-astra`, medium), review artifact (`gpt-6.2-sol`, medium), and GitHub publication (`gpt-6.2-sol`, low).
- [ ] **AC-002 · US-001** The orchestrator uses the assignments to dispatch workers in separate sessions according to the workflow. Designated humans retain approval authority.
- [ ] **AC-003 · US-001** When the host cannot select or verify the assigned model or effort, the orchestrator reports the limitation and arranges a supported manual handoff or asks for an explicit exception. It records any exception and keeps the affected step pending until an authorized path is available. It never silently substitutes an assignment or claims an unverified dispatch.
- [ ] **AC-004 · US-001** The assignments apply to work on Workflow Kit itself. The reusable workflow engine and CLI require no provider or model knowledge. Runtime role assignment support is deferred to M5.

## Risk and compatibility

The repository guidance affects dispatch. An unsupported assignment may pause
a step, so the instructions must make fallback and approval authority clear.
Use the standard three-reviewer council and separate synthesis. The change
needs no specialist, consumer migration or deployment. Reverting the
contributor guidance restores the previous dispatch policy.

## Implementation and verification

- **TASK-001** Add the six repository role assignments to `AGENTS.md`. Describe the repository and runtime scope. (AC-001, AC-004)
- **TASK-002** Describe how orchestrators apply role assignments, verify worker settings and handle unsupported settings. Retain separate sessions and human approvals. (AC-002, AC-003)
- **TASK-003** Check all values in a clean checkout, walk through supported and unsupported dispatch, and inspect the diff for engine and CLI changes. Self-review and freeze the implementation evidence. (AC-001, AC-002, AC-003, AC-004)

After verified synthesis, prepare the human review brief and publish a linked
pull request. Wait for separate human merge approval.
