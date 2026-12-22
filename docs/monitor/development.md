# Workflow monitor development

Contributor reference for the [reporting and monitoring tools](../monitor.md).

## Package responsibilities

The distribution is `workflow-kit` and imports use `workflow_kit`.
Run the viewer with `python -m workflow_kit.monitoring.cli` or its CLI.

| Package | Responsibility and dependency rules |
| --- | --- |
| `workflow_kit.state` | Models, record validation and serialization, identity and transition rules. Uses only the standard library. Models are independent, records may import models, and transitions may import both. State performs no filesystem, socket, watcher, clock or UI operations. |
| `workflow_kit.persistence` | Validates and durably publishes run images, with ownership, locking, batching and recovery. Depends on state. |
| `workflow_kit.reporting` | Host observations, durable pending intent and reconciliation, writer protocol, CLI and saved evidence verification. Uses state and persistence, without importing watchfiles or Textual. |
| `workflow_kit.monitoring.backend` | Read-only state snapshots, deltas, directory watching and reconciliation. Reads state and persistence. |
| `workflow_kit.monitoring.tui` | Interprets snapshots and deltas for terminal presentation and interaction. Read-only. |

The base package includes watchfiles. The optional `ui` extra adds Textual,
loaded only for interactive use. Entry points assemble service dependencies.
The contributor tooling suite checks package boundaries.

## Verification and performance

Run the [development checks](../RELEASING.md#development-checks), plus the build
and headless checks. [CI](../../.github/workflows/checks.yml) checks both environments.

```sh
uv build --python 3.14
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/state tests/persistence \
  tests/reporting tests/monitoring --ignore=tests/monitoring/tui
```

Run the benchmark on Linux with local SSD storage from the repository root
and a private, existing parent directory outside the checkout.

```sh
bench=$(mktemp -d) \
  && uv run --locked --extra ui python -m scripts.monitor.benchmarks.run \
    --parent "$bench" \
    >"$bench/results.jsonl"
```

Defaults are three trials each at 100 and 1,000 tasks across four ordered
parents, in headless and terminal modes. Each uses a warm filesystem cache,
2 KiB seed reports, a 120×40 PTY, 100 isolated updates, 60 seconds idle
sampling and 500 writes over two seconds. Seeds use writer batches. Paced
fixture writes use the validated atomic run-image commit under exclusive
ownership. Burst events preserve progress, then complete distinct tasks.

Final checks compare manifest, assignments and committed reports. The headless
reader compares ordered reports, task identities and parent summaries. The
terminal reader confirms Workflow mode and traverses rows with Ctrl+End,
Ctrl+Home and Down to check assignment details and counts. For recovery the
launcher holds native notifications, then releases an empty batch on SIGUSR1
to exercise full reconciliation, simulating overflow without filling the kernel
queue. Retain environment, measurement, state comparison and budget results
for the tested revision. Budgets remain unverified until timed trials pass.

| Proposed budget | 100 tasks | 1,000 tasks |
| --- | ---: | ---: |
| Startup to correct visible state | ≤ 1 s | ≤ 3 s |
| p95 snapshot save to visible update | ≤ 200 ms | ≤ 350 ms |
| Idle CPU (one core) | ≤ 1% | ≤ 1% |
| Settle after burst | ≤ 1 s | ≤ 2 s |
| Explicit rescan recovery | ≤ 2 s | ≤ 5 s |

Smoke run flags are `--tasks 100 --trials 1 --idle-seconds 1`. A shortened
trial cannot establish budgets. Record unmet budgets, failed comparisons or
unverified measurements before claiming performance.

## Roadmap

- [ ] View a task’s evidence directly in the workflow monitor.
