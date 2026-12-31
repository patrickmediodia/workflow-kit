# Workflow state publication

[Start the writer](#setup-and-use) that saves a run's state,
[record each worker](#host-dispatch-and-reporting), and
[recover or roll back](#recovery-and-rollback) when something fails.

**Publication** means saving a run's state through the **writer**, one running
process. The **state root** (`<root>`) is the private folder that holds the saved
runs.

Before you dispatch a worker, the writer must confirm that the run is saved in
`<root>/<run_id>/state.json`. The viewer is optional. Follow the
[workflow coordination rules](../../workflow/delegation.md#live-reporting).

## Setup and use

### Start the writer

1. On Linux, install uv.
2. Get a Workflow Kit checkout or verified archive of the revision that your
   guidance comes from, and keep it outside the adopting project. With the
   manager, `workflow-kit status` shows that revision's commit. See
   [how to make one](../setup/README.md#install-the-command), steps 1 and 2, and
   use that revision's commit in them.
   To change revisions, first see
   [switch revisions](#adopt-publication-or-switch-revisions).
3. From that copy, start the writer. `serve` keeps running, so start it in the
   background or in another terminal.

   ```sh
   uv python install 3.14 \
     && uv sync --locked \
     && export WORKFLOW_MONITOR_ROOT="${WORKFLOW_MONITOR_ROOT:-$HOME/.local/state/workflow-monitor}" \
     && uv run --locked workflow-monitor-report serve
   ```

4. Before you dispatch or resume work, confirm that `serve` has printed
   `{"ready": true}` in its terminal or background output.

Run one writer per state root.

### Stop the writer

1. Stop recording in every session that uses this state root.
2. Reconcile pending requests.
3. Press Ctrl+C or send SIGTERM. The writer saves the requests that it accepted,
   then exits.

### State root

The [start command](#start-the-writer) keeps a `WORKFLOW_MONITOR_ROOT` that you
have set, and otherwise uses the default, `~/.local/state/workflow-monitor`.
These rules apply to any state root:

- To use another folder, set `WORKFLOW_MONITOR_ROOT`, or pass
  `--root /absolute/private/path`. The writer, the recording commands and the
  viewer all accept both. With `workflow-monitor-report`, put `--root` before
  the subcommand.
- Use private local storage outside Git checkouts. All processes that share it
  must run as one Unix account. Anything that runs under that account is
  trusted.
- Only the owner may have access: mode 0700 for folders and 0600 for files.
  Symlinks are rejected.

## Host dispatch and reporting

You, the orchestrator, record the run. Workers never do. Name the run and task,
and the commands look up the IDs and numbers. From the Workflow Kit checkout or
archive that matches your guidance, run
`uv run --locked workflow-monitor-report COMMAND --help` for the options.

Keep in a durable private work record what the commands do not store: each
worker's session, role, settings and assigned criteria, its original reply with
any secret removed, the verdict, the result and evidence for each criterion,
your acceptance and human decisions. A review needs a verdict even without
assigned criteria, and is approved only if every criterion passes.

1. **Before every dispatch**, including planning and manual work, add every task
   you know of, with `create` for a new run or `add`, and add more as work
   becomes known. Give descriptive titles, because the monitor names the run
   after its first parent. For another attempt or a new owner, run `retry`
   first. Before you `retry` a started task, record its handoff or early exit,
   if you have not. Then run `show --task`, which must confirm that the writer is
   running and the task is saved. Write the worker's session, as the host reports
   it, its role, settings and criteria in your work record before you deliver
   the brief.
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

- **Save not confirmed.** The command keeps the update in a file, your pending
  request. Follow the printed steps before you record anything else in that run.
  Delete the file only when the tool says so. `Refused for good` needs no file:
  record only what is still missing and true. If you pause first, copy the file
  to your work record, because the system may clear its folder.
- **No output.** Run `show --task` before you run the command again. `show`
  holds only the latest update, so compare its number with the last one that you
  saw.
- **Wrong task named.** Read the title and owner that each command prints,
  because a wrong name can also be a valid one. Correct the wrong task by the
  first case that fits its state before the mistake, note it in your work
  record, then record the right task.
  - **Wrong `retry`:** if it changed the owner, `retry` with the old `--owner`.
    If the task had a handoff or early exit, record `start` and that event from
    the original reply.
  - **Blocked task:** record its real `block`, `handoff` or `early-exit` again,
    with all its blockers, evidence and details from the worker's messages,
    because the new record replaces the saved ones. After a wrong Completed
    handoff, first `retry` it and record `start`.
  - **Running task:** for a block, record `resume`. For a progress update,
    record a corrected one. For a handoff or early exit, `retry` it, and if its
    worker is still running, record `start` again.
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

## Recovery and rollback

### When publication fails

1. Recover the writer. If it stopped, restart it.
2. Reconcile the exact [pending request](#host-dispatch-and-reporting) before
   you dispatch, accept or record anything else in that run.

Do not discard the pending request, or raise its sequence number, to get past an
unconfirmed save. If the error is `Cannot check run ...`, the run that it names
has [bad saved state](#when-saved-state-is-missing-or-bad).

### When saved state is missing or bad

This covers state that is missing, malformed, unsafe (for example, it breaks a
[state root rule](#state-root)) or incompatible (your tools do not accept it).
`show --run NAME` reports the error.

One bad run also blocks new tasks in every other run of the same state root,
new runs included. There, `create`, `add` and `retry` fail with
`Cannot check run ...` and keep the update in a file, your pending request.
`resend` of that file also fails while the run stays bad.

1. Withhold dispatch and acceptance.
2. Preserve the state root.
3. Recover the history from sources other than the bad state, such as your work
   record. If you cannot verify the complete history, use a fresh state root and
   new IDs. `create` and `add` make a new ID (UUID) for each attempt.

Never edit saved state files to force acceptance.

### Adopt publication or switch revisions

Follow these steps when you start publishing for existing work, or move to
another Workflow Kit revision.

1. [Start the writer](#start-the-writer) from a copy that matches the revision
   that you adopt or switch to. If you are switching revisions, first reconcile
   pending publication with the current copy and
   [stop its writer](#stop-the-writer).
2. Reconcile prior records, worker bindings, revisions, evidence and approvals.
   Preserve the original history, and use a fresh state root and new IDs for
   history that you cannot verify.
3. Renew evidence as
   [evidence renewal](../../workflow/verification.md#renew-evidence) says.
4. Before you dispatch or recheck, save the task list and confirm it with `show`.
5. Withhold acceptance and dependent work until the saved handoffs and evidence
   are verified.

Record actual events as they occur. Never invent historical events.

With the manager, see also
[version changes](../setup/manager.md#version-changes).

### Roll back

1. Coordinate submissions, reconcile pending work and stop the writer.
2. Preserve the state root and your work record.
3. Restore the matching prior guidance and tools together. Use a fresh state root
   if the restored guidance or tools cannot use the saved state, and new IDs for
   work that you dispatch again.
4. Follow the publication and approval rules of the restored guidance.

## Further reading

- [Optional viewer and headless readers](viewer.md)
- [Share progress as a private web page](sharing.md)
- [Contributor reference](development.md)
