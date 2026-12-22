# Adoption examples

## Example project entry

Keep the adopted standalone [AGENTS.md](../../AGENTS.md) instructions or the
managed entry block, then add your project context. See
[customize the project entry](../setup.md#customize-the-project-entry).

For example, an order API could add these sections.

```markdown
## About this project

Python, FastAPI and PostgreSQL order API. Source in `src/`, tests in `tests/`,
and architecture decisions in `docs/architecture/`.

## Development commands

- Install dependencies — `uv sync --locked`
- Test — `uv run pytest`
- Check formatting — `uv run ruff format --check`
- Lint — `uv run ruff check`
- Check types — `uv run mypy src tests`

## Project-specific constraints

- Use database migrations for schema changes.
- Keep business logic independent of FastAPI.
- Preserve public API compatibility.
- Review architecture decisions before changing boundaries.
```

## Check assignment exchanges offline

Use a disposable work record and separate workers, following the
[delegation checks](../workflow/delegation.md). A monitor is optional.

1. Assign a writer to follow the workflow index and create only
   `greeting.sh` so `bash greeting.sh` prints hello and a newline. Ask
   for an outcome and check results. For managed installations, point to
   the index under `.workflow-kit/`.
2. Confirm the handoff's trusted session and current attempt, inspect
   the script, run the check independently and record evidence and
   revision before accepting the step.
3. Brief a fresh read-only reviewer directly or using the
   [dispatch template](../../templates/dispatch.md). Give the current script,
   evidence and AC-001 (hello followed by a newline). Expect a verdict,
   criterion result, findings and risk assessment.
4. Try a blocker, a decision request, a missing artifact, a changed script,
   an unexpected session or an old attempt. Acceptance stays pending.
   Renew affected evidence.

Retain original replies, attempt bindings, evidence and decisions in the
work record. Final human approval remains a separate gate. See
[review adoption](../setup.md#review-adoption) and [choosing tests](../workflow/testing.md#where-to-start).
