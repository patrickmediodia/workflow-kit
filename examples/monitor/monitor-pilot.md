# Minimal reporting pilot

Use this disposable exercise with a real agent host. The reference host
script implements a small work record, UUID4 allocation, session binding,
durable pending-request callback and evidence check. The script cannot
establish real worker session identities, settings or observations by itself.
The orchestrator supplies those facts and evaluates actual work independently.
Keep the raw messages, evidence, checks and decisions for the pinned candidate.

## Offline exchange

Use a fresh private directory outside every Git checkout and separate, fresh
workers for creation and review. Prepare the matching required publisher
and leave the viewer closed. The setup below works offline once the locked
dependencies are available locally. Use the same greeting plan as the
reporting exercise below. Record both tasks, the
outcome, criterion, dependencies, constraints, settings and fresh attempt UUIDs
in a work record. Publish and verify the manifest before dispatch. Bind each
attempt to its actual session before delivering the brief, and publish actual
lifecycle events and handoffs using the
[host reporting procedure](../../docs/monitor.md#host-dispatch-and-reporting).
Send the writer a direct dispatch with the matching reporting guide location
using the
[handoff guidance](../../docs/workflow/delegation.md#dispatch-and-handoff).
Verify the saved handoff and independently inspect its evidence before sending
the reviewer the
[dispatch template](../../templates/dispatch.md). Retain each worker's original
plain text or Markdown reply in its own private file, together with the trusted
session and attempt association.

Interpret each reply against the binding, expected evidence, role and current
criteria. Record outcome, meaningful summary, evidence, blockers, and any review
verdict and criterion results. Verify the independently observable file bytes
and record the technical decisions and pending human approval. Reopen the
record in a fresh host session, reconcile pending publication, and confirm
saved state, association, evidence and verdict.
Exercise wrong sender or attempt envelopes, superseded attempts and missing
required outcome, summary, evidence or blockers. Keep affected work pending
on unavailable publication or failed verification. No worker-side JSON parser
or reporting tool is needed.

## Live exercise

Use a separate, new private root and the pinned candidate with its locked
Python environment. From the candidate checkout or verified archive, prepare
an empty work record and project:

```sh
pilot=$(mktemp -d) \
  && export WORKFLOW_MONITOR_ROOT="$pilot/state" \
  && uv run --locked python examples/monitor/src/monitor_pilot.py \
    "$pilot" init \
  && uv run --locked workflow-monitor-report serve
```

The final command runs in the foreground. Wait for `{"ready": true}`. In a
second shell with `pilot` set to the same absolute path, run:

```sh
export WORKFLOW_MONITOR_ROOT="$pilot/state"
host_pilot() {
  uv run --locked python examples/monitor/src/monitor_pilot.py "$pilot" "$@"
}
host_pilot publish-manifest \
  && uv run --locked workflow-monitor --once >"$pilot/planned.json" \
  && host_pilot check --snapshot "$pilot/planned.json"
```

The host persists the intended manifest before publishing and the confirmed
manifest after comparing the writer receipt and validated current run image.
Dispatch and checks require this confirmation, even if an uncertain manifest
is visible. The host also checks the headless snapshot against the work record
and fails on any mismatch. The viewer may remain closed throughout. The task
briefs correspond to the following plan:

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

Give the worker the absolute project path and matching reporting guide
location (`docs/monitor.md` in the approved checkout or archive). Request a
concise conversational handoff, optionally Markdown. A
[completed example](monitor-fixtures/write-completed.md) illustrates the
expected kind of evidence. Keep the actual reply verbatim in a private file
such as `$pilot/write-reply.md`. Independently integrate the facts from the
reply into a separate host-owned file such as `$pilot/write-facts.json`,
following this [host facts example](monitor-fixtures/write-completed.json).
The host supplies all fields of `host.HandoffFacts` and resolves missing or
ambiguous evidence before proceeding. Workers have no obligation to supply
that file or follow its structure.

For actual lifecycle and progress observations, retain the original message
or lifecycle evidence and prepare a separate normalized JSON file under
`$pilot` with a summary and optional evidence, blockers and details. The host
supplies the bound session, observed event kind, unique event ID, predecessor
ID (omit for the initial event) and original observation time with UTC offset.
For a handoff, pass the original worker reply and the separate host facts file.
The script uses `host.HandoffObservation` to validate the host's interpreted
facts and derive the report. The host checks those facts against the reply. The following calls illustrate the actual captured values:

```sh
host_pilot event write "$writer_session" start "$start_id" "$start_time" \
  "$pilot/start.json" \
  && host_pilot event write "$writer_session" progress "$update_id" \
    "$update_time" "$pilot/update.json" --predecessor "$start_id" \
  && host_pilot event write "$writer_session" handoff "$result_id" \
    "$result_time" "$pilot/write-reply.md" --facts "$pilot/write-facts.json" \
    --predecessor "$update_id" >"$pilot/write-confirmation.json" \
  && host_pilot inspect write --reply "$pilot/write-reply.md"
```

Use the actual predecessor of each event. Questions and discoveries should be
ordinary session messages; normalize a meaningful progress update when one
occurs. A progress update retains the current progress and existing blockers
until an actual resume or other lifecycle event. `inspect` compares the
current saved handoff with its exact binding,
checks the retained original reply when `--reply` is supplied, checks the
recorded evidence and actual file bytes, then persists evidence
verification under the same host record lock. The host still decides acceptance
and keeps human approval pending. Retain failed output and inspect the work
record if an invocation fails. Every invocation reloads the record, including
the exact prepared request, original handoff prose and interpreted facts.
A newer correctly bound observation invalidates previous evidence verification
even if validation or publication fails. Resolve it through a corrected or
reconciled observation before reinspection or dependent dispatch.

After independent inspection, bind a fresh read-only reviewer before sending a
filled copy of [dispatch.md](../../templates/dispatch.md), supplying the current
file, AC-1 and the same absolute reporting guide location. Request a review
verdict and evidence against every assigned criterion.
Use the [example approval](monitor-fixtures/review-approved.md) for orientation.
The host retains the reviewer's prose and records the interpreted outcome,
verdict and criterion evidence in a separate
[host facts file](monitor-fixtures/review-approved.json).
For this pilot its AC-1 evidence must reference `project/greeting.txt` exactly.
Include the observed bytes in the summary. The reviewer bases the reply on
independently observed evidence. Bind the reviewer before delivering its
dispatch:

```sh
host_pilot bind review "$review_session" --settings "$review_settings"
```

Retain and report the reviewer's exact prose and interpreted facts using separate files and the actual
review observation metadata:

```sh
host_pilot event review "$review_session" start "$review_start_id" \
  "$review_start_time" "$pilot/review-start.json" \
  && host_pilot event review "$review_session" handoff "$review_result_id" \
    "$review_result_time" "$pilot/review-reply.md" \
    --facts "$pilot/review-facts.json" --predecessor "$review_start_id" \
    >"$pilot/review-confirmation.json" \
  && host_pilot inspect review --reply "$pilot/review-reply.md"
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
  a completed result with missing evidence, and a blocked result without
  blockers. For review, omit the verdict or AC-1 row in the host facts file.
  Exercise malformed host facts (duplicate JSON fields and multiple objects).
  Use the separate [rejection-only host facts and prose fixtures](../../tests/tooling/fixtures/monitor/)
  for malformed inputs and the [runnable sample inputs](monitor-fixtures/)
  for valid ones, keeping the same expected predecessor. Pass the prose handoff
  and the structured host facts as separate files.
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
  reply. It checks the saved raw prose and interpreted summary, verdict and
  criterion evidence, and current file bytes. Record actual settings
  verification and human approval separately.

## Settled view and cutover

Save and compare `workflow-monitor --once` output against the current work
record and the validated run image:

```sh
uv run --locked workflow-monitor --once >"$pilot/settled.json" \
  && host_pilot check --snapshot "$pilot/settled.json" --settled
```

The check compares parent order, task membership, attempt identity, revision,
sequence, progress, handoff, summary, evidence, blockers, details, retired
assignments and every progress count. It reloads the original replies
and validates their host-interpreted facts, then independently rechecks both tasks' evidence.
Every mismatch fails the command. To exercise the optional UI, start the
[terminal viewer](../../docs/monitor/viewer.md#terminal-viewer-optional) on the
same root. Check the mixed and all-done views,
collapsed complete parents, parent counts, selection and the flat Workflow view
with Ctrl+Home, Ctrl+End and Down. Check restart and negative identity/count
fixtures using the untimed benchmark reader tests. Avoid timed trials when
performance measurement is waived; record timing as unverified.

Close the viewer if open, stop new updates and drain the writer with SIGTERM
or Ctrl+C.
Reconcile any pending work and evidence before switching guidance or packages.
Retain the private state root, work record, original observations and artifacts
for review. Use a separate fresh root for any incompatible revision; reconcile
and redispatch outstanding work with fresh identities. Keep technical acceptance
and designated-human approval separate.
