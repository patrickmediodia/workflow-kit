# Local workflow monitor

The monitor is an optional Linux terminal view and framework-independent
reporting service. Reporting, coordination and the viewer have independent
lifecycles. The orchestrator owns the planned tasks, assignments and workflow
gates. A worker or its host proxy publishes progress only for its assignment.

## Setup and use

Install uv and Python 3.14. When adopting the guidance in another project,
keep the approved Workflow Kit checkout or verified extracted archive outside
that project. Record the location of its `docs/monitor.md` and provide it to
reporters. Adopt the guidance, templates and reporting tools from the same
approved revision. Follow [recovery and rollback](#recovery-and-rollback)
when switching incompatible revisions. From that checkout or archive:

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
keys to select a task or parent header. Enter toggles a parent header or focuses
the scrollable task details for a task. The table starts in Work mode, with
deliverable titles and their indented child tasks in manifest order. A parent
header shows done/total and the number of blocked children. Select the header
to inspect parent identity, all progress counts and blocked task IDs, even
when collapsed.

Completed parents start collapsed and collapse on completion unless explicitly
expanded or retaining the selected task. The first visible task is selected,
or the first parent header when all are collapsed. Explicit collapse choices
stay in memory for each run, and a parent reopens when a new blocker appears
or completed work becomes incomplete. Press G to switch between Work and
Workflow, which lists all tasks without parent headers in manifest traversal
order. Task selection is retained by identity across view changes and updates.
Use Up and Down or Page Up and Page Down to scroll details, Left and Right to
pan wide tables, Tab or Shift-Tab to cycle focus, and Ctrl+Q to exit. Ctrl+C
displays a quit hint. The navigation bar stays visible, and an accented border
identifies the pane with keyboard focus.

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
collapsed parents. Each child counts once in its parent and once in the run.
All children done means that parent's worker progress is complete. Task details
show the task identity, parent context, progress and latest handoff, with owner,
assignment, last update and event on separate aligned lines. Running tasks show
a gear alongside the readable progress label.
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
and new snapshots on state changes, one per line. Each run in the JSON output
includes `run_id`, manifest `revision`, `counts`, ordered `tasks` and ordered
`parents`. The `tasks` include `parent_id`, title, owner, current
assignment, progress and the matching report (or `null`). Each parent summary
includes `parent_id`, `title`, ordered `task_ids`, `counts`, `total` and
`blocked_task_ids`. The parent's `counts.done` and `total` give its completion
ratio. Applications can also consume immutable snapshots and changed run, task
and parent identities from the Python `workflow_monitor.monitor.Monitor` service
without importing the UI. The service scans at startup, processes coalesced
directory events and reconciles regularly (every five seconds). Native watching
uses a 50 ms step and debounce. The
reader reuses file paths only for current assignments and checks fresh metadata
during reconciliation. On Linux, sending SIGUSR1 to the viewer or headless
process requests an immediate full reconciliation.

## JSON contract

The orchestrator publishes a manifest at
`<root>/<run_id>/manifest.json`; reporters publish one current snapshot at
`<root>/<run_id>/<assignment_id>.json` per attempt. Use UTF-8 JSON objects with
unique keys and the fields below. One strict schema is supported. Unknown
fields, including `schema_version`, are rejected.

**Manifest example**

```json
{
  "run_id": "issue-12",
  "revision": 1,
  "parents": [
    {
      "parent_id": "validation",
      "title": "Validate CLI format",
      "tasks": [
        {"task_id": "verify", "title": "Verify format",
         "assignment_id": "verify-a1", "revision": 1, "owner": "verifier"}
      ]
    },
    {
      "parent_id": "assessment",
      "title": "Assess the change",
      "tasks": [
        {"task_id": "review", "title": "Review comparison",
         "assignment_id": "review-a1", "revision": 1, "owner": "reviewer"}
      ]
    }
  ]
}
```

All fields are required. The manifest projects every planned parent, child and
current assignment from the orchestrator's work record before dispatch. Each
run has at least one parent, and each parent has at least one assigned child.
Parent IDs, task IDs and assignment IDs must each be unique within a run.
Titles must be nonblank and safe to display. Increment the manifest revision
with every update. Preserve existing parents, tasks,
titles, relative order and membership when adding work. Changing an assignment
(including its owner) requires increasing that task's assignment revision and
issuing a fresh assignment ID. Regroup work only in a fresh run after
reconciling outstanding tasks. The store durably reserves superseded assignment
IDs in private `.retired-<assignment_id>` marker files beside the manifest,
including attempts without a report. Keep these markers and previous attempt
files for recovery. Only the matching current assignment counts, and observers
reconcile to the replacement manifest.

**Report example**

```json
{
  "run_id": "issue-12",
  "parent_id": "validation",
  "task_id": "verify",
  "assignment_id": "verify-a1",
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
  attempt at sequence 1. Once a sequence is reserved, later reports may skip
  reserved sequences but must increase. The report carries the run ID, parent
  ID, task ID, assignment ID and assignment revision for the current attempt.
  Manifest revision tracks projection updates independently. The publisher
  rejects delayed, conflicting, duplicate or superseded writes. The reader
  checks report identity and independent freshness metadata, including after
  restart. Direct edits to persisted files bypass publishing checks.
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
three outcomes independently of progress. Record acceptance, review verdicts,
publication and human decisions through the established workflow gates. The
viewer shows acceptance, review and human approval as unknown.

Publish with `workflow-monitor-report manifest FILE` (orchestrator) or
`workflow-monitor-report publish FILE` (worker/proxy). These validate records,
match current assignment identity and revision, and replace complete snapshots
using private sibling temporary files, locks and atomic rename. The first report
publication also durably creates an empty private `.required-<assignment_id>`
marker under the same run lock. Each publication atomically reserves its
sequence in a private `.watermark-<assignment_id>` file before replacing
the snapshot. The bounded watermark contains the full attempt identity, highest
reserved sequence and a digest of the validated report. It preserves freshness
checks if a snapshot disappears, and the separate marker requires the watermark to
exist even if it is lost. Readers require a matching watermark to credit a
snapshot. Prepare input JSON separately from the persisted files and publish
via the CLI. Retain requirement markers, watermarks, snapshots and retirement
markers.

Successful `manifest` and `publish` commands emit the full saved, validated
JSON record on stdout after storage returns successfully. Compare the manifest
confirmation with the entire planned projection and verify the current manifest
before dispatch. Compare each report confirmation with the full normalized
requested report, including the five identity fields and saved sequence. The
CLI returns a nonzero status and an error on stderr if publication fails.
An absent, invalid, mismatched or unsuccessful confirmation leaves the save
unconfirmed. Inspect durable state before retry or acknowledgement.

## Dispatch and reporting example

Both direct and [template-based dispatch](../templates/dispatch.md) carry the
same reporting obligations. The orchestrator sends the reporting guide location,
the root, exact run, parent, task and assignment IDs, assignment revision,
initial or last saved sequence (0 for a fresh attempt), and reporting method.
Include the parent title, outcome and completion criteria, child title and
objective, role, owner, inputs, dependencies, expected evidence and applicable
constraints from the work record. Require start before beginning, progress
after meaningful updates, block as soon as a blocker arises, resume on its
resolution, handoff before returning and early-exit for interrupted work.
These obligations hold with the viewer closed.

A worker having permission to write publishes its own reports. A read-only
worker sends the complete proposed JSON payload after every applicable event
to the host proxy. The proxy compares each identity field and sequence with
the current assignment and runs the same publishing command. After a successful
save, the proxy returns the full JSON confirmation to the worker. The worker
compares it with the requested report before acknowledging the save. A changed
parent ID alone invalidates a request or confirmation. Return any failed or
unconfirmed save in the handoff and keep acceptance pending. Coordinate one
publisher per attempt. If a worker exits unexpectedly, the host
can report observed termination as early-exit with the known evidence and
outstanding work. Silence without observed termination is insufficient to infer
an early exit.

Try the following in a separate shell from a UI-enabled checkout. The temporary
demo directory is outside the checkout. Prepare the manifest first, leaving
review planned under a separate parent:

```sh
demo=$(mktemp -d)
export WORKFLOW_MONITOR_ROOT="$demo/state"
cat > "$demo/manifest.json" <<'JSON'
{
  "run_id": "issue-12",
  "revision": 1,
  "parents": [
    {
      "parent_id": "validation",
      "title": "Validate CLI format",
      "tasks": [
        {"task_id": "verify", "title": "Verify format",
         "assignment_id": "verify-a1", "revision": 1, "owner": "verifier"}
      ]
    },
    {
      "parent_id": "assessment",
      "title": "Assess the change",
      "tasks": [
        {"task_id": "review", "title": "Review comparison",
         "assignment_id": "review-a1", "revision": 1, "owner": "reviewer"}
      ]
    }
  ]
}
JSON
uv run --locked --extra ui workflow-monitor-report manifest "$demo/manifest.json" \
    > "$demo/manifest-confirmation.json" || exit
uv run --locked --extra ui python - "$demo/manifest.json" "$demo/manifest-confirmation.json" <<'PY' || exit
import sys
from pathlib import Path
from workflow_monitor import state, storage

expected, confirmation = (
    state.parse_manifest(
        storage.read_json(Path(path), limit=state.MAX_MANIFEST_BYTES)
    )
    for path in sys.argv[1:]
)
store = storage.StateStore(storage.default_root())
if confirmation != expected or store.read_manifest(expected.run_id) != expected:
    raise SystemExit("Manifest confirmation mismatch")
PY
uv run --locked --extra ui workflow-monitor --once
```

To replay an example worker's lifecycle, use this function to create the
snapshot and send it to the publishing CLI. A proxy can run the same commands
with payloads received from the worker. The evidence strings below are
illustrative; actual workflows require inspectable current references.

```sh
report() {
    uv run --locked --extra ui python - "$demo/report.json" "$@" <<'PY' || return
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

path, seq, progress, event, evidence, steps, blockers, handoff = sys.argv[1:]
data = {
    "run_id": "issue-12",
    "parent_id": "validation",
    "task_id": "verify",
    "assignment_id": "verify-a1",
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
    uv run --locked --extra ui workflow-monitor-report publish "$demo/report.json" \
        > "$demo/confirmation.json" || return
    uv run --locked --extra ui python - "$demo/report.json" "$demo/confirmation.json" <<'PY'
import sys
from pathlib import Path
from workflow_monitor import state, storage

expected, confirmation = (
    state.parse_report(
        storage.read_json(Path(path), limit=state.MAX_REPORT_BYTES)
    )
    for path in sys.argv[1:]
)
if expected != confirmation:
    raise SystemExit("Report confirmation mismatch")
PY
}
report 1 running start '[]' '["Check parser"]' '[]' null || exit
report 2 running progress '["CLI help output"]' '["Check parser"]' '[]' null || exit
report 3 blocked block '["CLI help output"]' '["Obtain parser"]' '["Parser missing"]' null || exit
report 4 running resume '["CLI help output", "Parser source"]' '["Compare"]' '[]' null || exit
report 5 done handoff '["CLI help output", "Parser source", "Comparison"]' '[]' '[]' '"Completed"' || exit
uv run --locked --extra ui workflow-monitor --once
```

The verify task moves from planned to running, blocked, running and done.
During the blocked state, the validation parent has one blocker. After handoff,
validation is 1/1 done and assessment remains 0/1 done. Start the viewer with
`uv run --locked --extra ui workflow-monitor` using the same root. The completed
validation parent starts collapsed and the assessment task remains visible.
Press G to list both tasks in traversal order.

Alternatively, if verification exits before handoff after sequence 4, publish
this report in place of sequence 5:

```sh
report 5 blocked early-exit '["Parser source"]' '["Repeat comparison"]' '["Worker exited"]' null
```

For a normal handoff reply, require the saved report's five identity fields,
sequence and save result in addition to the [handoff](../templates/handoff.md)
fields. Compare all five identity fields of the reply with the current work
record before inspecting its evidence. For the successful example, check:

```sh
uv run --locked --extra ui workflow-monitor-report verify \
    --run-id issue-12 --parent-id validation --task-id verify \
    --assignment-id verify-a1 --revision 1 --sequence 5
```

Verification is read-only. It checks the matching current manifest, handoff
identity, sequence and evidence presence at one point in time. It emits the
verified report JSON on stdout and a pending-acceptance notice on stderr. The
orchestrator independently checks the work, revision, evidence and existing
criteria, review and approval requirements. The example's placeholder evidence
leaves acceptance pending. Recheck the current handoff identity and sequence
before accepting if inspection could outlive the current snapshot or attempt.
Serialize acceptance and reassignment in the work record. Missing, invalid,
stale, superseded or mismatched reports, failed saves and missing evidence keep
acceptance pending. The CLI writes no acceptance receipt.

For a negative check, change only the parent ID to `assessment`:

```sh
uv run --locked --extra ui workflow-monitor-report verify \
    --run-id issue-12 --parent-id assessment --task-id verify \
    --assignment-id verify-a1 --revision 1 --sequence 5
```

Verification exits nonzero and acceptance remains pending, including after
restarting the viewer.

The orchestrator can create a retry by publishing and verifying a manifest with
revision 2 and the verify assignment replaced by `verify-a2` at assignment
revision 2. Preserve validation, assessment and their tasks and the review
assignment. Validation reopens with verify planned and its next publisher
begins at sequence 1. The original `verify-a1` no longer contributes progress
and verification against that attempt fails.

## Recovery and rollback

- Restart the viewer at the same root. Reporting can continue without the
  viewer. A startup scan reconstructs the view of valid current reports.
- If the authoritative manifest is lost, keep acceptance pending. Preserve the
  state directory, including retirement markers and report freshness metadata.
  Without the manifest, the publisher cannot check its previous revision or
  distinguish current from retired assignments. The CLI rejects republishing
  assignment IDs for which prior attempt records remain. Reconcile outstanding
  tasks and evidence from independently established history and publish a fresh
  run with fresh assignment IDs before redispatch.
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
- If saving fails or confirmation is lost, inspect the actual current report
  identity, sequence and complete payload before acknowledging or retrying.
  The read-only inspection below compares the requested report with the
  current committed report under the run's shared lock. A matching report
  can establish observed current state after a lost confirmation. A save or
  sync error still requires resolution before claiming durability. Correct the
  cause and retry only with a fresh sequence if necessary. A failure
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
- This unreleased schema requires all reporters and readers to switch together
  in a fresh private root. Stop dispatching and drain or reconcile outstanding
  assignments before adopting the matching tools and guidance. Preserve existing
  roots untouched, and redispatch reconciled work with fresh identities.
- A retained watermark is checked even if its requirement marker is missing.
  A remaining report without a watermark is unavailable and cannot establish
  freshness for later writes. If the report,
  watermark and requirement marker all disappear, the store cannot reconstruct
  the missing history. When loss is suspected, reconcile against independently
  established history or retire the attempt. Preserve existing roots for
  inspection. Do not transfer progress credit from an incompatible root.

Use the following inspection when the report confirmation is missing. It
compares the full requested payload against the current committed report, with
freshness validation and the same run lock as handoff verification:

```sh
uv run --locked python - "$demo/report.json" <<'PY'
import sys
from pathlib import Path
from workflow_monitor import state, storage

expected = state.parse_report(
    storage.read_json(Path(sys.argv[1]), limit=state.MAX_REPORT_BYTES)
)
store = storage.StateStore(storage.default_root())
actual = store.read_current_report(expected.run_id, expected.assignment_id)
if actual != expected:
    raise SystemExit("Current report mismatch")
PY
```

For rollback, close the viewer at any time. To discontinue reporting itself,
coordinate an orderly stop of publishers with the orchestrator, verify all
outstanding work from handoffs and the work record, retain the private state
directory for future inspection, and restore the prior direct/template dispatch
guidance. If rolling back to an earlier reporting package, use a separate fresh
state root with the earlier approved tools and guidance, and redispatch
reconciled work using fresh identities. Uninstall the monitor package or remove
its separate checkout if no longer needed. Continue the established acceptance,
review, approval and handoff workflow. Ensure every pending task remains
represented in the work record.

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

The default workload runs three trials at each of 100 and 1,000 tasks, divided
into four ordered parents, in headless and terminal modes. It uses a warm
filesystem cache, seeded 2 KiB reports, a 120×40 PTY, 100 isolated updates,
60 seconds idle sampling and 500 writes over two seconds. Seed reports use the
production publisher. Paced fixture updates use validated canonical report encoding, the run writer lock
and atomic watermark and snapshot replacement in publication order. Fixtures
omit per-save manifest validation and filesystem syncs to measure monitor
latency at the specified pace. The final state comparison validates manifest
identity, assignments and committed snapshot/watermark pairs. The headless
reader compares ordered reports, task identities and parent summaries. The
terminal reader confirms Workflow mode before traversing task rows with
Ctrl+End, Ctrl+Home and Down, checking current assignment details and run counts.
The burst uses progress-preserving updates followed by completions of distinct
tasks, so the final aggregate requires every progress transition. The benchmark
launcher holds native notifications while saving the recovery workload, then releases
an empty notification batch on SIGUSR1 to exercise the full reconciliation
path. It simulates an overflow signal without filling the kernel queue. The
output records environment, measurements, final state comparison and
per-budget results. Store results for the tested revision with the work record.
Performance budgets for the grouped-assignment revision remain unverified
until timed trials have completed successfully.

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
