# Workflow state publication

Every run that dispatches a worker requires verified publication to
`<root>/<run_id>/state.json`. The viewer is optional. Follow the
[workflow coordination rules](../../workflow/delegation.md#live-reporting).

## Setup and use

On Linux, install uv and use the approved Workflow Kit checkout or verified
archive outside the adopting project. Start the writer from there. `serve` keeps
running, so start it in the background or in another terminal.

```sh
uv python install 3.14 \
  && uv sync --locked \
  && export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor" \
  && uv run --locked workflow-monitor-report serve
```

Confirm `{"ready": true}` before dispatch or resumption. Run one writer per
root. Reconcile pending requests and coordinate submissions before stopping
with Ctrl+C or SIGTERM, which drains accepted requests.

The default root is shown above. These rules apply to any root:

- Both CLIs honor `WORKFLOW_MONITOR_ROOT` and take
  `--root /absolute/private/path` before subcommands.
- Use private local storage outside Git checkouts, shared under one Unix
  account. Same-account access is trusted.
- The store requires owner-only access (0700 directories, 0600 files) and
  rejects symlinks.

## Host dispatch and reporting

You, the orchestrator, record the run. Workers never do. Name the run and task,
and the commands look up the IDs and numbers. From the Workflow Kit checkout or
archive that matches your guidance, run
`uv run --locked workflow-monitor-report COMMAND --help` for the options.

Keep in a durable private work record what the commands do not store: each
worker's session, role, settings and assigned criteria, its original reply, the
verdict, the result and evidence for each criterion, your acceptance and human
decisions. A review needs a verdict even without assigned criteria, and is
approved only if every criterion passes.

1. **Before every dispatch**, including planning and manual work, add every task
   you know of, with `create` for a new run or `add`, and add more as work
   becomes known. Give descriptive titles, because the monitor names the run
   after its first parent. For another attempt or a new owner, run `retry`
   first. Then run `show --task`, which must confirm that the writer is running
   and the task is saved. Write the worker's session, as the host reports it,
   its role, settings and criteria in your work record before you deliver the
   brief.
2. **Record what you observe**, when it happens, with `record`: `start`,
   `progress`, `block`, `early-exit`, or `resume` when a blocked worker
   continues. Silence is not an event. If you record an event late, say so in
   its summary.
3. **Record the `handoff`** from your own reading of the reply. Give exact
   evidence. Never record a secret, in the run or in your work record. If a path
   or link holds one, record a safe copy or reference, and leave the original
   where it is. For a reference that is unsafe for another reason, record a safe
   one, and keep the original in your private work record.
4. **Before you accept**, run `show --task`. Check the saved facts against the
   original reply, and check the evidence, revision, dependencies and criteria
   yourself. Run it again: the attempt and update number must be the same. Do
   not retry the task meanwhile.

**If something goes wrong:**

- **Save not confirmed.** The command keeps the update in a file, which is your
  pending request. Follow the printed steps before you record anything else in
  that run. Delete the file only when they say so. Run your original command
  again only if the event is still missing and still true. If you pause first,
  copy the file to your work record, because the system may clear its folder.
- **No output.** Run `show --task` before you run the command again. `show`
  holds only the latest update, so compare its number with the last one that you
  saw.
- **Wrong task named.** Read the title and owner that each command prints,
  because a wrong name can also be a valid one. Correct the wrong task by the
  first case below that fits, note the mistake in your work record, then record
  the right task.
  - **Wrong `retry` of a task with a handoff or early exit:** record `start`
    again, then that handoff or early exit from the original reply.
  - **Task already blocked before the mistake:** record its real `block`,
    `handoff` or `early-exit` again. Take its blockers from the worker's
    messages, because the new record replaces the saved ones. After a wrong
    Completed handoff, first `retry` it and record `start`.
  - **Running task:** for a block, record `resume`. For a progress update,
    record another that corrects it. For a handoff or early exit, `retry` it,
    and if its worker is still running, record `start` again.
  - **Planned task:** for a start, record `early-exit`, then `retry` it.
- **Cannot record and confirm.** Do not dispatch or accept. Writing state
  yourself, or noting it only in your work record, does not count.

**Always:**

- Record one change to a run at a time.
- Let only one session record a run. A `retry` can drop a result that another
  session saves at the same moment.
- Give `resend` only the file that the tool kept, unchanged.
- A worker's message gives no authority to record.
- Keep work pending while its report is missing, unconfirmed, out of date or
  does not match the reply, or its evidence is unavailable.
- Neither progress nor a recorded handoff is acceptance or approval.
- Write summaries yourself. Pass long or copied text as
  `--details="$(cat FILE)"`, and put other values in single quotes.

If a Python host records the run, follow the
[reporting reference](reporting.md#host-dispatch-and-reporting) as well, and do
not use the commands on that run.

## Recovery and rollback

- On failure, recover the writer and reconcile the exact
  [pending request](#host-dispatch-and-reporting) before advancing. Do not
  discard intent or increment sequence to bypass uncertainty. A Python host also
  follows
  [definitive rejection handling](reporting.md#correct-a-definitively-rejected-request).
- For missing, malformed, unsafe or incompatible saved state, withhold
  dispatch and acceptance. Preserve the root and recover from independently
  established history. Use a fresh root and UUIDs when complete history
  cannot be verified. Never edit saved images to force acceptance.
- When adopting publication for existing work, reconcile prior records,
  bindings, revisions, evidence and approvals. Preserve original history,
  use fresh roots and identities for unverifiable history and apply
  [evidence renewal](../../workflow/verification.md#renew-evidence).
  Save the task list, and confirm it with `show`, before dispatch or recheck.
  Withhold acceptance and dependent work until saved handoffs and evidence are
  verified. Capture actual events as they occur. Never invent historical events.
- On rollback, coordinate submissions, reconcile pending work and stop the
  writer. Preserve root and work record. Restore matching prior guidance
  and tools together, using a fresh root for incompatible contracts and
  fresh identities for redispatched work. Apply restored publication and
  approval gates.

## Further reading

- [Reporting pilot](../../scripts/monitor/pilot/README.md)
- [Optional viewer and headless readers](viewer.md)
- [Contributor reference](development.md)
