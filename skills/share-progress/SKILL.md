---
name: share-progress
description: Publish chosen Workflow Kit runs as a private progress page, and keep it updated for the rest of the session. Invoke explicitly to share the progress of named runs.
disable-model-invocation: true
---

# Share progress

Publish the runs that the user chooses as a page that only the user can open,
and keep it updated until the session ends.

`docs/monitor/README.md` is in the separate Workflow Kit checkout.

## Limits

- Share only the runs that the user named when they invoked this skill. If they
  named none, share this session's run. If neither is clear, ask. Never add
  another run without asking.
- Publish only a private page, with the host's own tool for that. If the host
  cannot publish a page that is private to the user, or you cannot tell that it
  would be, say why and stop.
- Do not change or work around a permission, or a publish that the host refuses.
- Publishing approves nothing and grants no permission.

## 1. Export

1. The first time, pick a new folder inside the temporary folder that the host
   gives this session, outside the project. Use the same folder for later
   updates. If the host gives no temporary folder, or cannot publish from it,
   say so and stop. Do not use the project instead.
2. From the Workflow Kit checkout that records this session's runs, run the
   export. `NAME` is the name that the run was created with. Repeat `--run` for
   each run. Give the folder's absolute path, with no links in it. If the writer
   uses another state root, add `--root`, as `docs/monitor/README.md` says.

   ```sh
   uv run --locked workflow-monitor --export FOLDER --run NAME
   ```

3. If the command fails, publish nothing from it. Do what its message says, and
   ask the user before you change which runs you share.
4. Read `data.json` in the folder. If it holds a secret, or something that the
   user may not want hosted, publish nothing and ask.

The command prints the path of each file to publish.

## 2. Publish

1. If the user gives, or your work record holds, the link of an earlier page
   for these runs,
   [check who can open it](#check-who-can-open-the-page), and publish to it.
   Otherwise, create a new page.
2. Publish every file that the command printed, each under its file name, with
   `index.html` as the page.
3. Note the Workflow Kit checkout's revision (`git rev-parse HEAD`) in your
   private work record.
4. [Check who can open the page](#check-who-can-open-the-page).
5. Keep the link in your private work record.
6. Give the user the link.
7. Tell them that the page shows the runs as of the last update, and that you
   will update it until the session ends or they say to stop.

If this first publish fails, say why and stop.

## 3. Update

For the rest of the session, update the page without another request. Update it
after you record a dispatch, block, handoff or early exit, or save or withdraw a
step, and before you ask the user for a decision. Send one update for events or
steps that happen together.

1. [Export](#1-export) again, with the same runs, and read `data.json`.
2. [Check who can open the page](#check-who-can-open-the-page).
3. Publish `data.json` alone to the same link. Publish every file instead if the
   Workflow Kit checkout has moved to another revision since you last sent them
   all, and then note the new revision.

If an update fails, say so in one line and continue the run's work. Update
again at the next of the events above.

## Check who can open the page

Use what the host's tool reports about the page's sharing. If anyone but the
user can open it, or you cannot tell, publish nothing more. Say why, and ask.
Publish again only when the page is private to the user.

## Stop

Stop updating when the user says so or the session ends. A new session shares
nothing until the user invokes this skill again. It can then use the saved link.
