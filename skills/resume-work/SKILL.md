---
name: resume-work
description: Continue paused or interrupted Workflow Kit work in a new session, after checking its saved record against the current state. Invoke explicitly to pick up earlier work.
disable-model-invocation: true
---

# Resume work

Find the saved work, check it against the real state, report, then continue with
what is approved.

Guide paths start with `.workflow-kit/` in a managed installation.
`docs/monitor.md` is in the separate Workflow Kit checkout.

## Limits

- The request to resume is not an approval or an answer to a recorded question.
- The record is a starting point, not proof. For facts, trust Git, GitHub, CI
  and saved monitor state over the record.
- An approval counts only if its original record shows who approved which text
  or revision or, for a standing approval, which branch and tickets.
- Until the user confirms that no other session is working on this, only read
  and run `git fetch`.
- Never discard, overwrite, reset or stash changes, and never force push.
- Never commit or push to the default branch or a feature branch to recover or
  continue saved work. Only approved steps in the guides may change them.

## 1. Find the work

Records are in this folder, one subfolder for each run:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/
```

- **If the user names a record folder, run, issue or pull request,** use it,
  even if it has no `paused.md`. If its record is for another project, say so
  and ask before reading further.
- **Otherwise,** look for `paused.md` files with `Status: Paused` or `Resumed`
  whose `Project` matches this repository's authoritative remote, as
  host/owner/repository. With no remote, match the main checkout's folder name
  and first commit. Read only those two lines until a record matches. Skip a
  resumed one if its issue is closed or its pull request is merged. Otherwise,
  say that another session may still be using it.
  - One paused: use it.
  - Several paused: list the title, status, stage, next step and date of each, and ask.
  - None, or only resumed ones: also look for unfinished work in this project's
    other records, open issues, pull requests, branches and worktrees. Give one
    line for each, with any sign that someone is still working on it. One such
    sign is a worker recorded as dispatched, on the issue or its parent, with no
    handoff. Include the resumed ones. Ask which to continue, then examine only
    that one. If there is nothing, say so and stop.

For work in other projects, say only how many paused records there are.

## 2. Read

Read `AGENTS.md`, then `workflow/README.md` and the guides for the recorded
stage. Read the whole record, and the issue and pull request with all comments.

## 3. Compare

Fetch without merging. Then check:

- **Branches.** Local, remote and recorded revisions, and who made any newer
  commits.
- **Local work.** The files, unpushed commits, stashes and worktrees that the
  record lists, and any it does not.
- **Issue and pull request.** Open or closed, head, base, auto-merge, reviews,
  and CI on the current head.
- **Approvals.** Whether each one still covers the current text or revision or,
  for a standing approval, this ticket and its conditions. Whether drafts still
  match their SHA-256. A `drive-to-completion` agreement ends, with its standing
  approval, when its milestone is merged or its agreed stopping point is
  reached. An ended approval covers no merge.
- **Base and guides.** What changed on the base branch since the pause that
  affects this work.
- **Workers.** The saved monitor state and any pending requests. A worker
  recorded as dispatched with no handoff may still be running, so say so. Leave
  the writer until section 5.

If you cannot check or find something, call it unknown, do not guess where it
is, and hold what depends on it. If the record is missing or contradicts itself,
rebuild the state from these sources. If they do not settle it, ask.

## 4. Report and confirm

In one message, tell the user:

- the current stage and state
- what differs from the record
- what is approved, what is not, and which decisions are open
- what is missing, or only on this computer
- the next step

Ask whether any other session is working on this, unless the user has already
said. Wait for the answer. A ticket that another session holds is not part of
this resume. Leave its worker, worktree, branch and issue text alone, and have
the user confirm that no other session is working on the rest.

## 5. Continue

1. Follow "Start or resume" in `workflow/README.md`. Use its steps for a parent
   issue for any kind of work, with this record and any issue in place of the
   parent issue. Reuse a worktree that already has the branch, and advance no
   ticket before step 7.
2. Change the record to `Status: Resumed <UTC time>` and correct it. After
   initial approval, correct the issue too.
3. If the work used workers, check that the monitor writer is ready and recover
   worker state under `docs/monitor.md`. Never start a second writer for the
   same folder.
   - Stop not confirmed, or dispatched with no handoff: before using its
     worktree or starting a new attempt, stop it or have the user confirm that
     it ended.
   - Unfinished task: use a new attempt and retire the old one.
   - Finished but not accepted: check the handoff and evidence before accepting.
4. Before any push that includes unpushed commits from before the pause, even
   where a guide says to push when a worker stops, check that they hold only
   this work and no secrets. If they do not, or you cannot tell, do not push,
   and ask. Ask first too if the pull request's head passed review or has final
   approval.
5. Update this work's worktree only if it is clean and can fast-forward.
   Otherwise, report the difference. Ask before updating a checkout of the
   default branch, because other sessions may use it.
6. Tell the next implementer which `WIP:` commits are unfinished and unchecked.
7. If the parent issue records a `drive-to-completion` agreement that still
   applies, stop here. Tell the user to invoke that skill with the parent issue,
   because you cannot start it yourself. Name any ticket that another session
   holds, because that skill covers them all.

   If the agreement has ended, say so. Ask whether to agree on a new one by
   invoking that skill, or to continue one named ticket without it, and wait for
   the answer.

   Otherwise, continue at the first unmet gate. If it needs an approval or
   decision, show the exact text again and ask.
