---
name: drive-to-completion
description: Drive the tickets of the agreed Workflow Kit milestones, one after another, until only the owner's decisions are left. Invoke explicitly with a goal or a parent issue.
disable-model-invocation: true
---

# Drive to completion

The owner is the designated human in `workflow/approvals.md`. Follow the guides
for every step.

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
  level. A Lightweight ticket gets a fresh reviewer too, although its short path
  uses no workers.
- Report a result only after you read it from the finished run, for the revision
  it covers. Otherwise, say that it is still running or unknown.

## 1. Agree

Read `workflow/README.md` and follow "Start or resume". If there is no approved
parent issue with a current milestone, plan it and get approval first.

Every time, run the commands under "Check" in `docs/setup/github-settings.md`.
Name the project's repository in them, not `{owner}/{repo}`, as "GitHub
commands" in `workflow/publication.md` says. A check that cannot run counts as
missing protection.

An agreement ends, with its standing and delegated approvals, when its last
milestone is merged or its stopping point is reached. The approvals for one
milestone end when it is merged. Plan approvals stay. If a recorded agreement
still applies and the checks find nothing new, confirm again that no other
session is working on these tickets, and go to section 2.

Otherwise, ask the owner, in one request, to agree on what is still missing:

- that no other session is working on these tickets
- the milestone, its tickets, their order, and what "done" means
- each ticket plan that is ready for approval
- whether the tickets land together on a feature branch. If so, ask for a
  standing approval, as `workflow/approvals.md` describes, that ends with this
  agreement. Otherwise, say that every merge will wait for them
- whether you may approve ticket plans yourself. This needs a feature branch. If
  so, ask for a delegated approval, as `workflow/approvals.md` describes, that
  ends with this agreement, and for the most plans that you may approve (suggest
  three). Otherwise, say that every plan will wait for them
- whether to go on to later milestones while earlier ones wait for their merge,
  as "Build on a waiting milestone" in `workflow/publication.md` describes. If
  so, ask which ones, and how many may wait at once (suggest two; with one, each
  starts only after the merge before it). For each, ask for its own standing
  approval, which also covers updates from the earlier milestone, and its own
  delegated approval. Otherwise, say that the next milestone will wait until
  they have approved this one's merge and chosen to continue
- what you may do alone, which is the work that the approved plans and any
  standing or delegated approval cover. Ask which other steps they want you to
  check with them before you take them
- the limits: workers at once (suggest two), failed attempts at the same problem
  (suggest three), and when to stop, such as a time with its time zone or a
  number of merged tickets
- any missing protection that the checks found, and whether merges into the
  feature branch may continue without it

Record the request, the reply and when the agreement ends on the parent issue,
and confirm the record. Treat anything unanswered as not agreed.

Build nothing until the owner agrees on everything except the ticket plans, the
standing approval, the delegated approval, later milestones and missing
protection. After that, an unapproved plan holds up only its ticket. Without a
standing approval, or with missing protection that the owner has not accepted,
only the merges wait.

## 2. Loop

Repeat these steps until section 3 applies:

1. Reread the parent issue, new messages from the owner, finished handoffs and
   CI results.
2. Choose the ready tickets. A ticket is ready when its plan is approved, its
   dependencies are merged and no other started ticket for the same branch
   changes the same files. A started ticket counts until it is merged, dropped
   or held. Work on several at once only within the agreed limit.
3. Take each one to its next gate. Do the same for the feature branch's final
   pull request.
4. If a ticket needs the owner, add it to the waiting list and continue with the
   others.
5. Update the parent issue. Always pass long GitHub text from a file, for
   example with `--body-file`.

Finishing a ticket, or waiting for CI or a worker, is not a reason to stop or to
ask whether to continue.

- **Unplanned ticket.** Have it planned shortly before it is needed. If a
  delegated approval covers the plan, approve and record it as
  `workflow/approvals.md` says. Otherwise, put the plan on the waiting list for
  approval.
- **New work.** If this milestone cannot work without it, treat it as an
  unplanned ticket. Otherwise, propose it on the waiting list for a later
  milestone. Create no ticket before its plan is approved.
- **Order.** Change the agreed order only if there is a real risk, and record
  why you changed it.
- **Same problem again.** Count each fix or rerun that leaves the same check or
  finding failing, and keep the count on the parent issue. At the agreed number,
  stop that ticket and those that depend on it, and put the cause on the waiting
  list. A new ticket for the same problem does not restart the count.
- **Held ticket.** A ticket is held when it is stopped, or when its work cannot
  go on until the owner answers. One that only waits for its merge is not held.
  Continue a held ticket only when it is ready again. First merge its base
  branch into its branch, and renew the affected checks and reviews.
- **Milestone ready.** Ask for final approval of its merges, as section 3 says,
  and continue. If the agreement covers the next milestone, start it when "Build
  on a waiting milestone" in `workflow/publication.md` allows. Follow that
  section too when an earlier milestone changes, merges or is rejected.
- **Message from the owner.** Answer it and record any change. Pause only the
  work that it affects: stop its worker and save the work. A new ticket or
  changed scope needs approval as usual. Get any approval that the change needs,
  record the change, and only then resume that work.

Keep two lists on the parent issue:

- **Waiting for the owner:** the question, your recommendation, the alternative
  and what it holds up.
- **Decided for the owner:** the choice, the reason and the alternative. Decide
  only reversible choices that the approved plans leave open, and never one that
  a plan or the agreement keeps for the owner. If "Changes after approval" in
  `workflow/approvals.md` sends the choice to a planner, have one design it
  first. Also list each plan that you approved, with a link to its approval
  comment and the number approved so far.

## 3. Stop

Stop when every milestone that you may start is ready, everything left waits for
the owner, the agreed stopping point is reached or the owner says so. A milestone
is ready when it waits as defined in "Build on a waiting milestone" in
`workflow/publication.md`.

Start no new work, dispatch no workers and merge nothing. Let running workers
hand off, and save their work as the guides require.

Update the parent issue. Then tell the owner, in this order:

1. what needs them
2. what now works
3. what was decided for them, including each plan that you approved
4. what failed, is unfinished or is not verified
5. how to continue: invoke this skill with the parent issue

For each ready milestone, in order, ask for final approval of its remaining
merges. Once the owner approves, merge them as the guides require. Then follow
"Split large work into milestones" in `workflow/planning.md`. If the agreement
still applies, go back to section 2. Otherwise, do not start the next milestone
until the owner chooses.
