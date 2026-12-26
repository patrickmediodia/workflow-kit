---
name: resume-work
description: Continue paused or interrupted Workflow Kit work in a new session, after checking its saved record against the current state. Invoke explicitly to pick up earlier work.
disable-model-invocation: true
---

# Resume work

Find the saved work, check it against the real state, report, then continue with
what is approved.

Guide paths start with `.workflow-kit/` in a managed installation.
`docs/monitor/README.md` is in the separate Workflow Kit checkout.

## Limits

- Until the user confirms that no other session is working on this, only read
  and run `git fetch`.
- The request to resume, or a reply that only says to continue, approves nothing
  and answers no other question.
- The record is a starting point, not proof. Trust Git, GitHub, CI and saved
  monitor state over it.
- An approval counts only if its original record shows who approved which text
  or revision or, for a standing approval, which branch and tickets.
- Never discard, overwrite, reset or stash changes, or force push.
- Never commit or push to the default branch or a feature branch to recover or
  continue saved work. Only approved steps in the guides may change them.
- In every `gh` command for the project, name its repository:
  `-R <owner>/<repository>`, or the path in `gh api`. If the host is not
  github.com, name it too: first in `-R`, or with `--hostname` in `gh api`.
  Otherwise, `gh` may use another repository, such as Workflow Kit's.

## 1. Find the work

Each run has a subfolder here:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/
```

**If the user names a record folder, run, issue or pull request,** use it, even
if it has no `paused.md`. If its record is for another project, say so and ask
before reading further.

**Otherwise,** look for this project's `paused.md` files:

1. Read only the lines that start with `- Status:` and `- Project:` until a
   record matches. The project is the authoritative remote as
   host/owner/repository or, with no remote, the main checkout's folder name and
   first commit.
2. If one is `Status: Paused`, use it. If several are, list the title, status,
   stage, next step and date of each, and ask.
3. If none is, look for unfinished work in this project's other records, open
   issues, pull requests, branches and worktrees. Give one line to each ticket,
   and one to each branch, worktree or pull request that has no ticket. Never
   put two tickets on one line or table row. On each line, add any sign that
   someone is still working on that item, such as a worker recorded on the issue
   or its parent as dispatched, with no handoff. Call a pull request reviewed or
   approved only if the review names its current head. Otherwise, name the
   revision that the review covers, or say that there is no review, that it
   names no revision or that you have not checked. Ask which to continue, then
   do sections 2 to 4 for only that one. If there is nothing, say so and stop.

Include `Status: Resumed` records in the list in step 2 or 3, and say that
another session may still be using them. Skip a resumed record if its issue is
closed or its pull request is merged.

For other projects, say only how many paused records there are.

## 2. Read

Read `AGENTS.md`, `workflow/README.md` and the guides for the recorded stage.
Read the whole record, and the issue and pull request with all comments.

## 3. Compare

Fetch without merging. Then check:

- **Branches.** Local, remote and recorded revisions, and who made any newer
  commits.
- **Local work.** Files, unpushed commits, stashes and worktrees, whether the
  record lists them or not.
- **Issue and pull request.** Open or closed, head, base, auto-merge, reviews,
  and CI on the current head. Call it reviewed or approved only if the review
  names that head.
- **Merges.** For each merged ticket of this work, whether CI passed and every
  independent review it needed finished on the merged head before the merge.
  Report any where either had not. A Lightweight ticket needs one only if
  project rules require it or `drive-to-completion` drove the ticket.
- **Approvals.** Whether each one still covers the current text or revision or,
  for a standing approval, this ticket and its conditions. Whether drafts still
  match their SHA-256.
- **Agreement.** Whether a `drive-to-completion` agreement still applies. It
  ends, with its standing approval, when its milestone is merged or its agreed
  stopping point is reached. An ended approval covers no merge.
- **Base and guides.** Changes on the base branch since the pause that affect
  this work.
- **Workers.** Saved monitor state and pending requests. A worker recorded as
  dispatched with no handoff may still be running, so say so.

If you cannot check or find something, call it unknown, do not guess, and hold
what depends on it. If the record is missing or contradicts itself, rebuild the
state from these sources. If they do not settle it, ask.

## 4. Report and confirm

In one message, tell the user the following and ask whether to continue. Then
stop and wait for the reply:

- the current stage and state
- what differs from the record, and any ticket that merged too early
- what is approved, what is not, and which decisions are open
- what is missing, or only on this computer
- the next step

Ask each open decision as its own question. Take a bare "yes" or "go on" only as
an answer to whether to continue.

Unless the user has already said, also ask whether another session is working on
this. A ticket that another session holds is not part of this resume. Leave its
worker, worktree, branch and issue text alone, and have the user confirm that no
other session is working on the rest.

Stop even if the user picked this work from a list or already said to go on,
because they have not seen this report.

## 5. Continue

Continue only when the reply to the section 4 report allows it.

1. Follow "Start or resume" in `workflow/README.md`. Use its steps for a parent
   issue for any kind of work, with this record and any issue in place of the
   parent issue. Reuse a worktree that already has the branch. Advance no ticket
   before step 8.
2. Change the record to `Status: Resumed <UTC time>` and correct it. If there is
   none, write one as section 2 of [pause-work](../pause-work/SKILL.md) says,
   with `Status: Resumed`, so that other sessions can see that this work is in
   use. After initial approval, correct the issue too. For a parent issue, also
   correct the issue of each active ticket in this resume.
3. If the work used workers, check that the monitor writer is ready and recover
   their state under `docs/monitor/README.md`. Never start a second writer for
   the same folder.
   - **May still be running** (stop not confirmed, or dispatched with no
     handoff): stop it, or have the user confirm that it ended, before using its
     worktree or starting a new attempt.
   - **Unfinished:** use a new attempt and retire the old one.
   - **Finished but not accepted:** check the handoff and evidence before
     accepting it.
4. Before pushing any commit from before the pause, even where a guide says to
   push, check that it holds only this work and no secrets. If not, or you
   cannot tell, ask instead. Ask too if the pull request's head passed review or
   has final approval, or the issue or record says that the work is held back.
5. Update this work's worktree only if it is clean and can fast-forward.
   Otherwise, report the difference. Ask before updating a checkout of the
   default branch, because other sessions may use it.
6. Tell the next implementer which `WIP:` commits are unfinished and unchecked.
7. Reread the record and the issues from step 2. Correct what is no longer true,
   such as pushed revisions, what is only on this computer and the next step.
   Add your unanswered questions to the open decisions.
8. Continue according to the agreement from section 3:
   - **It still applies:** tell the user, and record on the parent issue, which
     tasks need a new attempt and which `WIP:` commits are unchecked. Then stop.
     Tell the user to invoke `drive-to-completion` with the parent issue,
     because you cannot start it. Name any ticket that another session holds,
     because that skill works on every ticket in the milestone.
   - **It has ended:** say so. Ask whether to make a new one by invoking that
     skill, or to continue one named ticket without it, and wait. For a named
     ticket, continue as under "There is none".
   - **There is none:** continue at the first unmet gate. If it needs an
     approval or decision, show the exact text again and ask.
