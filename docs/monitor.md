# Local workflow monitor

This guide describes the required host reporting tools and optional terminal
viewer. Follow the
[dispatch and handoff guidance](workflow/delegation.md#dispatch-and-handoff)
for worker exchanges.

Every orchestrated run uses the Linux reporting writer to publish and verify
progress for each bound assignment in `<root>/<run_id>/state.json`, alongside
the private host work record. The terminal viewer is an optional read-only
consumer of the saved records and can start and stop independently. The
orchestrator owns the planned tasks, assignments and workflow gates, including
acceptance and human approvals.

## Setup and use

Install uv and Python 3.14. When adopting the guidance in another project,
keep the approved Workflow Kit checkout or verified extracted archive outside
that project. Record the location of its `docs/monitor.md` and provide it to
reporters. From that checkout or archive, install the base package and start the
writer.

```sh
uv python install 3.14 \
  && uv sync --locked \
  && export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor" \
  && uv run --locked workflow-monitor-report serve
```

Confirm `{"ready": true}` from the matching writer before the first dispatch
and confirm readiness when resuming an existing run. Keep affected dispatch
and acceptance pending if the host lacks the supported environment or the
writer is unavailable. One writer can run per root. Stop it with Ctrl+C or
SIGTERM after coordinating report delivery and reconciling pending requests.
The writer drains accepted requests before releasing ownership. The viewer
can start and stop independently. To open it, set the same root in another
terminal and install the optional UI extra.

```sh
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
the scrollable task details for a task. The task table starts in Work mode,
with tasks grouped by their declared parent in manifest order. Each parent
shows its completed and total task counts, and its details list blocked tasks.
Completed parents start collapsed. The first visible task is selected, or the
first parent header when all tasks are done. Press G to switch between Work
and Workflow (flat manifest order). Explicit collapse choices stay in memory
for each run. Parents reopen on new blockers, including after a run becomes
available again, or renewed work such as a retry or newly added unfinished
child. A selected task stays visible when changing views or completing its
parent. A temporary expansion ends when selection leaves that parent, while
explicit expansion choices persist. Use Up and Down or Page Up and Page
Down to scroll details, Left and Right to pan wide tables, Tab or Shift-Tab to
cycle focus, and Ctrl+Q to exit. Ctrl+C displays a quit hint.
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
The single-line summary and multiline details render Markdown. Fenced code
in details has syntax highlighting. Complete JSON values retain their literal
contents, with objects and arrays indented. Malformed JSON-shaped snippets
also retain their literal source. Recognizable block YAML displays with its
comments and structure intact, and fenced YAML is syntax highlighted. An
explicit top-level Markdown heading takes precedence over bare YAML, while an initial
YAML document marker or directive takes precedence over headings. Links are
inert and images display as text. Tables, block quotations and narrative that
cannot be safely formatted fall back to wrapped literal source. Blockers and
evidence are shown as separate literal lists with explicit empty states.
The last update shows the exact saved timestamp and an age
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

The first command emits one JSON snapshot. Each run includes its run ID,
manifest revision, counts, ordered tasks and ordered parents. The second emits
an initial snapshot and new snapshots on state changes, one per line.
Applications can also consume
immutable snapshots and changed run, task and parent identities from the Python
`workflow_kit.monitoring.backend.Monitor` service without importing the UI. The
service scans at startup, processes coalesced directory events and reconciles
regularly (every five seconds). Native watching uses a 50 ms step and debounce. The
reader reuses validated run images based on fresh filesystem metadata during
reconciliation, retrying failed reads. On Linux, sending SIGUSR1 to the viewer
or headless process requests an immediate full reconciliation.

## Package responsibilities

The installed distribution is `workflow-kit`. Python callers import the
relevant module from `workflow_kit`. The viewer can also run with
`python -m workflow_kit.monitoring.cli` in the installed environment.

| Package | Responsibility and dependency rules |
| --- | --- |
| `workflow_kit.state` | Models, record validation and serialization, identity and transition rules. Uses only the standard library. Models are independent, records may import models, and transitions may import both. State performs no filesystem, socket, watcher, clock or UI operations. |
| `workflow_kit.persistence` | Validates and durably publishes run images, with ownership, locking, batching and recovery. Depends on state. |
| `workflow_kit.reporting` | Host observations, durable pending intent and reconciliation, writer protocol, CLI and saved evidence verification. Uses state and persistence, without importing watchfiles or Textual. |
| `workflow_kit.monitoring.backend` | Read-only state snapshots, deltas, directory watching and reconciliation. Reads state and persistence. |
| `workflow_kit.monitoring.tui` | Interprets snapshots and deltas for terminal presentation and interaction. Read-only. |

The monitoring CLI loads the TUI only for interactive use. The base
installation retains watchfiles, and the optional `ui` extra adds Textual.
Entry points assemble dependencies for their respective services. Package
dependency checks run in the contributor tooling suite.

## JSON contract

One private run image at `<root>/<run_id>/state.json` contains the ordered
manifest, retired assignment UUIDs, and current reports with sequence and
SHA-256 digest receipts. The image is bounded to 128 MiB. The exclusive writer
publishes complete images using a private sibling temporary file, file fsync,
atomic replacement and directory fsync. First publication stages the complete
run directory before renaming and syncing the root. Readers validate the whole
image independently. Keep historical roots intact and use a fresh private root
for this contract.

These are the host's input records, in UTF-8 JSON with unique fields. They
are independent of the worker's conversational handoff. Unknown fields,
including `schema_version`, are rejected.

**Manifest example**

```json
{
  "run_id": "issue-12",
  "revision": 1,
  "parents": [
    {"parent_id": "validation", "title": "Validate CLI format", "tasks": [
      {"task_id": "verify", "title": "Verify format",
       "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
       "revision": 1, "owner": "verifier"},
      {"task_id": "review", "title": "Review comparison",
       "assignment_id": "737edae6-09e7-4e31-81e8-a9fc2e4fef1e",
       "revision": 1, "owner": "reviewer"}
    ]}
  ]
}
```

All manifest fields are required. Publish every planned parent, child and
current assignment before dispatch, including the first planner and manual
assignments. Start with known tasks and add subsequent work as the plan
develops. Parents must have at least one child.
Parent and task IDs are unique within the run. Assignment IDs must be globally
unique canonical UUID4s, including retired IDs. New work may be added in order
without removing, retitling, reordering or reparenting existing work. Increase
the manifest revision when changing it. Reassignment requires a fresh UUID4
and an increased assignment revision. It retires the prior attempt and removes
its report credit while retaining other work. The new attempt starts planned.
Manifest inputs are bounded to 4 MiB.

**Report example**

```json
{
  "run_id": "issue-12",
  "parent_id": "validation",
  "task_id": "verify",
  "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
  "revision": 1,
  "sequence": 1,
  "progress": "running",
  "event": "start",
  "updated_at": "2026-12-20T12:00:00+00:00",
  "summary": "Started CLI comparison",
  "evidence": [],
  "blockers": [],
  "details": "Compare CLI output with parser",
  "handoff": null
}
```

Run, parent and task IDs are 1–64 ASCII letters, digits, underscores or hyphens,
starting with a letter or digit. `manifest` is reserved. Revisions and sequences
are positive integers through 2^63−1. A report matches the exact current run,
parent, task, assignment and assignment revision. The first sequence is 1, and
subsequent updates increment by one. An exact replay can reconfirm durability
without advancing the sequence. Stale, conflicting and superseded reports are
rejected. The observation time is an ISO 8601 timestamp with a UTC offset.
`summary`, `details`, `evidence`, `blockers` and `handoff` are optional, defaulting
to empty text, empty arrays or null. Every report replaces the entire prior
snapshot. A handoff needs an outcome and a meaningful summary, with evidence for
Completed and blockers for Blocked. Each normalized report is bounded to 64 KiB,
including JSON escaping. Terminal control characters are sanitized for display.

| Event | Progress to publish |
| --- | --- |
| `start` | `running` |
| `progress` | Previously reported progress, including unresolved blockers |
| `block` | `blocked` |
| `resume` | `running` |
| `handoff` | Current progress, e.g. `done` or `blocked` |
| `early-exit` | `blocked` |

Planned progress comes from the manifest. An initial report requires an actual
lifecycle event, such as start, block or handoff. Ordinary progress preserves
the previously reported state and unresolved blockers. Completed, Blocked and
Needs decision are handoff outcomes. Review verdicts, acceptance and human
decisions remain
separate in the host's work record.

## Host dispatch and reporting

Use the same natural-language [handoff guidance](workflow/delegation.md) for
direct and template dispatch, including workers with read-only access and when
the viewer is closed. Confirm the current manifest and reconcile pending
publication before dispatch, including when resuming. The host binds trusted
sessions to the current attempt, records verified settings and role, and
captures and publishes actual start, meaningful progress, block, resume,
handoff and early-exit events. Silence alone establishes no lifecycle event.

The host or adapter uses `workflow_kit.reporting.host` with its existing
durable work record. The host provides callbacks that atomically persist records and return
only after durability. It serializes publication and manifest changes per run,
and acceptance with reassignment. Store the following before dispatch:

- A `ManifestRecord` for the run. Use `publish_manifest()` to publish the exact
  manifest and verify its durable confirmation before dispatch. When changing
  an existing manifest, supply every prior assignment UUID mapped to its durable
  `AttemptRecord`, explicitly using `None` only for an undispatched assignment
  with no report. The function reconciles all pending attempts before recording
  and submitting the manifest intent. Persist the updated manifest record with
  `manifest_record_data()` and reload with `parse_manifest_record()`.
- An `AttemptRecord` for each bound session (trusted run, parent, task, attempt,
  revision, owner, role, settings and review criteria). The session and owner
  must be nonblank. The owner must exactly match the current manifest assignment
  for reporting, reconciliation and independent verification. Record review role
  and assigned criteria from trusted dispatch context before receiving the reply.
  A review requires an explicit review verdict and evidence for every assigned
  criterion, including reviews with no named criteria. Mark the binding
  `review=True` for review work. Capture a stable event ID, predecessor ID and
  observation time from the bound session or adapter.
  Submit a lifecycle `Observation` using `report_event()`. This records the
  exact pending request before sending it to the writer. The host stores and
  restores records with `record_data()` and `parse_record()`.
- For a `HandoffObservation`, retain the original worker prose or Markdown and
  supply the host-interpreted `HandoffFacts`: outcome, summary, exact evidence
  references, blockers and optional details. For a review, retain the verdict
  and results and evidence for each assigned criterion. Interpret the handoff
  against the trusted session, role and work record. The program validates the
  typed facts and their saved projection; the host evaluates the prose and
  verifies its claims. Any exact evidence reference that cannot be represented
  safely in the report must be resolved to an independently inspectable safe
  reference before publishing. Preserve the original in the work record.

`report_event()` sends normalized requests to the shared writer and verifies
both the full confirmation and current saved state. The bounded FIFO queue
batches compatible updates per run and commits runs independently. An invalid
request does not invalidate unrelated updates. There is no direct-write
fallback. An uncertain save leaves the persisted intent pending. On restart,
reload the host records and reconcile a pending manifest using `publish_manifest()`
with the same pending manifest, then reconcile every pending attempt in a run
using `reconcile()` before processing new run intent. Keep dispatch, updates,
supersession and acceptance pending when reconciliation fails. Never discard a
pending intent based only on visible state: replay confirms directory durability.

The lower-level `workflow-monitor-report manifest FILE` and `publish FILE`
commands send host-owned JSON input records through the same writer. They emit
complete validated confirmations on stdout after successful durable publication,
and return nonzero with an error on stderr on failure. A CLI-based host must
provide the same durable pending-intent and current-confirmation checks as the
Python adapter. A worker's message does not supply reporter metadata or authorize
publication. Prepare input files separately from the persisted images.

For inspection, the read-only CLI can retrieve a saved report by full current
identity and sequence (substitute the actual confirmed sequence):

```sh
uv run --locked workflow-monitor-report verify \
  --run-id issue-12 --parent-id validation --task-id verify \
  --assignment-id cc7ecccb-4d9f-4d23-afd6-66c715884de9 \
  --revision 1 --sequence 5
```

Use `verify_saved_handoff()` with the corresponding acknowledged `AttemptRecord`
and an independent evidence inspection callback. It compares the full saved
report and rechecks current identity and sequence after evidence inspection.
The host must also check the retained original reply, interpreted review facts,
work revision, dependencies and criteria. CLI verification alone checks
current identity, sequence and required evidence presence. It prints the saved
report and a pending-acceptance notice. Keep acceptance pending for missing,
invalid, stale, superseded or mismatched reports, unconfirmed saves, inconsistent
interpreted facts or unavailable evidence. No monitor or writer operation
confers acceptance or approval. Keep dependent work pending until the
required publication and acceptance checks pass. The private host work
record retains interpreted outcomes, original handoffs, bindings, pending
intent, independent acceptance decisions and human approvals.

## Try the reporting workflow

Follow the [minimal exchange and pilot walkthrough](../examples/monitor/monitor-pilot.md)
using a fresh private directory and the matching checkout or archive. The
reference host demonstrates the durable callback and derives a report from
each retained conversational handoff and the host-interpreted facts. Its
`inspect` command checks the exact saved handoff against the real example evidence.
Its `check` command compares the planned projection and all confirmed reports
with the validated run image and an optional saved headless snapshot. Use
`--settled` to recheck both completed handoffs and their evidence. The
orchestrator of any host can drive the pilot. Use fresh worker sessions and
record real observations. The viewer can remain closed throughout.

## Recovery and rollback

- Restart the viewer independently. If publishing fails, retain the host's
  exact pending request and restart or recover the writer as needed. Reconcile
  it through the same request, never by increasing the sequence to bypass
  uncertainty. A definitive aggregate capacity rejection before publication
  lets the host correct an attempt's intent once its confirmed predecessor is
  still current. A definitive pre-publication manifest refusal due to aggregate
  capacity, retired UUID or a UUID allocated in another run lets the host correct
  manifest intent only after confirming the prior acknowledged manifest is still
  current (or the new run is absent). Invalid or unreadable state cannot establish
  absence. Failed or uncertain verification retains the original pending intent.
- If any run image is missing, malformed, unsafe or incompatible, withhold
  dispatch and acceptance while the orchestrator investigates. Preserve the
  affected root and recover work from independently established host history.
  Missing run directories can conceal allocation history; use a fresh root and
  fresh UUIDs if the complete current history cannot be verified. Do not edit
  persisted images to force acceptance.
- For first-time publication on work begun under earlier guidance, reconcile
  the existing work record, trusted bindings, current revisions, evidence and
  approvals before dispatch. Preserve original history. Where complete
  reporting history cannot be verified, use a fresh private root and fresh
  assignment identities. Independently determine which prior evidence remains
  valid under the [evidence renewal rules](workflow/verification.md#renew-evidence).
  Keep affected acceptance and dependent work pending until current saved
  handoffs and evidence are verified. Publish the new manifest before
  dispatching the required work or rechecks. Capture real lifecycle
  observations and handoffs as they occur. Never invent historical events to
  populate state.
- For rollback, coordinate submissions and reconcile pending work before
  stopping the writer. Preserve the reporting root and host work record.
  Restore prior guidance and matching tools together, using a separate fresh
  root when contracts are incompatible and redispatching reconciled work with
  fresh identities. Keep the established acceptance, review and human approval
  workflow and apply the publication contract of the restored revision.

## Verification and performance

Run the locked [CI checks](../.github/workflows/checks.yml):

```sh
uv lock --check
bash scripts/ci/check-static.sh
uv build --python 3.14
uv run --locked --extra ui python -m pytest
uv sync --locked --python 3.14
uv run --locked python -m pytest tests/state tests/persistence \
  tests/reporting tests/monitoring --ignore=tests/monitoring/tui
```

Run the benchmark from the repository on Linux with local SSD storage and a
private, existing parent directory outside the checkout. For example:

```sh
bench=$(mktemp -d) \
  && uv run --locked --extra ui python -m scripts.monitor.benchmarks.run \
    --parent "$bench" \
    >"$bench/results.jsonl"
```

The default workload runs three trials at each of 100 and 1,000 tasks, divided
into four ordered parents, in headless and terminal modes. It uses a warm
filesystem cache, seeded 2 KiB reports, a 120×40 PTY, 100 isolated updates,
60 seconds idle sampling and 500 writes over two seconds. Seed reports use
bounded batches from the exclusive state writer. Paced
fixture updates use the same validated, durable atomic run image commit, with
exclusive ownership for the entire trial in this isolated synthetic workload.
The final comparison validates manifest identity, assignments and every
committed report in the run image. The headless reader compares ordered reports, task identities and parent summaries. The
terminal reader confirms Workflow mode before traversing task rows with
Ctrl+End, Ctrl+Home and Down, checking current assignment details and run counts.
The burst uses progress-preserving updates followed by completions of distinct
tasks, so the final aggregate requires every progress transition. The benchmark
launcher holds native notifications while saving the recovery workload, then
releases an empty notification batch on SIGUSR1 to exercise the full reconciliation
path. It simulates an overflow signal without filling the kernel queue. The
output records environment, measurements, final state comparison and
per-budget results. Store results for the tested revision with the work record.
Performance budgets for this revised reporting and observation implementation
remain unverified until timed trials have completed successfully.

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
