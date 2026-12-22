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
| Up, Down | Select run or task, scroll focused details |
| Enter | Focus tasks from runs, toggle parent, focus task details |
| G | Toggle Work (grouped) and Workflow (flat manifest order) |
| E | Jump to evidence for the selected task |
| Home | Return to the top of focused details |
| Page Up/Down | Scroll details |
| Left/Right | Pan tables |
| Tab/Shift-Tab | Cycle focus |
| R | Start keyboard resizing, arrows adjust Runs divider, Tab switches divider, 0 resets sizing, Esc exits |
| Ctrl+Q | Quit |

Completed groups collapse initially. New blockers or unfinished tasks reopen
them. The viewer preserves selection and explicit collapse choices per run.

Wide terminals (118+ columns) put details beside the runs and tasks. Narrow
terminals stack them vertically. Drag dividers to resize, release to finish,
or press Esc to cancel. Sizes persist per layout during the session.

### Reading reports

Runs display the first parent's title, with "+ N more" for additional
parents. Tasks display their titles in both views. Details retain the exact
run, parent and task IDs to distinguish duplicate or clipped titles.

Counts include all current tasks, including hidden and planned ones. A running
task without a handoff displays "In progress". Actual handoff outcomes take
precedence, and other missing outcomes display "Unknown".

Task details show identity, owner, progress, event, update time, handoff,
blockers and evidence. The evidence count appears below Handoff. Select a
task and press E to read the full evidence list in the details pane.
Press Home to return to the report, or Shift-Tab to return to the task
table. Parent details show group counts and blocked tasks. Summaries and details support
Markdown, JSON and YAML. Links are inert and images display as text. Elapsed
time alone never changes worker status.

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
