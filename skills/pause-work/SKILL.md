---
name: pause-work
description: Save the state of one piece of Workflow Kit work so that a later session can continue it. Invoke explicitly when stopping work for now.
disable-model-invocation: true
---

# Pause work

Pause the work that this session is running, or the work that the user names. If
that could mean several, ask. If there is none, say so and stop. Tickets that
share a parent issue are one piece of work.

Guide paths start with `.workflow-kit/` in a managed installation.
`docs/monitor/README.md` is in the separate Workflow Kit checkout.

## Limits

- Save the work, but do not advance it. Start nothing new, and do not accept a
  worker's result just to finish the pause.
- Only an explicit answer approves something. Invoking this skill or saying
  "stop here" approves nothing and answers no open question.
- Pausing does not end, renew or extend an agreement, a standing approval or a
  delegated approval.
- Leave unrelated changes, and other sessions' tickets, workers, worktrees,
  branches and issue text, alone. Name such a ticket in the record. If you are
  unsure whose a change is, treat it as someone else's.
- Until this work has initial approval, save no code, and push or post nothing
  to GitHub.
- Never commit or push to the default branch or a feature branch, force push,
  skip hooks, merge, or create an issue or pull request.
- Never discard, overwrite, move or stash changes, or apply or drop a stash.

If a step fails or the host refuses it, record that and continue with the steps
that do not depend on it.

## 1. Stop the workers

Stop only the workers that this session started. Leave the monitor writer
running, because other work may use it. Push nothing in this section, even where
a guide says to push.

1. Ask each running worker to stop and hand off without pushing. Tell it to
   leave unfinished changes uncommitted, even where a guide says to commit
   before a handoff. If the user wants a worker to finish, wait instead.
2. If a worker does not reply, stop it through the host. If you cannot confirm
   that it stopped, record it as "stopped, not confirmed".
3. Keep each reply unchanged in the record folder (section 2). Remove any
   credentials from it, and say that you did.
4. Report the result under "Host dispatch and reporting" in
   `docs/monitor/README.md`, and reconcile pending requests. If that fails, keep
   the pending request and record it.

## 2. Write the record

Write the record before you save code. Save it as `paused.md` in this folder.
For `<run>`, use the monitor's run ID, or a short name if there is none:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/<run>/
```

- If the folder holds other work, choose another name. If it holds this work's
  `paused.md`, keep what is still unresolved.
- Give new folders mode 0700 and the file mode 0600.
- If the host blocks the folder, ask the user. Do not use the project instead.

Fill in every line, and write None where there is nothing:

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
- Delegated: <approver, milestone, most plans, plans approved so far, when it
  ends and where it is recorded, or Not given>

## Open decisions

- <question, recommendation, and Not answered>

## Branches

- <each branch, merged ones too: base, full pushed revision, what is unfinished,
  checks not run>

## Workers

- <each started task: accepted, finished but not accepted, or stopped, and what
  is left>

## Notes

- <facts and reasons that are not in the issue, pull request or a review report.
  For a finding in a report, give only the report's link, or its file name if it
  has no link. Write down a finding that is in no report>

## Files in this folder

- <name and purpose, with the SHA-256 of any draft shown for approval>

## On this computer only

- <worktree paths, unpushed commits, uncommitted files, stashes, monitor
  folder, pending requests, failed steps and how to finish them>
```

- **Links.** Link to the issue, pull request and reports. Do not copy them.
- **Parent issue.** Give it as the issue, with `Pull request: None`. Name the
  ticket to continue first under Stage and Next step.
- **Lost workers.** A lost worker counts as stopped, even if an earlier session
  started it. Add "not confirmed" if it may still be running.
- **This computer.** Keep absolute paths, session IDs and similar data only in
  the last section.
- **Project.** Use the authoritative remote's address without any user name or
  token. With no remote, use the main checkout's folder name and first commit.
- **Secrets.** Name a file that may hold one, but never its contents.

## 3. Save the code

List any changes in the default branch's checkout in the record, and leave them
there. Before initial approval, do the same with this work's changes, and go to
section 5.

Otherwise, find this work's worktrees with `git worktree list`, including those
of merged tickets:

- **Worker not confirmed as stopped:** leave its worktree alone, and list it in
  the record.
- **Merged ticket:** commit and push nothing. Record any uncommitted files, and
  any commits that are not in its pull request.
- **Any other worktree:** follow these steps.

1. Read the diff and every new file. Leave out ignored and generated files,
   credentials, private data and anything that is not this work's.
2. If the pull request's head passed review or has final approval, or you cannot
   tell, commit and push nothing. A new commit would cancel that approval or
   make the review stale. List the changes and ask the user.
3. Check that every line of the record is filled in and current. Then run
   `grep -c '^## ' <folder>/paused.md` in its own call. It must print at least 7.
   Read the number before your next call. If a line is missing or out of date, or
   the number is lower, finish section 2 before you commit anything.
4. Commit only on this work's own branch, and push only in step 6. Commit the
   files by name, so that other staged changes stay out. Start the message with
   `WIP:` and say what is unfinished. Use no closing keywords and no instruction
   to skip CI. If a hook refuses, leave the files as they are.
5. Check that every commit to be pushed holds only this work and no secrets. If
   not, or you cannot tell, do not push. Record why and ask.
6. Follow "GitHub commands" and "Auto-merge safeguards" in
   `workflow/publication.md`, then push. If the remote refuses or has commits
   that you do not have, do not merge or rebase. Record both revisions and how
   to finish.
7. Confirm with `git ls-remote` that the remote branch is at your revision.

## 4. Update the issue

Skip this section if there is no published issue, or if this work does not have
initial approval yet. Otherwise, follow "GitHub commands" and "Issue body and
comments" in `workflow/publication.md`.

1. For a single ticket, update Status with the branch, pushed revision, next
   step and what is waiting on people. Use the record's stage wherever this issue
   gives one.
2. For a parent issue, give these under "Where to resume" for each active ticket
   in this pause: branch, pushed revision, next step, what is waiting on people,
   and its own stage and pull request. Update the lists of waiting and
   made decisions, and the Status of each of those tickets' own issues, with
   that ticket's stage.
3. Say which pushed commits are unfinished, which work is not pushed and which
   workers are not confirmed as stopped.
4. If a check held work back, say that nobody may push it or merge its ticket
   until the user decides. Do not say where a possible secret is.
5. Post results and reasons that are not recorded yet as a comment. Say which
   results are not accepted, and credit a worker only with what its reply says.
   Do not claim in the comment that the user has details, unless you gave them.

Leave out local paths and private host or session data. Post an unapproved draft
only where the guides allow it.

## 5. Check and report

Reread the record, the issue, any comment that you posted and the remote
revisions. Correct the record and what you wrote in the issue body. Correct a
wrong comment by posting a new one that links back.

Call something saved only if you checked it. Then tell the user the following,
and stop:

- the stage and next step
- what is saved, and where
- what is only on this computer, and why
- what failed, and how to finish it
- which approvals and decisions are open
- how to continue: invoke `resume-work`, with the record's folder name if needed
