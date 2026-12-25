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

Use the [offline reporting pilot](../../scripts/monitor/pilot/README.md#offline-exchange)
with separate workers, a disposable private state root and a durable work
record:

1. Prepare the matching publisher before going offline or cache its
   dependencies.
2. Leave the viewer closed and exercise direct and template briefs, handoff
   verification and failure recovery.

Keep affected work pending if publication or verification cannot be confirmed.
For managed installations, point the orchestrator to the workflow index under
`.workflow-kit/`.

See [review adoption](../setup.md#review-adoption) and
[choosing tests](../../workflow/testing.md#where-to-start).
