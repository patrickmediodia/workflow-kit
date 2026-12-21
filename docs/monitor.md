# Local workflow monitor

The monitor is an optional Linux terminal view and framework-independent
reporting service. Reporting, coordination and the viewer have independent
lifecycles. The orchestrator owns the planned tasks, assignments, workflow
gates and reporting writer. Workers use the same
[authoritative result schema](../schemas/handoff.schema.json) and
[sample final replies](../examples/handoffs/) whether monitoring is enabled
or disabled.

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
uv run --locked workflow-monitor-report serve
```

The writer runs in the foreground and emits `{"ready": true}` once it owns
the root and its private local socket is ready. Start it before dispatching
workers or publishing a manifest. A competing writer fails to start. The
orchestrator must supervise the writer and stop it with SIGTERM or Ctrl+C
for orderly shutdown. In a separate shell with the same root, start the
optional viewer with `uv run --locked --extra ui workflow-monitor`.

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
a gear alongside the readable progress label. The single-line summary and
multiline details render Markdown. Fenced code in details has syntax highlighting.
Complete JSON objects and arrays display with indentation. Recognizable block
YAML displays with its comments and structure intact, and fenced YAML is syntax
highlighted. Links are inert, images display as text, and large or unrenderable
narrative can fall back to literal text. Summary, blockers, optional details and
evidence have separate sections with explicit empty states. Blockers and
evidence display as literal lists. The last update shows the exact saved
timestamp and an age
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
uses a 50 ms step and debounce. The reader observes atomic run image replacements and checks fresh metadata
during reconciliation. On Linux, sending SIGUSR1 to the viewer or headless
process requests an immediate full reconciliation.

## Host reporting contract

The worker returns a status (`Completed`, `Blocked` or `Needs decision`) and a
meaningful summary. Completed requires evidence, and Blocked requires blockers.
Optional details may use free-form Markdown. Reviewers also provide verdict,
criterion evidence and other applicable review deliverables. Workers can send
ordinary conversational questions, discoveries and progress. The host captures
actual messages and observed lifecycle events; it records the association with
the worker session, immutable event identity, predecessor and observation time.
The host or adapter derives the report metadata and saves it via the exclusive
writer. Read-only workers follow the same exchange; the host acts as proxy.

The machine-boundary JSON below is for the orchestrator and adapter. Use UTF-8
JSON objects with unique keys and the supported fields. Unknown fields,
including `schema_version`, are rejected.

### Manifest

[manifest.json](../examples/monitor-fixtures/manifest.json)

The orchestrator projects the full ordered hierarchy from the work record and
publishes it before dispatch. All manifest fields are required. Each run has
at least one parent, each parent at least one assigned task. Parent IDs, task
IDs and assignment IDs are unique within a run. Assignment IDs are canonical
lowercase UUID4 strings, allocated freshly for each attempt. Run, parent and
task IDs are 1–64 ASCII letters, digits, underscores or hyphens, starting with
a letter or digit. The ID `manifest` is reserved. Titles and owners must be
nonblank and safe to display. Increment the manifest revision on updates;
preserve existing parent and task IDs, titles, membership and relative order.
Changing assignment or owner requires increasing the task's assignment revision
and issuing a fresh UUID4. Superseded assignment IDs are durably retired even
when no report was submitted. Current tasks retain unrelated progress. A retry
starts at sequence 1. Regroup work only in a fresh run after reconciling it.

Publish the full projection and verify the confirmation and current image
against the work record before dispatch. The pilot host automates these checks
with `publish-manifest` and `check`. Integrating hosts can use the same
comparison with `writer.publish` and `StateStore.read_manifest`. The lower-level
CLI accepts the separate manifest input fixture above.

### Report

A host-normalized report for the verify task could be:

[report.json](../examples/monitor-fixtures/report.json)

The report's five identity fields match the current run, parent, task,
assignment UUID and assignment revision. The manifest revision tracks the
projection independently. Revisions and sequences range from 1 to 2^63−1.
Report sequences begin at 1 and increase for new actual events. An unchanged
current replay returns the same saved record. Delayed, reordered, conflicting
or superseded reports fail. `updated_at` is the ISO 8601 time of actual
observation with UTC offset. `summary` and `details` are strings; `evidence`
and `blockers` are arrays of strings. These fields default to empty strings
or arrays. `handoff` is null or a worker outcome and defaults to null. All
other report fields are required. Handoff requires meaningful summary and the
applicable evidence or blockers. Carry forward current applicable details when
normalizing an event into a complete snapshot. The manifest input is limited
to 4 MiB, a normalized report to 512 KiB and a run image to 128 MiB.

The shared worker reply limit is 64 KiB of UTF-8 JSON, including JSON syntax,
in both offline and live reporting. The larger report bound accounts for ASCII
JSON escaping (at most three times the input text bytes) and the second copy
of criterion evidence (six times in total). Indentation and separators need
at most another copy of the input bytes, and fixed host metadata and headings
need less than 1 KiB. The host retains the original worker reply and sanitizes
display strings of terminal and other control characters.

| Actual event | Progress |
| --- | --- |
| `start` | `running` |
| `progress` | Current progress, with all unresolved blockers preserved |
| `block` | `blocked` |
| `resume` | `running` |
| `handoff` | Current progress, often `done` or `blocked` |
| `early-exit` | `blocked` |

Planned progress comes from the manifest. Progress and handoff outcome remain
independent. A quiet worker's status remains unchanged until an actual event.
Only an observed interruption warrants early-exit. Independently record
acceptance, review verdicts, publication and human decisions through the
established workflow gates.

### Publishing and verification

The writer owns a private root for its lifetime. CLI clients connect to it
via the private local Unix socket and bounded FIFO queue. There is no direct
write fallback. The writer batches independent queued report updates for a
run and commits a complete `<root>/<run_id>/state.json` before confirming
success. Each image contains the manifest, retired UUIDs and current report
entries with sequence and digest. Private sibling temporary files, file sync,
atomic replacement and directory sync establish durability. Readers independently
validate the entire current image. No separate per-attempt snapshots are needed.

Use `workflow_monitor.host` from the host/adapter. Before dispatch, durably
store a `Binding` inside an `AttemptRecord` associated with the full work record.
Capture actual events as `Observation` values, retaining the event identity,
predecessor and observed timestamp across retries. Call `host.report_event`
with the current record, observation and a `save_record` callback that
atomically and durably updates the existing host work record. It saves the
prepared request first and submits it through the writer. If delivery fails,
reload the recorded pending request and call `host.reconcile` with the same
callback. Keep one in flight per attempt and reconcile a run's pending requests
before dispatching further updates in that run. Serialize delivery, acceptance
and reassignment at the host. Never assign a fresh sequence or timestamp to a
delayed message. The host records any failed or unconfirmed save and keeps
acceptance pending.

The lower-level CLI `workflow-monitor-report publish FILE` accepts a prepared
report from the host, using exactly the same writer. A successful `manifest`
or `publish` emits the full saved normalized JSON record after durable commit.
Compare it with the complete prepared request; a nonzero exit or missing or
mismatched confirmation leaves the update pending. The `verify` command is
read-only, for example after a handoff at sequence 5:

```sh
uv run --locked workflow-monitor-report verify \
    --run-id issue-12 --parent-id validation --task-id verify \
    --assignment-id e36ab156-8b51-477e-9b9a-4da42ad08f10 --revision 1 --sequence 5
```

The host's `verify_saved_handoff` additionally compares the current full saved
report with its bound attempt record, calls an independent evidence inspector,
and checks again for supersession. Acceptance remains a separate decision,
serialized with reassignment and based on the applicable criteria, review and
approval requirements. Any missing or mismatched receipt, invalid current
image, superseded attempt or failed evidence check leaves acceptance pending.

## Try the reporting workflow

Follow the [minimal exchange and pilot walkthrough](../examples/monitor-pilot.md)
using a fresh private directory and the matching checkout or archive. The
reference host demonstrates the durable callback and derives a report and
readable summary directly from each actual single JSON reply. Its `inspect`
command checks the exact saved handoff against the real example evidence.
Its `check` command compares the planned projection and all confirmed reports
with the validated run image and an optional saved headless snapshot. Use
`--settled` to recheck both completed handoffs and their evidence. It can be driven by the orchestrator of any host. Use fresh worker
sessions and record real observations. The viewer can remain closed throughout.

## Recovery and rollback

- Restart the viewer on the existing root at any time. Reporting can continue
  while the viewer is closed. An invalid, inaccessible or missing run image
  cannot establish its progress or acceptance. Healthy runs remain readable.
  For notification loss or delayed updates, wait for periodic reconciliation,
  invoke `--once` or send SIGUSR1 to request a full scan.
- If the writer stops, keep new updates pending and restart it on the same
  root. The new writer must acquire exclusive ownership and signal readiness.
  Reload the authoritative host work record. For each uncertain prepared
  request, compare the exact prior and requested state with the current image
  and reconcile through the writer. Exact current replay reconfirms durability
  and returns the same receipt; an unapplied request may be retried unchanged
  if still current. A superseded, conflicting or unexpectedly missing state
  remains pending. Do not advance the sequence to bypass a failed save.
- A failed replacement leaves the old or new complete image. A lost response
  or failed directory sync does not prove durability. Reconcile through the
  writer before acknowledging success. If an image is unreadable or missing,
  preserve the directory and independently check the host's record and evidence.
  Never initialize the lost run silently. If recovery cannot establish the
  latest committed state, reconcile outstanding work and create a fresh run
  with fresh assignment UUIDs.
- This format requires the same approved host reporting and observation tools.
  Start with a fresh private root when switching incompatible revisions; retain
  all historical roots for inspection. Stop dispatching before cutover, drain
  and stop the writer, reconcile pending work, and verify the full work record.
  Redispatch reconciled work with fresh identities using the matching workflow
  guidance. Do not migrate old state or credit progress from an incompatible root.

For rollback, close the viewer at any time. To discontinue reporting, stop new
updates, drain and stop the writer, reconcile unresolved requests and handoffs
against the retained host record and evidence, and restore the prior approved
workflow tooling and guidance. Keep all historical roots private and use a
separate fresh root for any earlier reporting package. Verify every pending
task remains represented. The established handoff, acceptance, review and human
approval workflow continues independently of reporting.

## Verification and performance

Run the locked [CI checks](../.github/workflows/checks.yml):

```sh
uv lock --check
bash scripts/ci/check-static.sh
uv build --wheel --python 3.14
uv run --locked --extra ui python -m pytest
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/test_state.py tests/test_monitor.py tests/test_observer.py tests/test_writer.py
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
60 seconds idle sampling and 500 writes over two seconds. Seed reports use bounded batches from the exclusive state writer. Paced
fixture updates use the same validated, durable atomic run image commit, with
exclusive ownership for each write in this isolated synthetic workload. The
final comparison validates manifest identity, assignments and every committed
report in the run image. The headless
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
Performance budgets for this revised reporting and observation implementation remain unverified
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
