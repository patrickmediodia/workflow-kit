# Adoption examples

## Example project entry

Keep the adopted standalone [AGENTS.md](../../AGENTS.md) instructions or the
managed entry block, then add your project context. See
[customize the project entry](README.md#customize-the-project-entry).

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

Use separate workers and a durable work record. While online, get the
dependencies from your Workflow Kit checkout or archive:

```sh
uv python install 3.14 && uv sync --locked
```

Then go offline and leave the viewer closed.

1. Start the writer as in [setup](../monitor/README.md#setup-and-use), but set
   `WORKFLOW_MONITOR_ROOT` to a new private practice folder, which `mktemp -d`
   makes. Set it to that folder in every shell, never to the default one.
2. [Record](../monitor/README.md#host-dispatch-and-reporting) these, and check
   each handoff:
   - a short direct brief
   - a brief from the [dispatch template](../../workflow/templates/dispatch.md)
   - a review that asks for changes, then approves a second attempt
3. During step 2, stop the writer before you record one event, so that its save
   is not confirmed. Then follow the printed steps.

Keep affected work pending if you cannot record and confirm it. For managed
installations, point the orchestrator to the workflow index under
`.workflow-kit/`.

See [review adoption](README.md#review-adoption) and
[choosing tests](../../workflow/testing.md#where-to-start).
