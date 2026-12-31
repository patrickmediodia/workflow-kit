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

### Upgrade a shared state root

The user does everything in this section, and "you" here means the user.

An older version, one without the `turn-on-states` command, cannot read a run
that uses a task kind, dependencies or a saved step. Its writer then refuses new
tasks in every run of the same state root. So in a state root that already has
runs, these new fields stay off until you turn them on. No agent does that. A
state root without runs starts with them on.

To see whether states are on, start the new writer, then run this. They are on
if it lists the file.

```sh
ls "${WORKFLOW_MONITOR_ROOT:-$HOME/.local/state/workflow-monitor}/.states-on"
```

Follow these steps once. Replace `TAG` and `SHA` with those of the release.
Steps 1 to 7 can be undone without any loss.

1. **Pause.** Let no session in any project record. If a session kept an unsaved
   update, finish it first with the command that it printed.

   *Confirm:* each session says that nothing is pending.
2. **Stop the old writer** with Ctrl+C in its terminal. Note which copy of
   Workflow Kit it ran from, for the way back.

   *Confirm:* this prints `stopped`. A writer of another folder does not matter.

   ```sh
   flock -n "${WORKFLOW_MONITOR_ROOT:-$HOME/.local/state/workflow-monitor}" true && echo stopped
   ```

3. **Copy the state folder.** If you set `WORKFLOW_MONITOR_ROOT`, use that
   folder instead, here and in the way back.

   ```sh
   cd ~/.local/state && cp -a workflow-monitor workflow-monitor-before
   ls workflow-monitor/*/state.json | wc -l
   ls workflow-monitor-before/*/state.json | wc -l
   ```

   If `workflow-monitor-before` exists already, use another name here and in the
   way back.

   *Confirm:* the two numbers are the same. Write the number down.
4. **Get the new version** in a new folder, and update the command.

   ```sh
   git clone https://github.com/patrickmediodia/workflow-kit.git ~/workflow-kit-TAG
   cd ~/workflow-kit-TAG && git checkout --detach SHA && git rev-parse HEAD
   uv python install 3.14 && uv sync --locked
   uv tool install --reinstall --python 3.14 ~/workflow-kit-TAG
   workflow-kit --version
   ```

   *Confirm:* the full `SHA`, then the new version.
5. **Upgrade each project** that shares the folder, on every branch and worktree
   where you still start sessions. From its root:

   ```sh
   workflow-kit status
   workflow-kit use TAG --approved-commit SHA
   workflow-kit use TAG --approved-commit SHA --apply
   workflow-kit status
   ```

   *Confirm:* the first `status` shows no local edits, the preview shows only
   what you expect, and the last `status` shows `TAG`. Then review and commit it
   as that project requires. Without the manager,
   [upgrade by hand](../setup/standalone.md#upgrade-or-roll-back).
6. **Start the new writer** and leave it running.

   ```sh
   cd ~/workflow-kit-TAG && uv run --locked workflow-monitor-report serve
   ```

   *Confirm:* it prints `{"ready": true}`.
7. **Check your runs** in another terminal.

   ```sh
   cd ~/workflow-kit-TAG
   uv run --locked workflow-monitor --once | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["runs"]))'
   ```

   *Confirm:* the number from step 3, or higher. If it is lower, stop and go
   back.
8. **Turn states on** in step 7's terminal, only when step 5 is done for every
   project.

   ```sh
   uv run --locked workflow-monitor-report turn-on-states
   ```

   *Confirm:* it prints "States are on" and your folder. Start sessions again,
   each from the new version.

**Before step 8,** nobody runs `turn-on-states`, and no project is told that it
can use states. During steps 6 to 8, a project that still has the older version
may record, because states are still off. **After step 8,** never start an older
writer on this folder. If it happens, no run is damaged, but new tasks are
refused: stop that writer and start the new one. While the new writer runs, a
forgotten project can still record its own runs, but cannot read or change a run
that uses the new fields.

**The way back**

1. Pause every session, as in step 1 above, and stop the new writer.
2. In each project that you upgraded, run `workflow-kit rollback --apply`, or
   [roll back by hand](../setup/standalone.md#upgrade-or-roll-back). Then review
   and commit it as in step 5.

   *Confirm:* `workflow-kit status` shows the old release.
3. If you updated the command in step 4,
   [install the old one](../setup/README.md#update-the-command) again.
4. If states were ever on in this folder, swap the folders. That is after step
   8, or in a folder that started with states on. If `workflow-monitor-new`
   exists already, use another name for it. Without a copy, run only the `mv`,
   and the old writer starts an empty folder.

   ```sh
   cd ~/.local/state && mv workflow-monitor workflow-monitor-new && cp -a workflow-monitor-before workflow-monitor
   ```

5. Start the old writer: in the old copy, run
   `uv run --locked workflow-monitor-report serve`.

   *Confirm:* it prints `{"ready": true}`, and step 7's count, run in the old
   copy, is the number from step 3, or higher before step 8. Without a copy, it
   is 0.

After a swap, runs recorded since the copy stay in `workflow-monitor-new`, which
only the new version opens. Each session adds its work under way again with
`create` and `add`.
Keep `workflow-monitor-before` until you are sure. It holds private text, like
the original.

## Host dispatch and reporting

You, the orchestrator, record the run. Workers never do. Name the run and task,
and the commands look up the IDs and numbers. From the Workflow Kit checkout or
archive that matches your guidance, run
`uv run --locked workflow-monitor-report COMMAND --help` for the options.

Keep in a durable private work record each worker's session, role, settings and
assigned criteria, its original reply with any secret removed, the verdict, the
result and evidence for each criterion, your acceptance and human decisions. A
saved step is only a pointer to that record. A review needs a verdict even
without assigned criteria, and is approved only if every criterion passes.

1. **Before every dispatch**, including planning and manual work, save and
   confirm the task:
   1. Add every task you know of, with `create` for a new run or `add`, and add
      more as work becomes known. Give descriptive titles, because the monitor
      names the run after its first parent. Save only what the plan says:
      - Add each review with `--kind review`.
      - Add each approval that a human must give with
        `--kind approval --owner human`.
      - Give each task the dependencies that the plan lists, with one
        `--depends-on` for each. If the plan changes them, run
        `set-dependencies` with the full new list.
   2. For another attempt or a new owner, run `retry`. Before you `retry` a
      started task, record its handoff or early exit, if you have not.
   3. Run `show --task`. It must confirm that the writer is running and the task
      is saved. If the task has dependencies, it must also say that it is ready.
      Otherwise, do not dispatch.
   4. Write the worker's session, as the host reports it, its role, settings and
      criteria in your work record. Then deliver the brief.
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
   yourself. Then run `accept` with the update number that you checked. Do not
   retry the task meanwhile.
5. **For an approval:**
   1. When you ask, save `request` with what it covers.
   2. When the human answers, record the approval where
      [approvals](../../workflow/approvals.md#recorded-approvals) says.
   3. Save `answer`, and link that record.

If a commit or text that was accepted or approved changes, `retry` the task that
made it. Then check or ask again for everything that shows as out of date. For a
commit from a new fix task, a change that no worker made, or a commit that an
early approval covers, follow [common cases](reporting.md#common-cases) instead.

The [saved steps reference](reporting.md#saved-steps-and-dependencies) lists
what each command needs, and what to do for a review that asks for changes, an
early approval, a dropped task or work that is out of date.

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
  because a wrong name can also be a valid one. To correct the wrong task, use
  the first case below that fits. A case names the wrong command, or the state
  that the task had before it. Note the correction in your work record, then
  record the right task.
  - **Wrong `accept`, `request`, `answer` or `cancel`:** run `withdraw`. It
    leaves no saved step, so save again any earlier one that was right.
  - **Wrong `retry`:** if it changed the kind, ask the user to drop the task,
    then add another. Otherwise, if it changed the owner, `retry` with the old
    `--owner`. If the task had a handoff or early exit, record `start` and that
    event from the original reply. If it had a saved step, save that again.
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
- A saved approval is only a pointer to its record. Never save one that the
  human did not give.
- Run `cancel` only when the user told you to drop the task.
- `withdraw` an acceptance only to correct a wrong save. To change a review's
  verdict, `retry` the review.
- If a command says that states are off, record without the new options and
  steps, and keep acceptance and approvals in your work record. Before you
  accept there, run `show --task` again: the attempt and update number must be
  the same. Only the user runs `turn-on-states`.
- Write summaries yourself. Pass long or copied text as
  `--details="$(cat FILE)"`, and put other values in single quotes.

## Recovery and rollback

### When publication fails

1. Recover the writer. If it stopped, restart it.
2. Reconcile the exact [pending request](#host-dispatch-and-reporting) before
   you dispatch, accept or record anything else in that run.

Do not discard the pending request, or raise its sequence number, to get past an
unconfirmed save. If the error is `Cannot check run ...`, the run that it names
has [bad saved state](#when-saved-state-is-missing-or-bad). But if `show` on that
run says `Writer did not confirm: Unexpected or missing record fields`, the run
is good and the running writer is older than your tools. Ask the user to stop it
and start the new one.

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

1. If the new revision has `turn-on-states` and the old one does not, the user
   follows [upgrade a shared state root](#upgrade-a-shared-state-root).
2. [Start the writer](#start-the-writer) from a copy that matches the revision
   that you adopt or switch to. If you are switching revisions, first reconcile
   pending publication with the current copy and
   [stop its writer](#stop-the-writer).
3. Reconcile prior records, worker bindings, revisions, evidence and approvals.
   Preserve the original history, and use a fresh state root and new IDs for
   history that you cannot verify.
4. Renew evidence as
   [evidence renewal](../../workflow/verification.md#renew-evidence) says.
5. Before you dispatch or recheck, save the task list and confirm it with `show`.
6. Withhold acceptance and dependent work until the saved handoffs and evidence
   are verified.

Record actual events as they occur. Never invent historical events.

With the manager, see also
[version changes](../setup/manager.md#version-changes).

### Roll back

To return to a revision without `turn-on-states`, follow
[the way back](#upgrade-a-shared-state-root) instead of steps 2 and 3 below.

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
