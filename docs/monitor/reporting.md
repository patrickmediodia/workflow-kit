# Workflow state reporting reference

## JSON contract

The private run image contains the ordered manifest, retired UUIDs and current
reports with sequence and SHA-256 receipts. Inputs use UTF-8 JSON with unique
fields. Unknown fields (including `schema_version`) are rejected.

The [recording commands](README.md#host-dispatch-and-reporting) and a Python
host write these records. Nobody writes one by hand for `resend`.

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

Use descriptive titles for parents and tasks. The viewer uses the first
parent's title as the run's display name.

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

| Field or record | Constraint |
| --- | --- |
| Run, parent, task IDs | 1–64 ASCII letters, digits, underscores or hyphens. Start alphanumeric. `manifest` reserved. Parent and task IDs unique within run. |
| Assignment IDs | Globally unique canonical UUID4s, including retired IDs. |
| Revisions and sequences | Integers from 1 through 2^63−1. Increase manifest revision on change. Report sequences start at 1 and advance by one. |
| Manifest | All fields required. Each parent has children. Add work in order without removing, retitling, reordering or reparenting existing work. |
| Reassignment | Fresh UUID4 and increased assignment revision. Retire old attempt and report credit, preserve other work. Starts planned. |
| Report identity | Exact current run, parent, task, assignment and assignment revision. Exact replay reconfirms durability. Reject stale, conflicting or superseded reports. |
| Report contents | Full replacement snapshot. ISO 8601 observation time with UTC offset. Optional summary/details, evidence/blockers and handoff default to empty text, empty arrays and null respectively. |
| Handoff | Outcome and meaningful summary. Completed requires evidence. Blocked requires blockers. |
| Size limits | Manifest input 4 MiB, normalized report 64 KiB (including JSON escaping), run image 128 MiB. |

| Event | Progress |
| --- | --- |
| `start` | `running` |
| `progress` | Previous progress, retaining unresolved blockers |
| `block` | `blocked` |
| `resume` | `running` |
| `handoff` | Current progress (e.g. `done` or `blocked`) |
| `early-exit` | `blocked` |

Planned progress comes from the manifest. The initial report requires an actual
event. Handoff outcomes are Completed, Blocked and Needs decision. Retain review
verdicts, acceptance and human decisions in the host record.

## Host dispatch and reporting

This section is only for a Python host, which records a run with
`workflow_kit.tracking.reporting.host`. The
[recording rules](README.md#host-dispatch-and-reporting) apply, with this API in
place of the commands. Persistence callbacks return only after atomic, durable
storage.

- Before dispatch, reconcile pending requests.
- Persist each exact update before you send it.
- Verify the confirmation against saved state.
- Before you accept, check the handoff with `verify_saved_handoff()`.

The API records:

- **`ManifestRecord`** — `publish_manifest()` persists exact intent and
  verifies durable confirmation. For changes, pass all prior assignment UUIDs
  mapped to durable `AttemptRecord` values (`None` only for undispatched
  assignments without reports). It reconciles pending attempts before manifest
  intent. Serialize with `manifest_record_data()`, reload with
  `parse_manifest_record()`. Pass both persistence callbacks as `callbacks`, a
  `SaveCallbacks(save_record=..., save_manifest=...)`.
- **`AttemptRecord`** — Bind trusted run, parent, task, attempt, revision,
  owner, session, role, settings and review criteria before dispatch.
  Session and owner must be nonblank and owner must match the manifest
  for reporting, reconciliation and verification. Set `review=True` for every
  review. Take criteria from trusted dispatch context. Require an explicit
  verdict even without named criteria and evidence for each assigned criterion.
  Submit an `Observation` (stable event ID, predecessor ID and observation
  time from trusted session or adapter) using `report_event()`. It persists
  exact intent and verifies the full confirmation and saved state. Serialize
  with `record_data()`, reload with `parse_record()`.
- **`HandoffObservation`** — Preserve original prose or Markdown. Supply
  interpreted `HandoffFacts` with outcome, summary, exact evidence, blockers
  and optional details, plus review verdict and per-criterion results/evidence
  where applicable. The API validates typed facts and their saved projection.
  The host interprets prose and verifies claims. Resolve unsafe evidence
  representations to inspectable safe references, retaining originals.

On restart, reload records, replay pending manifest via `publish_manifest()`,
then reconcile pending attempts using `reconcile()` before new intent.
Replay confirms directory durability. Withhold dispatch, updates, supersession
and acceptance on failed or uncertain reconciliation.

### Saved handoff verification

`verify_saved_handoff()` takes the acknowledged `AttemptRecord` and an
independent evidence inspection callback, compares the full report and rechecks
identity and sequence after inspection. Do not reassign the task during
acceptance.

Worker messages convey no publication authority. Any of these keeps work
pending:

- missing, invalid, stale, superseded or mismatched reports
- unconfirmed saves
- inconsistent facts
- unavailable evidence

## Correct a definitively rejected request

Correct intent only after definitive pre-publication rejection and confirmation
of the relevant predecessor.

| Rejection | Required confirmation |
| --- | --- |
| Attempt aggregate capacity | Confirmed predecessor remains current. |
| Manifest aggregate capacity, retired UUID or UUID allocated in another run | Acknowledged manifest remains current or new run is absent. |

Invalid or unreadable state cannot establish absence. Failed or uncertain
verification retains original intent. See [recovery](README.md#recovery-and-rollback).

## Pilot

See the [pilot reference host](../../scripts/monitor/pilot/README.md).
