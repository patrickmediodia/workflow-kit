# Implementation

## Worktrees and branches

The first implementer on a ticket creates the worktree, or reuses the group's
existing one, and reports its absolute path and branch. Later workers get that
path from the orchestrator and skip this section.

- Use one dedicated worktree per group of related changes.
- Name issue branches `<issue-id>-<issue-slug>`: unpadded number, lowercase
  kebab-case slug, no provider prefix (for example, `12-document-cli-help`).
- Inspect existing worktrees and branches first. For a new group, confirm the
  branch name and path are unused.
- Identify the authoritative remote, fetch its latest `main` and branch from
  that fetched revision (for example,
  `git worktree add -b <branch> <path> origin/main`).
- Keep work pending if the fetch fails or the remote authority or base cannot be
  confirmed.
- Leave unrelated staged, modified or untracked files where they are.
- Resolve branch or path conflicts within project rules. Never force a checkout,
  reset a branch or move unrelated changes.
- If the repository is genuinely local-only, confirm and use its local `main`.
- Without Git, follow the project's process and existing work record.

## Implement and update the plan

- Make only the approved change. Preserve behavior outside scope.
- Self-review under [check the change](verification.md#check-the-change). For
  tests, see [Choosing tests](testing.md#where-to-start).
- Commit locally. Do not push.
- If the approved plan or its
  [reuse decision](planning.md#reuse-or-implement-locally) no longer works, stop
  and report why. Do not redesign it.
- Report material decisions and deviations in your handoff.
- If your brief asks for pull request text, include it, say whether the real app
  was run, and mark where links and later results go.

## Engineering principles

Apply these in design, code and review, balanced against requirements and
project conventions:

- DRY, KISS, YAGNI and SOLID
- Dependency injection
- Single source of truth
- Separation of concerns
- Fail fast
- Principle of least astonishment
- Composition over inheritance
- Boy Scout rule: only small, relevant cleanups within the approved scope that
  preserve behavior. Propose wider ones separately.

## Coding conventions

Every programming or scripting language, including embedded scripts, needs these
documented and in place from its introduction:

- A named, linked style guide
- A linter and any available formatter, configured to match the guide and
  project conventions
- Compatible tool versions or locked dependencies
- Reproducible local check commands, also run as blocking CI jobs

Preserve stricter project requirements. Run required checks before handoff with
the project's configured tools and any locked dependencies. Include human review
of exceptions and rules the tools cannot enforce.

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).

- Use four spaces, an 80-column target, type annotations, Google-style
  docstrings and absolute module imports with qualified member references.
- Keep typing strict. Validate JSON shapes and values before use.
- Manually review permitted exceptions and ambiguous or unresolved imports, even
  when lint passes. Aliases must aid readability. Exemptions for `typing`,
  `typing_extensions` and `collections.abc` must serve type checking.
- Required checks cover formatting, lint, types and tests.

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).

- Use two-space indentation, descriptive names, quoted expansions and explicit
  error handling.
- Lint tracked scripts and Bash in CI workflows with
  [ShellCheck](https://www.shellcheck.net/).
- Check formatting without rewriting files, using
  [shfmt](https://github.com/mvdan/sh): `shfmt -d -i 2 -ci -bn`.
- Review shell semantics, quoting and failure handling.
