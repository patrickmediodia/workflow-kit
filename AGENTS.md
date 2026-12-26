# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates. It does small changes and publication
steps itself, and gives other work to fresh workers. The orchestrator reads the
[workflow index](workflow/README.md) before acting, uses its routes for new
changes and resumed work, checks gates and presents decisions to
designated humans for approval.

If you were dispatched as a worker, follow your brief and role, plus these
project instructions. Read the workflow guides they name. You do not need the
workflow index.

## Start of a session

If `components` in `.workflow-kit/manifest.json` includes `local`, the main
agent starts each session by running `workflow-kit roles --apply` from the
project root, without asking. Workers skip this.

- Say in one line what it fetched, if anything.
- If it fails, say why in one line and continue.
  - For `Invalid component selection.`, say that the command is too old and link
    [the update steps](https://github.com/patrickmediodia/workflow-kit/blob/main/docs/setup/README.md#update-the-command).
  - If the command is missing or cannot read the project, link
    [the setup guide](https://github.com/patrickmediodia/workflow-kit/blob/main/docs/setup/README.md#set-up-a-cloned-project).
- Do not install software, change permissions, run recovery or change an edited
  file.

## Engineering principles

Apply the
[engineering principles](workflow/implementation.md#engineering-principles)
to design and code. Workers read them when their brief says so.

## Enforce rules

Prefer a script, lint or other deterministic check to an instruction, in code
and in agent instructions. Follow
[enforce rules](workflow/implementation.md#enforce-rules) when you add a rule,
repeat a manual step or correct a mistake again.

## Coding conventions

Apply the
[coding conventions](workflow/implementation.md#coding-conventions) and
applicable language guidance to code. Workers read them when their brief says
so. Before handoff, run the checks that
[verification](workflow/verification.md#check-the-change) asks for. When
contributing to Workflow Kit itself, use the contributor-only development checks
and the rules for changing rules in `docs/contributing.md`.

Never write comments about history or backwards compatibility. Describe what the
code does now.

## Writing

Before you draft, edit or shorten documentation, guides, agent instructions,
issues, pull requests, comments on them, briefs or handoffs, start the
`write-docs-and-issues` skill. If you do not have it, read
[Writing](workflow/artifacts.md#writing).

## Save context

- Search first, then read only the lines you need. Read a whole file if it is
  short, or if your task, brief or role needs all of it.
- Do not read a file again unless it changed or you no longer have what you need
  from it.
- Save long command output to a file outside the repository. Show the exit
  status, failures, warnings and skipped checks, and a short summary.

Never skip evidence, required reading or a check to save context. If a shortened
result leaves doubt, read the rest.

## Reflect at ticket completion

The host follows the [reflection procedure](workflow/publication.md#reflection)
once per ticket after merge and any applicable deployment verification, or
immediately on an explicit "remember this" request.
