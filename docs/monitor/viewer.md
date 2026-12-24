# Workflow monitor viewer

Readers use the matching checkout or archive and private state root from the
[publication procedure](../monitor.md).

## Terminal viewer (optional)

Run in a separate terminal.

```sh
export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor"
uv run --locked --extra ui workflow-monitor
```

### Navigation and layout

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
| Ctrl+C | Display a quit hint |

The task table has two modes:

- **Work.** The table starts in this mode, grouped by parent in manifest order.
- **Workflow.** Displays a flat manifest order.

Groups and selection behave as follows:

- Completed groups collapse initially. New blockers or unfinished tasks reopen
  them.
- The viewer preserves selection and explicit collapse choices per run.
- A selected task stays visible when changing views or completing its parent.

The layout depends on the terminal width:

- Wide terminals (118+ columns) put details beside the runs and tasks.
- Narrow terminals stack them vertically.

To resize an area:

- Drag the divider between Runs and Tasks up or down.
- Drag the Task details divider horizontally in wide layouts or vertically in
  stacked layouts.

Release to finish, or press Esc to cancel.

Resize mode starts with the Runs divider selected.

| Key | Action in resize mode |
| --- | --- |
| Up / Down | Move the selected Runs divider or stacked Task details divider |
| Left / Right | Move the selected Task details divider in wide layouts |
| Tab / Shift-Tab | Switch between dividers |
| 0 | Restore automatic sizes for the current layout |
| Esc | Return to navigation |

Sizes persist separately for wide and stacked layouts during the session.

### Reading reports

Runs display the first parent's title, with "+ N more" for additional
parents. Tasks display their titles in both views. Details retain the exact
run, parent and task IDs to distinguish duplicate or clipped titles.

Counts include all current tasks, including hidden and planned ones. A running
task without a handoff displays "In progress". Actual handoff outcomes take
precedence, and other missing outcomes display "Unknown".

Task details show identity, owner, progress, event, update time, handoff,
blockers and evidence. The evidence count appears below Handoff.

In task details:

- To read the full evidence list in the details pane, select a task and press E.
- To return to the report, press Home.
- To return to the task table, press Shift-Tab.

Parent details show group counts and blocked tasks. Summaries and details
support Markdown, JSON and YAML. Links are inert and images display as text.
Elapsed time alone never changes worker status.

## Headless readers

The base installation supports these commands without Textual.

```sh
uv run --locked workflow-monitor --once
uv run --locked workflow-monitor --headless
```

`--once` emits a JSON snapshot. `--headless` emits an initial snapshot and
one line per change. Applications can use
`workflow_kit.monitoring.backend.Monitor` for immutable snapshots and deltas.
SIGUSR1 requests immediate full reconciliation in both reader modes on Linux.
