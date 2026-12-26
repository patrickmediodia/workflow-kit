---
name: pause-work
description: Save the state of one piece of Workflow Kit work so that a later session can continue it. Invoke explicitly when stopping work for now.
disable-model-invocation: true
---

# Pause work

Save what a new session needs, check that it arrived, then stop.

Pause the work this session is running, or the work the user names. If that
could mean several, ask. If there is none, say so and stop.

Tickets that share a parent issue are one piece of work. Leave out any ticket
that another session is working on: name it in the record, and do not touch its
worktree, branch or issue text.

Guide paths start with `.workflow-kit/` in a managed installation.
`docs/monitor/README.md` is in the separate Workflow Kit checkout.

## Limits

- Save work, do not advance it. Start nothing new, and accept no worker's result
  just to finish the pause.
- Invoking this skill approves nothing and answers no open question, and neither
  does "stop here". Record only approvals that were given. Pausing does not end,
  renew or extend an agreement or standing approval.
- Commit and push only this work's files, on its own branch, after initial
  approval. Before that, save no code and push or post nothing to GitHub.
- Never commit or push to the default branch or a feature branch, force push,
  skip hooks, merge, or create an issue or pull request.
- Never discard, overwrite, move or stash changes, or apply or drop a stash.
- Leave unrelated changes and other sessions' work where they are. If you are
  unsure whose a change is, treat it as someone else's.
- In every `gh` command for the project, name its repository:
  `-R <owner>/<repository>`, or the path in `gh api`. If the host is not
  github.com, name it too: first in `-R`, or with `--hostname` in `gh api`.
  Otherwise, `gh` may use another repository, such as Workflow Kit's.

If a step fails or the host refuses it, record that and continue with the steps
that do not depend on it.

## 1. Stop the workers

Handle only workers this session started. Leave the monitor writer running,
because other work may use it. Push nothing in this section, even where a guide
says to push after a handoff or when a worker stops. Section 3 pushes.

1. Ask each running worker to stop and hand off with its outcome, without
   pushing, and to leave unfinished changes uncommitted, even where a guide says
   to commit before a handoff. If the user wants it to finish, wait instead. If
   it does not reply, stop it through the host.
2. If you cannot confirm that it stopped, record it as "stopped, not confirmed".
3. Keep each reply unchanged in the record folder (section 2), except for
   credentials. Remove those and say so.
4. Report the result under "Host dispatch and reporting" in
   `docs/monitor/README.md`, and reconcile pending requests. If that fails, keep
   the pending request and record it.

## 2. Write the record

Fill in every section before saving code, so that a later failure leaves
something to resume from. Write None rather than leaving a line out. Save it as
`paused.md` in this folder. For `<run>`, use the monitor's run ID, or a short
name if there is none:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/<run>/
```

- If the folder holds other work, choose another folder name. If it holds this
  work's `paused.md`, keep anything still unresolved.
- Give new folders mode 0700 and the file mode 0600.
- If the host blocks the folder, ask the user. Do not use the project instead.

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

- <each branch, merged ones too: base, full pushed revision, what is unfinished,
  checks not run>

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

- **Links:** link to the issue, pull request and reports. Do not copy them.
- **Parent issue:** give it as the issue, and write `Pull request: None`. Name
  the ticket to continue first in the stage and next step.
- **Workers:** list every started task. A lost worker counts as stopped, even if
  an earlier session started it. Add "not confirmed" if it may still be
  running.
- **Project:** use the authoritative remote's address without any user name or
  token. With no remote, use the main checkout's folder name and first commit.
- **This computer:** keep absolute paths, session IDs and similar data in the
  last section.
- **Secrets:** name a file that may hold one, but never its contents.

## 3. Save the code

List changes in the default branch's checkout in the record and leave them
there. Before initial approval, do the same with this work's changes and go to
section 5.

Otherwise, find this work's worktrees with `git worktree list`, including those
of merged tickets:

- **Worker not confirmed as stopped:** leave the worktree alone and list it in
  the record.
- **Merged ticket:** commit and push nothing. Record any uncommitted files, and
  any commits that are not in its pull request.
- **Any other:** follow these steps.

1. Read the diff and every new file. Leave out ignored and generated files,
   credentials, private data and anything that is not this work's.
2. If the pull request's head passed review or has final approval, or you cannot
   tell, commit and push nothing. List the changes and ask the user, because a
   new commit would cancel that approval or make the review stale.
3. Check that the record is complete and current: every line of the section 2
   template is filled in, and `grep -c '^## ' <folder>/paused.md` must print at
   least 7. Run it on its own, in a separate call after writing the record, and
   read the number before the next call. If the record is not complete, finish
   section 2 before you commit anything.
4. Commit the files by name, so that other staged changes stay out. Start the
   message with `WIP:` and say what is unfinished. Use no closing keywords or
   instructions to skip CI. If a hook refuses, leave the files as they are.
5. Check that every commit to be pushed holds only this work and no secrets. If
   not, or you cannot tell, do not push. Record why and ask.
6. Follow "Auto-merge safeguards" in `workflow/publication.md`, then push. If
   the remote refuses or has commits you do not have, do not merge or rebase.
   Record both revisions and how to finish.
7. Confirm with `git ls-remote` that the remote branch is at your revision.

## 4. Update the issue

If there is no published issue, skip this section. Otherwise, follow "Issue body
and comments" in `workflow/publication.md`.

1. For a single ticket, update the Status with the branch, pushed revision, next
   step and what is waiting on people. Give the record's stage everywhere.
2. On a parent issue, give these under "Where to resume" for each active ticket
   in this pause, with its own stage and pull request. Update the lists of
   waiting and made decisions too, and the Status of each such ticket's own
   issue, with that ticket's stage.
3. Say which pushed commits are unfinished, which work is not pushed, and which
   workers are not confirmed as stopped. A later session may see only the issue.
4. If a check held work back, say that nobody may push it or merge its ticket
   until the user decides. Do not say where a possible secret is.
5. Post results and reasons that are not recorded yet as a comment. Say which
   results are not accepted, and credit a worker only with what its reply says.
   Do not say that the user already has details that you have not given yet.

Leave out local paths and private host or session data. Post an unapproved draft
only where the guides allow it.

## 5. Check and report

Reread the record, the issue, any comment you posted and the remote revisions.
Correct the record and what you wrote in the issue body. Correct a wrong comment
by posting another that links back.
Call something saved only if you checked it. Then tell the user, and stop:

- the stage and next step
- what is saved, and where
- what is only on this computer, and why
- what failed, and how to finish it
- which approvals and decisions are open
- how to continue: invoke `resume-work`, with the record's folder name if needed
