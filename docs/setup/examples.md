# Adoption examples

Write your project's `AGENTS.md`, and check that your agent can hand work to
workers and record it.

## Example project entry

Keep the kit's lines in your `AGENTS.md` (the copied
[instructions](../../AGENTS.md) or the manager's block) and add your project
context. See [customize the project entry](README.md#customize-the-project-entry).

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

Use separate workers and a durable work record.

1. While online, get the dependencies from your Workflow Kit checkout or archive.

   ```sh
   uv python install 3.14 && uv sync --locked
   ```

2. Go offline and leave the viewer closed.
3. Make a new private practice folder with `mktemp -d`.
4. Start the writer as in [setup](../monitor/README.md#setup-and-use), but put
   that folder in its `export WORKFLOW_MONITOR_ROOT` line. Set the variable to it
   in every other shell too, never to the default folder.
5. [Record](../monitor/README.md#host-dispatch-and-reporting) these, and check
   each handoff. For one of these events, stop the writer first, then follow the
   steps that the command prints.
   - a short direct brief
   - a brief from the [dispatch template](../../workflow/templates/dispatch.md)
   - a review that asks for changes, then approves a second attempt

Keep affected work pending if you cannot record and confirm it. For managed
installations, point the orchestrator to the workflow index under
`.workflow-kit/`.

See [choosing tests](../../workflow/testing.md#where-to-start).
