# Workflow monitor development

## Package responsibilities

Install `workflow-kit` and use `workflow_kit` imports.
The contributor tests enforce package boundaries.

| Package | Responsibility |
| --- | --- |
| `workflow_kit.state` | Standard-library models, records and transitions. Models independent, records may import models, transitions may import both. No I/O, clock or UI. |
| `workflow_kit.persistence` | Validation, durable commits, locking, batching and recovery. Depends on state. |
| `workflow_kit.reporting` | Host intent, reconciliation, writer protocol, CLI and evidence verification. Depends on state and persistence without watchfiles or Textual. |
| `workflow_kit.monitoring.backend` | Read-only snapshots, deltas, watching and reconciliation. Reads state and persistence. |
| `workflow_kit.monitoring.tui` | Read-only terminal presentation and interaction. |

Base installation includes watchfiles. The `ui` extra adds Textual for
interactive use. Entry points assemble dependencies.

Each part handles state as follows:

- **Writer.** Fsyncs a private sibling temporary file, atomically replaces the
  run image and fsyncs its directory. For first publication it stages the run
  directory before renaming and syncing the root.
- **Bounded FIFO batches.** Combine compatible updates per run, commit runs
  independently and isolate invalid requests.
- **Readers.** Validate entire images, coalesce events (50 ms step and
  debounce), reconcile every five seconds and retry failed reads.
- **Display.** Sanitizes terminal control characters.

## Verification and performance

Run [development checks](../contributing.md#development-checks) and the headless
build and tests. [CI](../../.github/workflows/checks.yml) covers both environments.

```sh
uv build --python 3.14
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/state tests/persistence \
  tests/reporting tests/monitoring --ignore=tests/monitoring/tui
```

Run benchmarks from the repository root on Linux with local SSD storage and
a private existing parent directory outside the checkout.

```sh
bench=$(mktemp -d) \
  && uv run --locked --extra ui python -m scripts.monitor.benchmarks.run \
    --parent "$bench" \
    >"$bench/results.jsonl"
```

Defaults use three trials each at 100 and 1,000 tasks (four parents), headless
and terminal modes, warm cache, 2 KiB seed reports, 120×40 PTY, 100 isolated
updates, 60 seconds idle and 500 writes over two seconds. The benchmark
validates committed and displayed state, progress and recovery from simulated
lost notifications via SIGUSR1. Retain environment, measurements, comparisons
and results for the tested revision.

| Proposed budget | 100 tasks | 1,000 tasks |
| --- | ---: | ---: |
| Startup to correct visible state | ≤ 1 s | ≤ 3 s |
| p95 snapshot save to visible update | ≤ 200 ms | ≤ 350 ms |
| Idle CPU (one core) | ≤ 1% | ≤ 1% |
| Settle after burst | ≤ 1 s | ≤ 2 s |
| Explicit rescan recovery | ≤ 2 s | ≤ 5 s |

Smoke flags `--tasks 100 --trials 1 --idle-seconds 1` cannot establish
budgets. Record unmet budgets, failed comparisons and unverified measurements.
Budgets remain unverified until timed trials pass.
