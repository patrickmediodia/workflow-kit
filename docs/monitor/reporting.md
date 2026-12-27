# Workflow state reporting reference

## JSON contract

The private run image contains the ordered manifest, retired UUIDs and current
reports with sequence and SHA-256 receipts. Inputs use UTF-8 JSON with unique
fields. Unknown fields (including `schema_version`) are rejected.

The [recording commands](README.md#host-dispatch-and-reporting) and
[Python code](#python-code) write these records. Nobody writes one by hand for
`resend`.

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
verdicts, acceptance and human decisions in your work record.

## Python code

Python code records by name, as the commands do. This example needs a running
writer and a running task `verify` in the saved run `issue-12`. It records that
the task's worker exited early, then starts a new attempt. Run it from the
Workflow Kit checkout or archive with `uv run --locked python FILE`.

```python
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import commands, named
from workflow_kit.tracking.state import models

# The same folder as the commands use: WORKFLOW_MONITOR_ROOT, if set.
store = storage.StateStore(storage.default_root())

run = named.saved_run(store, "issue-12")
facts = named.Facts(summary="Worker stopped without a handoff")
report = named.next_report(run, "verify", models.Event.EARLY_EXIT, facts)
commands.send(store, report, None)

run = named.saved_run(store, "issue-12")
manifest, last = named.next_attempt(run, "verify", None)  # None: same owner
commands.send(store, manifest, last)
```

- Load the run again before the next update.
- Pass `send()` `None`, except for a new attempt, which takes the number that
  `next_attempt` returns.
- If `send()` raises `commands.UnconfirmedError`, follow its message.

The [rules for recording](README.md#host-dispatch-and-reporting) apply.
