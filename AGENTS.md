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

## Language standards and checks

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

## Python coding conventions

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Manually review
aliases, permitted exceptions and ambiguous or unresolved imports even when
lint passes. Check that aliases aid readability and exemptions for `typing`,
`typing_extensions` and `collections.abc` serve type checking. Maintain strict
typing, validate unvalidated JSON shapes and values before use and explain
targeted lint and type suppressions.

Run formatting, lint, type and test checks. Workflow Kit uses Ruff for
formatting and lint, Pylint to check imports, strict mypy and pytest, with
contributor dependencies locked through uv.

## Shell coding conventions

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
Use two-space indentation, descriptive names, quoted expansions and explicit
error handling. Use [ShellCheck](https://www.shellcheck.net/) for lint and
[shfmt](https://github.com/mvdan/sh) for formatting. Check formatting with
`shfmt -d -i 2 -ci -bn` to report differences without rewriting files. Review
shell semantics, quoting, failure handling and guide requirements beyond
what tooling can enforce. Check tracked shell scripts and Bash snippets in
CI workflows using the same local and CI gates.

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
