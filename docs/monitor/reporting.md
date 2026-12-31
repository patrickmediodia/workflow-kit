# Workflow state reporting reference

Look up the records that a run saves, their limits, and how to record from
Python. To record with commands, see
[host dispatch and reporting](README.md#host-dispatch-and-reporting).

## JSON contract

Each run is saved in one file, `state.json`, the run image. It holds:

- the manifest: the run's ordered list of parents (deliverables) and tasks
- the retired attempt IDs
- the current reports, each with its sequence number and SHA-256 receipt

The manifest can also hold each task's [kind, dependencies and saved
step](#saved-steps-and-dependencies).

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
       "revision": 1, "owner": "reviewer", "kind": "review"},
      {"task_id": "release", "title": "Approve the release",
       "assignment_id": "0d3a5a52-6f0e-4f0e-9a51-0c6c1f0b7f11",
       "revision": 1, "owner": "human", "kind": "approval"}
    ]}
  ],
  "dependencies": {"review": ["verify"], "release": ["review"]},
  "decisions": {
    "verify": {
      "result": "accepted",
      "assignment_id": "cc7ecccb-4d9f-4d23-afd6-66c715884de9",
      "sequence": 4,
      "decided_at": "2026-12-20T12:00:00+00:00",
      "covers": "Commit 5a80c21",
      "relied_on": {}
    }
  }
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
| Manifest | All fields are required, except `kind`, `dependencies` and `decisions`, which are left out when unused. Each parent has at least one task. Add work without removing, retitling, reordering or reparenting existing work. |
| Reassignment (new attempt) | Use a fresh UUID4 and a higher assignment revision. This retires the old attempt and drops its report and saved step. Other work is kept. The new attempt starts as planned. |
| Report identity | Must match the current run, parent, task, assignment and assignment revision. An exact replay reconfirms that it is saved. Stale, conflicting or superseded reports are rejected. |
| Report contents | Each report replaces the last one in full. The time is ISO 8601 with a UTC offset. `summary`, `details`, `evidence`, `blockers` and `handoff` are optional, and default to empty text, empty arrays and null. |
| Handoff | Needs an outcome (Completed, Blocked or Needs decision) and a meaningful summary: say what was done or what blocks the task. Only a blank one is refused. Completed also needs evidence, and Blocked needs blockers. |
| Size limits | Manifest input 4 MiB, normalized report or saved step 64 KiB (including JSON escaping), run image 128 MiB. |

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
An approval has no worker and takes no event. A cancelled task takes no `start`.
Keep review verdicts, acceptance and human decisions in your work record, also
when a run saves them.

## Saved steps and dependencies

A **saved step** is what you, the orchestrator, saved about a task's current
attempt: acceptance, a request for approval, its answer or a cancellation. Done
means only that the worker finished. The
[rules for recording](README.md#host-dispatch-and-reporting) apply. In a state
root that already had runs, all of this is off until the user
[turns it on](README.md#upgrade-a-shared-state-root).

### Commands

| Command | Allowed when |
| --- | --- |
| `create --kind`, `add --kind` | `work` (default), `review` or `approval`. |
| `add --depends-on NAME` | Once for each known task that must count first. |
| `set-dependencies --depends-on NAME` | Any time, without a circle. It replaces the whole list. Without `--depends-on`, it clears the list. |
| `retry --kind` | Work on its first attempt, before it starts, can become a `review` or an `approval`, which then keeps its kind. For any other change, ask the user to drop the task, then add another. |
| `accept --update N --covers TEXT` | A work or review task that is done with a Completed handoff, or out of date. `N` is its saved update number, and everything that it depends on counts. A review also needs `--verdict`: `approved`, `changes requested`, `blocked` or `pending`. Out of date also needs `--note` with why the evidence still applies, and a review keeps its verdict. |
| `request --covers TEXT --record REF` | An approval, and everything that it depends on counts. `--early` saves an early request, even if nothing waits. Also asks again after any answer. |
| `answer approved` or `declined`, `--by human --record REF` | A request is saved and is not out of date. |
| `answer approved --by human --covers TEXT --record REF` | The task is approved early, and everything that it depends on now counts. |
| `answer approved --by orchestrator --covers TEXT --record REF` | Only under a [delegated approval](../../workflow/approvals.md#delegated-approval-of-ticket-plans). Once a human was asked, only the human answers, also after a `withdraw`. No request is saved, and everything that the task depends on counts. |
| `cancel --record REF` | The user told you to drop a task that is not accepted or approved. |
| `withdraw` | A saved step is wrong, or the human takes an approval back. The task returns to what its worker last reported. |
| `record start --early REASON` | The worker has already started, and its dependencies do not count. It never allows a dispatch. The reason is saved in the summary. |

`REF` links the record, and `TEXT` says what was checked or approved. Each
command takes `--run` and `--task`.

### What counts for later work

A task counts when later work that depends on it can go ahead:

- **Work:** accepted.
- **Review:** accepted with the verdict `approved`.
- **Approval:** approved, by the human or the orchestrator. Approved early does
  not count.

`show` prints each task's state and what it depends on. It marks an approval "as
recorded", with its record's link, because a saved answer is not proof. A planned
task is
`ready` when everything that it depends on counts. A task without saved
dependencies is never `ready`.

### When earlier work changes

An acceptance, request or approval is **out of date** when something that it
relied on changed: a new attempt, a withdrawn or repeated step, a new report or
a changed list of dependencies. This reaches every later step, at any distance. `retry`,
`withdraw`, `set-dependencies` and the other step commands list what they made
out of date. One exception: if only a dependency list changed, and it is put back
exactly as it was, the earlier steps count again. A commit or edited text is not
noticed: `retry` the task that made it, or see [common cases](#common-cases).

- **Work or review:** `accept` again with `--note`, if the evidence
  [still applies](../../workflow/verification.md#renew-evidence), or `retry`. A
  review keeps its verdict: for another one, `retry` it.
- **Approval:** `request` it again. For one that is approved early, confirm it
  instead, as in [common cases](#common-cases).

### Common cases

- **A review asks for changes:** `accept` it with `--verdict 'changes
  requested'`. Then `retry` the reviewed task, or add a fix that depends on the
  work that it changes, not on the review. Also make the review depend on the
  fix, with `set-dependencies`. When the retried task or the fix is accepted,
  `retry` the review. Later work waits until a review with the verdict
  `approved` is accepted.
- **A new fix task makes a commit after an approval:** add it in the same way. If
  no review covers it, make the approval depend on it. When the fix and any
  review of it count, `request` the approval again, unless an early approval
  covers the change.
- **The user approves before the checks finish:** `request --early`, then
  `answer approved --by human --record REF`, which saves it as approved early.
  When everything that it depends on counts, check that the
  [early approval](../../workflow/approvals.md#early-approval) still holds, then
  `answer approved --by human --covers TEXT --record REF`. `request` links your
  posted request, or the approval's record if you had posted none. Each `answer`
  links the approval's record.
- **An early approval covers a later commit:** do not ask the user again. Once
  everything that it depends on counts, check that the
  [early approval](../../workflow/approvals.md#early-approval) still holds. If
  you have not confirmed it yet, confirm it as above. If you have, save `request`
  with the new `--covers`, then `answer approved --by human`. Nobody is asked:
  the two commands only record the change. Give both the early approval's record.
- **A commit or text that no worker made changes:**
  [renew the evidence](../../workflow/verification.md#renew-evidence). `retry`
  each task whose evidence no longer applies, and dispatch a worker. Keep the
  others, and record why in your work record. Then `request` any approval that
  covered the old revision or text, unless an early approval covers the change.
- **The user drops a task:** first, stop its worker if one runs, and record its
  `early-exit`. If the task is accepted or approved, or a review with a verdict,
  `withdraw`. Then `cancel` it, with `--record` linking where you noted the
  instruction. If other tasks depend on it, set their dependencies as the changed
  plan says.

### Saved format

The manifest's optional `dependencies` and `decisions` objects are keyed by task
ID. They hold each task's array of dependencies and its saved step.

| Field of a saved step | Content |
| --- | --- |
| `result` | `accepted`, `requested`, `requested-early`, `approved`, `approved-early`, `declined` or `cancelled` |
| `assignment_id` | The task's current attempt |
| `decided_at` | ISO 8601 time with a UTC offset |
| `relied_on` | For each dependency that counted, the SHA-256 of its saved step in canonical JSON |
| `sequence` | Only for `accepted`: the report's update number |
| `covers` | What the step covers. Not for `cancelled` |
| `verdict` | Only for a review |
| `by` | Only for an answer: `human` or `orchestrator` |
| `record` | The record's link. Needed for a request, an answer and a cancellation |
| `note` | Only for `accepted`, when given |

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
