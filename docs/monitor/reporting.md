# Workflow state reporting reference

## JSON contract

The private run image contains the ordered manifest, retired UUIDs and current
reports with sequence and SHA-256 receipts. Inputs use UTF-8 JSON with unique
fields. Unknown fields (including `schema_version`) are rejected.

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

Implement the [host procedure](README.md#host-dispatch-and-reporting) with
`workflow_kit.tracking.reporting.host`. Persistence callbacks return only after atomic,
durable storage.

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

### CLI and saved handoff verification

From the matching checkout or archive, use these commands with separate
host-owned JSON inputs:

- `uv run --locked workflow-monitor-report manifest FILE`
- `uv run --locked workflow-monitor-report publish FILE`

Success emits the full durable confirmation on stdout. Failure returns nonzero
with stderr. Perform the same durable intent, confirmation and evidence checks
as the API. Worker messages convey no publication authority.

After subsequent events produce an acknowledged handoff at sequence 5, retrieve
it using the full current identity and sequence.

```sh
uv run --locked workflow-monitor-report verify \
  --run-id issue-12 --parent-id validation --task-id verify \
  --assignment-id cc7ecccb-4d9f-4d23-afd6-66c715884de9 \
  --revision 1 --sequence 5
```

The API and CLI verify a saved handoff differently:

- API `verify_saved_handoff()` takes the acknowledged `AttemptRecord` and
  independent evidence inspection callback, compares the full report and
  rechecks identity and sequence after inspection.
- CLI verification checks identity, sequence and required evidence presence and
  prints the saved report with acceptance pending.

Apply the [host acceptance procedure](README.md#host-dispatch-and-reporting)
before accepting. Any of these keeps work pending:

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
