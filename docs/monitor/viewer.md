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
| Up / Down or Page Up / Page Down | Scroll focused task details |
| Left / Right | Pan wide tables |
| Tab / Shift-Tab | Cycle focus |
| R | Enter resize mode |
| Ctrl+Q | Quit |
| Ctrl+C | Display a quit hint |

The task table starts in Work mode, grouped by parent in manifest order.
Workflow mode displays a flat manifest order. Completed groups collapse
initially. New blockers or unfinished tasks reopen them. The viewer preserves
selection and explicit collapse choices per run. A selected task stays visible
when changing views or completing its parent.

Wide terminals (118+ columns) put details beside the runs and tasks. Narrow
terminals stack them vertically. Drag the divider between Runs and Tasks up
or down. Drag the Task details divider horizontally in wide layouts or
vertically in stacked layouts. Release to finish, or press Esc to cancel.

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

Counts include all current tasks, including hidden and planned ones. Details
show identity, owner, progress, event, update time, handoff, blockers and evidence.
Summaries and details support Markdown, JSON and YAML. Links are inert and
images display as text. Elapsed time alone never changes worker status.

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
