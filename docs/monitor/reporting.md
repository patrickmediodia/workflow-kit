# Workflow state reporting reference

Look up the records that a run saves, their limits, and how to record from
Python. To record with commands, see
[host dispatch and reporting](README.md#host-dispatch-and-reporting).

## JSON contract

Each run is saved in one file, `state.json`, the run image. It holds:

- the manifest: the run's ordered list of parents (deliverables) and tasks
- the retired attempt IDs
- the current reports, each with its sequence number and SHA-256 receipt

The [recording commands](README.md#host-dispatch-and-reporting) and
[Python code](#python-code) write these records, and the file that `resend`
takes. Do not write that file by hand.

Records are UTF-8 JSON. Duplicate fields and unknown fields, including
`schema_version`, are rejected.

### Manifest example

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

Use descriptive titles for parents and tasks.

### Report example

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

### Limits and rules

| Field or record | Constraint |
| --- | --- |
| Run, parent and task IDs | 1–64 ASCII letters, digits, underscores or hyphens. Start with a letter or digit. `manifest` is reserved. Parent and task IDs are unique within a run. |
| Assignment (attempt) IDs | Canonical UUID4s, globally unique, retired ones included. |
| Revisions and sequences | Integers from 1 through 2^63−1. Increase the manifest revision on every change. An attempt's report sequence starts at 1 and advances by one. |
| Manifest | All fields are required. Each parent has at least one task. Add work without removing, retitling, reordering or reparenting existing work. |
| Reassignment (new attempt) | Use a fresh UUID4 and a higher assignment revision. This retires the old attempt and drops its report. Other work is kept. The new attempt starts as planned. |
| Report identity | Must match the current run, parent, task, assignment and assignment revision. An exact replay reconfirms that it is saved. Stale, conflicting or superseded reports are rejected. |
| Report contents | Each report replaces the last one in full. The time is ISO 8601 with a UTC offset. `summary`, `details`, `evidence`, `blockers` and `handoff` are optional, and default to empty text, empty arrays and null. |
| Handoff | Needs an outcome (Completed, Blocked or Needs decision) and a meaningful summary: say what was done or what blocks the task. Only a blank one is refused. Completed also needs evidence, and Blocked needs blockers. |
| Size limits | Manifest input 4 MiB, normalized report 64 KiB (including JSON escaping), run image 128 MiB. |

### Events and progress

| Event | Progress afterwards | Commands accept it when the task is |
| --- | --- | --- |
| `start` | `running` | Planned |
| `progress` | Unchanged, keeping unresolved blockers | Running or blocked |
| `block` | `blocked` | Running or blocked |
| `resume` | `running` | Blocked |
| `handoff` | `done` for Completed, otherwise `blocked` | Running or blocked |
| `early-exit` | `blocked` | Running or blocked |

A task with no report is planned. An attempt's first report must record
an actual event, not `progress`. A done task takes no event: `retry` reopens it.
Keep review verdicts, acceptance and human decisions in your work record.

## Python code

The
[rules for recording](README.md#host-dispatch-and-reporting) apply.

The example below records that the worker of task `verify` exited early, then
starts a new attempt. Before you run it, you need:

- a running writer
- a running task `verify` in the saved run `issue-12`

Run it from the Workflow Kit checkout or archive with
`uv run --locked python FILE`.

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
- The third argument of `send()` is `None`. For a new attempt only, pass the
  `last` that `next_attempt` returns.
- If `send()` raises `commands.UnconfirmedError`, the error text gives the steps
  to take. Follow them.
