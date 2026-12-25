---
name: pause-work
description: Save the state of one piece of Workflow Kit work so that a later session can continue it. Invoke explicitly when stopping work for now.
disable-model-invocation: true
---

# Pause work

Save what a new session needs to continue, check that it arrived, then stop.

Pause the work this session is running, or the work the user names. If that
could mean several pieces of work, ask. If there is none, say so and stop.

Tickets that share a parent issue are one piece of work. Name the parent issue
in the record, and keep each ticket's state on that issue, under "Where to
resume". A ticket that another session is working on is not part of this pause.
Name it in the record, and leave its worktree, branch and issue text alone.

Guide paths start with `.workflow-kit/` in a managed installation.
`docs/monitor.md` is in the separate Workflow Kit checkout.

## Limits

Invoking this skill lets you save work, not advance it.

- It is not an approval or an answer to an open question. Neither is "stop
  here". Record only approvals that were given.
- Commit only this work's files, only on its own branch. Push only that branch,
  and only after initial approval.
- Never commit or push to the default branch or a feature branch, force push,
  skip hooks, merge, or create an issue or pull request.
- Never discard, overwrite, move or stash changes. Never apply or drop a stash.
- Leave unrelated changes and other sessions' work where they are. If you are
  unsure whose a change is, treat it as someone else's.
- Pausing does not end, renew or extend an agreement or standing approval.
- Start no new work.

If a step fails or the host refuses it, record that and continue with the steps
that do not depend on it.

## 1. Stop the workers

Handle only workers this session started.

1. Ask each running worker to hand off and stop. Tell it to leave unfinished
   changes uncommitted, even where a guide says to commit before a handoff,
   because section 3 saves them under the limits above. If the user wants them
   to finish, wait instead. If a worker does not reply, stop it through the
   host. Push nothing here, even where a guide says to push after a handoff or
   when a worker stops. Section 3 pushes. If you cannot confirm that a worker
   stopped, record it as "stopped, not confirmed", list its worktree under "On
   this computer only" and leave that worktree out of section 3.
2. Keep each reply unchanged in the work record. If a reply quotes a credential,
   remove the value and say so. Report what happened under "Host dispatch and
   reporting" in `docs/monitor.md`, and reconcile pending requests. If that
   fails, keep the pending request and record it.
3. Do not accept work just to finish the pause.
4. Leave the monitor writer running. Other work may use it.

## 2. Write the record

Write it before saving the code, so that a later failure leaves something to
resume from. Use `paused.md` in this folder, with the run ID from the monitor or
a short name if there is none:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/<run>/
```

If the folder already holds records of another project or other work, use
another folder name. If this work's `paused.md` exists, read it first and keep
anything still unresolved.

Give new folders mode 0700 and the file mode 0600. If the host blocks this
folder, ask the user. Do not save the record in the project instead.

```markdown
# <Title of the work>

- Status: Paused <UTC time>
- Project: <host/owner/repository>
- Run: <run>
- Issue: <link or None>
- Pull request: <link or None>
- Stage: <stage from the workflow index>
- Next step: <one action>

## Approvals

- Initial: <approver, what it covers and where it is recorded, or Not given>
- Final: <the same, with the revision or, for a standing approval, the branch,
  tickets and when it ends, or Not given>

## Open decisions

- <question, recommendation, and Not answered>

## Branches

- <branch, base, full pushed revision, what is unfinished, checks not run>

## Workers

- <task: accepted, finished but not accepted, or stopped (say if not confirmed),
  and what is left>

## Notes

- <facts and reasons that are not in the issue or pull request>

## Files in this folder

- <name and purpose, with the SHA-256 of any draft shown for approval>

## On this computer only

- <worktree paths, unpushed commits, uncommitted files, stashes, monitor
  folder, pending requests, failed steps and how to finish them>
```

- Link to the issue, pull request and reports. Do not copy them.
- With a parent issue, write `Pull request: None`, and name the ticket to
  continue first in the stage and next step. Each ticket's own stage and pull
  request belong on the parent issue.
- Give every started task one of the three worker states. A worker that was lost
  counts as stopped, even if an earlier session started it. If it may still be
  running, add "not confirmed".
- Keep absolute paths, session IDs and other data about this computer in the
  last section.
- Take the project from the authoritative remote's address, without any user
  name or token. With no remote, use the main checkout's folder name and the
  first commit.
- Name a file that may hold a secret, but never its contents.

## 3. Save the code

List any changes in the default branch's checkout in the record, and leave them
there.

Before initial approval, save no code and list this work's changes in the record
too. Otherwise, find this work's worktrees with `git worktree list`. Leave out
the worktree of any worker recorded as not confirmed, even one that an earlier
session started. For each of the others:

1. List changed and untracked files. Read the diff and every new file.
2. Leave out ignored files, credentials, private data, generated files and
   anything that is not this work's.
3. If the pull request's current head passed review or has final approval, or
   you cannot tell, do not commit or push. List the changes and ask the user,
   because a new commit would cancel that approval or make the review stale.
4. Commit the remaining files by name, so that other staged changes stay out.
   Start the message with `WIP:` and say what is unfinished. Use no closing
   keywords or instructions to skip CI. If a hook refuses the commit, leave the
   files as they are.
5. Check that the commits to push hold only this work and no secrets. If they do
   not, or you cannot tell, do not push. Record why and ask. Otherwise, follow
   "Auto-merge safeguards" in `workflow/publication.md`, then push. If the
   remote refuses or has commits you do not, do not merge, rebase or force.
   Record both revisions and how to finish.
6. If you pushed, confirm with `git ls-remote` that the remote branch is at your
   local revision.

## 4. Update the issue

Before initial approval, publish nothing. Otherwise, if the work has a published
issue, update its Status, or "Where to resume" on a parent issue. Follow "Issue
body and comments" in `workflow/publication.md`.

- Give the same stage as the record everywhere in the Status, and the branch,
  pushed revision, next step and what is waiting on people.
- On a parent issue, do this for each active ticket in this pause, with that
  ticket's own stage and pull request. Say which pushed revisions are unfinished
  `WIP:` commits, which work is not pushed, and which workers were not confirmed
  as stopped. A session that sees only the parent issue must
  not take that work for finished or missing. Bring its lists of waiting and
  made decisions up to date too.
- If a check held work back, say that nobody may push that work or merge its
  ticket until the user decides. Do not say where a possible secret is.
- Post results or reasons that are not recorded yet as a comment. Say which
  results are not accepted.
- Leave out local paths and private host or session data. Post an unapproved
  draft only where the guides allow it.

If there is no issue, publish nothing.

## 5. Check and report

Reread the record, the issue and the remote revisions, and correct the record.
Then tell the user:

- the stage and next step
- what is saved, and where
- what is only on this computer, and why
- what failed, and how to finish it
- which approvals and decisions are still open
- how to continue: invoke `resume-work`, with the record's folder name if needed

Call something saved only if you checked it. Then stop.
