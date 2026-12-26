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

- Until the user confirms that no other session is working on this work, only
  read and run `git fetch`. The one exception: when you see that auto-merge is
  on for a pull request of this work, disable it then, without waiting for that
  confirmation. Follow "GitHub commands" and "Auto-merge safeguards" in
  `workflow/publication.md`, and say that you did.
- Leave other sessions' tickets, workers, worktrees, branches and issue text
  alone.
- Only an explicit answer approves something. A request to resume, or a reply
  that only says to continue, approves nothing and answers no other question.
- An approval counts only if its original record shows who approved which text
  or revision or, for a standing approval, which branch and tickets.
- The record is a starting point, not proof. Trust Git, GitHub, CI and saved
  monitor state over it.
- Never discard, overwrite, reset or stash changes, or force push.
- Never commit or push to the default branch or a feature branch to recover or
  continue saved work. Only approved steps in the guides may change them.

## 1. Find the work

Each run has a subfolder here:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/
```

If the user names a record folder, run, issue or pull request, use it, even if
it has no `paused.md`. If its record is for another project, say so and ask
before you read further.

Otherwise, look for this project's `paused.md` files. Read only the lines of a
file that start with `- Status:` and `- Project:`, unless they show that it is
this project's. The project is the authoritative remote as host/owner/repository
or, with no remote, the main checkout's folder name and first commit.

A `Status: Resumed` record may be in use by another session. Skip it if its
issue is closed or its pull request is merged. Then:

- **One record, and it is `Status: Paused`:** use it.
- **Several records, at least one Paused:** list each with its title, status,
  stage, next step and date. Say that another session may be using each Resumed
  one, and ask which to continue.
- **No Paused record:** look for unfinished work in this project's Resumed
  records, open issues, pull requests, branches and worktrees. List it as below,
  and ask which to continue. If there is nothing, say so and stop.

In that list of unfinished work:

- Give one line to each ticket, and one to each branch, worktree or pull request
  that has no ticket. Never put two tickets on one line or table row.
- Add any sign that someone is still working on an item, such as a Resumed
  record, or a worker that the issue or its parent shows as dispatched with no
  handoff.
- Call a pull request reviewed or approved only if the review names its current
  head. Otherwise, give the revision that the review covers, or say that there
  is no review, that it names no revision or that you have not checked.

Do sections 2 to 4 for one piece of work only: the one record that you use, or
the work that the user picks. For other projects, say
only how many paused records there are.

## 2. Read

Read `AGENTS.md`, `workflow/README.md` and the guides for the recorded stage.
Read the whole record, and the issue and pull request with all comments.

## 3. Compare

Fetch without merging. Then check:

- **Branches:** local, remote and recorded revisions, and who made any newer
  commits.
- **Local work:** files, unpushed commits, stashes and worktrees, whether the
  record lists them or not.
- **Issue and pull request:** open or closed, head, base, auto-merge, reviews,
  and CI on the current head. Call it reviewed or approved only if the review
  names that head.
- **Merges:** for each merged ticket of this work, whether CI passed and every
  independent review that it needed finished on the merged head before the
  merge. Report each ticket that merged before either had finished. A
  Lightweight ticket needs a review only if project rules require one or
  `drive-to-completion` drove it.
- **Approvals:** whether each one still covers the current text or revision or,
  for a standing approval, this ticket and its conditions. Check that drafts
  still match their SHA-256.
- **Agreement:** whether a `drive-to-completion` agreement still applies. It
  ends, with its standing approval, when its milestone is merged or its agreed
  stopping point is reached. An ended approval covers no merge.
- **Base and guides:** changes on the base branch since the pause that affect
  this work.
- **Workers:** saved monitor state and pending requests. A worker recorded as
  dispatched with no handoff may still be running, so say so.

If you cannot check or find something, call it unknown, do not guess, and hold
what depends on it. If the record is missing or contradicts itself, rebuild the
state from these sources. If they do not settle it, ask.

## 4. Report and confirm

In one message, give the user the following and ask whether to continue:

- the current stage and state
- what differs from the record, and any ticket that merged too early
- what is approved, what is not, and which decisions are open
- what is missing, or only on this computer
- the next step

Ask each open decision as its own question. Take a bare "yes" or "go on" only as
an answer to whether to continue.

Unless the user has already said, also ask whether another session is working on
this. A ticket that another session holds is not part of this resume. Have the
user confirm that no other session is working on the rest.

Then stop and wait for the reply. Do this even if the user picked this work from
a list or already said to go on, because they have not seen this report.

## 5. Continue

Continue only when, and as far as, the reply to the section 4 report allows it.

1. Follow "Start or resume" in `workflow/README.md`, and read the guides that
   its first step names before you write anything. Use its steps for a parent
   issue for any kind of work. Without a parent issue, use this record, and the
   work's issue if it has one, where those steps name the parent issue. Reuse a
   worktree that already has the branch. Advance no ticket before step 8.
2. Change the record to `Status: Resumed <UTC time>` and correct it, so that
   other sessions can see that this work is in use. If there is no record, write
   one as section 2 of [pause-work](../pause-work/SKILL.md) says, with that
   status. After initial approval, correct the issue too. For a parent issue,
   also correct the issue of each active ticket in this resume.
3. If the work used workers, check that the monitor writer is ready, then
   recover their state under `docs/monitor/README.md`. Never start a second
   writer for the same folder. If a worker may still be running (stop not
   confirmed, or dispatched with no handoff), stop it, or have the user confirm
   that it ended, before you use its worktree or start a new attempt.
4. Before you push any commit from before the pause, even where a guide says to
   push, check that it holds only this work and no secrets. If not, or you
   cannot tell, ask instead. Ask too if the pull request's head passed review or
   has final approval, or the issue or record says that the work is held back.
5. Update this work's worktree only if it is clean and can fast-forward.
   Otherwise, report the difference. Ask before you update a checkout of the
   default branch, because other sessions may use it.
6. Tell the next implementer which `WIP:` commits are unfinished and unchecked.
7. Reread the record and the issues from step 2. Correct what is no longer true,
   such as pushed revisions, what is only on this computer and the next step.
   Add your unanswered questions to the open decisions.
8. Continue according to the agreement from section 3:
   - **It still applies:** record on the parent issue which tasks need a new
     attempt and which `WIP:` commits are unchecked, and tell the user. Then
     stop, and tell the user to invoke `drive-to-completion` with the parent
     issue, because you cannot start it. Name any ticket that another session
     holds, because that skill works on every ticket in the milestone.
   - **It has ended:** say so. Ask whether to make a new one by invoking that
     skill, or to continue one named ticket without it, and wait. Continue a
     named ticket as under "There is none".
   - **There is none:** continue at the first unmet gate. If it needs an
     approval or decision, show the exact text again and ask.
