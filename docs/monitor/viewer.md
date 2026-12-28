# Workflow monitor viewer

Watch runs, tasks and their evidence, in a terminal viewer or as JSON. Both only
read. Use the checkout or archive and the private state root from the
[publication procedure](README.md), and run the commands from that copy.

## Terminal viewer (optional)

In a separate terminal, run these commands. If your writer uses another state
root, set that one.

```sh
export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor"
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

- **Work**, the starting view, groups tasks by parent, in the order of the run's
  task list (its manifest).
- **Workflow** lists all tasks in manifest order, without groups.

Groups behave as follows:

- Completed groups start collapsed. New blockers or unfinished tasks reopen them.
- The viewer keeps your selection, and the groups that you collapsed, for each
  run.
- A selected task stays visible when you change views or its parent completes.

Terminals of 118 columns or more put task details beside the runs and tasks.
Narrower terminals put them below.

To resize with the mouse, drag a divider and release it, or press Esc to cancel:

- Drag the divider between Runs and Tasks up or down.
- Drag the Task details divider left or right in wide layouts, or up or down in
  narrow ones.

To resize with the keyboard, press R. The Runs divider is selected first.

| Key | Action in resize mode |
| --- | --- |
| Up / Down | Move the Runs divider, or the Task details divider in narrow layouts |
| Left / Right | Move the Task details divider in wide layouts |
| Tab / Shift-Tab | Switch between dividers |
| 0 | Restore automatic sizes for the current layout |
| Esc | Return to navigation |

Until you quit, the viewer keeps separate sizes for wide and narrow layouts.

### Reading reports

- A run is named after its first parent's title, with "+ N more" for other
  parents.
- Tasks show their titles. Task details give the exact run, parent and task IDs,
  to tell apart titles that match or are cut off.
- Counts include all current tasks, including planned ones and ones in collapsed
  groups.
- The handoff column shows the recorded outcome. Without one, a running task
  shows "In progress" and any other task "Unknown".
- Task details show identity, owner, progress, latest event, update time,
  handoff, blockers and evidence. The evidence count is below Handoff.
- Acceptance, Review and Human approval always show "unknown", because the run
  state does not record them.
- Parent details show the group's counts and blocked tasks.
- Summaries and details display Markdown, JSON and YAML. Links are inert, and
  images display as text.
- Elapsed time alone never changes a worker's status.

## Headless readers

Get runs as JSON. These commands need no UI extra (Textual).

| Command | Output |
| --- | --- |
| `uv run --locked workflow-monitor --once` | One JSON snapshot |
| `uv run --locked workflow-monitor --headless` | A first snapshot, then one line for each change |

On Linux, send SIGUSR1 to make the terminal viewer or `--headless` reread all
state at once. Python applications can use
`workflow_kit.monitoring.backend.Monitor` for immutable snapshots and deltas.
