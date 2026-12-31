# Workflow monitor development

Find which package owns a job, and test and benchmark the monitor.

## Package responsibilities

Install the `workflow-kit` package and use `workflow_kit` imports. The
[boundary test](../../tests/tooling/test_package_boundaries.py) enforces which
packages may import which.

| Package | Responsibility |
| --- | --- |
| `workflow_kit.tracking.state` | Models, records and transitions, using the standard library only. Its `models` module imports neither of the others, `records` may import `models`, and `transitions` may import both. No I/O, clock or UI. |
| `workflow_kit.tracking.persistence` | Validation, durable commits, locking, batching and recovery. Depends on state. |
| `workflow_kit.tracking.reporting` | Recording commands, named updates and writer protocol. Depends on state and persistence, without watchfiles or Textual. |
| `workflow_kit.monitoring.backend` | Read-only snapshots, deltas, watching and reconciliation. Reads state and persistence. |
| `workflow_kit.monitoring.export` | Builds the shared page's data from the named runs, through backend. |
| `workflow_kit.monitoring.export_folder` | Writes an export into a private folder outside Git checkouts. |
| `workflow_kit.monitoring.names` | Names of runs and tasks, shared by the terminal viewer and the export. |
| `workflow_kit.monitoring.tui` | Read-only terminal presentation and interaction. |
| `workflow_kit.monitoring.web` | The files of the shared progress page, which reads only the exported `data.json`. No Python. |

Each command's `cli.py` reads the options, handles signals and passes the other
modules what they need.

### State handling

- **Writer.** Fsyncs a private temporary file beside the run image, atomically
  replaces the image and fsyncs its directory. For a run's first save, it builds
  the run folder under a temporary name, renames it and fsyncs the state root.
- **Writer batches.** The writer takes queued requests in arrival order, up to
  64 at a time. It saves one run's reports together, but not two for the same
  attempt, and saves a manifest alone. Each run is saved separately, and an
  invalid request fails alone.
- **Readers.** Validate entire images, group file events that arrive together
  (watchfiles `step` and `debounce`, both 50 ms), reconcile every five seconds
  and retry failed reads.
- **Display.** Sanitizes terminal control characters.

## Verification and performance

### Test the headless installation

Run the [development checks](../contributing.md#development-checks), then the
headless build and tests. The browser tests are part of the full checks, so the
headless run leaves them out. [CI](../../.github/workflows/checks.yml) runs the
tests with and without the `ui` extra, but not `uv build`.

```sh
uv build --python 3.14
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/tracking \
  tests/monitoring --ignore=tests/monitoring/tui \
  --ignore=tests/monitoring/web
```

### Run the benchmarks

Run from the repository root on Linux, with a private, existing parent directory
on local SSD storage, outside the checkout. `mktemp -d` below creates it under
`$TMPDIR` or `/tmp`. If your `/tmp` is in memory, first set `TMPDIR` to a folder
on the SSD.

```sh
bench=$(mktemp -d) \
  && uv run --locked --extra ui python -m scripts.monitor.benchmarks.run \
    --parent "$bench" \
    >"$bench/results.jsonl"
```

Keep `results.jsonl`, which holds the environment, measurements and comparisons,
with the revision that you tested. Record unmet budgets, failed comparisons and
unverified measurements. Budgets remain unverified until the benchmark trials
pass. A smoke run with
`--tasks 100 --trials 1 --idle-seconds 1` cannot establish them.

### What the benchmarks measure

By default, three trials run at each of 100 and 1,000 tasks (four parents), in
headless and terminal modes, with:

- a warm cache and 2 KiB seed reports
- a 120×40 terminal (PTY)
- 100 isolated updates, 60 seconds idle and 500 writes over two seconds

The benchmark checks the saved state, the displayed state and progress. It also
holds back file notifications, as if they were lost, and checks that a SIGUSR1
reread catches up.

| Proposed budget | 100 tasks | 1,000 tasks |
| --- | ---: | ---: |
| Startup to correct visible state | ≤ 1 s | ≤ 3 s |
| p95 snapshot save to visible update | ≤ 200 ms | ≤ 350 ms |
| Idle CPU (one core) | ≤ 1% | ≤ 1% |
| Settle after burst | ≤ 1 s | ≤ 2 s |
| Explicit rescan recovery | ≤ 2 s | ≤ 5 s |
