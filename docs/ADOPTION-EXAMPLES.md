# Adoption examples

Use these examples while [customizing](SETUP.md#customize-the-project-entry)
and [reviewing adoption](SETUP.md#review-adoption).

## Example project entry

The following entry illustrates standalone and manual adoption. With a
managed installation, keep the manager's entry block and add only the
project-specific overview, commands and constraints outside it.
This order API example combines local context with the shared working
instructions. Use the project's actual commands and documentation paths.

```markdown
# Project instructions

## About this project

Order management API using Python, FastAPI and PostgreSQL.
Source lives in `src/`, tests in `tests/`, and architecture
decisions in `docs/architecture/`.

## Development commands

- Install dependencies — `uv sync --locked`
- Run tests — `uv run pytest`
- Check formatting — `uv run ruff format --check`
- Run lint — `uv run ruff check`
- Check types — `uv run mypy src tests`

## Working on this project

Follow project instructions, conventions and host requirements. Inspect
existing work and, when resuming, check the latest handoff against the
current revision. Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers
execute each assigned step. The orchestrator checks gates and presents
decisions to designated humans for approval. Every participant must read
the [workflow index](docs/workflow.md) and the required sections for
their assignment before acting, including its new change and resume routes.

## Engineering principles

Follow the [engineering principles](docs/workflow/implementation.md#engineering-principles)
when designing, implementing or reviewing a change.

## Coding conventions

Follow the [coding conventions](docs/workflow/implementation.md#coding-conventions)
and applicable language guidance. Run required project checks before handoff.

## Project-specific constraints

- Use database migrations for schema changes.
- Keep business logic independent of FastAPI.
- Preserve backward compatibility for public API endpoints.
- Consult [architecture decisions](docs/architecture/) before changing
  architectural boundaries.

## Reflect at ticket completion

The host follows the [reflection procedure](docs/workflow/publication.md#reflection)
once per ticket after merge and any applicable deployment verification,
or immediately on an explicit "remember this" request.
```

## Check assignment exchanges offline

Use a disposable work record and separate workers. In the example, the
paths refer to a standalone installation. For managed guidance, refer to
the applicable files under `.workflow-kit/`. Follow the host checks in
[delegation](workflow/delegation.md). No monitor installation is needed.
Assign a writer directly, for example, with the following request.

> Follow `docs/workflow/implementation.md` and the required reading in
> `docs/workflow.md`. Create `greeting.sh` so that `bash greeting.sh` prints
> hello followed by a newline. Change only that script. Let me know the outcome
> and how you checked it.

A possible conversational reply follows.

> Created greeting.sh. Running bash greeting.sh prints hello followed by a
> newline. The script is ready for review.

The orchestrator verifies the delivering session against the recorded attempt,
inspects the script, runs the check independently, and records the result and
current revision before accepting the step. Then brief a separate read-only
reviewer directly or with the [dispatch template](../templates/dispatch.md). Assign AC-001 (the script prints hello followed by a newline), the
current script and evidence, and require independent review of that criterion
without editing files. A possible Markdown handoff follows.

> **Approved.** AC-001 passes. I inspected `greeting.sh` and ran
> `bash greeting.sh`; it prints exactly hello and a newline. No findings.
> The change remains lightweight because it is small and reversible.

Also try replies reporting a blocker (e.g. the script was inaccessible) or
a decision needed (e.g. the expected greeting is ambiguous). Neither completes
the assigned step. Try an unavailable artifact, a modified script, a reply
from a different session or an old attempt after reassignment. The
orchestrator leaves acceptance pending in each case and renews any affected
acceptance. Retain the actual replies, assignment bindings, evidence and
decisions in the work record. Review verdicts and acceptance of worker steps
remain distinct from final human approval.

If you're reviewing test coverage, see [Choosing tests](workflow/testing.md#where-to-start).
