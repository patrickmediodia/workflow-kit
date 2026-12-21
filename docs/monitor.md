# Local workflow monitor

This guide describes the monitor's existing reporting protocol pending the
coordinated monitor cutover. Follow the
[dispatch and handoff guidance](workflow/delegation.md#dispatch-and-handoff)
for worker exchanges. The JSON below is the monitor's persisted state and
reporting input.

The monitor is an optional Linux terminal view and framework-independent
reporting service. Reporting, coordination and the viewer have independent
lifecycles. The orchestrator owns the planned tasks, assignments and workflow
gates. A worker or its host proxy publishes progress only for its assignment.

## Setup and use

Install uv and Python 3.14. When adopting the guidance in another project,
keep the approved Workflow Kit checkout or verified extracted archive outside
that project. Record the location of its `docs/monitor.md` and provide it to
reporters. From that checkout or archive:

```sh
uv python install 3.14
uv sync --locked --extra ui
export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor"
uv run --locked --extra ui workflow-monitor
```

The state root defaults to the path above. Both CLI tools accept
`--root /absolute/private/path` before subcommands and honor
`WORKFLOW_MONITOR_ROOT`. Choose a directory outside all Git checkouts on local
storage, shared by the orchestrator and its reporters under the same Unix
account. The store creates private directories and files and rejects
symlink paths. It requires owner-only access to the root, run directories and
state files (normally modes 0700 and 0600). Keep this directory out of version
control. Same-account filesystem access is trusted. Route read-only or otherwise
restricted workers through the host proxy.

Use the arrow keys to select a run, Enter to focus its task table and the arrow
keys to select a task or group header. Enter toggles a group header or focuses
the scrollable task details for a task. The task table starts in Status mode,
with blocked, running, planned and done groups in workflow order within each
group. Only the Done group starts collapsed in each run. The first visible
task is selected, or the Done header if all tasks are done. Press G to switch
between Status and Workflow (flat manifest order). Each group's total includes
its collapsed tasks. Explicit collapse choices stay in memory for each run.
A selected task stays visible when its group changes. Use Up and Down or Page
Up and Page Down to scroll details, Left and Right to pan wide tables, Tab or
Shift-Tab to cycle focus, and Ctrl+Q to exit. Ctrl+C displays a quit hint.
The navigation bar stays visible, and an accented border identifies the pane
with keyboard focus.

On terminals at least 118 columns wide, the run and task tables share the
left side, and the selected task's scrollable details fill the right side.
On narrower terminals, all three panes stack vertically. Drag the divider
between Runs and Tasks up or down. Drag the divider at the left edge of Task
details horizontally in wide terminals, or its top edge vertically in stacked
terminals. Release the mouse anywhere to finish, or press Esc to cancel a drag.
For keyboard resizing, press R, use Up or Down to move the Runs divider and
press Tab to switch to the Task details divider. Use Left or Right in wide
terminals and Up or Down in stacked terminals. Press 0 to restore automatic
sizes for the current layout and Esc to return to navigation. Sizes are remembered
separately for wide and stacked layouts for the current viewer session. Small
terminals limit resize ranges or hide the dividers to keep rows and details
visible where space permits. Terminal resizing ends a drag, reflows the layout
and retains the selected run and task. Table columns adapt to the available
width, with longer identifiers and owners visible in the task details.

The viewer shows each run's planned, running, blocked and done counts, followed
by a total of all current tasks, including those without reports or hidden by
collapsed groups. Task details highlight the task identity, progress and latest
handoff, with owner, assignment, last update and event on separate aligned
lines. Running tasks show a gear alongside the readable progress label.
Blockers, next steps and evidence are shown as separate lists, with explicit
empty states. The last update shows the exact saved timestamp and an age
rounded to five-second ranges during the first minute, then whole minutes or
hours. A task without a matching report has planned progress and unknown
report details. Age is informational and a quiet worker's status never changes
merely through elapsed time.

For a headless installation, use `uv sync --locked` and omit `--extra ui`.
Headless use does not require Textual:

```sh
uv run --locked workflow-monitor --once
uv run --locked workflow-monitor --headless
```

The first command emits one JSON snapshot. The second emits an initial snapshot
and new snapshots on state changes, one per line. Applications can also consume
immutable snapshots and changed run/task identities from the Python
`workflow_monitor.monitor.Monitor` service without importing the UI. The service
scans at startup, processes coalesced directory events and reconciles regularly
(every five seconds). Native watching uses a 50 ms step and debounce. The
reader reuses file paths only for current assignments and checks fresh metadata
during reconciliation. On Linux, sending SIGUSR1 to the viewer or headless
process requests an immediate full reconciliation.

## Version 1 JSON contract

The orchestrator publishes a manifest at
`<root>/<run_id>/manifest.json`; reporters publish one current snapshot at
`<root>/<run_id>/<assignment_id>.json` per attempt. Use UTF-8 JSON objects with
unique keys and the fields below. Unknown fields or schema versions are
rejected.

**Manifest example**

```json
{
  "schema_version": 1,
  "run_id": "issue-12",
  "revision": 1,
  "tasks": [
    {"task_id": "verify",
     "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
     "revision": 1, "owner": "verifier"},
    {"task_id": "review",
     "assignment_id": "737edae6-09e7-4e31-81e8-a9fc2e4fef1e",
     "revision": 1, "owner": "reviewer"}
  ]
}
```

All fields are required. The manifest lists all planned tasks before dispatch,
including later steps. Task and assignment IDs must each be unique within a run.
Use globally unique UUID4 values for actual assignment IDs, following
[delegation](workflow/delegation.md#coordinate-assignments); the demo uses fixed
example values. Increment the manifest revision with every update. Keep every existing task in
the new manifest. Add new tasks if the agreed plan changes. Changing an
assignment (including its owner) requires increasing that task's assignment
revision and issuing a fresh assignment UUID4. Never recycle an assignment ID
or remove tasks to hide outstanding work. The store durably reserves superseded
IDs in private `.retired-<assignment_id>` marker files beside the manifest,
including attempts without a report. Keep these markers and previous attempt
files for recovery. Only the current assignment counts.

**Report example**

```json
{
  "schema_version": 1,
  "run_id": "issue-12",
  "task_id": "verify",
  "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
  "revision": 1,
  "sequence": 1,
  "progress": "running",
  "event": "start",
  "updated_at": "2026-12-20T12:00:00+00:00",
  "evidence": [],
  "next_steps": ["Compare CLI formats with parser"],
  "blockers": [],
  "handoff": null
}
```

- IDs are 1–64 ASCII letters, digits, underscores or hyphens, starting with a
  letter or digit. The ID `manifest` is reserved.
- Revisions and sequences are integers from 1 through 2^63−1. The report's
  revision is the current assignment revision from the manifest. Start each
  attempt at sequence 1. Every published update increases the sequence. Delayed,
  conflicting, duplicate or superseded writes are rejected by the publisher.
  The reader also rejects stale or conflicting snapshots it observes during
  its lifetime. Direct edits to persisted files bypass publishing checks.
  Retained freshness metadata provides independent sequence history for the
  reader after restart. Legacy snapshots have only their own sequence.
- `updated_at` is an ISO 8601 timestamp with a UTC offset. Set it to the
  actual time of the update.
- `evidence`, `next_steps` and `blockers` are optional arrays of strings,
  defaulting to empty. Carry forward all applicable current details because a
  report replaces the prior snapshot. `handoff` is optional, defaults to null,
  and otherwise is `Completed`, `Blocked` or `Needs decision`. All other
  report fields are required. A handoff event requires a handoff outcome.
- Manifest files are limited to 4 MiB, report files to 64 KiB. Display strings
  are sanitized of terminal and other control characters.

| Event | Progress to publish |
| --- | --- |
| `start` | `running` |
| `progress` | Current progress, normally `running` |
| `block` | `blocked` |
| `resume` | `running` |
| `handoff` | Current progress, e.g. `done` when completed, `blocked` when unresolved |
| `early-exit` | `blocked` |

Planned progress comes from the manifest. For a handoff, maintain the existing
three outcomes independently of progress. Report review verdicts and human
decisions in the established work record. Acceptance, review and approval
remain orchestrator-owned and the UI shows them as unknown.

Publish with `workflow-monitor-report manifest FILE` (orchestrator) or
`workflow-monitor-report publish FILE` (worker/proxy). These validate records,
match current assignment identity and revision, and replace complete snapshots
using private sibling temporary files, locks and atomic rename. The first report
publication also durably creates an empty private `.required-<assignment_id>`
marker under the same run lock. Each publication atomically reserves its
sequence in a private `.watermark-<assignment_id>` file before replacing
the snapshot. The bounded watermark contains the highest reserved sequence
and a digest of the validated report. It preserves freshness checks if a
snapshot disappears, and the separate marker requires the watermark to
exist even if it is lost. Readers check the snapshot against the watermark
when present and treat a missing required watermark as unavailable. Prepare
input JSON separately from the persisted files and publish via the CLI.
Retain requirement markers, watermarks, snapshots and retirement markers.
The CLI reports errors with a nonzero exit status. Inspect and resolve
failures before claiming a saved report.

## Dispatch and reporting example

Both direct and [template-based dispatch](../templates/dispatch.md) carry the
same reporting obligations. The orchestrator sends the reporting guide location,
the root and exact run/task/attempt identities and revision, initial or last
saved sequence, and the reporting method. Require start before beginning,
progress after meaningful updates, block as soon as a blocker arises, resume on
its resolution, handoff before returning and early-exit for interrupted work.
These obligations hold with the viewer closed.

A worker with permission to publish may use the reporting CLI directly.
Alternatively, including for read-only workers, the host proxy publishes.
Workers can communicate updates and handoffs in natural language. The proxy
interprets their messages and observed lifecycle events, verifies the trusted
assignment, and prepares the complete current snapshot for the same publishing
CLI. Publish only events supported by actual messages or observations. The
host acknowledges the saved sequence or returns the failure. Coordinate one
publisher per attempt. If a worker exits unexpectedly, the host can report
observed termination as early-exit with the known evidence and outstanding
work. Silence without observed termination is insufficient to infer an early
exit.

Try the following in a separate shell from a UI-enabled checkout. The temporary
demo directory is outside the checkout. Prepare the manifest first, leaving
review planned:

```sh
demo=$(mktemp -d)
export WORKFLOW_MONITOR_ROOT="$demo/state"
cat > "$demo/manifest.json" <<'JSON'
{
  "schema_version": 1,
  "run_id": "issue-12",
  "revision": 1,
  "tasks": [
    {"task_id": "verify",
     "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
     "revision": 1, "owner": "verifier"},
    {"task_id": "review",
     "assignment_id": "737edae6-09e7-4e31-81e8-a9fc2e4fef1e",
     "revision": 1, "owner": "reviewer"}
  ]
}
JSON
uv run --locked --extra ui workflow-monitor-report manifest "$demo/manifest.json"
uv run --locked --extra ui workflow-monitor --once
```

To replay an example worker's lifecycle, use this function to create the
snapshot and send it to the publishing CLI. A proxy can run the same commands
with snapshot values it determines from messages and observed events. The
evidence strings below are illustrative; actual workflows require inspectable
current references.

```sh
report() {
    uv run --locked --extra ui python - "$demo/report.json" "$@" <<'PY' || return
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

path, seq, progress, event, evidence, steps, blockers, handoff = sys.argv[1:]
data = {
    "schema_version": 1,
    "run_id": "issue-12",
    "task_id": "verify",
    "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
    "revision": 1,
    "sequence": int(seq),
    "progress": progress,
    "event": event,
    "updated_at": datetime.now(UTC).isoformat(),
    "evidence": json.loads(evidence),
    "next_steps": json.loads(steps),
    "blockers": json.loads(blockers),
    "handoff": json.loads(handoff),
}
Path(path).write_text(json.dumps(data), encoding="utf-8")
PY
    uv run --locked --extra ui workflow-monitor-report publish "$demo/report.json"
}
report 1 running start '[]' '["Check parser"]' '[]' null
report 2 running progress '["CLI help output"]' '["Check parser"]' '[]' null
report 3 blocked block '["CLI help output"]' '["Obtain parser"]' '["Parser missing"]' null
report 4 running resume '["CLI help output", "Parser source"]' '["Compare"]' '[]' null
report 5 done handoff '["CLI help output", "Parser source", "Comparison"]' '[]' '[]' '"Completed"'
uv run --locked --extra ui workflow-monitor --once
```

The verify task moves from planned to running, blocked, running and done.
Review remains planned. Alternatively, if verification exits before handoff
after sequence 4, publish this report in place of sequence 5:

```sh
report 5 blocked early-exit '["Parser source"]' '["Repeat comparison"]' '["Worker exited"]' null
```

The orchestrator can create a retry by publishing a manifest with revision 2
and assigning a fresh UUID4 to verify (e.g. `66d74eae-6fb5-453c-b4cc-dc00c034958c`)
at assignment revision 2. Keep review in the manifest with its existing
assignment. The new verify task starts planned; its next publisher begins at
sequence 1 for the new assignment.

For a handoff reply, confirm the saved report identity, revision and sequence
using the trusted reporting context and reporter's save confirmation. The
worker can deliver the handoff in natural language. For the successful example,
check:

```sh
uv run --locked --extra ui workflow-monitor-report verify \
    --run-id issue-12 --task-id verify \
    --assignment-id cc7ecccb-4d9f-4d23-afd6-66c715884de9 \
    --revision 1 --sequence 5
```

Verification checks the matching current handoff snapshot and presence of
evidence references. It does not check the referenced evidence. In the example,
the references are placeholders and actual acceptance is pending. The
orchestrator independently checks the work, revision, evidence and existing
criteria, review and approval requirements. Compare the report's outcome and
evidence with the interpreted handoff. A missing, invalid, stale or mismatched
report, inconsistent handoff, failed save or missing evidence keeps acceptance
pending.

## Recovery and rollback

- Restart the viewer at the same root. Reporting can continue without the
  viewer. A startup scan reconstructs the view of valid current reports.
- If the authoritative manifest is lost, keep acceptance pending while the
  orchestrator recovers it. Restore the latest known run revision with all
  planned tasks and current assignments, preserving retirement markers and
  report freshness metadata. Increment the revision for subsequent updates.
  Without the manifest, the publisher cannot check its previous revision. A
  regressed replacement may be rejected by an existing viewer but accepted
  at startup. If the latest manifest history cannot be verified, start a new
  run ID and carry forward the outstanding tasks and evidence for verification.
- If an update is absent, wait for periodic reconciliation, request a rescan
  (SIGUSR1), or inspect with `--once`. Inspect the source manifest and report
  identity, revision and sequence, access permissions and CLI save result.
  Malformed, oversized, inaccessible or mismatched reports may leave task
  details unavailable. A missing snapshot retains planned progress and unknown
  details even when its watermark is available. Never infer success from
  missing information. An obsolete sequence or a snapshot differing from its
  watermark remains unavailable to both the viewer and handoff verification.
  An active writer lock defers a consistent report read while other runs
  remain usable. The viewer retries deferred reads; handoff verification
  during that time remains pending.
- If saving fails, inspect whether the intended report is already persisted.
  Correct the cause and retry only with a fresh sequence if necessary. A failure
  after the watermark is advanced but before the snapshot is replaced reserves
  the attempted sequence and leaves details unavailable. A fresh publication
  must exceed the reserved sequence as well as any remaining snapshot sequence.
  If the current assignment was superseded, relay the failure to the orchestrator
  and use the current assignment only when authorized. Preserve valid data and
  repair invalid records with an orchestrator-coordinated recovery or a fresh
  assignment. Restore backups with matching watermarks and requirement
  markers, preserving the newest independently known sequence floor. Even an
  internally matching older backup may be stale. A missing required watermark
  leaves reads and writes unavailable because the reserved sequence cannot be
  reconstructed. This may also occur if the initial publication is interrupted
  after the requirement marker is installed but before the first watermark is
  installed. When freshness cannot be established, coordinate a fresh
  assignment. Keep work pending until matching evidence can be verified.
- Version 1 is the supported public schema. Legacy snapshots without a
  requirement marker or watermark remain readable and acquire both on their
  next publication with the updated CLI. A retained watermark is checked even
  if its requirement marker is missing. If all independent freshness
  metadata disappears, the store cannot distinguish the remaining or restored
  snapshot from a legacy record, or reconstruct a lost sequence when no
  snapshot remains. Keep the private state directory intact and upgrade all
  reporters and readers together. Older versions ignore requirements and may
  ignore or fail to update watermarks, so an in-place package downgrade on an
  active root is unsafe. Other schema versions remain unavailable to this
  reader. Back up reports before any schema migration, validate a converted
  copy in a separate private root, and switch reporters and viewers together.
  Never overwrite an incompatible record to force a reader to accept it.

For rollback, close the viewer at any time. To discontinue reporting itself,
coordinate an orderly stop of publishers with the orchestrator, verify all
outstanding work from handoffs and the work record, retain the private state
directory for future inspection, and restore the prior direct/template dispatch
guidance. Uninstall the monitor package or remove its separate checkout if no
longer needed. Continue the established acceptance, review, approval and
handoff workflow. Ensure every pending task remains represented in the work
record.

## Verification and performance

Run the locked [CI checks](../.github/workflows/checks.yml):

```sh
uv lock --check
bash scripts/ci/check-static.sh
uv run --locked --extra ui python -m pytest
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/test_state.py tests/test_monitor.py
```

Run the benchmark from the repository on Linux with local SSD storage and a
private, existing parent directory outside the checkout. For example:

```sh
bench=$(mktemp -d)
uv run --locked --extra ui python benchmarks/run.py --parent "$bench" \
    > "$bench/results.jsonl"
```

The default workload runs three trials at each of 100 and 1,000 tasks, in
headless and terminal modes. It uses a warm filesystem cache, seeded 2 KiB
reports, a 120×40 PTY, 100 isolated updates, 60 seconds idle sampling and 500
writes over two seconds. Seed reports use the production publisher. Paced
fixture updates use validated canonical report encoding, the run writer lock
and atomic watermark and snapshot replacement in publication order. Fixtures
omit per-save manifest validation and filesystem syncs to measure monitor
latency at the specified pace. The final state comparison validates manifest
identity, assignments and committed snapshot/watermark pairs. The burst uses
progress-preserving updates followed by completions of distinct tasks, so
the final aggregate requires every progress transition. The benchmark launcher
holds native notifications while saving the recovery workload, then releases
an empty notification batch on SIGUSR1 to exercise the full reconciliation
path. It simulates an overflow signal without filling the kernel queue. The
output records environment, measurements, final state comparison and
per-budget results. Store results
for the tested revision with the work record.

| Proposed budget | 100 tasks | 1,000 tasks |
| --- | ---: | ---: |
| Startup to correct visible state | ≤ 1 s | ≤ 3 s |
| p95 snapshot save to visible update | ≤ 200 ms | ≤ 350 ms |
| Idle CPU (one core) | ≤ 1% | ≤ 1% |
| Settle after burst | ≤ 1 s | ≤ 2 s |
| Explicit rescan recovery | ≤ 2 s | ≤ 5 s |

For a quick smoke run, use `--tasks 100 --trials 1 --idle-seconds 1`.
A shortened trial cannot establish the proposed budgets. Inspect and record
any unmet budget, failed state comparison or unverified measurement before
claiming performance.

## Roadmap

- [ ] View a task’s evidence directly in the workflow monitor.
