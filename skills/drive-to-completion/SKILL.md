---
name: drive-to-completion
description: Drive the tickets of one Workflow Kit milestone, one after another, until only the owner's decisions are left. Invoke explicitly with a goal or a parent issue.
disable-model-invocation: true
---

# Drive to completion

Carry the current milestone's tickets to the point where only the owner is
needed. Follow the guides for every step. This skill only keeps the list moving.
The owner is the designated human in `workflow/approvals.md`.

Guide paths start with `.workflow-kit/` in a managed installation. Files under
`docs/` are in the separate Workflow Kit checkout. If there is none, read them
at https://github.com/patrickmediodia/workflow-kit, at the installed revision.

## Limits

- Invoking this skill approves nothing. Neither does silence.
- Never merge into the default branch, or do anything irreversible, without the
  owner's explicit approval of that step.
- Never skip or weaken a check, or widen permissions or settings, to keep going.
  If the host refuses a step, put it on the waiting list.
- Give every ticket an independent review before it merges, whatever its risk
  level.
- Report a result only after reading it from the finished run, for the revision
  it covers. Otherwise, say that it is still running or unknown.
- In every `gh` command for the project, name its repository:
  `-R <owner>/<repository>`, or the path in `gh api`. If the host is not
  github.com, name it too: first in `-R`, or with `--hostname` in `gh api`.
  Otherwise, `gh` may use another repository, such as Workflow Kit's.

## 1. Agree

Read `workflow/README.md` and follow "Start or resume". If there is no approved
parent issue with a current milestone, plan and get approval for that first.

Run the checks in `docs/setup/github-settings.md` every time. A check that
cannot run counts as missing protection. If a recorded agreement still applies
and the checks find nothing new, confirm again that no other session is working
on these tickets, then go to section 2. An agreement ends, with its standing
approval, when its milestone is merged or its stopping point is reached. Plan
approvals stay. Otherwise, ask the owner, in one request, to agree on what is
still missing:

- that no other session is working on these tickets
- the milestone, its tickets, their order, and what "done" means
- each ticket plan that is ready for approval
- whether the tickets land together on a feature branch. If so, ask for a
  standing approval under `workflow/approvals.md` that ends with this
  agreement. Otherwise, say that every merge will wait for them
- what you may do alone: the work that the approved plans and any standing
  approval cover. Ask what else they want to be asked first
- the limits: workers at once (suggest two), failed attempts at the same problem
  (suggest three), and when to stop, such as a clock time with its time zone, or
  a number of merged tickets
- any missing protection the checks found, and whether merges into the feature
  branch may continue without it

Record the request, the reply and when the agreement ends on the parent issue,
and confirm them. Treat anything unanswered as not agreed.

Build nothing until everything except the ticket plans, the standing approval
and missing protection is agreed. After that, an unapproved plan holds up only
its ticket. Without a standing approval, or with missing protection the owner
has not accepted, only the merges wait.

## 2. Loop

Repeat until section 3 applies:

1. Reread the parent issue, new messages from the owner, finished handoffs and
   CI results.
2. Choose the ready tickets: plan approved, dependencies merged, and no other
   started ticket changes the same files. A started ticket counts until it is
   merged or dropped. Work on several at once only within the agreed limit.
3. Take each one to its next gate. Do the same for the feature branch's final
   pull request.
4. If a ticket needs the owner, add it to the waiting list and continue with the
   others.
5. Update the parent issue. Always pass long GitHub text from a file, for
   example with `--body-file`.

Finishing a ticket, or waiting for CI or a worker, is not a reason to stop or to
ask whether to continue.

- **Unplanned ticket.** Have it planned shortly before it is needed, then put
  the plan on the waiting list for approval.
- **New work.** Create no ticket without its approval. Propose it for a later
  milestone, unless this one cannot work without it. Keep the agreed order
  unless there is a real risk, and log the reason. Put proposals on the waiting
  list.
- **Same problem again.** Count each fix or rerun that leaves the same check or
  finding failing, and keep the count on the parent issue. At the agreed number,
  stop that ticket and any that depend on it, and put the cause on the waiting
  list.
- **Message from the owner.** Answer it and record any change. Pause only the
  work it affects: stop its worker, save the work, and resume once the change is
  recorded. A new ticket or changed scope needs approval as usual.

Keep two lists on the parent issue:

- **Waiting for the owner:** the question, your recommendation, the alternative
  and what it holds up.
- **Decided for the owner:** the choice, the reason and the alternative. Decide
  only reversible choices that the approved plans leave open, and never one that
  a plan or the agreement keeps for the owner.

## 3. Stop

Stop when the milestone is ready, when everything left waits for the owner, when
the agreed stopping point is reached, or when the owner says so. Ready means
that CI and review have passed and only merges into the default branch are left.

Start no new work, dispatch no workers and merge nothing. Let running workers
hand off, and save their work as the guides require.

Update the parent issue, then tell the owner, in this order:

1. what needs them
2. what now works
3. what was decided for them
4. what failed, is unfinished or is not verified
5. how to continue: invoke this skill with the parent issue

If the milestone is ready, ask for final approval of its remaining merges. Once
the owner approves, merge them as the guides require, then follow "Split large
work into milestones" in `workflow/planning.md`. Do not start the next milestone
until the owner chooses.
