# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers execute
each assigned step. The orchestrator checks gates and presents decisions to
designated humans for approval. Every participant must read the
[workflow index](docs/workflow.md) and the sections it requires for their
assignment before acting.

## Engineering principles

Apply these principles in design, implementation and review, balancing them
against the actual requirements and established project conventions.

- **DRY (Don't Repeat Yourself).** Centralize repeated knowledge and business
  rules. Extract shared behavior when genuine uses have the same semantics.
- **KISS (Keep It Simple, Stupid).** Prefer direct control flow, clear names
  and the simplest design that meets the requirements and handles failures.
- **Dependency injection.** Supply required clients, configuration, clocks
  and other external dependencies through explicit parameters. Assemble them
  at entry points so callers and tests can choose suitable implementations.
- **YAGNI (You Aren't Gonna Need It).** Introduce abstractions, extension
  points and infrastructure when present requirements justify them.
- **Single source of truth.** Give each shared rule, value or state one
  authoritative definition. Derive other representations from it.
- **Separation of concerns.** Keep responsibilities such as domain rules,
  persistence and presentation at clear boundaries with explicit contracts.
- **SOLID.** Apply these design principles at appropriate boundaries.
  - **Single responsibility.** Give each function, module or class a cohesive
    responsibility and a clear reason to change.
  - **Open/closed.** Where an extension point is justified, allow new
    behavior through its stable contract while preserving existing behavior.
  - **Liskov substitution.** Ensure interchangeable implementations honor
    the promised inputs, outputs, invariants and failure behavior.
  - **Interface segregation.** Give callers focused interfaces containing
    only the operations they need.
  - **Dependency inversion.** Have high-level policy depend on contracts
    independent of infrastructure. Keep concrete choices at entry points.
- **Fail fast.** Validate required inputs, configuration and preconditions
  before side effects. Give actionable errors and preserve consistent state.
- **Principle of least astonishment.** Follow established conventions and
  make interface names, defaults and failure behavior predictable to callers.
- **Composition over inheritance.** Build behavior from cooperating
  functions and objects. Use inheritance when a genuine substitutable type
  relationship justifies it.
- **Boy Scout rule.** Leave the code you touch easier to understand and
  maintain. Make small, relevant cleanups within the approved scope, preserve
  behavior and propose wider cleanup separately.

## Coding conventions

For each programming or scripting language used in the project, including
embedded scripts and new languages introduced later, document a named and
linked style guide, an aligned linter, and a formatter where available. Choose
and configure tools according to the guide and project conventions. Record
compatible tool versions or lock their dependencies, document reproducible
local check commands and run the same checks as blocking CI jobs. Set up
these standards and checks when introducing a language. Record any formatter
availability gaps and how they are covered in review.

Run required checks before handoff. Include human review of compliance with
rules the tools cannot enforce. Review any exceptions and explain targeted
suppressions. Preserve stricter project requirements and use the project's
configured tools and locked dependencies where available. When contributing
to Workflow Kit itself, use the contributor-only development checks in
`docs/RELEASING.md`.

- If writing Python, follow the
  [Python conventions](docs/workflow/implementation.md#python).
- If writing Bash, follow the
  [Bash conventions](docs/workflow/implementation.md#bash).

## Live reporting

When adopting local reporting, follow `docs/monitor.md` in the approved
Workflow Kit checkout or verified extracted archive. Record the guide location
for the adopting project and give it to reporters. The orchestrator publishes
the run manifest with every planned task and current assignment before dispatch.
Keep existing tasks in manifest updates and use a fresh assignment ID and
increased revision for retries. Only the orchestrator assigns work.

For both direct dispatch and `templates/dispatch.md`, give the worker the state
root, run ID, task ID, assignment ID, assignment revision and saved sequence.
Require durable start, progress, block, resume, handoff and early-exit reports as
applicable, with complete current evidence, next steps, blockers and handoff.
Report even when the viewer is closed. Use a host proxy for workers that cannot
write to the state root. Coordinate one writer per attempt and require the worker
or proxy to confirm each save, reporting failures in the handoff.

Require the matching report identity and sequence in the handoff. Verify that
report and independently inspect its evidence against the current work and
revision. Keep acceptance pending for missing, invalid, superseded or mismatched
reports, failed saves or unavailable evidence. A progress state, elapsed time or
handoff outcome cannot authorize acceptance, review, publication or approval.

## Reflect at ticket completion

Once per ticket, after merge and any applicable deployment verification, the
host automatically gives brief consideration to novel, actionable, reusable
lessons with a natural existing destination. Skip reflection after individual
workers, stages and retries. Remain silent if no lesson qualifies.

Batch qualifying lessons into one review. Choose the narrowest applicable
existing instruction, skill, agent definition or workflow document for each.
Include the reason, destination path and exact proposed diff, and request
explicit opt-in for each suggestion individually. An explicit "remember this"
request triggers the same review immediately. Omit lessons already proposed
for the ticket. Declined or unanswered suggestions and those without explicit
opt-in cause no persistent changes and do not block ticket completion.

Apply existing change controls to approved suggestions and use follow-up work
for closed tickets. Obtain any designated formal approvals separately.
