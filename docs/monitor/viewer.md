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
