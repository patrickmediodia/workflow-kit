# Share progress as a web page

Follow chosen runs from a phone or a computer: what needs you, what is running
and what is done.

## Share runs

In a Claude Code session,
[install the skill](../setup/integrations.md#optional-progress-sharing-skill),
invoke `/share-progress` and name the runs. The session gives you the link of a
private page, and updates it until you tell it to stop or the session ends. In a
new session, invoke the skill again, and give the link to keep using it.

Claude Code publishes the page as an artifact, which needs
[v2.1.281 or later and a claude.ai sign-in](https://code.claude.com/docs/en/artifacts)
with a Pro, Max, Ultra, Team or Enterprise plan. The host may ask before it
publishes, so an update can wait for you.

## What leaves your computer

Only the runs that you name, and of those:

- titles of runs and tasks
- each task's status and last report time
- summaries and blockers
- a short key for each run and task, used in its address

Task details, evidence, owners and saved IDs stay on your computer. The session
reads the data before each publish, but no check can find every secret written
in a title, summary or blocker. To remove a page, delete it from your Claude
artifacts list. You cannot prove that no copy remains.

## What the page shows

- Every blocked task in the shared runs under "Needs you", including workers
  that stopped early and tasks that you cancelled.
- Each run's done count and tasks by status. "Done" means only that the worker
  finished. Nothing on the page is acceptance or approval.
- How old its data is. It is not live: it changes only when the session
  publishes again. After 30 minutes, it says that work may have moved on.

It does not show that the session is waiting for your approval, unless a task is
blocked on it.

## Export without publishing

From the Workflow Kit checkout, with the same state root as your writer
([setup](README.md#setup-and-use)):

```sh
uv run --locked workflow-monitor --export FOLDER --run NAME
```

`NAME` is the name that the run was created with. Repeat `--run` to export more
runs, in the order to show them. The command writes the page files and
`data.json` to `FOLDER` and prints each path. It never changes saved runs.

`FOLDER` must be:

- new, empty or an earlier export
- open only to you
- outside Git checkouts and the state root
- given by a path without links

If an upgrade removed a page file, use a new folder. The command fails and writes
nothing if a run is unknown or unreadable.

The page loads its data over HTTP, so opening `index.html` as a file shows no
runs.
