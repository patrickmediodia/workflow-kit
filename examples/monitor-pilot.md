# Minimal reporting pilot

Use this disposable exercise with a real agent host. The reference host
script implements a small work record, UUID4 allocation, session binding,
durable pending-request callback and evidence check. The script cannot
establish real worker session identities, settings or observations by itself.
The orchestrator supplies those facts and evaluates actual work independently.
Keep the raw messages, evidence, checks and decisions for the pinned candidate.

## Offline exchange

Use a fresh private directory outside every Git checkout and separate, fresh
workers for creation and review. Monitoring is disabled for this exercise.
Use the same greeting plan as the live exercise below. Record both tasks, the
outcome, criterion, dependencies, constraints, settings and fresh attempt UUIDs
in a work record. Bind each attempt to its actual session before delivering
the brief. Send writing directly using the [handoff contract](../templates/handoff.md).
Independently inspect its evidence before sending review using the
[dispatch template](../templates/dispatch.md) and [review contract](../templates/review.md).
Retain each worker's single JSON reply verbatim in its own private file.

Resolve the session or detached envelope against the current work record
before invoking the standalone parser. From the candidate checkout or verified
archive, use the following command with the actual current context for each
reply (the example is the review task):

```sh
python3 src/workflow_monitor/handoff.py "$offline/review-reply.json" \
    --run-id greeting-offline --parent-id inspect --task-id review \
    --assignment-id "$review_assignment" --revision "$review_revision" \
    --role reviewer --owner "$review_session" --settings "$review_settings" \
    --review --criterion AC-1 > "$offline/review-summary.md"
```

For the writer, use its own current bound context, omit `--review` and
`--criterion`, and save `write-summary.md`. The generated summaries and raw
JSON remain inspectable. Verify evidence independently against the actual
file bytes and record the technical decisions and pending human approval in
the work record. Reopen the record in a fresh host session and confirm the
association, evidence and verdict. Test wrong sender or attempt envelopes,
superseded attempts, malformed JSON and absent summary, evidence or blockers.
For an offline scripted illustration, run `python3 examples/offline_exchange.py`.
Scripted examples do not substitute for real worker evidence.

## Live exercise

Use a separate, new private root and the pinned candidate with its locked
Python environment. From the candidate checkout or verified archive, prepare
an empty work record and project:

```sh
pilot=$(mktemp -d)
export WORKFLOW_MONITOR_ROOT="$pilot/state"
uv run --locked python scripts/monitor_pilot.py "$pilot" init
uv run --locked workflow-monitor-report serve
```

The final command runs in the foreground. Wait for `{"ready": true}`. In a
second shell with `pilot` set to the same absolute path, run:

```sh
export WORKFLOW_MONITOR_ROOT="$pilot/state"
host_pilot() { uv run --locked python scripts/monitor_pilot.py "$pilot" "$@"; }
host_pilot publish-manifest
uv run --locked workflow-monitor --once > "$pilot/planned.json"
host_pilot check --snapshot "$pilot/planned.json"
```

The host persists the intended manifest before publishing and the confirmed
manifest after comparing the writer receipt and validated current run image.
Dispatch and checks require this confirmation, even if an uncertain manifest
is visible. The host also checks the headless snapshot against the work record
and fails on any mismatch. Keep the viewer closed until the settled-state
comparison. The task briefs correspond to the following plan:

- Create greeting. Write `project/greeting.txt` containing exactly `hello`
  followed by LF. Edit that file only. Evidence is the file and actual content.
- Inspect greeting. Independently inspect the current file, check AC-1 (exact
  expected content) and return a verdict and criterion evidence. Read-only.
  The reference host requires the creation evidence check before review.

Allocate a fresh real worker session for `write` and record the session ID and
verified settings (or Unverified) before delivering its concise direct brief:

```sh
host_pilot bind write "$writer_session" --settings "$writer_settings"
```

Use the relevant absolute project path in the brief. Require one raw JSON
object as the final reply, using the [handoff contract](../templates/handoff.md).
For example, a completed writer reply has this shape:

[write-completed.json](monitor-fixtures/write-completed.json)

A blocked reply requires a summary and blockers. Free-form Markdown may be
included in optional fields such as `details` or `findings`. The worker does
not additionally render Markdown, repeat its facts or supply assignment
identity, event identity, revision, sequence, timestamp or settings. The host
already holds those associations. Keep the actual final reply verbatim,
including its whitespace, in a private file such as `$pilot/write-reply.json`.
Do not rewrite or extract the JSON from a malformed response. Ask the worker
to return a corrected single object and retain the rejected response.

For actual lifecycle and progress observations, retain the original message
or lifecycle evidence and prepare a separate normalized JSON file under
`$pilot` with a summary and optional evidence, blockers and details. The host
supplies the bound session, observed event kind, unique event ID, predecessor
ID (omit for the initial event) and original observation time with UTC offset.
For a handoff, pass the original worker reply file directly. The script uses
`host.HandoffObservation` and the shared parser to derive the report and
readable summary. The following calls illustrate the actual captured values:

```sh
host_pilot event write "$writer_session" start "$start_id" "$start_time" "$pilot/start.json"
host_pilot event write "$writer_session" progress "$update_id" "$update_time" "$pilot/update.json" --predecessor "$start_id"
host_pilot event write "$writer_session" handoff "$result_id" "$result_time" "$pilot/write-reply.json" --predecessor "$update_id" > "$pilot/write-confirmation.json"
host_pilot inspect write --reply "$pilot/write-reply.json"
```

Use the actual predecessor of each event. Questions and discoveries should be
ordinary session messages; normalize a meaningful progress update when one
occurs. A progress update retains the current progress and existing blockers
until an actual resume or other lifecycle event. `inspect` compares the
current saved handoff with its exact binding,
checks the retained original reply when `--reply` is supplied, checks the
parsed evidence and actual file bytes, then persists evidence
verification under the same host record lock. The host still decides acceptance
and keeps human approval pending. Retain failed output and inspect the work
record if an invocation fails. Every invocation reloads the record, including
the exact prepared request, original handoff JSON and generated readable summary.
A newer correctly bound observation invalidates previous evidence verification
even if validation or publication fails. Resolve it through a corrected or
reconciled observation before reinspection or dependent dispatch.

After independent inspection, bind a fresh read-only reviewer before sending a
filled copy of [dispatch.md](../templates/dispatch.md), supplying the current
file and AC-1. Require the [review contract](../templates/review.md), including
an actual verdict and evidence for AC-1 in the one JSON reply. For this
pilot, its AC-1 evidence must reference `project/greeting.txt` exactly. Include
the observed bytes in the summary. A completed
review can have this shape if supported by independently observed evidence:

[review-approved.json](monitor-fixtures/review-approved.json)

The criterion row is sufficient completion evidence. Do not duplicate it in
`details` or a second evidence field. Bind the reviewer before delivering its dispatch:

```sh
host_pilot bind review "$review_session" --settings "$review_settings"
```

Retain and report the reviewer's exact JSON using a separate file and the actual
review observation metadata:

```sh
host_pilot event review "$review_session" start "$review_start_id" "$review_start_time" "$pilot/review-start.json"
host_pilot event review "$review_session" handoff "$review_result_id" "$review_result_time" "$pilot/review-reply.json" --predecessor "$review_start_id" > "$pilot/review-confirmation.json"
host_pilot inspect review --reply "$pilot/review-reply.json"
```

Adjust the predecessor to the actual last review event. To exercise blocking,
temporarily move `project/greeting.txt` within the private pilot root after
binding the reviewer, before delivering its brief. Binding checks the writer's
confirmed report and rechecks the exact file bytes.
Record the move. Let the reviewer discover the actual missing file and report
the blocker, with an unverified AC-1 row if it returns a blocked handoff.
Restore the exact original file, record the restoration and observe actual
resumption by the same bound worker if the host supports it. Capture actual
block and resume events as they occur. Independently inspect the completed
review response and exercise a fresh retry as described below. Keep a distinct
file for every raw reply, including blocked replies. The reviewer has no
reporting state write obligation: the orchestrator processes the actual
session events as its proxy.

## Negative cases and recovery

Retain all output and the actual event envelope for each check.

- Feed an otherwise valid handoff from a mismatched session, a missing summary,
  a completed result with missing evidence, duplicate JSON fields, multiple
  JSON objects and a blocked result without blockers. For review, omit the
  verdict or AC-1 row in a negative fixture. Use the separate
  [negative fixtures](monitor-fixtures/) and the same expected predecessor.
  Save the headless snapshot before each rejection and run
  `host_pilot check --snapshot "$pilot/before-rejection.json"` afterward.
  Rejection is required to return nonzero and the check must succeed.
- Deliberately interrupt delivery of one real event by stopping the writer
  before calling `host_pilot event`. Verify that the saved work record has a
  pending request, startup without writer ownership cannot publish and
  acceptance fails. Restart the writer, wait for readiness, then call
  `host_pilot reconcile TASK`. Reconciliation compares the exact saved
  prepared report, including its observation timestamp and sequence.
- Exercise the lost-confirmation case by using `--lose-confirmation` on one
  real event. The reference callback intentionally fails to record the saved
  acknowledgment after the writer commits, leaving the original prepared
  request pending. Restart the writer and host, then reconcile. Compare the
  exact saved report using `host_pilot check --snapshot FILE` and the saved
  pre-reconcile snapshot. Replaying
  the original event must be idempotent; tampering with its payload or replaying
  an earlier predecessor must fail. For transport-level disconnect and crash
  checks use the dedicated writer tests.
- Exercise a review retry after reconciling the run with
  `host_pilot retry review`. This durably changes the planned projection and
  publishes it through the writer. It keeps retired attempt metadata and
  preserves the writer task. If publication is uncertain, recover the writer
  and replay the same projection with `host_pilot publish-manifest` before
  dispatching again. A missing previously confirmed run cannot be recreated by
  this command. Preserve the remaining state and reconcile the work record.
  The retry is planned until a fresh worker binds and starts. Verify stale
  messages from the retired session fail. Observe a quiet worker without inferring failure;
  publish `early-exit` only if termination was observed.
- Independently inspect the real evidence again after restart. A missing file,
  mismatched content or superseded report must fail evidence verification.
  Use `host_pilot inspect TASK --reply FILE` with the original retained raw
  reply. It checks the saved raw JSON and rendered summary, verdict and
  criterion evidence, and current file bytes. Record actual settings
  verification and human approval separately.

## Settled view and cutover

Save and compare `workflow-monitor --once` output against the current work
record and the validated run image:

```sh
uv run --locked workflow-monitor --once > "$pilot/settled.json"
host_pilot check --snapshot "$pilot/settled.json" --settled
```

The check compares parent order, task membership, attempt identity, revision,
sequence, progress, handoff, summary, evidence, blockers, details, retired
assignments and every progress count. It reloads and validates the raw replies
and generated summaries, then independently rechecks both tasks' evidence.
Every mismatch fails the command. Start the real terminal viewer on the same
root. Check the mixed and all-done views,
collapsed complete parents, parent counts, selection and the flat Workflow view
with Ctrl+Home, Ctrl+End and Down. Check restart and negative identity/count
fixtures using the untimed benchmark reader tests. Avoid timed trials when
performance measurement is waived; record timing as unverified.

Close the viewer, stop new updates and drain the writer with SIGTERM or Ctrl+C.
Reconcile any pending work and evidence before switching guidance or packages.
Retain the private state root, work record, original observations and artifacts
for review. Use a separate fresh root for any incompatible revision; reconcile
and redispatch outstanding work with fresh identities. Keep technical acceptance
and designated-human approval separate.
