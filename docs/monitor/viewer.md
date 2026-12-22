# Workflow monitor viewer

The viewer and headless readers consume saved state independently of the
[required publication procedure](../monitor.md). Use the same private state root
as the writer, with the matching Workflow Kit checkout or archive.

## Terminal viewer (optional)

Install the optional UI extra and start the viewer in a separate terminal.

```sh
export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor"
uv run --locked --extra ui workflow-monitor
```

### Navigation and layout

Use arrows to select a run, Enter to focus its task table, and arrows to select
a task or group. Enter toggles a group or focuses task details. G switches
between Work (grouped by parent) and Workflow (flat manifest order). Parents
show completed and total counts, with blockers in details. Completed parents
start collapsed. Selection starts at the first visible task or first parent
when all are done. Explicit collapse choices stay in memory per run.
New blockers (including after run recovery), retries or new unfinished
tasks reopen parents. Selection remains visible across view and completion
changes. Temporary expansion ends when selection leaves the parent.

Up, Down or Page Up/Down scroll details, Left/Right pan tables, Tab/Shift-Tab
cycle focus, Ctrl+Q exits and Ctrl+C shows a quit hint. The navigation bar is
always visible and a border marks focus.

At 118 columns or more, runs and tasks stack on the left and details fill
the right. Narrower terminals stack all three. Drag the Runs/Tasks divider
vertically and the details divider horizontally (wide) or vertically (stacked).
Release to finish or Esc to cancel. Keyboard resizing uses R, arrows for the
Runs divider, Tab for the details divider, 0 for automatic sizing and Esc
to exit. Sizes persist per layout for the session. Small terminals constrain
resizing or hide dividers. Terminal resizing ends a drag but retains selection.
Columns adapt to available width and details retain full identities.

### Reading reports

Run counts include all current tasks (planned, running, blocked and done),
including hidden tasks and tasks without reports. Details show identity,
progress, handoff, owner, assignment, last update and event. Running tasks
show a gear alongside the label. Summaries and details render Markdown with
highlighted fenced code. Complete JSON retains literal contents with indented
objects and arrays. Malformed JSON-shaped snippets retain literal source.
Recognizable block YAML retains comments and structure, and fenced YAML is
highlighted. A top-level Markdown heading takes precedence over bare YAML.
An initial YAML document marker or directive takes precedence over headings.
Links are inert and images display as text. Tables, block quotes and narrative
that cannot safely render fall back to wrapped literal source. Blockers and
evidence display as separate literal lists with explicit empty states.

The last update shows the saved timestamp and age in five-second ranges during
the first minute, then whole minutes or hours. Tasks without matching reports
have planned progress and unknown report details. Elapsed time alone never
changes a quiet worker's status.

## Headless readers

Headless readers use the base installation without Textual.

```sh
uv run --locked workflow-monitor --once
uv run --locked workflow-monitor --headless
```

`--once` emits one JSON snapshot (run IDs, manifest revisions, counts, ordered
tasks and parents). `--headless` emits an initial snapshot and one line per
state change. Python applications can use `workflow_kit.monitoring.backend.Monitor`
for immutable snapshots and changed run, task and parent identities without
the UI. It scans at startup, coalesces directory events (50 ms step and
debounce), reconciles every five seconds, reuses validated images based on
fresh metadata and retries failed reads. SIGUSR1 requests immediate full
reconciliation in both viewer and headless processes on Linux.
