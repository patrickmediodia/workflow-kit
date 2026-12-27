# Minimal reporting pilot

Use the pinned candidate and a disposable project with a real agent host.
The reference script persists records, bindings, pending requests and evidence
checks. The orchestrator supplies actual session identities, settings and
observations, evaluates replies and decides acceptance.

## Offline exchange

With locked dependencies available locally, follow the exercise below in a
fresh private directory outside Git checkouts, leaving the viewer closed.
The pilot is a Python host. Use the actual creation and review sessions, direct
and template briefs, and the
[reporting reference for Python hosts](../../../docs/monitor/reporting.md#host-dispatch-and-reporting).
Retain original replies, trusted bindings, interpreted facts, checks,
acceptance and pending human approval in the work record.

Reopen the record in a fresh host session, reconcile publication and recheck
saved state, association, evidence and verdict. Exercise the negative cases
below, including:

- wrong sender
- superseded attempt
- missing outcome or other facts
- missing evidence
- unavailable writer
- uncertain save

Exercise a Needs decision handoff as well as a Blocked handoff. Both remain
unresolved. Workers may respond in prose or Markdown.

## Live exercise

Use a separate, new private root and the pinned candidate with its locked
Python environment. From the candidate checkout or verified archive, prepare
an empty work record and project:

```sh
pilot=$(mktemp -d) \
  && export WORKFLOW_MONITOR_ROOT="$pilot/state" \
  && uv run --locked python -m scripts.monitor.pilot.run \
    "$pilot" init \
  && uv run --locked workflow-monitor-report serve
```

The final command runs in the foreground. Wait for `{"ready": true}`. In a
second shell, also in the kit's root and with `pilot` set to the same absolute
path, run:

```sh
export WORKFLOW_MONITOR_ROOT="$pilot/state"
host_pilot() {
  uv run --locked python -m scripts.monitor.pilot.run "$pilot" "$@"
}
host_pilot publish-manifest \
  && uv run --locked workflow-monitor --once >"$pilot/planned.json" \
  && host_pilot check --snapshot "$pilot/planned.json"
```

The pilot requires verified durable manifest confirmation before dispatch
and compares the headless snapshot with the work record. The viewer may stay
closed. Use this task plan.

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

Then brief the worker and record the reply:

1. Give the worker the absolute project path. Request a concise conversational
   handoff, optionally Markdown. A
   [completed example](fixtures/write-completed.md) illustrates the
   expected kind of evidence.
2. Keep the actual reply verbatim in a private file such as
   `$pilot/write-reply.md`.
3. Independently integrate the facts from the reply into a separate host-owned
   file such as `$pilot/write-facts.json`, following this
   [host facts example](fixtures/write-completed.json).

The host supplies all fields of `host.HandoffFacts` and resolves missing or
ambiguous evidence before proceeding. Workers have no obligation to supply that
file or follow its structure.

Prepare the input for each kind of observation:

- **Actual lifecycle and progress observations.** Retain the original message or
  lifecycle evidence and prepare a separate normalized JSON file under `$pilot`
  with a summary and optional evidence, blockers and details.
- **Handoff.** Pass the original worker reply and the separate host facts file.
  The script uses `host.HandoffObservation` to validate the host's interpreted
  facts and derive the report. The host checks those facts against the reply.

The host supplies the bound session, observed event kind, unique event ID,
predecessor ID (omit for the initial event) and original observation time with
UTC offset. The following calls illustrate the actual captured values:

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

When recording events:

- Use the actual predecessor of each event.
- Questions and discoveries should be ordinary session messages; normalize a
  meaningful progress update when one occurs.
- A progress update retains the current progress and existing blockers until an
  actual resume or other lifecycle event.

`inspect` makes these checks:

- It compares the current saved handoff with its exact binding.
- It checks the retained original reply when `--reply` is supplied.
- It checks the recorded evidence and actual file bytes.

It then persists evidence verification under the same host record lock. The host
still decides acceptance and keeps human approval pending.

Across invocations:

- Retain failed output and inspect the work record if an invocation fails.
- Every invocation reloads the record, including the exact prepared request,
  original handoff prose and interpreted facts.
- A newer correctly bound observation invalidates previous evidence verification
  even if validation or publication fails. Resolve it through a corrected or
  reconciled observation before reinspection or dependent dispatch.

After independent inspection, bind a fresh read-only reviewer. Binding checks
the writer's confirmed report and rechecks the exact file bytes.

```sh
host_pilot bind review "$review_session" --settings "$review_settings"
```

To exercise blocking, temporarily move `project/greeting.txt` within the
private pilot root now, before delivering the review brief. Record the move.

Send a filled copy of [dispatch.md](../../../workflow/templates/dispatch.md),
supplying the current file and AC-1. Request a review verdict and evidence
against every assigned criterion. Use the
[example approval](fixtures/review-approved.md) for orientation. The
reviewer bases the reply on independently observed evidence.

If exercising blocking:

1. Let the reviewer discover the missing file and report the blocker, with an
   unverified AC-1 row if it returns a blocked handoff.
2. Restore the exact original file, record the restoration and observe actual
   resumption by the same bound worker if the host supports it.

Capture actual block and resume events as they occur. Keep a distinct file for
every raw reply, including blocked replies.

For the review handoff:

- The host retains the reviewer's exact prose and records the interpreted
  outcome, verdict and criterion evidence in a separate
  [host facts file](fixtures/review-approved.json).
- For this pilot its AC-1 evidence must reference `project/greeting.txt`
  exactly. Include the observed bytes in the summary.
- Report the prose and interpreted facts using separate files and the actual
  review observation metadata.

The following shows a review with no intervening events. Adjust the predecessor
to the actual last review event.

```sh
host_pilot event review "$review_session" start "$review_start_id" \
  "$review_start_time" "$pilot/review-start.json" \
  && host_pilot event review "$review_session" handoff "$review_result_id" \
    "$review_result_time" "$pilot/review-reply.md" \
    --facts "$pilot/review-facts.json" --predecessor "$review_start_id" \
    >"$pilot/review-confirmation.json" \
  && host_pilot inspect review --reply "$pilot/review-reply.md"
```

Independently inspect the completed review response and exercise a fresh retry
as described below. The reviewer has no reporting state write obligation.
The orchestrator processes the actual session events as its proxy.

## Negative cases and recovery

Retain all output and the actual event envelope for each check.

- Feed an otherwise valid handoff from a mismatched session, a missing summary,
  a completed result with missing evidence, and a blocked result without
  blockers. For review, omit the verdict or AC-1 row in the host facts file.
  Exercise malformed host facts (duplicate JSON fields and multiple objects).
  Use the separate [rejection-only host facts and prose fixtures](../../../tests/tooling/fixtures/monitor/)
  for malformed inputs and the [runnable sample inputs](fixtures/)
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

The check does the following. Every mismatch fails the command.

- It compares parent order, task membership, attempt identity, revision,
  sequence, progress, handoff, summary, evidence, blockers, details, retired
  assignments and every progress count.
- It reloads the original replies and validates their host-interpreted facts,
  then independently rechecks both tasks' evidence.

To exercise the optional UI:

1. Start the
   [terminal viewer](../../../docs/monitor/viewer.md#terminal-viewer-optional) on
   the same root.
2. Check the mixed and all-done views, collapsed complete parents, parent
   counts, selection and the flat Workflow view with Ctrl+Home, Ctrl+End and
   Down.

Check restart and negative identity/count fixtures using the untimed benchmark
reader tests. Avoid timed trials when performance measurement is waived; record
timing as unverified.

Close the viewer if open, stop new updates and drain the writer with SIGTERM or
Ctrl+C.

For the pilot's work and records:

- Reconcile any pending work and evidence before switching guidance or packages.
- Retain the private state root, work record, original observations and artifacts
  for review.
- Use a separate fresh root for any incompatible revision; reconcile and
  redispatch outstanding work with fresh identities.
- Keep technical acceptance and designated-human approval separate.
