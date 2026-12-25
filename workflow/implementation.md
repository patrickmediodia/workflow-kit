# Implementation

## Worktrees and branches

The first implementer on a ticket creates or reuses the worktree, and reports
its absolute path and branch. Later workers get that path from the orchestrator
and skip this section.

Use one dedicated worktree per group of related changes. On a feature branch,
each ticket pull request needs its own worktree and branch. To set one up:

1. Inspect existing worktrees and their branches. Reuse an existing worktree
   and skip the remaining steps: on a feature branch, only this ticket pull
   request's own; otherwise, the group's.
2. Name the branch `<issue-id>-<issue-slug>` for a numbered issue: unpadded
   number, lowercase kebab-case slug, no provider prefix (for example,
   `12-document-cli-help`).
3. Confirm the branch name and worktree path are unused.
4. Identify the authoritative remote and fetch the latest base branch, which is
   `main` unless your brief names another. If the repository is genuinely
   local-only, confirm and use the local base branch.
5. Create the branch in a separate worktree from that revision (for example,
   `git worktree add -b <branch> <path> origin/<base>` after updating
   `origin/<base>`).

Throughout:

- Keep work pending if the fetch fails or the remote authority or base cannot be
  confirmed.
- Leave unrelated staged, modified or untracked files where they are.
- Resolve branch or path conflicts within project rules. Never force a checkout,
  reset a branch or move unrelated changes.
- Follow the project's process and existing work record if there is no Git.

## Implement and update the plan

- Make only the approved change. Preserve behavior outside scope.
- Consult a library's official documentation for the version in use, as needed,
  when using or changing its integration. Reuse research from planning.
- See [Choosing tests](testing.md#where-to-start) when adding or adapting tests,
  and [show that they can fail](testing.md#show-that-a-test-can-fail).
- Self-review under [check the change](verification.md#check-the-change).
- Commit locally after each finished part and before every handoff. Do not
  push.
- Stop and report why if the approved plan or its
  [reuse decision](planning.md#reuse-or-implement-locally) no longer works. Do
  not redesign it.
- Report material decisions and deviations in your handoff.
- Include pull request text if your brief asks for it. Say whether the real app
  was run, and mark where links and later results go.

## Engineering principles

Apply these in design, code and review, balanced against requirements and
project conventions:

- SOLID, single source of truth, separation of concerns, principle of least
  astonishment and composition over inheritance.
- **DRY.** Extract shared behavior only when its uses have the same meaning.
- **KISS and YAGNI.** Add abstractions only for present requirements.
- **Dependency injection.** Pass in clients, configuration and clocks
  explicitly. Assemble them at entry points.
- **Fail fast.** Validate inputs and preconditions before side effects. Give
  actionable errors and keep state consistent.
- **Boy Scout rule.** Make only small, relevant cleanups within the approved
  scope that preserve behavior. Propose wider ones separately.

## Enforce rules

Agents can miss instructions. In the project's code and its agent instructions,
when a mistake happens twice or one failure would be costly, use the first of
these that works:

1. A design with one source of truth, or one supported way to do the task
2. A type, schema or generated file
3. A lint, script or test that runs locally and as a blocking CI job
4. An instruction, for what needs judgment

For an action that must never happen, use a setting or permission where it
happens, such as the repository or cloud account. Changing one needs the owner's
approval. Use a host hook only if neither works, and name the hosts it misses.

- Show that the check fails on the mistake. Its error says how to fix it.
- If a check cannot run, treat it as failed, never as passed.
- A check never replaces a required approval or independent review.
- Skip a check that would often be wrong, or cost more to maintain than the
  mistakes it prevents.
- Remove an instruction once a check fully covers it. Keep style guide links.
- Script any step that should give the same result every time, even if it has
  never gone wrong.

Change the project's own files for this, never installed Workflow Kit files. In
the contributor guide, keep one table of rules and their checks. List an
unenforced rule only if breaking it would be costly.

## Coding conventions

Every programming or scripting language, including embedded scripts, needs these
documented and in place from its introduction:

- A named, linked style guide
- A linter and any available formatter, configured to match the guide and
  project conventions
- Lint limits on function complexity and the number of arguments, where the
  linter supports them
- How review covers any gap left by these tools
- Compatible tool versions or locked dependencies
- Reproducible local check commands, also run as blocking CI jobs

Each project chooses its own limits. Start from the linter's defaults, and check
that the rules are on, because many linters leave them off. Never raise a limit
or exempt a whole file to make code pass.

When adding a limit to existing code, suppress it for each function already over
it, or use the linter's own baseline, so that new functions are still held to
it. Do not rewrite working code only to meet the limit.

When changing code:

- Preserve stricter project requirements.
- Before handoff, run the checks that
  [verification](verification.md#check-the-change) asks for, with the project's
  configured tools and any locked dependencies.
- Include human review of exceptions and rules the tools cannot enforce.
- Explain targeted suppressions.
- Never write comments or docstrings about history or backwards compatibility.
  Describe what the code does now. History belongs in Git and the work record.

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).

- Use four spaces, an 80-column target, type annotations, Google-style
  docstrings and absolute module imports with qualified member references.
- Keep typing strict.
- Validate JSON shapes and values before use.
- Review permitted exceptions and ambiguous or unresolved imports manually, even
  when lint passes.
- Check that aliases aid readability, and that exemptions for `typing`,
  `typing_extensions` and `collections.abc` serve type checking.

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).

- Use two-space indentation, descriptive names, quoted expansions and explicit
  error handling.
- Lint tracked scripts and Bash in CI workflows with
  [ShellCheck](https://www.shellcheck.net/).
- Check formatting without rewriting files, using
  [shfmt](https://github.com/mvdan/sh): `shfmt -d -i 2 -ci -bn`.
- Review shell semantics, quoting and failure handling.
