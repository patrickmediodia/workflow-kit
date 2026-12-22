# Workflow state reporting reference

Use this reference with the [operational guide](../monitor.md) for the writer's
input records, host API, CLI and verification contract.

## JSON contract

Each private run image at `<root>/<run_id>/state.json` (128 MiB limit) contains
the ordered manifest, retired assignment UUIDs and current reports with
sequence and SHA-256 receipts. The exclusive writer uses a private sibling
temporary file, file fsync, atomic replacement and directory fsync. First
publication stages the complete run directory before renaming and syncing
the root. Readers validate the whole image independently.

Host input records use UTF-8 JSON with unique fields. Unknown fields,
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

All manifest fields are required. Parents must have at least one child.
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
lifecycle event, such as start, block or handoff. Completed, Blocked and
Needs decision are handoff outcomes. Review verdicts, acceptance and human
decisions stay in the host's work record.

## Host dispatch and reporting

Implement the [host procedure](../monitor.md#host-dispatch-and-reporting) using
`workflow_kit.reporting.host` with the durable work record. The host supplies
callbacks that atomically persist records and return only after durability.
Store the manifest record before dispatch and bind each attempt in the work
record before delivering its brief.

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
  against the trusted session, role and work record. The program validates
  typed facts and their saved projection. The host evaluates the prose and
  verifies its claims. Resolve any evidence reference that cannot be safely
  represented in the report to an independently inspectable safe reference
  before publication. Preserve the original in the work record.

`report_event()` verifies the full confirmation and saved state. The bounded
FIFO queue batches compatible updates per run, commits runs independently
and isolates invalid requests. On restart, reload the records and replay the
pending manifest with `publish_manifest()`, then reconcile every pending attempt
using `reconcile()` before new intent. Replay also confirms directory durability.
Keep dispatch, updates, supersession and acceptance pending on reconciliation
failure.

The CLI commands `workflow-monitor-report manifest FILE` and `publish FILE`
send host-owned, separate JSON input files to the writer. Success emits the
full durable confirmation on stdout and failure returns nonzero with stderr.
Apply the same intent and confirmation checks as the Python adapter. Worker
messages supply neither reporter metadata nor publication authority.

Retrieve a saved report by full current identity and confirmed sequence.

```sh
uv run --locked workflow-monitor-report verify \
  --run-id issue-12 --parent-id validation --task-id verify \
  --assignment-id cc7ecccb-4d9f-4d23-afd6-66c715884de9 \
  --revision 1 --sequence 5
```

Use `verify_saved_handoff()` with the corresponding acknowledged `AttemptRecord`
and an independent evidence inspection callback. It compares the full saved
report and rechecks current identity and sequence after evidence inspection.
CLI verification prints the saved report and a pending-acceptance notice.
Apply the full [independent verification procedure](../monitor.md#host-dispatch-and-reporting).
Keep acceptance pending for missing, invalid, stale, superseded or mismatched
reports, unconfirmed saves, inconsistent interpreted facts or unavailable
evidence.

## Correct a definitively rejected request

For a definitive aggregate capacity rejection before publication, correct
attempt intent only if its confirmed predecessor remains current. For a
definitive pre-publication manifest refusal (aggregate capacity, retired UUID
or UUID allocated in another run), correct manifest intent only after confirming
the acknowledged manifest is current or the new run is absent. Invalid or
unreadable state cannot establish absence. Failed or uncertain verification
retains the original intent. See [recovery](../monitor.md#recovery-and-rollback).

## Pilot

The [pilot reference host](../../examples/monitor/monitor-pilot.md) demonstrates
durable callbacks and real handoffs. Its `inspect` command checks saved handoffs
against actual evidence. Its `check` command compares the planned projection
and confirmed reports with the run image and optional headless snapshot.
Use `--settled` to recheck both completed handoffs and their evidence.
