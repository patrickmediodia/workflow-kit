# Workflow monitor viewer

Watch runs, tasks and their evidence, in a terminal viewer or as JSON. Neither
changes saved state. Use the same kit copy and state root as your writer
([setup](README.md#setup-and-use)).

**A missing run is not proof that there is none.** The viewer and the headless
readers show no runs if the state root is wrong, missing, unreadable or open to
other users, and they silently leave out a run whose saved state is damaged or
unreadable. To check a run, make sure that the writer is running, and run
`uv run --locked workflow-monitor-report show --run NAME`. `NAME` is the `--run`
name that the run was created with, not its title in the viewer. If `show` cannot
read the run, it prints the error.

## Terminal viewer (optional)

In a separate terminal, run these commands. They keep `WORKFLOW_MONITOR_ROOT` if
this terminal has it, and otherwise use the default. If your writer uses a
different folder, set the variable to that folder first.

```sh
export WORKFLOW_MONITOR_ROOT="${WORKFLOW_MONITOR_ROOT:-$HOME/.local/state/workflow-monitor}"
uv run --locked --extra ui workflow-monitor
```

### Navigation and layout

To read a task's report:

1. Select a run with Up / Down, then press Enter to focus its task table.
2. Select a task. Its report appears in Task details.
3. Press E to jump to its evidence, and read the full list there.
4. Press Home to return to the top of the report, or Shift-Tab to return to the
   task table.

Press Ctrl+Q to quit.

| Key | Action |
| --- | --- |
| Up / Down | Select a run, task or group header in the focused table |
| Enter | Focus a run's task table, toggle a group header or focus task details |
| G | Switch between Work and Workflow views |
| E | Jump to evidence for the selected task |
| Home | Return to the top of focused task details |
| Up / Down or Page Up / Page Down | Scroll focused task details |
| Left / Right | Pan wide tables |
| Tab / Shift-Tab | Cycle focus |
| R | Enter resize mode |
| Ctrl+Q | Quit |
| Ctrl+C | Show a hint on how to quit |

The task table has two views:

- **Work**, the starting view, groups tasks by parent.
- **Workflow** lists all tasks without groups.

Both follow the order of the run's task list.

Groups behave as follows:

- Completed groups start collapsed. New blockers or unfinished tasks reopen them.
- In each run, the groups that you collapsed stay collapsed until you quit.
- Your selected task stays selected through updates and view changes, even when
  its parent completes. If you switch runs, the task selection starts over.

Terminals of 118 columns or more put task details beside the runs and tasks.
Narrower terminals put them below.

To resize with the mouse, drag a divider and release it, or press Esc to cancel:

- Drag the divider between Runs and Tasks up or down.
- Drag the Task details divider left or right in wide layouts, or up or down in
  narrow ones.

To resize with the keyboard, press R. The Runs divider is selected first.

| Key | Action in resize mode |
| --- | --- |
| Up or Left | Move the selected divider up, or left if it is vertical |
| Down or Right | Move the selected divider down, or right if it is vertical |
| Tab / Shift-Tab | Switch between dividers |
| 0 | Restore automatic sizes for the current layout |
| R or Esc | Return to navigation |

The Task details divider is vertical in wide layouts.

Until you quit, the viewer keeps separate sizes for wide and narrow layouts.

### Reading reports

- A run is named after its first parent's title, with "+ N more" for other
  parents.
- Counts include all current tasks, including planned ones and ones in collapsed
  groups. A requested approval counts as blocked, an answered one as done, and a
  cancelled task only in the total.
- The handoff column shows the recorded outcome. Without one, a running task
  shows "In progress" and any other task "Unknown".
- Task details show identity, owner, progress, latest event, update time,
  handoff, blockers and evidence. They give the exact run, parent and task IDs,
  to tell apart titles that match or are cut off.
- In a run that uses kinds, dependencies or saved steps, Progress shows the
  [state](reporting.md#saved-steps-and-dependencies).
- Task details show Decision, Covers, Record and Depends on. Without a saved
  step, Decision says "Not recorded". Done means only that the worker finished,
  Accepted is the session's own check, and approvals are as the session recorded
  them.
- Parent details show the group's counts and blocked tasks.
- Summaries and details display Markdown, JSON and YAML. Links are inert, and
  images display as text.
- Elapsed time alone never changes a worker's status.

## Headless readers

These commands need no UI extra.

| Command | Output |
| --- | --- |
| `uv run --locked workflow-monitor --once` | One JSON snapshot |
| `uv run --locked workflow-monitor --headless` | A first snapshot, then one line for each change |

Each task has `kind`, `state`, `depends_on` and `decision`. `state` is `null` in
a run without states.

On Linux, send SIGUSR1 to make the terminal viewer or `--headless` reread all
state at once. Python applications can use
`workflow_kit.monitoring.backend.Monitor`. Its `scan()` and `updates()` return
immutable deltas: a snapshot of all runs, and the IDs of what changed.
