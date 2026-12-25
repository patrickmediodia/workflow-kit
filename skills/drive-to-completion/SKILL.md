---
name: drive-to-completion
description: Drive the tickets of one Workflow Kit milestone, one after another, until only the owner's decisions are left. Invoke explicitly with a goal or a parent issue.
disable-model-invocation: true
---

# Drive to completion

Carry the current milestone's tickets to the point where only the owner is
needed. Follow the guides for every step. This skill only keeps the list moving.

Guide paths start with `.workflow-kit/` in a managed installation. Files under
`docs/` are in the separate Workflow Kit checkout.

## Limits

- Invoking this skill approves nothing. Neither does silence.
- Never merge into the default branch, or do anything irreversible, without the
  owner's explicit approval of that step.
- Never skip or weaken a check, or widen permissions or settings, to keep going.
  If the host refuses a step, put it on the waiting list.
- Report a result only after reading it from the finished run, for the revision
  it covers. Otherwise, say that it is still running or unknown.

## 1. Agree

Read `workflow/README.md` and follow "Start or resume". If there is no approved
parent issue with a current milestone, plan and get approval for that first. If
a recorded agreement still applies, go to section 2.

Run the checks in `docs/setup/github-settings.md`. Then ask the owner, in one
request, to agree on:

- the milestone, its tickets, their order, and what "done" means
- each ticket plan that is ready for approval
- whether the tickets land together on a feature branch. If so, ask for a
  standing approval under `workflow/approvals.md`. Otherwise, say that every
  merge will wait for them
- anything else to ask first, beyond what the guides already require
- the limits: workers at once (suggest two), failed attempts at the same problem
  (suggest three), and when to stop, such as a time or number of tickets
- any missing protection the checks found, and whether merges into the feature
  branch may continue without it

Record the request and the reply on the parent issue and confirm them. Treat
anything unanswered as not agreed.

## 2. Loop

Repeat until section 3 applies:

1. Reread the parent issue, new messages from the owner, finished handoffs and
   CI results.
2. Choose the ready tickets: plan approved, dependencies merged. Work on several
   at once only within the agreed limit, and only if they change different
   files.
3. Take each one to its next gate.
4. If a ticket needs the owner, add it to the waiting list and continue with the
   others.
5. Update the parent issue.

Finishing a ticket is not a reason to stop or to ask whether to continue.

- **Unplanned ticket.** Have it planned shortly before it is needed, then put
  the plan on the waiting list for approval.
- **New work.** Create no ticket without its approval. Propose it for a later
  milestone, unless this one cannot work without it. Keep the agreed order
  unless there is a real risk.
- **Same problem again.** Count each fix that leaves the same check or finding
  failing. At the agreed number, stop that ticket and any that depend on it, and
  put the cause on the waiting list.
- **Message from the owner.** Answer it and record any change. Pause only the
  work it affects. A new ticket or changed scope needs approval as usual.

Keep two lists on the parent issue:

- **Waiting for the owner:** the question, your recommendation, the alternative
  and what it holds up.
- **Decided for the owner:** the choice, the reason and the alternative. Decide
  only what the approved plans leave open.

## 3. Stop

Stop when the milestone is ready for its final merge, when everything left waits
for the owner, when a limit is reached, or when the owner says so. Start no new
work, let running workers hand off, and save their work as the guides require.

Update the parent issue, then tell the owner, in this order:

1. what needs them
2. what now works
3. what was decided for them
4. what failed, is unfinished or is not verified
5. how to continue: invoke this skill with the parent issue

If the milestone is ready, ask for final approval of its remaining merges. After
they merge, follow "Split large work into milestones" in `workflow/planning.md`.
Do not start the next milestone until the owner chooses.
