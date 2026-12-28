# Workflow monitor development

Find which package owns a job, and test and benchmark the monitor.

## Package responsibilities

Install the `workflow-kit` package and use `workflow_kit` imports. The
[boundary test](../../tests/tooling/test_package_boundaries.py) enforces which
packages may import which.

| Package | Responsibility |
| --- | --- |
| `workflow_kit.tracking.state` | Models, records and transitions, using the standard library only. Models are independent, records may import models, and transitions may import both. No I/O, clock or UI. |
| `workflow_kit.tracking.persistence` | Validation, durable commits, locking, batching and recovery. Depends on state. |
| `workflow_kit.tracking.reporting` | Recording commands, named updates and writer protocol. Depends on state and persistence, without watchfiles or Textual. |
| `workflow_kit.monitoring.backend` | Read-only snapshots, deltas, watching and reconciliation. Reads state and persistence. |
| `workflow_kit.monitoring.tui` | Read-only terminal presentation and interaction. |

The base installation includes watchfiles. The `ui` extra adds Textual for
interactive use. Entry points assemble dependencies.

State is handled as follows:

- **Writer.** Fsyncs a private temporary file beside the run image, atomically
  replaces the image and fsyncs its directory. For a run's first publication, it
  stages the run directory, then renames it and syncs the root.
- **Writer batches.** Bounded FIFO batches combine compatible updates for each
  run, commit runs independently and isolate invalid requests.
- **Readers.** Validate entire images, coalesce events (50 ms step and
  debounce), reconcile every five seconds and retry failed reads.
- **Display.** Sanitizes terminal control characters.

## Verification and performance

### Test the headless installation

Run the [development checks](../contributing.md#development-checks), then the
headless build and tests. [CI](../../.github/workflows/checks.yml) runs the tests
with and without the `ui` extra, but not `uv build`.

```sh
uv build --python 3.14
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/tracking \
  tests/monitoring --ignore=tests/monitoring/tui
```

### Run the benchmarks

Run from the repository root on Linux, with a private, existing parent directory
on local SSD storage, outside the checkout. `mktemp -d` below creates it under
`$TMPDIR` or `/tmp`. Some systems keep `/tmp` in memory, so set `TMPDIR` to a
folder on the SSD there.

```sh
bench=$(mktemp -d) \
  && uv run --locked --extra ui python -m scripts.monitor.benchmarks.run \
    --parent "$bench" \
    >"$bench/results.jsonl"
```

Retain the environment, measurements, comparisons and results for the tested
revision. Record unmet budgets, failed comparisons and unverified measurements.
Budgets remain unverified until timed trials pass. A smoke run with
`--tasks 100 --trials 1 --idle-seconds 1` cannot establish them.

### What the benchmarks measure

By default, three trials run at each of 100 and 1,000 tasks (four parents), in
headless and terminal modes, with:

- a warm cache and 2 KiB seed reports
- a 120×40 terminal (PTY)
- 100 isolated updates, 60 seconds idle and 500 writes over two seconds

The benchmark checks committed and displayed state, progress, and recovery from
simulated lost notifications through SIGUSR1.

| Proposed budget | 100 tasks | 1,000 tasks |
| --- | ---: | ---: |
| Startup to correct visible state | ≤ 1 s | ≤ 3 s |
| p95 snapshot save to visible update | ≤ 200 ms | ≤ 350 ms |
| Idle CPU (one core) | ≤ 1% | ≤ 1% |
| Settle after burst | ≤ 1 s | ≤ 2 s |
| Explicit rescan recovery | ≤ 2 s | ≤ 5 s |
