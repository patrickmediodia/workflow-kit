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
Use the same plan as the live exercise below. Record both tasks, the outcome,
criterion, dependencies, constraints, settings and fresh attempt UUIDs in a
work record. Bind each attempt to its actual session before delivering the
brief. Send writing directly. Independently inspect its evidence before sending
review using the dispatch template. Record the actual replies and settings
and keep the approval gate pending. Reopen the record in a fresh host session
and confirm the association, evidence and verdict. Test a wrong sender or
attempt envelope, a superseded attempt and absent summary, evidence or blockers.
For an offline scripted illustration, run `bash examples/offline-exchange.sh`.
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
uv run --locked workflow-monitor --once
```

Check both parents and planned children against `work-record.json`. Keep the
viewer closed until the settled-state comparison. The task briefs correspond
to the following plan:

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

Use the relevant absolute project path in the brief. Ask for the minimal
handoff or equivalent JSON reply. JSON is an optional convenience for this
reference script. It does not require worker metadata. A completed reply has
this shape (retain the actual reply and the actual observations):

```json
{"status":"Completed","summary":"Created the greeting with the expected content","evidence":["project/greeting.txt"]}
```

A blocked reply requires a summary and blockers. An optional `details` string
can contain free-form Markdown, including the review template's criterion
evidence and verdict. Do not request assignment identity, event identity,
revision, sequence, timestamp or settings metadata in worker text. The actual
host holds those associations. If a reply uses Markdown, normalize it from the
actual retained message into the same shape with no invented facts.

For each actual observation, retain the raw message or lifecycle evidence and
prepare its normalized JSON in a private separate file under `$pilot`. The
host supplies the bound session, observed event kind, unique event ID,
predecessor event ID (omit for the initial event) and original observation time
with UTC offset. A lifecycle or progress message requires a summary, with
optional evidence, blockers and details. Only a handoff carries `status`.
The following calls illustrate how to use real captured values:

```sh
host_pilot event write "$writer_session" start "$start_id" "$start_time" "$pilot/start.json"
host_pilot event write "$writer_session" progress "$update_id" "$update_time" "$pilot/update.json" --predecessor "$start_id"
host_pilot event write "$writer_session" handoff "$result_id" "$result_time" "$pilot/write-reply.json" --predecessor "$update_id"
host_pilot inspect write
```

Use the actual predecessor of each event. Questions and discoveries should be
ordinary session messages; normalize a meaningful progress update when one
occurs. `inspect` checks the current saved handoff, its exact binding and
actual file bytes, then persists evidence verification under the same host
record lock. The host still decides acceptance and keeps human approval pending.
Retain failed output and inspect the work record if an invocation fails.
Every invocation reloads the record, including the exact prepared request.

After independent inspection, bind a fresh read-only reviewer and send a
filled copy of [dispatch.md](../templates/dispatch.md), supplying current evidence
and AC-1. Request the [review template](../templates/review.md) or equivalent
review facts in `details` and the minimal status, summary and evidence. For the
pilot's exact criterion, use `Verdict: approved` and an AC-1 result in details
only when the real review reaches that verdict. If the file is temporarily
unavailable or another actual blocker occurs, let the reviewer report it in
ordinary conversation or as a blocked handoff. Normalize actual block and
resume events as they occur, and independently check the reviewer’s completed
result using `host_pilot inspect review`. The worker has no reporting state
write obligation; the orchestrator processes the actual session events as its
proxy.

## Negative cases and recovery

Retain all output and the actual event envelope for each check.

- Feed an otherwise valid handoff from a mismatched session, a missing summary,
  a completed result with missing evidence and a blocked result without blockers.
  Require nonzero results and unchanged current counts. Use the same expected
  predecessor. Correct the input only from actual facts.
- Deliberately interrupt delivery of one real event by stopping the writer
  before calling `host_pilot event`. Verify that the saved work record has a
  pending request, startup without writer ownership cannot publish and
  acceptance fails. Restart the writer, wait for readiness, then call
  `host_pilot reconcile TASK`. Confirm the same event, timestamp and sequence.
- Exercise the lost-confirmation case by using `--lose-confirmation` on one
  real event. The reference callback intentionally fails to record the saved
  acknowledgment after the writer commits, leaving the original prepared
  request pending. Restart the writer and host, then reconcile. Compare the
  exact saved report and confirm its sequence did not advance again. Replaying
  the original event must be idempotent; tampering with its payload or replaying
  an earlier predecessor must fail. For transport-level disconnect and crash
  checks use the dedicated writer tests.
- If the pilot requires a retry, reconcile the run first, then call
  `host_pilot retry review`. This durably changes the planned projection and
  publishes it through the writer. It keeps retired attempt metadata and
  preserves the writer task. If publication is uncertain, recover the writer
  and run `host_pilot publish-manifest` before dispatching again. The retry is
  planned until a fresh worker binds and starts; verify stale messages from
  the retired session fail. Observe a quiet worker without inferring failure;
  publish `early-exit` only if termination was observed.
- Independently inspect the real evidence again after restart. A missing file,
  mismatched content or superseded report must fail evidence verification.
  Retain the actual review artifact and inspect its verdict and AC-1 evidence;
  the example's string check is specific to this exercise. Record actual
  settings verification and human approval separately.

## Settled view and cutover

Save `workflow-monitor --once` output and read the current validated run image
using `workflow_monitor.storage.StateStore.read_run`. Compare both with the
current work record: parent order, task membership, attempt identity, revision,
sequence, progress, handoff, summary, evidence, blockers and details. Start the
real terminal viewer on the same root. Check the mixed and all-done views,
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
